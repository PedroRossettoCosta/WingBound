"""Retarget Unreal mannequin clips (JSON from tools/unreal/export_clips.py) onto the Roblox R15 rig.

    python -I tools/mocap/retarget.py <clip.json> <OutName> [--socket bone px py pz pitch yaw roll]

Steps (same idea as the reference workflow):
  1. 70 bones -> 15 parts: each R15 part copies the world rotation of its source bone, through a fixed
     offset measured in the rest pose (limbs aim along the real bone, so twist comes from the source).
  2. Sword: rigidly attached to the right hand (grip offset measured from the clip's socket).
  3. Left hand: when the source left hand is on the handle, two-bone IK puts it on the R15 handle.
  4. Every frame is checked for the blade passing through the torso/head; the count is printed.
  5. Writes src/Shared/Mocap/<OutName>.luau: per-frame joint Transforms (quaternions) + Root offset,
     the sword grip CFrame, and the strike times (sword-tip speed peaks).
"""
import json
import math
import re
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(__file__))
from ue_math import frame_y_z, mat_to_quat, quat_to_mat, rotator_to_quat, ue_pos, ue_rot, unit  # noqa: E402

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))

# ---- R15 rig (measured in Studio from the Sparring Partner; all rig attachments have identity rotation) ----
ATT = {
    ("HumanoidRootPart", "Root"): (0, -1.0, 0), ("LowerTorso", "Root"): (0, -0.2, 0),
    ("LowerTorso", "Waist"): (0, 0.2, 0), ("UpperTorso", "Waist"): (0, -0.849, 0),
    ("UpperTorso", "Neck"): (0, 0.849, 0), ("Head", "Neck"): (0, -0.576, 0),
    ("UpperTorso", "RightShoulder"): (0.972, 0.598, 0), ("RightUpperArm", "RightShoulder"): (-0.501, 0.419, 0),
    ("RightUpperArm", "RightElbow"): (0, -0.355, 0), ("RightLowerArm", "RightElbow"): (0, 0.275, 0),
    ("RightLowerArm", "RightWrist"): (0, -0.532, 0), ("RightHand", "RightWrist"): (0, 0.132, 0),
    ("UpperTorso", "LeftShoulder"): (-0.972, 0.598, 0), ("LeftUpperArm", "LeftShoulder"): (0.501, 0.419, 0),
    ("LeftUpperArm", "LeftElbow"): (0, -0.355, 0), ("LeftLowerArm", "LeftElbow"): (0, 0.275, 0),
    ("LeftLowerArm", "LeftWrist"): (0, -0.532, 0), ("LeftHand", "LeftWrist"): (0, 0.132, 0),
    ("LowerTorso", "RightHip"): (0.498, -0.2, 0), ("RightUpperLeg", "RightHip"): (0, 0.471, 0),
    ("RightUpperLeg", "RightKnee"): (0, -0.449, 0), ("RightLowerLeg", "RightKnee"): (0, 0.413, 0),
    ("RightLowerLeg", "RightAnkle"): (0, -0.596, 0), ("RightFoot", "RightAnkle"): (0, 0.106, 0),
    ("LowerTorso", "LeftHip"): (-0.498, -0.2, 0), ("LeftUpperLeg", "LeftHip"): (0, 0.471, 0),
    ("LeftUpperLeg", "LeftKnee"): (0, -0.449, 0), ("LeftLowerLeg", "LeftKnee"): (0, 0.413, 0),
    ("LeftLowerLeg", "LeftAnkle"): (0, -0.596, 0), ("LeftFoot", "LeftAnkle"): (0, 0.106, 0),
}
# joint: (parent part, child part)
JOINTS = {
    "Root": ("HumanoidRootPart", "LowerTorso"), "Waist": ("LowerTorso", "UpperTorso"), "Neck": ("UpperTorso", "Head"),
    "RightShoulder": ("UpperTorso", "RightUpperArm"), "RightElbow": ("RightUpperArm", "RightLowerArm"),
    "RightWrist": ("RightLowerArm", "RightHand"),
    "LeftShoulder": ("UpperTorso", "LeftUpperArm"), "LeftElbow": ("LeftUpperArm", "LeftLowerArm"),
    "LeftWrist": ("LeftLowerArm", "LeftHand"),
    "RightHip": ("LowerTorso", "RightUpperLeg"), "RightKnee": ("RightUpperLeg", "RightLowerLeg"),
    "RightAnkle": ("RightLowerLeg", "RightFoot"),
    "LeftHip": ("LowerTorso", "LeftUpperLeg"), "LeftKnee": ("LeftUpperLeg", "LeftLowerLeg"),
    "LeftAnkle": ("LeftLowerLeg", "LeftFoot"),
}
JOINT_ORDER = list(JOINTS.keys())
# part: (source bone, aim child bone or None for "upright, facing forward" parts)
SOURCE = {
    "LowerTorso": ("pelvis", None), "UpperTorso": ("spine_03", None), "Head": ("head", None),
    "RightUpperArm": ("upperarm_r", "lowerarm_r"), "RightLowerArm": ("lowerarm_r", "hand_r"),
    "RightHand": ("hand_r", "middle_01_r"),
    "LeftUpperArm": ("upperarm_l", "lowerarm_l"), "LeftLowerArm": ("lowerarm_l", "hand_l"),
    "LeftHand": ("hand_l", "middle_01_l"),
    "RightUpperLeg": ("thigh_r", "calf_r"), "RightLowerLeg": ("calf_r", "foot_r"), "RightFoot": ("foot_r", "ball_r"),
    "LeftUpperLeg": ("thigh_l", "calf_l"), "LeftLowerLeg": ("calf_l", "foot_l"), "LeftFoot": ("foot_l", "ball_l"),
}
# Torso/head boxes for the blade check (half sizes, studs, slightly shrunk so grazing doesn't count)
BODY_BOXES = {"UpperTorso": (0.9, 0.8, 0.45), "LowerTorso": (0.9, 0.2, 0.45), "Head": (0.5, 0.55, 0.5)}
HIP_HEIGHT = 2.19  # LowerTorso root attachment above the ground, studs
GAME_BLADE = (0.3, 4.4)  # game sword blade from grip: start, end (studs along -Y of the grip frame)
SWORD_SOCKET = ("middle_01_r", (-3.23, 4.25, 0.31), (-3.9, -45.68, -17.08))  # TC Sword pack socket
SOURCE_BLADE = (0.0, 108.0)  # source sword: grip -> tip along socket +Z (cm)
SOURCE_HANDLE = (-31.0, 0.0)


# unarmed strike points (part, offset in the part frame): fists and toes
UNARMED_TIPS = [("RightHand", (0, -0.15, 0)), ("LeftHand", (0, -0.15, 0)),
                ("RightFoot", (0, 0, -0.4)), ("LeftFoot", (0, 0, -0.4))]


def att(part, joint):
    return np.array(ATT[(part, joint)], dtype=float)


def load(path):
    with open(path) as f:
        return json.load(f)


def convert(d):
    """Source data -> per-frame dicts of Roblox-space positions (studs, root-relative) and rotations."""
    scale = HIP_HEIGHT / d["ref_world"]["pelvis"][2]

    def conv(world):
        pos = {b: ue_pos(v[:3]) * scale for b, v in world.items()}
        rot = {b: ue_rot(quat_to_mat(v[3:])) for b, v in world.items()}
        return pos, rot

    rest = conv(d["ref_world"])
    frames = [conv(f["world"]) for f in d["frames"]]
    return scale, rest, frames


def aligned_rest(part, rest_pos):
    bone, child = SOURCE[part]
    if child is None:
        return np.eye(3)
    v = rest_pos[child] - rest_pos[bone]
    if part.endswith("Foot"):
        z = unit(-np.array([v[0], 0.0, v[2]]))
        y = np.array([0.0, 1.0, 0.0])
        return np.column_stack([np.cross(y, z), y, z])
    return frame_y_z(-v, np.array([0.0, 0.0, 1.0]))


class CF:
    def __init__(self, r=None, p=None):
        self.r = np.eye(3) if r is None else r
        self.p = np.zeros(3) if p is None else np.asarray(p, dtype=float)

    def __mul__(self, o):
        return CF(self.r @ o.r, self.p + self.r @ o.p)

    def inv(self):
        return CF(self.r.T, -self.r.T @ self.p)

    def point(self, v):
        return self.p + self.r @ v


def fk(rots, root_offset):
    """World CFrames of all parts (HRP at origin) given each part's world rotation and the Root offset."""
    world = {"HumanoidRootPart": CF()}
    for j in JOINT_ORDER:
        parent, child = JOINTS[j]
        p0 = world[parent]
        a0 = p0.point(att(parent, j))
        if j == "Root":
            a0 = a0 + root_offset
        r = rots[child]
        world[child] = CF(r, a0 - r @ att(child, j))
    return world


def two_bone(shoulder, target, pole, L1, L2):
    """Elbow position for a 2-bone chain reaching target, bending toward pole."""
    d = target - shoulder
    dist = np.clip(np.linalg.norm(d), abs(L1 - L2) + 1e-3, L1 + L2 - 1e-3)
    dirv = unit(d)
    a = (L1 * L1 - L2 * L2 + dist * dist) / (2 * dist)
    h = math.sqrt(max(L1 * L1 - a * a, 0.0))
    side = pole - dirv * np.dot(pole, dirv)
    side = unit(side) if np.linalg.norm(side) > 1e-6 else unit(np.cross(dirv, [1.0, 0, 0]))
    return shoulder + dirv * a + side * h, shoulder + dirv * dist


def seg_box_hits(a, b, box_cf, half):
    """Does segment a-b pass through an oriented box?"""
    la, lb = box_cf.inv().point(a), box_cf.inv().point(b)
    t0, t1 = 0.0, 1.0
    dvec = lb - la
    for i in range(3):
        if abs(dvec[i]) < 1e-9:
            if abs(la[i]) > half[i]:
                return False
            continue
        u0 = (-half[i] - la[i]) / dvec[i]
        u1 = (half[i] - la[i]) / dvec[i]
        if u0 > u1:
            u0, u1 = u1, u0
        t0, t1 = max(t0, u0), min(t1, u1)
        if t0 > t1:
            return False
    return True


def grip_from_module(name):
    """Reuse the R15 sword grip of an already generated clip (for clips that carry no sword)."""
    text = open(os.path.join(REPO, "src", "Shared", "Mocap", name + ".luau")).read()
    vals = [float(v) for v in re.search(r"grip = CFrame\.new\(([^)]*)\)", text).group(1).split(",")]
    return CF(np.array(vals[3:]).reshape(3, 3), np.array(vals[:3]))


def joint_row(world, root_offset):
    row = []
    for j in JOINT_ORDER:
        parent, child = JOINTS[j]
        q = mat_to_quat(world[parent].r.T @ world[child].r)
        if q[3] < 0:
            q = -q
        row.extend(round(float(x), 4) for x in q)
    row.extend(round(float(x), 4) for x in root_offset)
    return row


def main():
    src, out_name = sys.argv[1], sys.argv[2]
    reuse_grip = sys.argv[sys.argv.index("--grip-from") + 1] if "--grip-from" in sys.argv else None
    in_place = "--in-place" in sys.argv  # strip the root bone's travel (root-motion clips: the game moves the character)
    unarmed = "--unarmed" in sys.argv  # no sword: strikes = fist/foot speed peaks (--strike-limb RightFoot to force one)
    d = load(src)
    if "spine_05" in d["bones"]:  # UE5 Manny: five spine bones
        SOURCE["UpperTorso"] = ("spine_05", None)
    scale, (rest_pos, rest_rot), frames = convert(d)
    fps = d["fps"]
    offsets = {part: rest_rot[SOURCE[part][0]].T @ aligned_rest(part, rest_pos) for part in SOURCE}

    sock_bone, sock_p, sock_r = SWORD_SOCKET
    sock_q = quat_to_mat(rotator_to_quat(*sock_r))
    pelvis_rest = rest_pos["pelvis"]

    L1 = np.linalg.norm(att("LeftUpperArm", "LeftElbow") - att("LeftUpperArm", "LeftShoulder"))
    L2 = np.linalg.norm(att("LeftLowerArm", "LeftWrist") - att("LeftLowerArm", "LeftElbow"))

    out_frames, tips, hits, grip_cf = [], [], 0, None
    limb_pts = []
    grip_w = 0.0
    for fi, (pos, rot) in enumerate(frames):
        rots = {part: rot[SOURCE[part][0]] @ offsets[part] for part in SOURCE}
        root_offset = pos["pelvis"] - pelvis_rest
        if in_place:
            root_offset = root_offset - np.array([pos["root"][0], 0.0, pos["root"][2]])
        world = fk(rots, root_offset)

        if unarmed:
            limb_pts.append([world[p].point(np.array(o, dtype=float)) for p, o in UNARMED_TIPS])
            out_frames.append(joint_row(world, root_offset))
            continue

        # sword in source (Roblox axes, studs): socket frame, blade along socket +Z
        hand = world["RightHand"]
        if reuse_grip:
            if grip_cf is None:
                grip_cf = grip_from_module(reuse_grip)
            sword = hand * grip_cf
            blade_r15 = -sword.r[:, 1]
            g = sword.p
            tips.append(g + blade_r15 * GAME_BLADE[1])
            a, b = g + blade_r15 * GAME_BLADE[0], g + blade_r15 * GAME_BLADE[1]
            if any(seg_box_hits(a, b, world[p], np.array(h)) for p, h in BODY_BOXES.items()):
                hits += 1
            out_frames.append(joint_row(world, root_offset))
            continue
        # socket = bone position + bone rotation * socket offset (computed in UE space, then converted)
        bone_world = d["frames"][fi]["world"][sock_bone]
        bone_r_ue = quat_to_mat(bone_world[3:])
        grip_src = ue_pos(np.array(bone_world[:3]) + bone_r_ue @ np.array(sock_p)) * scale
        blade_dir = unit(ue_pos(bone_r_ue @ sock_q @ np.array([0.0, 0.0, 1.0])))
        edge_dir = unit(ue_pos(bone_r_ue @ sock_q @ np.array([1.0, 0.0, 0.0])))

        # grip CFrame relative to the R15 right hand (measured on the first frame, then constant)
        hand = world["RightHand"]
        if grip_cf is None:
            hand_src_wrist = pos["hand_r"]
            # grip point relative to the source wrist, expressed in the (source-aligned) hand part frame
            local = rots["RightHand"].T @ (grip_src - hand_src_wrist)
            y = -blade_dir  # game sword: -Y of the grip frame = blade
            r = frame_y_z(y, edge_dir)
            grip_cf = CF(rots["RightHand"].T @ r, att("RightHand", "RightWrist") + local)
        sword = hand * grip_cf
        blade_r15 = -sword.r[:, 1]
        g = sword.p
        tips.append(g + blade_r15 * GAME_BLADE[1])

        # left hand on the handle?
        rel = pos["hand_l"] - grip_src
        along = np.dot(rel, blade_dir) / scale
        perp = np.linalg.norm(rel - blade_dir * np.dot(rel, blade_dir)) / scale
        on_handle = SOURCE_HANDLE[0] - 10 <= along <= SOURCE_HANDLE[1] + 5 and perp < 22
        grip_w += ((1.0 if on_handle else 0.0) - grip_w) * 0.35
        if grip_w > 0.02:
            # wrist target: same offset from the handle as in the source, on the R15 sword
            wrist_off = (pos["hand_l"] - (grip_src + blade_dir * np.dot(rel, blade_dir)))
            handle_pt = g + blade_r15 * (along * scale) * 1.0
            target = handle_pt + wrist_off
            ut = world["UpperTorso"]
            shoulder = ut.point(att("UpperTorso", "LeftShoulder"))
            # the R15 upper arm's shoulder attachment is offset from the arm axis; aim from the pivot
            elbow_src = pos["lowerarm_l"]
            pole = elbow_src - pos["upperarm_l"]
            fk_wrist = world["LeftLowerArm"].point(att("LeftLowerArm", "LeftWrist"))
            target = fk_wrist + (target - fk_wrist) * grip_w
            elbow, wrist = two_bone(shoulder, target, pole, L1, L2)
            # rebuild upper/lower arm rotations: Y axis along -(segment), keep source twist hint for Z
            ua_r = frame_y_z(-(elbow - shoulder), rots["LeftUpperArm"][:, 2])
            la_r = frame_y_z(-(wrist - elbow), rots["LeftLowerArm"][:, 2])
            rots["LeftUpperArm"], rots["LeftLowerArm"] = ua_r, la_r
            world = fk(rots, root_offset)

        # blade through the body?
        a, b = g + blade_r15 * GAME_BLADE[0], g + blade_r15 * GAME_BLADE[1]
        if any(seg_box_hits(a, b, world[p], np.array(h)) for p, h in BODY_BOXES.items()):
            hits += 1

        out_frames.append(joint_row(world, root_offset))

    strike_limbs = []
    if unarmed:
        # strikes: the single fastest fist/foot peak (one strike per unarmed clip); limb = whose peak it is
        pts = np.array(limb_pts)  # frames x 4 x 3
        sp = np.r_[np.zeros((1, pts.shape[1])), np.linalg.norm(np.diff(pts, axis=0), axis=2) * fps]
        sm = np.stack([np.convolve(sp[:, k], np.ones(3) / 3, mode="same") for k in range(sp.shape[1])], axis=1)
        limb = int(sm.max(axis=0).argmax())
        if "--strike-limb" in sys.argv:  # e.g. a spinning kick whose arms swing faster than the kicking foot
            want = sys.argv[sys.argv.index("--strike-limb") + 1]
            limb = [n for n, _ in UNARMED_TIPS].index(want)
        grip_cf = CF()
        speed = sp[:, limb]
    else:
        # strikes: sword tip speed peaks (studs/s), at least 0.35 s apart
        tips = np.array(tips)
        speed = np.r_[0, np.linalg.norm(np.diff(tips, axis=0), axis=1) * fps]
    smooth = np.convolve(speed, np.ones(3) / 3, mode="same")
    thresh = max(25.0, 0.45 * smooth.max())
    strikes = []
    for i in range(1, len(smooth) - 1):
        if smooth[i] >= thresh and smooth[i] >= smooth[i - 1] and smooth[i] >= smooth[i + 1]:
            if not strikes or (i - strikes[-1]) / fps > 0.35:
                strikes.append(i)
            elif smooth[i] > smooth[strikes[-1]]:
                strikes[-1] = i
    strike_times = [round(i / fps, 3) for i in strikes]
    if unarmed:
        # the hit lands where the fist/foot is furthest forward, near its speed peak (a hook is fastest
        # mid-arc, beside the head, and only reaches the target at the end of the arc)
        peak_i = int(np.argmax(smooth))
        win = range(max(0, peak_i - int(0.15 * fps)), min(len(pts), peak_i + int(0.2 * fps) + 1))
        strikes = [min(win, key=lambda i: pts[i, limb, 2])]
        if "--strike-at-peak" in sys.argv:  # the first fist version: hit = speed peak itself
            strikes = [peak_i]
        strike_times = [round(strikes[0] / fps, 3)]
        strike_limbs = [UNARMED_TIPS[limb][0]]

    def lua_cf(cf):
        vals = list(cf.p) + list(cf.r.flatten())
        return "CFrame.new(" + ", ".join("%.4f" % v for v in vals) + ")"

    lines = [
        "--!strict",
        "-- GENERATED by tools/mocap/retarget.py from %s. Do not edit by hand." % os.path.basename(src),
        "-- Per frame: 15 joint Transforms as quaternions (x, y, z, w) in `joints` order, then the Root offset (x, y, z).",
        "return {",
        '\tsource = "%s",' % d["clip"],
        "\tfps = %g," % fps,
        "\tlength = %.4f," % ((len(out_frames) - 1) / fps),
        "\tjoints = { %s }," % ", ".join('"%s"' % j for j in JOINT_ORDER),
        "\tgrip = %s, -- sword grip frame relative to RightHand (-Y = blade)" % lua_cf(grip_cf),
        "\tstrikes = { %s }," % ", ".join("%.3f" % t for t in strike_times),
        "\tstrikeLimbs = { %s }," % ", ".join('"%s"' % l for l in strike_limbs),
        "\tframes = {",
    ]
    for row in out_frames:
        lines.append("\t\t{ " + ", ".join(("%g" % v) for v in row) + " },")
    lines += ["\t},", "}", ""]
    out_dir = os.path.join(REPO, "src", "Shared", "Mocap")
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, out_name + ".luau")
    with open(path, "w", newline="\n") as f:
        f.write("\n".join(lines))
    print("%s: %d frames, %.2f s, scale %.4f studs/cm" % (out_name, len(out_frames), (len(out_frames) - 1) / fps, scale))
    print("  strikes at", strike_times, "peak tip speed %.0f studs/s" % smooth.max())
    print("  frames with the blade inside the torso/head: %d of %d" % (hits, len(out_frames)))
    print("  wrote", os.path.relpath(path, REPO), "%.0f KB" % (os.path.getsize(path) / 1024))


if __name__ == "__main__":
    main()

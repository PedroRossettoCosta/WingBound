"""Build the "Wild" sword set (src/Shared/Mocap/TCSwordWild.luau, git-ignored: licensed sources).

    python tools/mocap/build_sword_wild.py

Unlike "Mocap" (build_sword_mocap.py), body and arms are played straight from the recording, joint by joint, and then
pushed further: turns, lean, hip drop and free arm. Hits 1 to 3 are one unbroken take of the Mixamo one-handed sword
(pose ideas: docs/animation/sword-swarm.md, Lead Animator):
  1 Shoulder drop: huge diagonal from behind the right shoulder   2 Rip up: backhand out of the crouch, raised to high right
  3 Full turn: the backhand's momentum carries him round in a low hop (recorded leap), into a second, flat backhand
WARP says which recording second hips, turn and feet show at each clip second, ARM_WARP the same for lean and arms.
The slow stretches after a cut are what a slow click sees.
From KEYS_FROM on, body turns, bends, heights and steps are key poses (KEYS, FEET); the arms still come from recordings where there is one:
  4 Falling chop (T.C. Sword strike 4)   5 Charge (thrust, by hand)   H Dragon drop (Mixamo leap chop, second hand put on the grip)
Coordinates: character space, -Z forward, +X right, yaw + = turned left.
"""
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_sword_mocap as b  # noqa: E402
import retarget as rt  # noqa: E402
from ue_math import unit  # noqa: E402

OUT = os.path.join(rt.REPO, "src/Shared/Mocap/TCSwordWild.luau")
FPS = 60
# clip second -> recording second; first clip frame is the guard (never played, only the offline player's idle)
WARP = [(0.05, 0.27), (0.19, 0.50), (0.30, 0.72), (0.46, 0.97), (0.80, 1.05),  # 1
        (0.86, 1.13), (59 / 60, 1.27), (1.14, 1.66), (1.48, 1.69),  # 2
        (1.52, 1.72), (1.86, 2.13), (2.00, 2.28), (2.16, 2.56), (2.60, 2.64)]  # 3
SPIN_FROM = 1.14
SPIN_ARMS = [(1.14, 1.60), (1.48, 1.62), (1.80, 1.17), (2.00, 1.28), (2.16, 1.56), (2.60, 1.62)]  # the backhand once more
# hip height against the guard, and how far sword arm and blade are raised (degrees), by clip second
HEIGHT = [(0.0, -0.10), (0.05, -0.05), (0.15, 0.15), (0.26, -0.45), (0.30, -0.55), (0.46, -0.75), (0.80, -0.80), (0.86, -0.75), (0.98, -0.20), (1.14, 0.15),
          (1.48, -0.05), (1.54, -0.20), (1.77, 0.70), (2.00, -0.70), (2.16, -0.90), (2.60, -0.65)]
RAISE = [(0.0, 0), (0.22, 0), (0.30, 20), (0.42, 0), (0.80, 0), (59 / 60, 24), (1.14, 68), (1.48, 60), (1.80, 6), (2.00, 14), (2.16, 6), (2.60, 5)]
CONTACTS = [18 / 60, 59 / 60, 120 / 60, 175 / 60, 224 / 60, 323 / 60]  # whole frames
SIDE = [0.95, 0.95, 0.95, 0.85, 0.95, 0.7]  # where the tip is at contact, studs to the right: past the shoulder it shows from behind
# How the blade shows from behind AT contact (hit stop holds that pose), degrees: whole arm up, wrist turned left, wrist up.
# The chops meet the enemy at the shoulder, still on their way down; hit 3 has a low hand and the blade tilted up.
SHOW = [(0, 0, 0), (0, 0, 15), (-22, -30, 28), (28, -8, 0), (0, 0, 0), (60, -8, 0)]
SHOW_HOLD = [0, 0, 0, 0, 0, 0.04]  # seconds after contact that pose stays: hit stop starts when the server's hit arrives, a few frames late
TURN = 1.12  # hip and chest turn, against the recording, away from each contact
LEAN = 1.25  # torso lean
BACK = [0.45, 0.45, 0.45, 0.25, 0.75, 0.0]  # studs the hips stay back at contact, so the tip reaches 7 and not more
# hit 1 steps with the right foot from the guard (the recording leads with the left): clip s, ankle x, z, lift
STEP = {"Right": [(0.0, 0.30, -1.24, 0), (0.12, 0.55, -0.15, 0.55), (0.19, 0.5, -0.85, 0.55), (0.28, 0.40, -1.40, 0.0), (0.46, 0.40, -1.35, 0)],
        "Left": [(0.0, -0.38, 0.95, 0), (0.12, -0.45, 0.75, 0), (0.30, -0.45, 1.45, 0.0), (0.46, -0.6, 1.1, 0.0)]}
STEP_TOE = {"Right": 8.0, "Left": 55.0}
STEP_OUT = (0.46, 0.86)  # clip seconds over which hit 1's steps become the recording's feet

for _s in ("Left", "Right"):  # wide low cuts can meet the legs too
    b.BOXES[_s + "UpperLeg"], b.BOXES[_s + "LowerLeg"] = np.array([0.50, 0.66, 0.50]), np.array([0.46, 0.62, 0.46])

ARMS = [(p, c) for s in ("Right", "Left") for p, c in (("UpperTorso", s + "UpperArm"), (s + "UpperArm", s + "LowerArm"), (s + "LowerArm", s + "Hand"))]


class Take:
    """A whole recording on the R15 body: turn, lean, arm joints, feet around the hips."""

    def __init__(self, path):
        d = json.load(open(path))
        src = dict(rt.SOURCE)
        if "spine_05" in d["bones"]:
            src["UpperTorso"] = ("spine_05", None)
        _, (rp, rr), frames = rt.convert(d)
        off = {p: rr[src[p][0]].T @ rt.aligned_rest(p, rp) for p in src}
        self.fps, self.f = d["fps"], []
        for pos, rot in frames:
            w = rt.fk({p: rot[src[p][0]] @ off[p] for p in src}, pos["pelvis"] - rp["pelvis"])
            hip, chest = w["LowerTorso"], w["UpperTorso"]
            o = {"y": pos["pelvis"][1] - rp["pelvis"][1], "hy": b.yaw_of(hip.r), "cy": b.yaw_of(chest.r)}
            o["hl"] = b.ry(-o["hy"]) @ b.rot_vec(b.between(np.array([0, 1.0, 0]), hip.r[:, 1]))  # lean in the body's own frame
            o["cl"] = b.ry(-o["cy"]) @ b.rot_vec(b.between(np.array([0, 1.0, 0]), chest.r[:, 1]))
            for p, c in ARMS:
                o[c] = w[p].r.T @ w[c].r
            for s in ("Right", "Left"):
                ank = w[s + "LowerLeg"].point(rt.att(s + "LowerLeg", s + "Ankle"))
                top = w[s + "UpperLeg"].point(rt.att(s + "UpperLeg", s + "Hip"))
                knee = w[s + "UpperLeg"].point(rt.att(s + "UpperLeg", s + "Knee"))
                o[s + "Ank"] = ank - np.array([hip.p[0], 0, hip.p[2]])
                o[s + "Pole"] = knee - (ank + top) / 2
                o[s + "Foot"] = w[s + "Foot"].r
            self.f.append(o)
        for k in ("hy", "cy"):
            v = np.unwrap([o[k] for o in self.f], period=360)
            for o, x in zip(self.f, v):
                o[k] = x
        for s in ("Right", "Left"):
            low = np.percentile([o[s + "Ank"][1] for o in self.f], 15)
            for o in self.f:
                o[s + "Lift"] = max(0.0, o[s + "Ank"][1] - low - 0.05)

    def at(self, t):
        x = np.clip(t * self.fps, 0, len(self.f) - 1.001)
        i, k = int(x), x - int(x)
        A, B = self.f[i], self.f[i + 1]
        return {n: b.lerp_rot(A[n], B[n], k) if np.ndim(A[n]) == 2 else A[n] + (B[n] - A[n]) * k for n in A}


def track(keys, t):
    ts = [k[0] for k in keys]
    i = int(np.clip(np.searchsorted(ts, t, side="right") - 1, 0, len(keys) - 2))
    k = b.smooth((t - ts[i]) / (ts[i + 1] - ts[i]))
    return np.array(keys[i][1:], float) * (1 - k) + np.array(keys[i + 1][1:], float) * k


def body(o, t, head):
    """Pose at clip second t -> world rotations of all parts, Root offset."""
    r = {"LowerTorso": b.ry(o["hy"]) @ b.rot_exp(o["hl"]), "UpperTorso": b.ry(o["cy"]) @ b.rot_exp(o["cl"])}
    r["Head"] = b.ry(head + o["nod"]) @ b.rot_exp(b.ry(o["cy"] - head) @ o["cl"] * 0.35)
    for p, c in ARMS:
        r[c] = r[p] @ o[c]
    up, left, tilt = o.get("show", (0, 0, 0))
    for c in ("RightUpperArm", "RightLowerArm", "RightHand"):
        r[c] = b.rx(up) @ r[c]
    r["RightHand"] = b.ry(left) @ b.rx(tilt) @ r["RightHand"]
    root = np.array([0.0, o["y"], o["back"]])
    for p in rt.SOURCE:
        r.setdefault(p, np.eye(3))
    w = rt.fk(r, root)
    def lift_arm(w, deg):
        out = sword(w) - w["UpperTorso"].point(rt.att("UpperTorso", "RightShoulder"))
        have = np.degrees(np.arctan2(out[1], np.hypot(out[0], out[2])))
        lift = b.rot_exp(unit(np.array([-out[2], 0, out[0]])) * np.radians(min(deg, max(0, 60 - have))))
        for c in ("RightUpperArm", "RightLowerArm", "RightHand"):
            r[c] = lift @ r[c]
        return rt.fk(r, root)
    if o["raise"] > 0.1:
        w = lift_arm(w, o["raise"])
    floor = track(FLOOR, t)[0]
    for _ in range(160):  # the tip may touch the ground, not sink in
        if sword(w)[1] > floor:
            break
        w = lift_arm(w, 0.4)
    if o["two"] > 0:  # left hand on the end of the grip
        ut, h = w["UpperTorso"], w["RightHand"]
        sh = ut.point(rt.att("UpperTorso", "LeftShoulder"))
        want = h.point(b.GRIP.p) - (h.r @ b.BLADE_IN_HAND) * 0.55
        elbow, wrist = rt.two_bone(sh, want, ut.r @ np.array([-0.8, -0.6, 0.2]), b.ARM1, b.ARM2)
        ua = b.limb_rot("LeftUpperArm", "LeftShoulder", "LeftElbow", sh, elbow, ut.r[:, 2])
        la = b.limb_rot("LeftLowerArm", "LeftElbow", "LeftWrist", elbow, wrist, ua[:, 2])
        for c, m in (("LeftUpperArm", ua), ("LeftLowerArm", la), ("LeftHand", la)):
            r[c] = b.lerp_rot(r[c], m, o["two"])
    for s in ("Right", "Left"):
        hip = w["LowerTorso"].point(rt.att("LowerTorso", s + "Hip"))
        ankle, pole = np.array([o[s + "Ank"][0], b.ANKLE_Y + o[s + "Lift"], o[s + "Ank"][2]]), o[s + "Pole"]
        toe = -o[s + "Foot"][:, 2]
        pole = unit(unit(pole) + 0.5 * unit(np.array([toe[0], 0, toe[2]])))
        knee, got = rt.two_bone(hip, ankle, pole, *b.LEG[s])
        hinge = unit(np.cross(pole, hip - got))
        r[s + "UpperLeg"] = b.limb_rot(s + "UpperLeg", s + "Hip", s + "Knee", hip, knee, np.cross(hinge, hip - knee))
        r[s + "LowerLeg"] = b.limb_rot(s + "LowerLeg", s + "Knee", s + "Ankle", knee, got, np.cross(hinge, knee - got))
        flat = b.ry(np.degrees(np.arctan2(-toe[0], -toe[2])))
        up = np.clip(max(o[s + "Lift"], got[1] - b.ANKLE_Y) / 0.5, 0, 1)  # flat on the floor, as recorded in the air
        r[s + "Foot"] = b.lerp_rot(flat, o[s + "Foot"], up)
    return r, root


def push(o, t, C):
    """Exaggerate one recorded pose. C = the recorded poses at the contacts (turn is pushed away from those)."""
    i = int(np.argmin([abs(t - c) for c in CONTACTS[:3]]))
    o = dict(o, two=0.0, nod=0.0)
    for k in ("hy", "cy"):
        d = o[k] - C[i][k]
        g = {"hy": 0.45, "cy": 0.74}[k] if i == 0 and d < 0 else TURN if abs(d) < 150 else 1.0  # hit 1 coils out of the guard, not from a full turn
        o[k] = C[i][k] + d * g if abs(d) < 150 else o[k]
    o["cl"] = o["cl"] * LEAN
    o["y"], o["raise"] = track(HEIGHT, t)[0], track(RAISE, t)[0]
    for s in ("Right", "Left"):
        k = 1 - b.smooth((t - STEP_OUT[0]) / (STEP_OUT[1] - STEP_OUT[0]))
        if k > 0:
            x, z, h = track(STEP[s], t)
            swing = 0.35 * np.sin(np.pi * k) if s == "Left" else 0
            o[s + "Ank"] = o[s + "Ank"] * (1 - k) + np.array([x, 0, z]) * k
            o[s + "Lift"] = o[s + "Lift"] * (1 - k) + h * k + swing
            foot = b.ry(STEP_TOE[s])
            o[s + "Foot"] = b.lerp_rot(o[s + "Foot"], foot, k)
            o[s + "Pole"] = unit(o[s + "Pole"]) * (1 - k) - foot[:, 2] * k
    return o


def sword(w):
    h = w["RightHand"]
    d = h.r @ b.BLADE_IN_HAND
    return h.point(b.GRIP.p) + d * rt.GAME_BLADE[1]


KEYS_FROM = 2.56
# lowest tip height by clip second: the floor (-2.95), plus what the lean of the lunge takes off in play
FLOOR = [(0, -2.95), (0.30, -2.75), (0.46, -2.75), (0.70, -2.95), (2.85, -2.9), (2.92, -2.35), (3.10, -2.45), (3.40, -2.9), (3.70, -2.4), (3.80, -1.75), (4.20, -2.1), (4.50, -2.9),
         (5.30, -2.6), (5.36, -1.55), (5.60, -1.9), (5.90, -2.9), (9, -2.9)]
G = -360.0  # one full turn has been made by then


def right_arm(cy, bend, reach, blade):
    """Sword arm joints that put the grip `reach` from the shoulder with the blade along `blade` (character space)."""
    cw = np.array([-np.radians(bend), 0, 0])
    sh = (b.rot_exp(cw) @ b.ry(cy)) @ rt.att("UpperTorso", "RightShoulder")
    b._roll.clear()
    r, _ = b.solve(dict(hips=cy, chest=cy, hl=np.zeros(3), cl=cw, y=0.0, hand=sh + np.array(reach, float), blade=unit(np.array(blade, float)),
                        lua=np.eye(3), lla=np.eye(3), rate=180), -1.2, 0, 1.0, 0, 0)
    return {c: r[p].T @ r[c] for p, c in ARMS[:3]}


def left_arm(cy, bend, way, fold=25):
    """Free arm pointing along `way` (character space)."""
    chest = b.rot_exp(np.array([-np.radians(bend), 0, 0])) @ b.ry(cy)
    ua = b.between(chest @ np.array([0, -1.0, 0]), np.array(way, float)) @ chest
    return {"LeftUpperArm": chest.T @ ua, "LeftLowerArm": b.rx(fold), "LeftHand": np.eye(3)}


def key_poses(mx, tc, first):
    """(clip second, pose) from hit 4 on. hy/cy hips and chest turn, bend forward and side lean in degrees, y hip height."""
    def arm(take, t, side=None):
        f = take.at(t)
        return {c: f[c] for _, c in ARMS if side is None or c.startswith(side)}

    def K(t, hy, cy, bend, y, arms, side=0, two=0.0, nod=0.0, back=0.0, hbend=None):
        o = dict(hy=G + hy, cy=G + cy, y=y, two=two, nod=nod, back=back)
        o["raise"] = 0.0
        o["cw"] = np.radians(np.array([-bend, 0, -side], float))
        o["hw"] = np.radians(np.array([-(bend * 0.35 if hbend is None else hbend), 0, -side * 0.3], float))
        return t, dict(o, **arms)
    guard_r, _ = b.solve(dict(b.GUARD, rate=180), b.GUARD_FEET[0], 0, b.GUARD_FEET[1], 0, 0)
    ga = {c: guard_r[p].T @ guard_r[c] for p, c in ARMS}
    coil5 = {**right_arm(-90, 32, (0.75, -1.15, 0.75), (0.86, 0.02, -0.5)), **left_arm(-90, 32, (-0.2, -0.45, -1.0))}
    coil5b = {**right_arm(-96, 40, (0.75, -1.05, 0.95), (0.90, 0.02, -0.42)), **left_arm(-96, 40, (-0.25, -0.5, -1.0))}
    mid5 = {**right_arm(-28, 43, (1.05, -0.40, -0.85), (0.35, 0.10, -0.93)), **left_arm(-28, 43, (-0.9, -0.3, -0.3))}
    hit5 = {**right_arm(52, 45, (0.52, 0.50, -1.62), (-0.05, 0.14, -1.0)), **left_arm(52, 45, (-0.40, -1.0, 0.30), 12)}
    skid = {**right_arm(62, 42, (0.52, 0.42, -1.62), (0.0, 0.10, -1.0)), **left_arm(62, 42, (-0.40, -1.0, 0.25), 12)}
    # the chops end beside the right foot, not in front of the body: seen from behind
    out4 = {**arm(tc, 4.12), **right_arm(-14, 52, (1.20, -1.08, -0.76), (0.28, -0.24, -0.93))}
    out4b = {**arm(tc, 4.12), **right_arm(-14, 52, (1.30, -1.06, -0.70), (0.42, -0.20, -0.88))}
    outh = {**arm(mx, 2.54), **right_arm(-12, 57, (1.10, -0.95, -0.68), (0.30, -0.18, -0.93)), **left_arm(-12, 57, (-0.25, -0.75, -0.65))}
    outh2 = {**outh, **right_arm(-12, 57, (1.15, -0.90, -0.58), (0.42, -0.16, -0.89))}
    roll = {**right_arm(20, 14, (0.95, -1.0, -0.85), (0.75, -0.35, -0.6)), **left_arm(20, 14, (-0.55, -1.0, 0.1))}
    return [
        (KEYS_FROM, first),
        # 4 falling chop: up on the toes, arched, a short hang, then everything falls forward
        K(2.67, -28, -46, -12, 0.45, arm(tc, 3.80)),
        K(2.79, -20, -34, -20, 0.85, arm(tc, 3.85)),
        K(175 / 60, 14, 4, 42, -0.80, arm(tc, 4.04), back=0.45),
        K(2.965, 8, -12, 52, -0.92, out4),
        K(3.08, 2, -24, 54, -0.95, out4b),
        K(3.40, -38, -66, 40, -0.92, coil5),
        # 5 charge: low like a bull, then the whole body behind the blade
        K(3.50, -52, -90, 32, -0.98, coil5),
        K(3.58, -56, -98, 40, -1.08, coil5b),
        K(3.665, 0, -28, 43, -0.95, mid5),
        K(224 / 60, 64, 52, 43, -0.92, hit5, back=0.9),
        K(3.95, 72, 62, 42, -0.85, skid, back=0.4),
        K(4.00, 72, 62, 40, -0.82, skid, back=0.3),
        K(4.13, 66, 44, 26, -0.55, roll, side=10, nod=-14),
        K(4.24, 62, 24, 10, -0.25, roll, side=-13, nod=20),
        K(4.36, 66, 40, 4, -0.14, ga, side=5, nod=-12),
        K(4.52, 70, 50, 0, -0.12, ga),
        K(4.75, 70, 50, 0, -0.12, ga),
        # heavy, Dragon drop: crouch, real leap with both hands on the grip, lands with the cut, stuck, ripped free
        K(4.93, 8, -30, 34, -0.82, arm(mx, 1.55, "Right") | left_arm(-30, 34, (-0.5, -0.5, -1.0))),
        K(4.98, 6, -26, 24, -0.55, arm(mx, 1.62, "Right") | left_arm(-26, 24, (-0.4, 0.2, -1.0))),
        K(5.12, 10, -10, -24, 1.10, arm(mx, 2.20), two=1.0),
        K(5.23, 10, -6, -18, 1.00, arm(mx, 2.30), two=1.0),
        K(323 / 60, 12, 0, 50, -0.95, arm(mx, 2.455), two=1.0),
        K(5.44, 10, -10, 56, -1.06, outh | left_arm(-10, 56, (0.35, 0.25, -1.0)), two=0.6),
        K(5.54, 8, -14, 55, -1.05, outh2),
        K(5.72, 0, -58, 16, -0.55, arm(mx, 1.45, "Right") | left_arm(-58, 16, (-0.45, -0.75, -0.6)), side=10),
        K(5.88, 35, 0, 10, -0.30, arm(mx, 1.45, "Right") | {c: ga[c] for c in ("LeftUpperArm", "LeftLowerArm", "LeftHand")}, side=-6),
        K(6.10, 70, 50, 0, -0.12, ga),
        K(6.45, 70, 50, 0, -0.12, ga)]


# clip s, ankle x, z, lift, toe turn. The first entry of each is where the recording left the foot.
FEET = {"Left": [(2.60, -0.45, -0.10, 0.05, 10), (2.68, -0.45, -0.25, 0.75, 10), (2.80, -0.55, -0.60, 1.25, 5), (2.905, -0.62, -0.95, 0.40, 8), (2.945, -0.62, -1.15, 0, 8), (3.38, -0.62, -1.05, 0, 5),
                 (3.48, -0.45, -1.15, 0.35, 10), (3.57, -0.45, -1.45, 0, 15), (3.62, -0.45, -1.30, 0, 20), (3.68, -0.50, -0.10, 0.25, 35), (3.74, -0.50, 0.95, 0.10, 48), (3.79, -0.50, 1.35, 0, 52), (3.95, -0.50, 1.60, 0, 55),
                 (4.12, -0.45, 1.45, 0, 58), (4.30, -0.38, 0.95, 0.15, 60), (4.40, -0.38, 0.95, 0, 60), (4.75, -0.38, 0.95, 0, 60),
                 (4.96, -0.45, 0.75, 0, 45), (5.12, -0.45, 0.75, 1.75, 30), (5.24, -0.50, 0.85, 1.75, 35), (5.32, -0.50, 1.00, 1.05, 40), (5.383, -0.50, 1.15, 0, 45),
                 (5.90, -0.50, 1.25, 0, 50), (6.02, -0.42, 1.05, 0.15, 58), (6.10, -0.38, 0.95, 0, 60), (6.45, -0.38, 0.95, 0, 60)],
        "Right": [(2.62, 0.52, 0.60, 0.05, -20), (2.70, 0.55, 0.75, 0.60, -25), (2.80, 0.60, 0.95, 0.90, -28), (2.88, 0.65, 1.05, 0.35, -30), (2.93, 0.65, 1.10, 0, -30), (3.40, 0.55, 1.05, 0, -45), (3.49, 0.60, 1.00, 0, -40), (3.59, 0.62, 0.25, 0.40, -20),
                  (3.67, 0.55, -0.70, 0.55, 0), (3.715, 0.45, -0.70, 0.30, 8), (3.765, 0.40, -0.90, 0, 10), (4.14, 0.38, -1.20, 0, 15), (4.26, 0.32, -1.3, 0.12, 20), (4.36, 0.30, -1.24, 0, 22),
                  (4.75, 0.30, -1.24, 0, 22), (4.86, 0.42, -0.85, 0.15, 10), (4.95, 0.42, -0.75, 0, 5), (5.12, 0.45, -0.35, 1.95, 5), (5.24, 0.45, -0.70, 1.75, 5), (5.32, 0.42, -0.90, 1.15, 6), (5.35, 0.40, -0.95, 0.55, 7),
                  (5.383, 0.38, -1.0, 0, 8), (6.05, 0.38, -1.0, 0, 15), (6.18, 0.32, -1.28, 0.10, 20), (6.28, 0.30, -1.24, 0, 22), (6.45, 0.30, -1.24, 0, 22)]}


def coil_one(o, t):
    """Hit 1: blade hanging down the back in the coil; free arm points at the enemy, drops and swings back with the cut."""
    k = 1 - b.smooth((t - 0.19) / 0.06)
    if k > 0:
        for c, m in right_arm(-60, -6, (-0.45, 0.85, 0.65), (-0.12, -0.85, 0.42)).items():
            o[c] = b.lerp_rot(o[c], m, k)
    k = 1 - b.smooth((t - 0.50) / 0.30)
    if k > 0:
        way = [np.interp(t, [0.17, 0.26, 0.34, 0.46], v) for v in ([-0.25, -0.6, -0.7, -0.6], [0.05, -0.8, -0.7, -0.15], [-1.0, -0.25, 0.6, 1.0])]
        for c, m in left_arm(o["cy"], 10, way).items():
            o[c] = b.lerp_rot(o[c], m, k)


def even_turn(P, frames):
    """The turn from hit 2 through hit 3 at one steady speed (no stall when the clicks are fast). Feet in the air turn along."""
    for (a, z), feet in frames:
        ya, yz = P[a]["cy"], P[z]["cy"]
        for i in range(a + 1, z):
            o, y = P[i], ya + (yz - ya) * (i - a) / (z - a)
            d = b.ry(y - o["cy"])
            o["cy"], o["hy"] = y, o["hy"] + y - o["cy"]
            if feet:
                for s in ("Right", "Left"):
                    o[s + "Ank"], o[s + "Foot"], o[s + "Pole"] = d @ o[s + "Ank"], d @ o[s + "Foot"], d @ o[s + "Pole"]


def key_frames(ts, keys, last):
    """Poses at the clip seconds ts, straight between the keys (corners are rounded later). last = the recorded pose feet start from."""
    kt = [k[0] for k in keys]
    out = []
    start = {s: (KEYS_FROM, last[s + "Ank"][0], last[s + "Ank"][2], last[s + "Lift"], np.degrees(np.arctan2(last[s + "Foot"][0, 2], last[s + "Foot"][2, 2]))) for s in ("Left", "Right")}
    for t in ts:
        i = int(np.clip(np.searchsorted(kt, t, side="right") - 1, 0, len(kt) - 2))
        k = np.clip((t - kt[i]) / (kt[i + 1] - kt[i]), 0, 1)
        A, B = keys[i][1], keys[i + 1][1]
        o = {n: b.lerp_rot(A[n], B[n], k) if np.ndim(A[n]) == 2 else A[n] + (B[n] - A[n]) * k for n in B}
        for s in ("Left", "Right"):
            x, z, h, toe = track([start[s]] + FEET[s], t)
            foot = b.ry(toe) @ b.rx(-min(h, 1) * 25)
            o[s + "Ank"], o[s + "Lift"], o[s + "Foot"], o[s + "Pole"] = np.array([x, 0, z]), max(h, 0), foot, -foot[:, 2]
        out.append(o)
    return out


def round_off(P, a):
    """Small blur over time from frame a on: key poses are joined by straight moves, this takes the corners off."""
    out = list(P)
    for i in range(a, len(P)):
        o = dict(P[i])
        l, n = P[max(i - 1, 0)], P[min(i + 1, len(P) - 1)]
        for k in ["hy", "cy", "hw", "cw", "y", "two", "nod"]:
            o[k] = (l[k] + 2 * o[k] + n[k]) / 4
        for _, c in ARMS:
            o[c] = b.lerp_rot(o[c], b.lerp_rot(l[c], n[c], 0.5), 0.5)
        out[i] = o
    return out


def main():
    take = Take(os.path.join(b.LOCAL, "mixamo", "mixamo_slash.json"))
    ct, rs = zip(*WARP)
    n = int(round(KEYS_FROM * FPS)) + 1
    ts = np.arange(n) / FPS
    rec = np.interp(ts, ct, rs)
    k = np.array([1, 2, 3, 2, 1]) / 9  # round the corners of the warp, but keep the contacts where they are
    soft = np.convolve(np.pad(rec, 2, mode="edge"), k, mode="valid")
    near = np.min([np.abs(ts - c) for c in CONTACTS[:3]], axis=0)
    rec = np.where(near < 0.02, rec, soft)
    arms = np.where(ts > SPIN_FROM, np.interp(ts, *zip(*SPIN_ARMS)), rec)
    C = [take.at(np.interp(c, ct, rs)) for c in CONTACTS]
    P = []
    for t, x, a in zip(ts, rec, arms):
        o, u = take.at(x), take.at(a)
        o.update({k: u[k] for k in ["cl"] + [c for _, c in ARMS]})
        P.append(push(o, t, C))
        coil_one(P[-1], t)
    # from here on leans are kept about world axes, so a bend goes toward the enemy whatever the body's turn
    for o in P:
        o["hw"], o["cw"] = b.ry(o["hy"]) @ o["hl"], b.ry(o["cy"]) @ o["cl"]
    tc = Take(os.path.join(b.MOCAP, "tc_sword/json/KBS_Sword_ATK_Combo_01_001_IP.json"))
    keys = key_poses(take, tc, dict(P[-1], back=0.0))
    n0, n = n, int(round(keys[-1][0] * FPS)) + 1
    more = key_frames(np.arange(n0, n) / FPS, keys, P[-1])
    ts = np.arange(n) / FPS
    P = P + more
    for t, o in zip(ts, P):
        o["show"] = sum(np.array(g, float) * np.exp(-((t - c if t < c else max(0.0, t - c - h)) / 0.05) ** 2) for g, c, h in zip(SHOW, CONTACTS, SHOW_HOLD))
        k = np.sin(np.pi * np.clip((t - 2.17) / 0.42, 0, 1))  # after hit 3 the body swings on and comes back, a slow click must not freeze
        o["cy"], o["hy"], o["y"] = o["cy"] - 16 * k, o["hy"] - 9 * k, o["y"] - 0.10 * k
        o["back"] = max(g * np.exp(-((t - c) / 0.10) ** 2) for g, c in zip(BACK, CONTACTS))
    for _ in range(2):
        P = round_off(P, n0 - 2)
    P = [dict(o) for o in P]
    for o in P:
        o["hl"], o["cl"] = b.ry(-o["hy"]) @ o["hw"], b.ry(-o["cy"]) @ o["cw"]
    # aim: turn the body a little so the tip is in front at contact
    for _ in range(3):
        for c, side in zip(CONTACTS, SIDE):
            i = int(round(c * FPS))
            tip = sword(rt.fk(*body(P[i], c, 0.0)))
            a = np.degrees(np.arctan2(tip[0] - side, -tip[2]))
            for j in range(n):
                g = a * np.exp(-((j - i) / 7.0) ** 2)
                P[j]["hy"], P[j]["cy"] = P[j]["hy"] + g * 0.6, P[j]["cy"] + g
    P[90]["cy"], P[90]["hy"] = P[68]["cy"] - 27, P[68]["hy"] - 27  # where the drift of a slow click ends and the turn starts
    even_turn(P, [((59, 68), False), ((68, 90), True), ((90, 120), True), ((120, 130), False)])
    # head: eyes on the enemy as long as the neck allows, then it whips round ahead of the body
    cy = np.array([p["cy"] for p in P])
    head = np.array([np.clip(360 * np.round((c - 25) / 360), c - 95, c + 95) for c in cy])
    # hit 3: round once at a steady speed, on the enemy again 3 frames before contact
    turn = np.interp(np.arange(n), [90, 113.5], [0.0, G])
    head = np.array([np.clip(h, c - 105, c + 105) if 68 <= i <= 124 else x for i, (x, h, c) in enumerate(zip(head, turn, cy))])
    g = np.exp(-(np.arange(-9, 10) / 2.0) ** 2)
    head = np.convolve(np.pad(head, 9, mode="edge"), g / g.sum(), mode="valid")
    sols = [body(p, t, h) for p, t, h in zip(P, ts, head)]
    left = b.clear_hands(sols)
    rows = []
    for r, root in sols:
        rows.append(rt.joint_row(rt.fk(r, root), root))
    guard = b.solve(dict(b.GUARD, rate=180), b.GUARD_FEET[0], 0, b.GUARD_FEET[1], 0, 0.55 * b.GUARD_FEET[0] + 0.45 * b.GUARD_FEET[1])
    rows[0] = rt.joint_row(rt.fk(*guard), guard[1])
    for x, y in zip(rows, rows[1:]):
        for j in range(15):
            if np.dot(x[j * 4:j * 4 + 4], y[j * 4:j * 4 + 4]) < 0:
                y[j * 4:j * 4 + 4] = [-v for v in y[j * 4:j * 4 + 4]]
    L = ["--!strict", "-- GENERATED by tools/mocap/build_sword_wild.py (Mixamo source: licensed, keep out of git).",
         "-- Per frame: 15 joint Transforms as quaternions (x, y, z, w) in `joints` order, then the Root offset (x, y, z).",
         "return {", '\tsource = "SwordWild",', "\tfps = %d," % FPS, "\tlength = %.4f," % ((n - 1) / FPS),
         "\tjoints = { %s }," % ", ".join('"%s"' % j for j in rt.JOINT_ORDER),
         next(x for x in open(os.path.join(rt.REPO, "src/Shared/Mocap/TCSwordCombo.luau")).read().split("\n") if x.startswith("\tgrip = ")),
         "\tstrikes = { %s }," % ", ".join("%.3f" % c for c in CONTACTS), "\tstrikeLimbs = {  },", "\tframes = {"]
    L += ["\t\t{ " + ", ".join("%g" % v for v in r) + " }," for r in rows] + ["\t},", "}", ""]
    with open(OUT, "w", newline="\n") as f:
        f.write("\n".join(L))
    print("frames %d, blade still inside the body in %d" % (n, left))
    for i, c in enumerate(CONTACTS):
        w = rt.fk(*sols[int(round(c * FPS))])
        print("hit %d tip %s chest %.0f" % (i + 1, np.round(sword(w), 2), P[int(round(c * FPS))]["cy"]))


if __name__ == "__main__":
    main()

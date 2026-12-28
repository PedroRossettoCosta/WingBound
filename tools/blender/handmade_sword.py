"""Hand-keyed sword combo ("Handmade" set) on an R15 control rig, in headless Blender.

    blender -b --factory-startup -P tools/blender/handmade_sword.py -- build            keys below -> art/sword_handmade.blend
    blender -b art/sword_handmade.blend -P tools/blender/handmade_sword.py -- export    controls in the .blend -> SwordHandmade.luau
    ... -- render <out dir> [fast|slow|heavy|clip] [side|behind]                        frames as the game would show them

The .blend holds plain control empties (hips, chest, head, sword hand, free hand, feet) with ordinary keyframes: poses can be
moved by hand there and exported again. `build` starts over from the key table and overwrites the .blend.
Character space while keying: x = right, f = forward, h = height above the ground (studs). Yaw + = turned left.
"""
import math
import os
import re
import sys

import bpy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(REPO, "tools", "mocap"))
import retarget as R  # noqa: E402
from ue_math import frame_y_z, mat_to_quat, quat_to_mat, unit  # noqa: E402

FPS = 60
BLEND = os.path.join(REPO, "art", "sword_handmade.blend")
OUT = os.path.join(REPO, "src", "Shared", "Mocap", "SwordHandmade.luau")
# same grip as TCSwordCombo (the game welds the sword with that one for every set)
GRIP = R.CF(np.array([0.3969, 0.2652, 0.8787, 0.8190, 0.3299, -0.4695, -0.4144, 0.9060, -0.0862]).reshape(3, 3),
            np.array([-0.0986, -0.0774, 0.0095]))
GROUND = -3.19  # HumanoidRootPart space

# ---------------------------------------------------------------- keys
C1, C2, C3, C4, C5, CH = 0.40, 1.15, 1.90, 2.65, 3.40, 5.10  # contact times
LENGTH = 6.0
KEYS = {}


def key(t0, dt, **ch):
    for name, v in ch.items():
        KEYS.setdefault(name, {})[round(t0 + dt, 4)] = v


# hips/chest/head: (lean forward, tilt right, yaw left) degrees. blade: (yaw left, up) degrees; past 90 up = over the top.
exec(open(os.path.join(HERE, "handmade_sword_keys.py")).read())

def rad(v):
    return [math.radians(a) for a in v]


def build():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.fps = FPS
    sc.frame_start, sc.frame_end = 0, round(LENGTH * FPS)
    objs = {}
    for name in ("Hips", "Chest", "Head", "SwordHand", "FreeHand", "TwoHands", "Reach", "Elbow", "FootR", "FootL"):
        o = bpy.data.objects.new("CTRL_" + name, None)
        o.empty_display_size = 0.4
        o.rotation_mode = "ZYX"  # yaw first, then tilt in character space
        sc.collection.objects.link(o)
        objs[name] = o
    objs["SwordHand"].rotation_mode = "XYZ"
    objs["SwordHand"].empty_display_type = "SINGLE_ARROW"

    def put(o, path, t, vals):
        setattr(o, path, vals)
        o.keyframe_insert(path, frame=t * FPS)

    for name, keys in KEYS.items():
        for t, v in sorted(keys.items()):
            if name == "hips":
                put(objs["Hips"], "location", t, v)
            elif name in ("hipsR", "chestR", "headR"):
                put(objs[{"hipsR": "Hips", "chestR": "Chest", "headR": "Head"}[name]], "rotation_euler", t, rad((-v[0], v[1], v[2])))
            elif name == "hand":
                put(objs["SwordHand"], "location", t, v)
            elif name == "blade":
                put(objs["SwordHand"], "rotation_euler", t, rad((v[1], 0, v[0])))
            elif name == "lhand":
                put(objs["FreeHand"], "location", t, v)
            elif name == "elbow":
                put(objs["Elbow"], "location", t, v)
            elif name == "two":
                put(objs["TwoHands"], "location", t, (v, 0, 0))
            elif name == "reach":
                put(objs["Reach"], "location", t, (v, 0, 0))
            elif name in ("footR", "footL"):
                put(objs["Foot" + name[-1]], "location", t, v)
            else:
                put(objs["Foot" + name[4]], "rotation_euler", t, rad((-v[0], 0, v[1])))
    for o in objs.values():
        for fc in fcurves(o):
            for k in fc.keyframe_points:
                k.interpolation = "BEZIER"
                k.handle_left_type = k.handle_right_type = "AUTO_CLAMPED"
            fc.update()
    os.makedirs(os.path.dirname(BLEND), exist_ok=True)


def fcurves(o):
    act = o.animation_data and o.animation_data.action
    if not act:
        return []
    if hasattr(act, "fcurves"):
        return list(act.fcurves)
    return [fc for l in act.layers for s in l.strips for b in s.channelbags for fc in b.fcurves]


# ---------------------------------------------------------------- controls -> R15
M = np.array([[1.0, 0, 0], [0, 0, 1.0], [0, -1.0, 0]])  # (x, f, h) -> Roblox axes


def rx(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])


def ry(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])


def rz(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])


def body_rot(e):
    return M @ (rx(e[0]) @ ry(e[1]) @ rz(e[2])) @ M.T


def pos(v):
    return M @ np.array(v, dtype=float) + np.array([0, GROUND, 0])


def sample_controls():
    out = []
    curves = {}
    for n in ("Hips", "Chest", "Head", "SwordHand", "FreeHand", "TwoHands", "Reach", "Elbow", "FootR", "FootL"):
        curves[n] = {(fc.data_path, fc.array_index): fc for fc in fcurves(bpy.data.objects["CTRL_" + n])}
    for f in range(round(LENGTH * FPS) + 1):
        c = {}
        for n, cs in curves.items():
            c[n] = (np.array([cs[("location", i)].evaluate(f) if ("location", i) in cs else 0.0 for i in range(3)]),
                    np.array([cs[("rotation_euler", i)].evaluate(f) if ("rotation_euler", i) in cs else 0.0 for i in range(3)]))
        out.append(c)
    return out


def limb(root, target, pole, v1, L2):
    """Elbow position + upper/lower rotations. v1 = root->mid vector in the upper part's own frame (bend goes against pole)."""
    L1 = np.linalg.norm(v1)
    mid, end = R.two_bone(root, target, pole, L1, L2)
    d = unit(mid - root)
    z = pole - d * np.dot(pole, d)
    low = unit(end - root)
    z = unit((mid - root) - low * np.dot(mid - root, low)) if np.linalg.norm(np.cross(d, low)) > 0.05 else unit(z)
    z = unit(z - d * np.dot(z, d))
    a = unit(v1)
    up = np.column_stack([d, z, np.cross(d, z)]) @ np.column_stack([a, [0, 0, 1.0], np.cross(a, [0, 0, 1.0])]).T
    return mid, end, up, z


def turn_between(a, b):
    v, c = np.cross(a, b), float(a @ b)
    BEND.append(math.degrees(math.acos(min(max(c, -1), 1))))
    k = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + k + k @ k / max(1 + c, 1e-4)


BEND = []
LAST_BEND = []


def fore_rot(mid, end, up):
    """Forearm on the same elbow axis as the upper arm, so a deep bend never flips it."""
    y = unit(mid - end)
    x = up[:, 0]
    return frame_y_z(y, np.cross(x, y))


ARM1 = {s: R.att(s + "UpperArm", s + "Elbow") - R.att(s + "UpperArm", s + "Shoulder") for s in ("Right", "Left")}
ARM2 = np.linalg.norm(R.att("RightLowerArm", "RightWrist") - R.att("RightLowerArm", "RightElbow"))
LEG1 = np.linalg.norm(R.att("RightUpperLeg", "RightKnee") - R.att("RightUpperLeg", "RightHip"))
LEG2 = np.linalg.norm(R.att("RightLowerLeg", "RightAnkle") - R.att("RightLowerLeg", "RightKnee"))
BLADE_IN_HAND = -GRIP.r[:, 1]


ANG = []  # sword arm: angle between arm and elbow direction (near 0 or 180 the elbow flips)


WANT = []  # per frame: forearm turn that would put the blade in the hand's natural plane, and how clear that is


def solve_smooth(ctrls):
    """Turn the forearm with the blade, smoothly: where the blade lies along the forearm the turn is carried over."""
    twist = None
    for _ in range(4):
        for l in (ANG, BEND, WANT, LAST_BEND):
            l.clear()
        res = solve(ctrls, twist)
        n = len(ctrls)
        goal, w, cur = np.zeros(n), np.array([x[1] ** 2 for x in WANT]), 0.0
        for i, (a, c) in enumerate(WANT):
            a = cur + (a - cur + math.pi) % (2 * math.pi) - math.pi
            goal[i] = a
            cur += (a - cur) * min(1, 3 * c * c)
        lam = 12.0
        A = np.diag(w + 1e-3)
        for i in range(n - 1):
            A[i, i] += lam; A[i + 1, i + 1] += lam; A[i, i + 1] -= lam; A[i + 1, i] -= lam
        twist = np.linalg.solve(A, w * goal)
    return res


def solve(ctrls, twist=None):
    rows, worlds, notes = [], [], []
    for fi, c in enumerate(ctrls):
        rots = {p: np.eye(3) for p in R.SOURCE}
        rots["LowerTorso"], rots["UpperTorso"], rots["Head"] = (body_rot(c[n][1]) for n in ("Hips", "Chest", "Head"))
        h = c["Hips"][0]
        off = np.array([h[0], h[2] - R.HIP_HEIGHT, -h[1]])
        w = R.fk(rots, off)
        short = {}
        # legs: ankle where the foot control says; knees over the toes
        for s in ("Right", "Left"):
            p, e = c["Foot" + s[0]]
            foot = body_rot(e)
            ankle = pos((p[0], p[1], p[2])) + np.array([0, 0.256, 0])
            hip = w["LowerTorso"].point(R.att("LowerTorso", s + "Hip"))
            if np.linalg.norm(ankle - hip) > LEG1 + LEG2:
                short[s + "Leg"] = np.linalg.norm(ankle - hip) - LEG1 - LEG2
            toes = -foot[:, 2] * np.array([1, 0, 1])
            pole = unit(unit(toes) + 0.35 * -rots["LowerTorso"][:, 2])
            knee, ank = R.two_bone(hip, ankle, pole, LEG1, LEG2)
            hinge = unit(np.cross(ank - hip, pole))  # knee axis: the same for thigh and shin
            rots[s + "UpperLeg"] = frame_y_z(hip - knee, np.cross(hinge, hip - knee))
            rots[s + "LowerLeg"] = frame_y_z(knee - ank, np.cross(hinge, knee - ank))
            rots[s + "Foot"] = foot
        # sword arm
        hp, he = c["SwordHand"]
        blade = M @ rz(he[2]) @ rx(he[0]) @ np.array([0, 1.0, 0])
        grip = pos(hp)
        sh = w["UpperTorso"].point(R.att("UpperTorso", "RightShoulder"))
        pole = w["UpperTorso"].r @ unit(c["Elbow"][0])
        wrist = grip
        least = c["Reach"][0][0]  # keyed: the arm is at least this long from shoulder to hand
        for _ in range(8 if least > 0 else 4):
            mid, end, up, z = limb(sh, wrist, pole, ARM1["Right"], ARM2)
            rf = fore_rot(mid, end, up)
            want = rf.T @ blade
            tw = twist[fi] if twist is not None else 0.0
            rf = rf @ ry(tw)
            rh = turn_between(rf @ BLADE_IN_HAND, blade) @ rf
            palm = grip - rh @ GRIP.p
            d = np.linalg.norm(palm - sh)
            if d < least:
                grip = grip + unit(palm - sh) * (least - d)
            wrist = grip - rh @ (GRIP.p - R.att("RightHand", "RightWrist"))
        LAST_BEND.append(BEND[-1])
        WANT.append((math.atan2(want[0], want[2]) - math.atan2(BLADE_IN_HAND[0], BLADE_IN_HAND[2]), math.hypot(want[0], want[2])))
        gap = np.linalg.norm(wrist - end)
        ANG.append(math.degrees(math.acos(float(np.clip(unit(wrist - sh) @ pole, -1, 1)))))
        if gap > 0.03:
            short["SwordArm"] = gap
        rots["RightUpperArm"], rots["RightLowerArm"], rots["RightHand"] = up, rf, rh
        # free arm: hand given from the left shoulder in chest space; "two" pulls it onto the handle
        ls = w["UpperTorso"].point(R.att("UpperTorso", "LeftShoulder"))
        lt = ls + w["UpperTorso"].r @ (M @ c["FreeHand"][0])
        two = c["TwoHands"][0][0]
        lp = w["UpperTorso"].r @ unit(np.array([-0.7, -0.65, 0.5]) * (1 - two) + np.array([-0.6, -0.8, 0.0]) * two)
        lt = lt * (1 - two) + (end + (grip - wrist) - blade * 0.55 + np.array([-0.1, -0.1, 0])) * two
        lmid, lend, lup, lz = limb(ls, lt, lp, ARM1["Left"], ARM2)
        if two > 0.95 and np.linalg.norm(lend - lt) > 0.05:
            short["LeftHandOffHandle"] = np.linalg.norm(lend - lt)
        rots["LeftUpperArm"], rots["LeftLowerArm"] = lup, fore_rot(lmid, lend, lup)
        rots["LeftHand"] = rots["LeftLowerArm"]
        w = R.fk(rots, off)
        rows.append(R.joint_row(w, off))
        worlds.append(w)
        notes.append(short)
    return rows, worlds, notes


# ---------------------------------------------------------------- what the game shows (client timing, crossfades, lunge; clipFeet = the feet are the clip's own)
TIMING = {k: {"wind": [(0, c - 0.25), (0.42, c - 0.14), (1, c)], "rec": [(0, c), (0.5, c + 0.16), (1, c + 0.36)]}
          for k, c in enumerate((C1, C2, C3, C4), 1)}
TIMING[4]["wind"][1] = (0.55, C4 - 0.12)
TIMING[5] = {"wind": [(0, C5 - 0.25), (0.48, C5 - 0.13), (1, C5)], "rec": [(0, C5), (0.35, C5 + 0.11), (1, C5 + 0.30)]}
TIMING[6] = {"wind": [(0, CH - 0.63), (0.76, CH - 0.15), (1, CH)], "rec": [(0, CH), (1, CH + 0.58)]}


def curve(pts, u, start=None):
    for i in range(1, len(pts)):
        a, b = pts[i - 1], pts[i]
        if u <= b[0]:
            t = start if i == 1 and start is not None else a[1]
            return t + (b[1] - t) * min(max((u - a[0]) / (b[0] - a[0]), 0), 1)
    return pts[-1][1]


def lerp_row(a, b, k):
    out = np.array(a, dtype=float) * (1 - k) + np.array(b, dtype=float) * k
    for j in range(15):
        qa, qb = np.array(a[j * 4:j * 4 + 4]), np.array(b[j * 4:j * 4 + 4])
        d = float(qa @ qb)
        if d < 0:
            qb, d = -qb, -d
        if d < 0.9995:
            th = math.acos(min(d, 1))
            q = (math.sin((1 - k) * th) * qa + math.sin(k * th) * qb) / math.sin(th)
        else:
            q = qa * (1 - k) + qb * k
        out[j * 4:j * 4 + 4] = q / np.linalg.norm(q)
    return out


def at(rows, t):
    x = min(max(t * FPS, 0), len(rows) - 1)
    i = int(x)
    return lerp_row(rows[i], rows[min(i + 1, len(rows) - 1)], x - i)


def row_world(row, z=0.0):
    w = {"HumanoidRootPart": R.CF(p=np.array([0, 0, z]))}
    for j, name in enumerate(R.JOINT_ORDER):
        a, b = R.JOINTS[name]
        t = R.CF(quat_to_mat(row[j * 4:j * 4 + 4]), np.array(row[60:63]) if name == "Root" else None)
        w[b] = w[a] * R.CF(p=R.att(a, name)) * t * R.CF(p=-R.att(b, name))
    return w


def play(rows, mode, dt=1 / 60):
    """List of (part CFrames, label) at game speed. fast = combo cancels, slow = one click after each hit ends."""
    if mode == "clip":
        return [(row_world(r), "%.2f" % (i / FPS)) for i, r in enumerate(rows)]
    seq = [("H", 6, 0.63, 0.58, 4.0)] if mode == "heavy" else [(str(k), k, 0.25, 0.32, 3.0 if k == 5 else 1.5) for k in range(1, 6)]
    guard = at(rows, 0)
    out, last, z, prev = [], guard, 0.0, None

    def show(row, label):
        out.append((row_world(row, z), label))

    for _ in range(15):
        show(guard, "guard")
    for n, (name, k, wd, rc, lunge) in enumerate(seq):
        full = mode != "fast" or n == len(seq) - 1
        dur = wd + rc * (1 if full else 0.5)
        start = prev if n else None
        fade, base, z0 = (0.05 if n else 0.12), last, z
        for i in range(round(dur / dt)):
            e = i * dt
            t = curve(TIMING[k]["wind"], e / wd, start) if e < wd else curve(TIMING[k]["rec"], (e - wd) / rc)
            z = z0 - lunge * min(max((e - 0.6 * wd) / (0.4 * wd), 0), 1)
            b = min(e / fade, 1)
            last = lerp_row(base, at(rows, t), b * b * (3 - 2 * b))
            prev = t
            show(last, name + (" contact" if abs(e - wd) <= dt / 2 + 1e-6 and not (out and "contact" in out[-1][1]) else ""))
        z = z0 - lunge
        if full:
            hold = 0.35 if n == len(seq) - 1 else 0.2
            for i in range(round(hold / dt)):
                prev += dt * 0.5
                last = at(rows, prev)
                show(last, name + " linger")
    base = last
    for i in range(30):
        b = min(i * dt / 0.4, 1)
        show(lerp_row(base, guard, b * b * (3 - 2 * b)), "guard")
    return out


# ---------------------------------------------------------------- numbers
def yaw_of(r):
    return math.degrees(math.atan2(-r[0, 2], r[2, 2])) * -1


def blade_ends(w):
    s = w["RightHand"] * GRIP
    return s.point(np.array([0, -R.GAME_BLADE[0], 0])), s.point(np.array([0, -R.GAME_BLADE[1], 0]))


# Shift-lock camera: focus 1.75 right and 2 above the root, 12.5 studs back, looking 20 and 35 degrees down
CAMS = [(1.75, 2 + 12.5 * math.sin(math.radians(d)), 12.5 * math.cos(math.radians(d))) for d in (20, 35)]


def measure(rows, notes):
    print("== clip")
    for name, c in (("1", C1), ("2", C2), ("3", C3), ("4", C4), ("5", C5), ("H", CH)):
        w = row_world(at(rows, c))
        tip = blade_ends(w)[1]
        print("  hit %s contact: tip %.2f ahead, %+.2f right, height %.2f | chest %+.0f hips %+.0f" % (
            name, -tip[2], tip[0], tip[1] - GROUND, yaw_of(w["UpperTorso"].r), yaw_of(w["LowerTorso"].r)))
        arm = [float(np.linalg.norm(v["RightHand"].p - v["UpperTorso"].point(R.att("UpperTorso", "RightShoulder"))))
               for v in (row_world(at(rows, c + i / FPS)) for i in range(0, 11))]
        print("      shoulder to hand: contact %.2f, least until +0.16 s %.2f" % (arm[0], min(arm)))
    ch = [yaw_of(row_world(r)["UpperTorso"].r) for r in rows]
    print("  chest yaw range %.0f..%.0f, hips height %.2f..%.2f" % (min(ch), max(ch), min(r[61] for r in rows) + 2.19, max(r[61] for r in rows) + 2.19))
    bad = {}
    for i, n in enumerate(notes):
        for k, v in n.items():
            if v > bad.get(k, (0, 0))[0]:
                bad[k] = (round(float(v), 2), round(i / FPS, 2))
    k = [int(i) for i in np.argsort(ANG)[:3]] + [int(np.argmax(ANG))]
    print("  arm/elbow angle, extremes:", [(round(i / FPS, 2), round(ANG[i])) for i in k])
    wb = LAST_BEND
    if "-v" in sys.argv:
        for i in range(0, len(rows)):
            print("    %.2f bend %3.0f arm %3.0f want %4.0f (%.2f) short %s" % (i / FPS, wb[i], ANG[i], math.degrees(WANT[i][0]), WANT[i][1], {k: round(float(v), 2) for k, v in notes[i].items()}))
    print("  wrist bend: worst %.0f deg at %.2f s" % (max(wb), wb.index(max(wb)) / FPS))
    print("  out of reach (worst studs, time):", bad)
    for mode in ("fast", "slow", "heavy"):
        fr = play(rows, mode)
        SL, views, still = [], {}, []
        hits, legs, floor, jump, slide, prevw = [], [], [], (0, 0, ""), {}, None
        joins = {}
        run = {"Right": 0.0, "Left": 0.0}
        for i, (w, lab) in enumerate(fr):
            a, b = blade_ends(w)
            if any(R.seg_box_hits(a, b, w[p], np.array(h)) for p, h in R.BODY_BOXES.items()):
                hits.append((i, lab))
            root = (w["RightHand"] * GRIP).point(np.array([0, -0.8, 0]))  # from the guard on, for the arm that holds it
            for p in SIZES:
                if ("Arm" in p or "Leg" in p or p == "LeftHand") and R.seg_box_hits(root, b, w[p], np.array(SIZES[p]) / 2 - 0.04):
                    legs.append((i, lab, p))
            if "contact" in lab:
                f = w["HumanoidRootPart"].p
                vis = []
                for cam in CAMS:
                    eye, seen = f + np.array(cam), 0
                    for q in np.linspace(0.05, 1, 20):
                        pt = root + (b - root) * q
                        seen += not any(R.seg_box_hits(eye, pt, w[p], np.array(SIZES[p]) / 2) for p in SIZES)
                    vis.append(seen * 5)
                views[lab.split()[0]] = tuple(vis)
            if b[1] - GROUND < 0.05:
                floor.append((i, lab))
            if prevw:
                for j in R.JOINT_ORDER:
                    p, c = R.JOINTS[j]
                    q = (prevw[p].r.T @ prevw[c].r).T @ (w[p].r.T @ w[c].r)
                    ang = math.degrees(math.acos(min(max((np.trace(q) - 1) / 2, -1), 1)))
                    n = lab.split()[0]
                    away = min(abs(i - k) for k, x in enumerate(fr) if "contact" in x[1])
                    if ang > 45 and away > 8:
                        still.append((i, lab, j, round(ang)))
                    if n.isdigit() and sum(1 for x in fr[:i] if x[1].split()[0] == n) < 3 and ang > joins.get(n, (0,))[0]:
                        joins[n] = (round(ang), j)
                    if ang > jump[0]:
                        jump = (ang, i, j + " in " + lab)
                for s in run:
                    y = w[s + "Foot"].p[1] - GROUND
                    y0 = prevw[s + "Foot"].p[1] - GROUND
                    if y < 0.18 and y0 < 0.18:  # sole within 0.03 of the floor
                        slide.setdefault(s, 0.0)
                        d = float(np.linalg.norm((w[s + "Foot"].p - prevw[s + "Foot"].p)[[0, 2]]))
                        slide[s] += d
                        if d > 0.05:
                            SL.append((s[0], i, lab, round(d, 2)))
            prevw = w
        print("== %s: %d frames | blade in body %s | through arms/legs %s | tip in floor %s" % (mode, len(fr), hits[:6] or 0, legs[:6] or 0, floor[:4] or 0))
        print("   blade seen from behind at contact, percent (camera 20, 35 deg down):", views)
        print("   joints over 45 deg in one frame outside the cut:", still or 0)
        tipv = [float(np.linalg.norm(blade_ends(fr[i][0])[1] - blade_ends(fr[i - 1][0])[1])) * 60 for i in range(1, len(fr))]
        cs = [i for i, x in enumerate(fr) if "contact" in x[1]]
        print("   frames between hits with the tip under 5 studs/s:", [sum(v < 5 for v in tipv[p:q]) for p, q in zip(cs, cs[1:])])
        print("   biggest joint step in the first 3 frames of each hit:", joins)
        print("   biggest joint step per 1/60 s: %.0f deg (frame %d, %s) | foot slide while down, studs in total: %s" % (*jump, {k: round(v, 2) for k, v in slide.items()}), SL[:12])


def export(rows):
    f = lambda v: "%g" % v
    cf = "CFrame.new(-0.0986, -0.0774, 0.0095, 0.3969, 0.2652, 0.8787, 0.8190, 0.3299, -0.4695, -0.4144, 0.9060, -0.0862)"
    lines = ["--!strict", "-- GENERATED by tools/blender/handmade_sword.py from art/sword_handmade.blend. Do not edit by hand.",
             "-- Own work, keyed by hand (no motion capture data).",
             "-- Per frame: 15 joint Transforms as quaternions (x, y, z, w) in `joints` order, then the Root offset (x, y, z).",
             "return {", '\tsource = "sword_handmade.blend",', "\tfps = %d," % FPS, "\tlength = %.4f," % ((len(rows) - 1) / FPS),
             "\tjoints = { %s }," % ", ".join('"%s"' % j for j in R.JOINT_ORDER),
             "\tgrip = %s, -- sword grip frame relative to RightHand (-Y = blade)" % cf,
             "\tstrikes = { %s }," % ", ".join("%.3f" % c for c in (C1, C2, C3, C4, C5, CH)), "\tstrikeLimbs = {  },", "\tframes = {"]
    lines += ["\t\t{ " + ", ".join(f(v) for v in r) + " }," for r in rows] + ["\t},", "}", ""]
    with open(OUT, "w", newline="\n") as fh:
        fh.write("\n".join(lines))
    print("wrote", OUT, os.path.getsize(OUT) // 1024, "KB")


# ---------------------------------------------------------------- pictures
SIZES = {"Head": (1.2, 1.2, 1.2), "UpperTorso": (2, 1.6, 1), "LowerTorso": (2, 0.4, 1)}
for _s in ("Right", "Left"):
    SIZES.update({_s + "UpperArm": (1, 1.17, 1), _s + "LowerArm": (1, 1.05, 1), _s + "Hand": (1, 0.3, 1),
                  _s + "UpperLeg": (1, 1.22, 1), _s + "LowerLeg": (1, 1.19, 1), _s + "Foot": (1, 0.3, 1)})


def render(rows, out, mode, view, every=1, res=(640, 480)):
    from mathutils import Matrix
    fr = play(rows, mode)[::every]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    mats = {}

    def mat(n, col):
        m = bpy.data.materials.new(n)
        m.diffuse_color = (*col, 1)
        mats[n] = m
        return m

    def box(name, size, col):
        me = bpy.data.meshes.new(name)
        x, y, z = (s / 2 for s in size)
        v = [(a * x, b * y, c * z) for a in (-1, 1) for b in (-1, 1) for c in (-1, 1)]
        me.from_pydata(v, [], [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)])
        me.materials.append(mats.get(str(col)) or mat(str(col), col))
        o = bpy.data.objects.new(name, me)
        sc.collection.objects.link(o)
        return o

    B = np.array([[1.0, 0, 0], [0, 0, -1.0], [0, 1.0, 0]])  # Roblox -> Blender

    def place(o, r, p):
        m = np.eye(4)
        m[:3, :3], m[:3, 3] = B @ r, B @ (p - np.array([0, GROUND, 0]))
        o.matrix_world = Matrix(m.tolist())

    parts = {}
    for p, s in SIZES.items():
        col = (0.85, 0.65, 0.5) if p in ("Head", "RightHand", "LeftHand") else (0.1, 0.45, 0.4) if "Torso" in p else \
            (0.75, 0.25, 0.15) if p.startswith("Right") and "Arm" in p else (0.8, 0.45, 0.15) if p.startswith("Right") else (0.2, 0.3, 0.6)
        parts[p] = box(p, s, col)
    face = box("Face", (0.7, 0.2, 0.06), (0.05, 0.05, 0.05))
    blade = box("Blade", (0.1, 3.96, 0.32), (0.95, 0.97, 1.0))
    guard = box("Guard", (0.3, 0.12, 0.9), (0.8, 0.6, 0.1))
    handle = box("Handle", (0.2, 1.4, 0.2), (0.3, 0.05, 0.05))
    zend = fr[-1][0]["HumanoidRootPart"].p[2]
    foe = box("Foe", (2, 4.6, 1), (0.55, 0.5, 0.4))
    place(foe, np.eye(3), np.array([0, GROUND + 2.5, zend - 4.5 if mode != "clip" else -5.5]))
    for i in range(-8, 30):
        for j in range(-6, 6):
            t = box("t", (1.96, 0.02, 1.96), (0.32, 0.33, 0.36) if (i + j) % 2 else (0.26, 0.27, 0.3))
            place(t, np.eye(3), np.array([j * 2 + 1, GROUND - 0.01, -i * 2]))
    trail = [box("tr%d" % i, (0.12, 0.12, 0.12), (1, 0.85, 0.2)) for i in range(10)]
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam.data.lens_unit = "FOV"
    r = sc.render
    r.engine = "BLENDER_WORKBENCH"
    sc.display.shading.light = "STUDIO"
    sc.display.shading.color_type = "MATERIAL"
    sc.display.shading.show_shadows = True
    sc.display.shading.show_object_outline = True
    sc.world = bpy.data.worlds.new("w")
    sc.view_settings.view_transform = "Standard"
    r.resolution_x, r.resolution_y, r.resolution_percentage = res[0], res[1], 100
    r.image_settings.file_format = "PNG"
    os.makedirs(out, exist_ok=True)
    from mathutils import Vector
    tips = []
    for i, (w, lab) in enumerate(fr):
        for p, o in parts.items():
            place(o, w[p].r, w[p].p)
        place(face, w["Head"].r, w["Head"].point(np.array([0, 0.1, -0.6])))
        s = w["RightHand"] * GRIP
        place(blade, s.r, s.point(np.array([0, -2.75, 0])))
        place(guard, s.r, s.point(np.array([0, -0.7, 0])))
        place(handle, s.r, s.point(np.array([0, 0.0, 0])))
        tips.append(s.point(np.array([0, -4.7, 0])))
        for k, o in enumerate(trail):
            place(o, np.eye(3), tips[max(0, len(tips) - 1 - k)])
        f = -w["HumanoidRootPart"].p[2]
        if view == "side":
            cam.location, look = Vector((15, f + 1.5, 3.6)), Vector((0, f + 1.5, 2.9))
            cam.data.angle = math.radians(42)
        else:
            cam.location, look = Vector((1.75, f - 11.0, 11.0)), Vector((0.7, f + 1.5, 3.0))
            cam.data.angle = math.radians(45)
        cam.rotation_euler = (look - cam.location).to_track_quat("-Z", "Y").to_euler()
        r.use_stamp = True
        for a in ("date", "time", "render_time", "frame", "camera", "scene", "filename", "memory", "hostname", "lens", "marker", "sequencer_strip"):
            if hasattr(r, "use_stamp_" + a):
                setattr(r, "use_stamp_" + a, False)
        r.use_stamp_note = True
        r.stamp_note_text = "%s %s f%d" % (mode, lab, i * every)
        r.stamp_font_size = 16
        r.filepath = os.path.join(out, "f%04d.png" % i)
        bpy.ops.render.render(write_still=True)
    print("rendered", len(fr), out)


def main():
    a = sys.argv[sys.argv.index("--") + 1:]
    if a[0] == "build":
        build()
        bpy.ops.wm.save_as_mainfile(filepath=BLEND, compress=True)
    rows, worlds, notes = solve_smooth(sample_controls())
    if a[0] in ("build", "export"):
        measure(rows, notes)
        export(rows)
    elif a[0] == "render":
        render(rows, a[1], a[2], a[3], int(a[4]) if len(a) > 4 else 1)


main()

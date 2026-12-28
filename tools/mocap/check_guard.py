"""The two-handed sword guard offline: the same maths as AnimController.guardPose and FootLock.stand, with FootLock's feet.

    python tools/mocap/check_guard.py [out.npz]     (the npz holds the poses for tools/blender/render_set.py)

Prints, for several body sizes: left fist off the handle, blade through the body, crossed legs while standing and walking,
and how far joints turn per frame on the way in and out. Keep GUARD in step with the one in AnimController.
The walking lines start and end in the idle, whose feet stand in one line: "idle" is the same walk without a block.
"""
import os
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import play_sword_set as P  # noqa: E402
import retarget as rt  # noqa: E402
from ue_math import frame_y_z, mat_to_quat, quat_to_mat, unit  # noqa: E402

V = lambda *a: np.array(a, float)  # noqa: E731
FPS = 60
GUARD = dict(hips=40, chest=5, lean=14, head=2, drop=0.27, back=0.0,  # degrees; drop and feet in leg lengths
             right=(0.42, -0.36, -24), left=(-0.46, 0.34, 48),  # foot: x, z, toes turned left (degrees)
             grip=V(0.0, -0.28, -0.72), hold=0.95, blade=unit(V(-0.62, 0.78, -0.06)), along=0.6,
             pole_r=unit(V(0.6, -1, 0.1)), pole_l=unit(V(-0.6, -1, 0.1)))
BODIES = {"normal": (1, 1, 1, 1), "small 0.7": (0.7, 0.7, 0.7, 0.7), "large 1.4": (1.4, 1.4, 1.4, 1.4), "slim tall": (0.75, 1.15, 0.8, 0.9),
          "wide": (1.2, 0.9, 1.1, 1.1)}  # width, height, depth, head
BASE = dict(rt.ATT)
BOX0 = {k: dict(getattr(m, n)) for k, m, n in (("body", rt, "BODY_BOXES"), ("limb", P, "LIMBS"))}


def ry(a):
    a = np.radians(a)
    return np.array([[np.cos(a), 0, np.sin(a)], [0, 1, 0], [-np.sin(a), 0, np.cos(a)]])


def rx(a):
    return P.rot(np.radians(a), 0)


def body(size):
    """resize the test figure; the sword stays the same size"""
    w, h, d, head = size
    rt.ATT = {k: tuple(np.array(v, float) * (head if k[0] == "Head" else V(w, h, d))) for k, v in BASE.items()}
    P.ARMS = {s: P.arm(s) for s in ("Right", "Left")}
    boxes = {}
    for k in ("body", "limb"):
        for n, b in BOX0[k].items():
            boxes[n] = np.array(b, float) * (head if n == "Head" else V(w, h, d))
    return boxes, P.fist_grip(P.HAND_DEPTH * d)


def leg_size():
    return sum(np.linalg.norm(V(*rt.ATT[k])) for k in (("LeftUpperLeg", "LeftHip"), ("LeftUpperLeg", "LeftKnee"), ("LeftLowerLeg", "LeftKnee"), ("LeftLowerLeg", "LeftAnkle")))


def setj(row, j, m):
    i = rt.JOINT_ORDER.index(j) * 4
    row[i:i + 4] = mat_to_quat(m)


def getj(row, j):
    i = rt.JOINT_ORDER.index(j) * 4
    return quat_to_mat(row[i:i + 4])


def idle(rows, t=0.0):
    """applyIdleStance"""
    row = rows[int(t * 30) % (len(rows) - 1)].copy()
    setj(row, "Root", ry(70) @ getj(row, "Root"))
    setj(row, "Waist", ry(-20) @ getj(row, "Waist"))
    setj(row, "Neck", ry(-50 + 35) @ getj(row, "Neck"))
    torso = (getj(row, "Root") @ getj(row, "Waist")).T
    R = P.ARMS["Right"]
    lo, hi = P.arm_reach(R, np.radians(150)), P.arm_reach(R, 0)
    rise, right = np.radians(30), np.radians(20)
    sol = P.arm_solve(R, R["s"] + unit(V(0.75, -1.1, -1.05)) * (lo + (hi - lo) * 0.97),
                      torso @ V(np.sin(right) * np.cos(rise), np.sin(rise), -np.cos(right) * np.cos(rise)), unit(V(0.6, -0.4, 0.5)))
    for j, m in zip(("Shoulder", "Elbow", "Wrist"), sol):
        setj(row, "Right" + j, m)
    setj(row, "LeftShoulder", P.rot(0, np.radians(-8)))
    setj(row, "LeftElbow", P.rot(np.radians(10), 0))
    setj(row, "LeftWrist", np.eye(3))
    return row


def stand(row, G):
    """FootLock.stand: feet flat on the ground at the given spots, whatever the size of the legs"""
    rest = P.fk(np.array([0, 0, 0, 1.0] * 15 + [0, 0, 0]))["LeftLowerLeg"].point(rt.att("LeftLowerLeg", "LeftAnkle"))[1]
    size = leg_size()
    row[60:63] = V(0, -G["drop"] * size, G["back"] * size)
    w = P.fk(row)
    lt = w["LowerTorso"]
    for s in ("Right", "Left"):
        x, z, toes = G[s.lower()]
        hip, ft = lt.point(rt.att("LowerTorso", s + "Hip")), ry(toes)
        L1 = np.linalg.norm(rt.att(s + "UpperLeg", s + "Knee") - rt.att(s + "UpperLeg", s + "Hip"))
        L2 = np.linalg.norm(rt.att(s + "LowerLeg", s + "Ankle") - rt.att(s + "LowerLeg", s + "Knee"))
        knee, ank = rt.two_bone(hip, V(x * size, rest, z * size), -ft[:, 2], L1, L2)
        ul, ll = frame_y_z(hip - knee, ft[:, 2]), frame_y_z(knee - ank, ft[:, 2])
        setj(row, s + "Hip", lt.r.T @ ul)
        setj(row, s + "Knee", ul.T @ ll)
        setj(row, s + "Ankle", ll.T @ ft)
    return row


def left_on_handle(right, along, pole):
    a, (p, h) = P.ARMS["Left"], P.fist(P.ARMS["Right"], *right)
    goal = p + h[:, 2] * along
    s = P.arm_solve(a, goal, -h[:, 2], pole)
    for _ in range(2):
        s = P.arm_solve(a, goal - s[0] @ s[1] @ s[2] @ a["c"], -h[:, 2], pole)
    return s


def guard(G=GUARD):
    row = np.array([0, 0, 0, 1.0] * 15 + [0, 0, 0])
    root, chest = ry(G["hips"]), rx(-G["lean"]) @ ry(G["chest"])
    setj(row, "Root", root)
    setj(row, "Waist", root.T @ chest)
    setj(row, "Neck", chest.T @ rx(-G["head"]))
    stand(row, G)
    R, L, blade = P.ARMS["Right"], P.ARMS["Left"], chest.T @ G["blade"]
    reach = P.arm_reach(L, 0)
    fist = (R["s"] + L["s"]) / 2 + G["grip"] * reach
    fist = fist + V(0, 0.5 * max(1.7 - reach, 0), 0)  # short arms: lift the pommel (always the same size) off the thigh
    far = fist - blade * G["along"] - L["s"]  # the left arm has to cross: broad shoulders bring both fists in
    fist = fist - unit(far) * max(np.linalg.norm(far) - reach * G["hold"], 0)
    right = P.arm_solve(R, fist, blade, G["pole_r"])
    for _ in range(2):
        right = P.arm_solve(R, fist - right[0] @ right[1] @ right[2] @ R["c"], blade, G["pole_r"])
    left = left_on_handle(right, G["along"], G["pole_l"])
    for s, sol in (("Right", right), ("Left", left)):
        for j, m in zip(("Shoulder", "Elbow", "Wrist"), sol):
            setj(row, s + j, m)
    return row


def miss(row, along):
    r, l = (P.fist(P.ARMS[s], *(getj(row, s + j) for j in ("Shoulder", "Elbow", "Wrist"))) for s in ("Right", "Left"))
    return np.linalg.norm(l[0] - r[0] - r[1][:, 2] * along)


def hits(w, grip, boxes, skip=("RightLowerArm", "RightHand", "LeftHand", "LeftLowerArm")):
    s = w["RightHand"] * grip
    blade, pommel = (s.p - s.r[:, 1] * 0.66, s.p - s.r[:, 1] * 4.73), (s.p, s.p + s.r[:, 1] * 0.92)
    return ["%s%s" % (n, "" if seg is blade else " (pommel)") for seg in (blade, pommel) for n, h in boxes.items()
            if n not in skip and rt.seg_box_hits(*seg, w[n], h)]


def legs(w, pos):
    """is a leg through the other one, how far apart the shins are, right ankle right of the left one"""
    seg = {}
    for s in ("Right", "Left"):
        seg[s] = [w[s + "UpperLeg"].point(rt.att(s + "UpperLeg", s + "Knee")), w[s + "LowerLeg"].point(rt.att(s + "LowerLeg", s + "Ankle"))]
    a, b = (np.linspace(*seg[s], 12) for s in ("Right", "Left"))
    return np.linalg.norm(a[:, None] - b[None], axis=2).min(), seg["Right"][1][0] - seg["Left"][1][0]


def turns(rows):
    q = rows[:, :60].reshape(len(rows), 15, 4)
    return 2 * np.degrees(np.arccos(np.clip(np.abs((q[1:] * q[:-1]).sum(2)), 0, 1)))


def play(start, vel, guard_row, idle_row, off=9.0, end=1.0, feet=None, lead=0.4):
    """guard key of stepMocap: blend from the shown pose with BLOCK_BLEND_SPEED (25); letting go fades over 0.4 s"""
    feet = feet or P.Feet()
    out, zs, pos, k, shown = [], [], np.zeros(3), 0.0, start
    if not any(g["planted"] is not None for g in feet.leg.values()):
        for _ in range(int(lead * FPS)):  # moving before the guard comes up
            shown = feet.step(start, pos, vel, 1 / FPS, None, True)
            pos = pos + vel / FPS
    frm, held, gone, memo = shown, True, 0.0, {}
    w = 0.0
    for f in range(int(end * FPS)):
        t = f / FPS
        if t >= off:
            if held:
                held, frm, gone, memo = False, shown, t, {}
            k = P.smooth((t - gone + 1 / FPS) / 0.4)
            target = idle_row
        else:
            w += (1 - w) * min(1, 25 / FPS)
            k, target = w, guard_row
        shown = P.blend(frm, target, k)
        shown[:4] = P.blend_turn(frm[:4], target[:4], k, 0, memo) if k < 1 else target[:4]
        shown = feet.step(shown, pos, vel, 1 / FPS, None, True)
        out.append(shown)
        zs.append(pos)
        pos = pos + vel / FPS
    return np.array(out), np.array(zs)


def slides(rows, zs):
    worst = 0
    for s in ("Right", "Left"):
        p = np.array([P.fk(r)[s + "LowerLeg"].point(rt.att(s + "LowerLeg", s + "Ankle")) + z for r, z in zip(rows, zs)])
        low = p[:, 1].min() + 0.02
        d = np.hypot(*(p[1:] - p[:-1])[:, [0, 2]].T)
        worst = max(worst, d[np.maximum(p[1:, 1], p[:-1, 1]) < low].sum())
    return worst


def check(name):
    rows, _ = P.load_clip("CosindraIdle")
    boxes, grip = body(BODIES[name])
    g, i = guard(), idle(rows)
    w = P.fk(g)
    s = w["RightHand"] * grip
    text = ["== %s: left fist %.3f studs off its place, sword in: %s, tip %s, wrists bent %s deg" % (
        name, miss(g, GUARD["along"]), hits(w, grip, boxes) or "nothing", np.round(s.p - s.r[:, 1] * 4.73, 1),
        [round(np.degrees(np.arccos(np.clip(getj(g, x + "Wrist")[1, 1], -1, 1)))) for x in ("Right", "Left")])]
    text.append("   idle: sword in %s" % (hits(P.fk(i), grip, boxes) or "nothing"))
    keep = []
    for deg in [None] + list(range(0, 360, 45)):
        vel = np.zeros(3) if deg is None else 9 * V(np.sin(np.radians(deg)), 0, -np.cos(np.radians(deg)))
        r, z = play(i, vel, g, i, off=1.4, end=2.1)
        W = [P.fk(x) for x in r]
        cut = [hits(x, grip, boxes) for x in W]
        L, a, fists = np.array([legs(x, 0) for x in W]), turns(r), max(miss(x, GUARD["along"]) for x in r[20:84])
        base = play(i, vel, i, i, end=2.1)[0]
        bl, ba = np.array([legs(P.fk(x), 0) for x in base]), turns(base)
        f, j = np.unravel_index(a[:, :9].argmax(), a[:, :9].shape)
        phase = lambda q, s: "".join(" %s %s" % (n, q(s[x:y])) for n, x, y in (("up", 0, 24), ("held", 24, 84), ("down", 84, 125)))  # noqa: E731
        sword = phase(lambda c: ",".join(sorted({h for x in c for h in x})) or "-", cut)
        text.append("  %-8s sword in:%s | shins apart:%s (idle %.1f) | right ankle right of left:%s (idle %+.1f) | leg deg/frame:%s (idle %.0f) | arm/body %.0f (%s, %.2f s) | fists %.2f | slide %.2f (idle %.2f)" % (
            "stand" if deg is None else "walk %d" % deg, sword, phase(lambda c: "%.1f" % c.min(), L[:, 0]), bl[:, 0].min(), phase(lambda c: "%+.1f" % c.min(), L[:, 1]), bl[:, 1].min(),
            phase(lambda c: "%.0f" % c.max(), a[:, 9:]), ba[:, 9:].max(), a[f, j], rt.JOINT_ORDER[j], f / FPS, fists, slides(r, z), slides(base, play(i, vel, i, i, end=2.1)[1])))
        if name == "normal":
            keep += [(x, q, "%s %.2f" % ("stand" if deg is None else "walk %d" % deg, n / FPS)) for n, (x, q) in enumerate(zip(r, z))]
    return "\n".join(text), keep, i, g


def main():
    with ProcessPoolExecutor(5) as pool:
        done = list(pool.map(check, BODIES))
    print("\n".join(d[0] for d in done))
    if len(sys.argv) > 1:
        _, grip = body(BODIES["normal"])
        _, keep, i, g = done[0]
        save(sys.argv[1], [(i, np.zeros(3), "idle"), (g, np.zeros(3), "block")] + keep, grip)


def save(out, frames, grip):
    parts = ["HumanoidRootPart"] + [rt.JOINTS[j][1] for j in rt.JOINT_ORDER]
    p, r, z, labels = [], [], [], []
    for row, pos, label in frames:
        w = P.fk(row)
        c = [w[n] for n in parts] + [w["RightHand"] * grip]
        p.append([x.p for x in c])  # the camera walks along
        r.append([x.r for x in c])
        z.append(0.0)
        labels.append(label)
    np.savez(out, p=np.array(p), r=np.array(r), z=np.array(z), names=np.array(parts + ["Sword"]), labels=np.array(labels))


if __name__ == "__main__":
    main()

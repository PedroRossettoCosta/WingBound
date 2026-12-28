"""The sword in the hand outside the attacks: idle, block, draw and sheathe, for several hand depths.

    python tools/mocap/check_grip.py [out.npz]     (the npz holds the poses for tools/blender/render_set.py)

Copies the numbers of AnimController (idle, block, draw keys), CombatService.gripInFist and Config.Sword; keep them in step.
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import play_sword_set as P  # noqa: E402
import retarget as rt  # noqa: E402
from ue_math import mat_to_quat, unit  # noqa: E402

V = lambda *a: np.array(a, float)  # noqa: E731
R = P.ARMS["Right"]
BLADE = unit(V(-0.45, -1, 0))
GUARD = V(0.55, 0.85, 0.62)
BACK = rt.CF(np.stack([V(0, 0, 1), -BLADE, np.cross(V(0, 0, 1), -BLADE)], 1), GUARD - BLADE * 1.01)  # Handle on the back
FIST_ON_BACK = BACK.point(V(0, -0.3, 0))
UP, LEFT, OVER, RAISE, BEHIND = unit(V(0, 1, 0.2)), unit(V(-0.9, 0.4, 0)), R["s"] + V(0.4, 1, -0.2), R["s"] + V(0.3, 0.5, -0.3), FIST_ON_BACK + V(0.1, 0.3, 0)
DRAW = [(0.18, RAISE, V(0, -1, 0)), (0.4, FIST_ON_BACK, BLADE), (0.62, BEHIND, LEFT), (0.8, OVER, UP)]
SHEATHE = [(0.25, OVER, UP), (0.45, BEHIND, LEFT), (0.6, FIST_ON_BACK, BLADE), (0.8, RAISE, V(0, -1, 0))]


def slerp(a, b, u):
    return P.turn(np.eye(3), P.between(a, b), u) @ a if a @ b < 0.9999 else b


def key(keys, k):
    if k <= keys[0][0]:
        return keys[0][1:]
    for a, b in zip(keys, keys[1:]):
        if k < b[0]:
            u = P.smooth((k - a[0]) / (b[0] - a[0]))
            return a[1] * (1 - u) + b[1] * u, slerp(a[2], b[2], u)
    return keys[-1][1:]


def reach_for(point, blade, grip):
    pole, inside = unit(V(1, 0.3, 0.3)), R["c"] + grip.p
    s = P.arm_solve(R, point, blade, pole)
    for _ in range(2):
        s = P.arm_solve(R, point - s[0] @ s[1] @ s[2] @ inside, blade, pole)
    return s


def left_on_handle(right, along, pole):
    """leftOnHandle (AnimController.luau), used by the block"""
    a, (p, h) = P.ARMS["Left"], P.fist(R, *right)
    goal = p + h[:, 2] * along
    s = P.arm_solve(a, goal, -h[:, 2], pole)
    for _ in range(2):
        s = P.arm_solve(a, goal - s[0] @ s[1] @ s[2] @ a["c"], -h[:, 2], pole)
    return s, np.linalg.norm(P.fist(a, *s)[0] - goal)


def flat_roll(hand, grip):
    f = (hand @ grip.r).T @ BACK.r[:, 2]
    a = np.arctan2(f[0], f[2])
    return a - np.floor(a / np.pi + 0.5) * np.pi


def yrot(a):
    return np.array([[np.cos(a), 0, np.sin(a)], [0, 1, 0], [-np.sin(a), 0, np.cos(a)]])


def held(sol, grip, roll):
    """the Handle in UpperTorso space"""
    p, h = P.fist(R, *sol)
    return rt.CF(h, p) * grip * rt.CF(yrot(roll)) * rt.CF(None, V(0, 0.3, 0))


def jump(a, b):
    edge = np.degrees(np.arccos(np.clip(abs(a.r[:, 2] @ b.r[:, 2]), 0, 1)))
    return np.linalg.norm(a.p - b.p), np.degrees(np.arccos(np.clip(a.r[:, 1] @ b.r[:, 1], -1, 1))), edge


def main():
    for depth in (0.5, 0.75, 1.0, 1.2, 1.5):
        g = P.fist_grip(depth)
        front, guard, pommel = depth / 2, 0.714 - g.p[2], g.p[2] + 0.92
        sol = reach_for(*DRAW[1][1:], g)
        grab = held(sol, g, flat_roll(sol[0] @ sol[1] @ sol[2], g))
        no_roll = held(sol, g, 0)
        ins = reach_for(*SHEATHE[2][1:], g)
        put = held(ins, g, flat_roll(ins[0] @ ins[1] @ ins[2], g))
        print("hand %.2f deep: guard %.2f in front of the fist, handle %.2f off its middle, pommel %.2f behind it | sword jumps at the grab %.2f studs %.0f deg, edge %.0f (%.0f without the roll); putting away %.2f studs %.0f deg, edge %.0f" % (
            depth, guard - front, np.hypot(*g.p[:2]), pommel - front, *jump(BACK, grab), jump(BACK, no_roll)[2], *jump(BACK, put)))
    if len(sys.argv) < 2:
        return
    grip, rows, labels = P.fist_grip(), [], []

    def add(label, sol, left=None, roll=0.0):
        row = np.array([0, 0, 0, 1.0] * 15 + [0, 0, 0])
        for side, s in (("Right", sol), ("Left", left)):
            for i, m in zip(P.ARM_JOINTS[side], s or ()):
                row[i:i + 4] = mat_to_quat(m)
        rows.append((row, roll))
        labels.append(label)
    rise, right = np.radians(30), np.radians(20)
    lo, hi = P.arm_reach(R, np.radians(150)), P.arm_reach(R, 0)
    add("idle", P.arm_solve(R, R["s"] + unit(V(0.75, -1.1, -1.05)) * (lo + (hi - lo) * 0.97), V(np.sin(right) * np.cos(rise), np.sin(rise), -np.cos(right) * np.cos(rise)), unit(V(0.6, -0.4, 0.5))))
    block = P.arm_solve(R, R["s"] + unit(V(0.3, 0.35, -0.85)) * (lo + (hi - lo) * 0.62), V(-1, 0.2, -0.15), unit(V(1, -0.5, 0.2)))
    left, miss = left_on_handle(block, 0.5, unit(V(-0.45, -1, 0.45)))
    print("block: left fist %.2f studs from its place on the handle" % miss)
    add("block", block, left)
    run = P.load_clip("TCSwordRun")[0]
    for i in (0, len(run) // 2):
        rows.append((run[i], 0.0))
        labels.append("run")
    for name, keys, swap in (("draw", DRAW, 0.4), ("sheathe", SHEATHE, 0.6)):
        base = None
        for k in np.arange(0.2, 0.86, 0.1):
            k = round(k, 2)
            sol = reach_for(*key(keys, k), grip)
            fl = flat_roll(sol[0] @ sol[1] @ sol[2], grip)
            inhand = k >= swap if name == "draw" else k < swap
            if name == "draw":
                base = fl if base is None and inhand else base
                roll = (base or 0) * (1 - P.smooth((k - swap) / 0.4))
            else:
                roll = fl * P.smooth(k / swap)
            add("%s %.1f%s" % (name, k, "" if inhand else " (on back)"), sol, None, roll if inhand else None)
    parts = ["HumanoidRootPart"] + [rt.JOINTS[j][1] for j in rt.JOINT_ORDER]
    p, r = [], []
    for row, roll in rows:
        w = P.fk(row)
        c = [w[n] for n in parts]
        c.append(w["UpperTorso"] * BACK * rt.CF(None, V(0, -0.3, 0)) if roll is None else w["RightHand"] * grip * rt.CF(yrot(roll)))
        p.append([x.p for x in c])
        r.append([x.r for x in c])
    np.savez(sys.argv[1], p=np.array(p), r=np.array(r), z=np.zeros(len(p)), names=np.array(parts + ["Sword"]), labels=np.array(labels))


if __name__ == "__main__":
    main()

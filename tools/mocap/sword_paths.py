"""SwordPaths.luau for the offline tools: reads the keys from the Luau file and does the same sums on a clip.

play_sword_set.load_clip calls it, so every offline check sees the arms that the game shows.
WB_SWORD_PATHS=off gives the clips without the paths (to compare before and after).
"""
import os, re
import numpy as np
import retarget as rt

FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../src/Shared/Modules/SwordPaths.luau")
NEAR, FAR = 0.65, 1.0


def paths(file=None):
    """clip name -> list of tables: clip second, right, up, back, X, Y, Z degrees"""
    file = file or os.environ.get("WB_SWORD_PATHS") or FILE
    if file == "off" or not os.path.exists(file):
        return {}
    out = {}
    for name, body in re.findall(r"\n\t(\w+) = \{\n(.*?)\n\t\},", open(file, encoding="utf8").read(), re.S):
        out[name] = [np.array([[float(v) for v in key.split(",")] for key in re.findall(r"\{ ([-\d., ]+) \}", b)])
                     for b in re.findall(r"\t\t\{\n(.*?)\n\t\t\}", body, re.S)]
    return out


def value(path, t):
    """valueAt: a smooth curve through the keys, at rest at both ends"""
    k, x = path[:, 0], path[:, 1:]
    slope = np.zeros_like(x)
    slope[1:-1] = (x[2:] - x[:-2]) / (k[2:] - k[:-2])[:, None]
    i = int(np.clip(np.searchsorted(k, t, side="right") - 1, 0, len(k) - 2))
    h = k[i + 1] - k[i]
    u = np.clip((t - k[i]) / h, 0, 1)
    return ((2 * u**3 - 3 * u**2 + 1) * x[i] + (u**3 - 2 * u**2 + u) * h * slope[i]
            + (3 * u**2 - 2 * u**3) * x[i + 1] + (u**3 - u**2) * h * slope[i + 1])


def turn(v):
    a = np.linalg.norm(v)
    if a < 1e-9:
        return np.eye(3)
    x, y, z = v / a
    K = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    return np.eye(3) + np.sin(a) * K + (1 - np.cos(a)) * K @ K


def between(a, b):
    a, b = a / np.linalg.norm(a), b / np.linalg.norm(b)
    v = np.cross(a, b)
    s = np.linalg.norm(v)
    return turn(v / max(s, 1e-12) * np.arctan2(s, a @ b))


def reach(arm, s, e, hand, middle):
    """the elbow opens or closes until the hand's middle can be there, then the whole arm swings over"""
    u, f = arm["u"], arm["f"]
    to, lower = middle - hand @ arm["c"] - arm["s"], e @ f
    L1, L2, axis = np.linalg.norm(u), np.linalg.norm(f), np.cross(u, lower)
    was = np.arccos(np.clip(u @ lower / L1 / L2, -1, 1))
    now = np.arccos(np.clip((to @ to - L1**2 - L2**2) / (2 * L1 * L2), -0.9, 0.9995))
    e = turn(axis / np.linalg.norm(axis) * (now - was)) @ e
    s = between(s @ (u + e @ f), to) @ s
    return s, e, (s @ e).T @ hand


def apply(name, rows, fps, arms, to_mat, to_quat):
    """rows (blade already straight in the hand) with the paths of this clip; the rest stays as it is"""
    rows = rows.copy()
    at = {s: [rt.JOINT_ORDER.index(s + j) * 4 for j in ("Shoulder", "Elbow", "Wrist")] for s in ("Right", "Left")}
    for path in paths().get(name, []):
        for f in range(len(rows)):
            t = f / fps
            if not path[0, 0] <= t <= path[-1, 0]:
                continue
            v = value(path, t)
            move, spin = v[:3], np.radians(v[3:])
            if np.linalg.norm(move) < 1e-3 and np.linalg.norm(v[3:]) < 0.05:
                continue
            hand, middle, joints = {}, {}, {}
            for side in at:
                a = arms[side]
                s, e, w = joints[side] = [to_mat(rows[f, c:c + 4]) for c in at[side]]
                hand[side], middle[side] = s @ e @ w, a["s"] + s @ (a["u"] + e @ a["f"]) + s @ e @ w @ a["c"]
            goal, apart = middle["Right"] + move, middle["Left"] - middle["Right"]
            new = {"Right": reach(arms["Right"], *joints["Right"][:2], turn(spin) @ hand["Right"], goal)}
            k = np.clip((FAR - np.linalg.norm(apart)) / (FAR - NEAR), 0, 1)
            k = k * k * (3 - 2 * k)
            if k > 0:
                held = middle["Left"] + (goal + turn(spin) @ apart - middle["Left"]) * k
                new["Left"] = reach(arms["Left"], *joints["Left"][:2], turn(spin * k) @ hand["Left"], held)
            for side, ms in new.items():
                for c, m in zip(at[side], ms):
                    rows[f, c:c + 4] = to_quat(m)
    return rows

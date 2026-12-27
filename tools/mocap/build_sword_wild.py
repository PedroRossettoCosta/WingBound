"""Build the "Wild" sword set (src/Shared/Mocap/TCSwordWild.luau, git-ignored: licensed sources). ROUGH: hits 1 to 3.

    python tools/mocap/build_sword_wild.py

Unlike "Mocap" (build_sword_mocap.py), body and arms are played straight from the recording, joint by joint, and then
pushed further: turns, lean, hip drop and free arm. Hits 1 to 3 are one unbroken take of the Mixamo one-handed sword
(pose ideas: docs/animation/sword-swarm.md, Lead Animator):
  1 Shoulder drop: huge diagonal from behind the right shoulder   2 Rip up: backhand out of the crouch, raised to high right
  3 Full turn: the backhand's momentum carries him round in a low hop (recorded leap), into a second, flat backhand
WARP says which recording second hips, turn and feet show at each clip second, ARM_WARP the same for lean and arms.
The slow stretches after a cut are what a slow click sees.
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
        (0.86, 1.13), (0.98, 1.27), (1.14, 1.66), (1.48, 1.69),  # 2
        (1.52, 1.72), (1.86, 2.13), (2.00, 2.28), (2.16, 2.56), (2.60, 2.64)]  # 3
SPIN_FROM = 1.14
SPIN_ARMS = [(1.14, 1.60), (1.48, 1.62), (1.80, 1.17), (2.00, 1.28), (2.16, 1.56), (2.60, 1.62)]  # the backhand once more
# hip height against the guard, and how far sword arm and blade are raised (degrees), by clip second
HEIGHT = [(0.0, -0.10), (0.05, -0.05), (0.15, 0.15), (0.26, -0.45), (0.30, -0.55), (0.46, -0.75), (0.80, -0.80), (0.86, -0.75), (0.98, -0.20), (1.14, 0.15),
          (1.48, -0.05), (1.54, -0.20), (1.77, 0.70), (2.00, -0.40), (2.16, -0.70), (2.60, -0.55)]
RAISE = [(0.0, 0), (0.80, 0), (0.98, 14), (1.14, 68), (1.48, 60), (1.80, 12), (2.00, 14), (2.16, 14), (2.60, 5)]
CONTACTS = [0.30, 0.98, 2.00]
ENDS = [0.46, 1.14, 2.16]
TURN = 1.12  # hip and chest turn, against the recording, away from each contact
LEAN = 1.25  # torso lean
BACK = 0.45  # studs the hips stay back at contact, so the tip reaches 7 and not more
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
    r["Head"] = b.ry(head) @ b.rot_exp(b.ry(o["cy"] - head) @ o["cl"] * 0.35)
    for p, c in ARMS:
        r[c] = r[p] @ o[c]
    root = np.array([0.0, o["y"], o["back"]])
    for p in rt.SOURCE:
        r.setdefault(p, np.eye(3))
    w = rt.fk(r, root)
    if o["raise"] > 0.1:
        out = sword(w) - w["UpperTorso"].point(rt.att("UpperTorso", "RightShoulder"))
        have = np.degrees(np.arctan2(out[1], np.hypot(out[0], out[2])))
        lift = b.rot_exp(unit(np.array([-out[2], 0, out[0]])) * np.radians(min(o["raise"], max(0, 60 - have))))
        for c in ("RightUpperArm", "RightLowerArm", "RightHand"):
            r[c] = lift @ r[c]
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
    i = int(np.argmin([abs(t - c) for c in CONTACTS]))
    o = dict(o)
    for k in ("hy", "cy"):
        d = o[k] - C[i][k]
        g = {"hy": 0.45, "cy": 0.70}[k] if i == 0 and d < 0 else TURN if abs(d) < 150 else 1.0  # hit 1 coils out of the guard, not from a full turn
        o[k] = C[i][k] + d * g if abs(d) < 150 else o[k]
    o["cl"] = o["cl"] * LEAN
    o["y"], o["raise"] = track(HEIGHT, t)[0], track(RAISE, t)[0]
    o["back"] = BACK * max(np.exp(-((t - c) / 0.10) ** 2) for c in CONTACTS)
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


def main():
    take = Take(os.path.join(b.LOCAL, "mixamo", "mixamo_slash.json"))
    ct, rs = zip(*WARP)
    n = int(round(ct[-1] * FPS)) + 1
    ts = np.arange(n) / FPS
    rec = np.interp(ts, ct, rs)
    k = np.array([1, 2, 3, 2, 1]) / 9  # round the corners of the warp, but keep the contacts where they are
    soft = np.convolve(np.pad(rec, 2, mode="edge"), k, mode="valid")
    near = np.min([np.abs(ts - c) for c in CONTACTS], axis=0)
    rec = np.where(near < 0.02, rec, soft)
    arms = np.where(ts > SPIN_FROM, np.interp(ts, *zip(*SPIN_ARMS)), rec)
    C = [take.at(np.interp(c, ct, rs)) for c in CONTACTS]
    P = []
    for t, x, a in zip(ts, rec, arms):
        o, u = take.at(x), take.at(a)
        o.update({k: u[k] for k in ["cl"] + [c for _, c in ARMS]})
        P.append(push(o, t, C))
    # aim: turn the body a little so the tip is in front at contact
    for _ in range(3):
        for c in CONTACTS:
            i = int(round(c * FPS))
            tip = sword(rt.fk(*body(P[i], c, 0.0)))
            a = np.degrees(np.arctan2(tip[0], -tip[2]))
            for j in range(n):
                g = a * np.exp(-((j - i) / 7.0) ** 2)
                P[j]["hy"], P[j]["cy"] = P[j]["hy"] + g * 0.6, P[j]["cy"] + g
    # head: eyes on the enemy as long as the neck allows, then it whips round ahead of the body
    cy = np.array([p["cy"] for p in P])
    head = np.array([np.clip(360 * np.round((c - 15) / 360), c - 85, c + 85) for c in cy])
    g = np.exp(-(np.arange(-9, 10) / 4.5) ** 2)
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

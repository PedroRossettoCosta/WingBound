"""Do FootLock and the crossfade survive a hit with a full turn and low hop, and a heavy with a real leap?

    python tools/mocap/test_spin_leap.py [case text] [-v]
    python tools/mocap/test_spin_leap.py --set Handmade [fast|slow|heavy] [-v]      the same checks on a real set

Builds both moves from the TCSwordMocap clip (no wild clip needed): spin = strike 2 with a 360 degree turn of the whole body and
a 0.5 stud hop in the middle of it, leap = the heavy with the hips 1.2 studs higher. Then plays them through play_sword_set.
  pinned  worst height error of a foot while the clip has both feet in the air (0 = follows the clip)
  twist   worst angle between a foot and the hips, compared with the clip
  slide   studs both feet slide while on the ground
  pop     biggest foot move in one frame beyond what the clip itself does
  jerk    biggest foot turn in one frame beyond the clip, degrees
  turn    degrees the hips turn in total
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import play_sword_set as P  # noqa: E402
import retarget as rt  # noqa: E402
from ue_math import mat_to_quat, quat_to_mat  # noqa: E402

MOVES = [("full lunge", dict()), ("no lunge", dict(lunge=0)), ("walking 10 forward", dict(walk=10)), ("walking 10 sideways", dict(walk=10, side=True)),
         ("body 6 frames late", dict(lag=6))]


def yaw_of(q):
    m = quat_to_mat(q)
    return np.degrees(np.arctan2(m[0, 2], m[2, 2]))


def build(sign=1):
    """Strike 7: spin that ends at contact, strike 8: spin that goes on through the recovery, heavy: leap"""
    S = P.load_set("Mocap")
    rows, fps = P.load_clip("TCSwordMocap")
    S["clip_feet"] = True
    S["timing"] = list(S["timing"])

    def at(t):
        x = np.clip(t * fps, 0, len(rows) - 1.001)
        return P.blend(rows[int(x)], rows[int(x) + 1], x - int(x))

    def add(strike, u0, u1, turn, up):
        """a copy of a strike, one clip second per game second; the turn runs over fractions u0..u1 of windup + recovery"""
        nonlocal rows
        w, r, _ = P.HEAVY if strike == 6 else P.LIGHT
        wind, rec = S["timing"][strike - 1]
        t0, new = len(rows) / fps, []
        n = int(np.ceil((w + r) * fps)) + 1
        for i in range(n + int(0.3 * fps)):
            t = min(i / fps, w + r)
            row = at(P.curve_at(wind, t / w) if t < w else P.curve_at(rec, (t - w) / r)).copy()
            k = np.clip((t / (w + r) - u0) / (u1 - u0), 0, 1)
            a = np.radians(turn) * P.smooth(k)
            Y = np.array([[np.cos(a), 0, np.sin(a)], [0, 1, 0], [-np.sin(a), 0, np.cos(a)]])
            row[:4] = mat_to_quat(Y @ quat_to_mat(row[:4]))
            row[60:63] = Y @ row[60:63]
            air = np.clip((k - 0.25) / 0.5, 0, 1)  # in the air for the middle half
            row[61] += up * np.sin(np.pi * air)
            new.append(row)
        rows = np.vstack([rows, new])
        S["timing"].append((((0, t0), (1, t0 + w)), ((0, t0 + w), (1, t0 + w + r))))
        return len(S["timing"])
    a = add(2, 0.0, 0.25 / 0.57, sign * 360, 0.5)
    b = add(2, 0.05, 0.95, sign * 360, 0.5)
    S["heavy"] = add(6, 0.15, 0.62, 0, 1.2)
    return S, rows, fps, a, b


def feet_of(rows, zs):
    out = {}
    W = [P.fk(r) for r in rows]
    for s in ("Left", "Right"):
        p = np.array([w[s + "LowerLeg"].point(rt.att(s + "LowerLeg", s + "Ankle")) + z for w, z in zip(W, zs)])
        rel = [w["LowerTorso"].r.T @ w[s + "Foot"].r for w in W]
        out[s] = p, rel
    return out


def angle(a, b):
    return np.degrees(np.arccos(np.clip((np.trace(a.T @ b) - 1) / 2, -1, 1)))


def run(label, S, rows, fps, plan, move, last):
    raw, z, _ = P.play(S, rows, fps, plan, rows[0], dict(move, raw=True))
    got, z2, _ = P.play(S, rows, fps, plan, rows[0], move)
    a, b = feet_of(raw, z), feet_of(got, z2)
    f0, f1 = int(plan[0][0] * 60), min(int(last * 60), len(raw) - 1)
    rest = P.Feet().rest
    air = np.minimum(a["Left"][0][:, 1], a["Right"][0][:, 1]) - rest
    pinned = twist = slide = pop = jerk = 0
    Ra, Rb = [{s: P.fk(r)[s + "Foot"].r for s in ("Left", "Right")} for r in raw], [{s: P.fk(r)[s + "Foot"].r for s in ("Left", "Right")} for r in got]
    at = {}
    for s in ("Left", "Right"):
        p, q = a[s][0], b[s][0]
        for f in range(f0, f1):
            if air[f] > 0.1:
                e = abs(p[f, 1] - q[f, 1])
                if e > pinned:
                    pinned, at["pinned"] = e, f
            e = angle(a[s][1][f], b[s][1][f])
            if e > twist:
                twist, at["twist"] = e, f
            d, d0 = np.linalg.norm(q[f + 1] - q[f]), np.linalg.norm(p[f + 1] - p[f])
            if d - d0 > pop:
                pop, at["pop"] = d - d0, f
            j = angle(Rb[f][s], Rb[f + 1][s]) - angle(Ra[f][s], Ra[f + 1][s])
            if j > jerk:
                jerk, at["jerk"] = j, f
            if max(q[f, 1], q[f + 1, 1]) < rest + 0.08:
                slide += np.hypot(*(q[f + 1] - q[f])[[0, 2]])
    y = np.unwrap([yaw_of(r[:4]) for r in got], period=360)[f0:f1 + 30]
    print("  %-34s pinned %.2f  twist %3.0f  slide %5.2f  pop %.2f  jerk %3.0f  turn %4.0f   %s" % (
        label, pinned, twist, slide, pop, jerk, y[-1] - y[0], " ".join("%s@%.2f" % (k, v / 60) for k, v in at.items()) if "-v" in sys.argv else ""))


def cuts():
    """Cut the spin off at different moments and see which way the hips go back to guard. Then a goal that turns on during a fade."""
    print("spin cut off: hips already turned -> hips turn after that (plain Lerp), biggest hip turn in one frame")
    for sign in (1, -1):
        S, rows, fps, _, b = build(sign)
        S["strikes"] = [b] + list(S["strikes"])[1:]
        for stop in np.arange(0.40, 0.90, 0.05):
            res = []
            for plain in (False, True):
                r, _, _ = P.play(S, rows, fps, [(0.3, "light", 1)], rows[0], dict(stop=stop, plain=plain))
                y = np.unwrap([yaw_of(x[:4]) for x in r], period=360)
                f = int(np.ceil(stop * 60 - 1e-6))
                res.append((y[f - 1] - y[0], y[-1] - y[f - 1], np.abs(np.diff(y)).max()))
            print("  %5.0f -> %5.0f (%5.0f)   %3.0f (%3.0f)" % (res[0][0], res[0][1], res[1][1], res[0][2], res[1][2]))
    q = lambda a: np.array([0, np.sin(np.radians(a) / 2), 0, np.cos(np.radians(a) / 2)])  # noqa: E731
    for name, f in (("new", lambda a, b, w, m: P.blend_turn(a, b, w, 0, m)), ("plain", lambda a, b, w, m: P.blend(np.tile(a, 16)[:63], np.tile(b, 16)[:63], w)[:4])):
        memo, y = {}, []
        for i in range(21):
            y.append(yaw_of(f(q(0), q(i * 15), P.smooth(i / 20), memo)))  # goal runs to 300 degrees while fading in
        d = (np.diff(y) + 180) % 360 - 180
        print("  goal turns 300 degrees during the fade, %-5s: total %4.0f, biggest step %3.0f, turns back %3.0f" % (name, d.sum(), np.abs(d).max(), -min(d.min(), 0)))


def main():
    if "--cuts" in sys.argv:
        return cuts()
    if "--set" in sys.argv:
        name = sys.argv[sys.argv.index("--set") + 1]
        S = P.load_set(name)
        rows, fps = P.load_clip(S["clip"])
        plans = {"fast": [(0.3 + i * 25 / 60, "light", i + 1) for i in range(5)], "slow": [(0.3 + i * 0.9, "light", i + 1) for i in range(5)], "heavy": [(0.3, "heavy", 0)]}
        for k, plan in plans.items():
            if any(x in sys.argv for x in plans) and k not in sys.argv:
                continue
            print(name, k)
            for label, move in MOVES:
                run(label, S, rows, fps, plan, move, plan[-1][0] + 1.4)
        return
    want = sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith("-") else ""
    for sign in (1, -1):
        S, rows, fps, a, b = build(sign)
        side = "left" if sign > 0 else "right"
        base = list(S["strikes"])
        cases = []
        for name, st in (("turn in windup", a), ("turn to the end", b)):
            cases.append(("%s %s" % (name, side), st, [(0.3, "light", 1)], 1.6))
            cases.append(("%s %s, next hit cuts in" % (name, side), st, [(0.3, "light", 1), (0.3 + 25 / 60, "light", 2)], 2.0))
        if sign > 0:
            cases.append(("leap", None, [(0.3, "heavy", 0)], 2.4))
        for name, st, plan, last in cases:
            if want not in name:
                continue
            S["strikes"] = [st or base[0]] + base[1:]
            print(name)
            for label, move in MOVES:
                run(label, S, rows, fps, plan, move, last)


if __name__ == "__main__":
    main()

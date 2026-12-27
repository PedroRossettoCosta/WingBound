"""Play a sword set offline the way AnimController.stepMocap does (curves, chains, crossfades, the player's lunge)
with the clip's own feet, print the swarm's measurements and save the frames for tools/blender/render_set.py.

    python tools/mocap/play_sword_set.py <SetName> <out.npz> [fast|slow|heavy|all] [slow-motion factor] [--no-lunge]

fast = clicks as early as a cancel allows (25 frames apart), slow = a click every 0.9 s. Not simulated: hit stop, edge roll, FootLock, walking.
"""
import os
import re
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import retarget as rt  # noqa: E402
from ue_math import quat_to_mat  # noqa: E402

FPS = 60
LIGHT, HEAVY = (0.25, 0.32, 1.5), (0.63, 0.58, 4.0)
BOXES = {p: np.array(h) for p, h in rt.BODY_BOXES.items()}
# arms and legs as drawn by the renderer, slightly shrunk (the sword arm itself is left out: the hand holds the blade)
LIMBS = {"LeftUpperArm": (0.36, 0.53, 0.36), "LeftLowerArm": (0.34, 0.5, 0.34), "LeftHand": (0.34, 0.15, 0.34), "RightUpperArm": (0.36, 0.53, 0.36),
         "LeftUpperLeg": (0.4, 0.58, 0.4), "LeftLowerLeg": (0.38, 0.55, 0.38), "RightUpperLeg": (0.4, 0.58, 0.4), "RightLowerLeg": (0.38, 0.55, 0.38)}
SOLID = {"UpperTorso": (0.95, 0.82, 0.48), "LowerTorso": (0.95, 0.22, 0.48), "Head": (0.55, 0.57, 0.55), **LIMBS, "RightLowerArm": (0.37, 0.55, 0.37)}
CAMERA = np.array([2.2, 3.2, 11.0])  # the renderer's "game" view, behind and above


def shown_from_behind(w, a, b):
    """How long the blade looks from the game camera, in degrees of view, counting only what the body does not hide."""
    pts = [a + (b - a) * k for k in np.linspace(0, 1, 21)]
    ok = [not any(rt.seg_box_hits(CAMERA, p, w[n], np.array(h)) for n, h in SOLID.items()) for p in pts]
    d = [(p - CAMERA) / np.linalg.norm(p - CAMERA) for p in pts]
    return sum(np.degrees(np.arccos(np.clip(x @ y, -1, 1))) for x, y, i, j in zip(d, d[1:], ok, ok[1:]) if i and j)


def load_clip(name):
    t = open(os.path.join(rt.REPO, "src/Shared/Mocap", name + ".luau")).read()
    rows = [[float(x) for x in m.split(",") if x.strip()] for m in re.findall(r"\{([^{}]*)\}", t[t.index("frames = {") + 10:])]
    return np.array(rows), float(re.search(r"fps = ([\d.]+)", t).group(1))


def load_set(name):
    t = open(os.path.join(rt.REPO, "src/Shared/Modules/SwordSets.luau")).read()
    b = re.search(r"\n\t" + name + r" = \{\n(.*?)\n\t\},", t, re.S).group(1)
    curves = [[[float(x) for x in p.split(",")] for p in re.findall(r"\{\s*([\d.]+\s*,\s*[\d.]+)\s*\}", c)]
              for c in re.findall(r"(?:wind|rec) = \{(.*?\})\s*\}", b)]

    def num(k):
        m = re.search(k + r" = ([\d.]+)", b)
        return float(m.group(1)) if m else None
    return dict(clip=re.search(r'clip = "(\w+)"', b).group(1), timing=list(zip(curves[::2], curves[1::2])),
                strikes=[int(x) for x in re.search(r"strikes = \{([^}]*)\}", b).group(1).split(",")],
                chains={int(x) for x in re.findall(r"\[(\d+)\] = true", b)}, heavy=num("heavyStrike"), fin=num("finisherStrike"),
                fade=num("attackFade"), chain=num("chainFade"))


def curve_at(c, u, start=None):
    for i in range(1, len(c)):
        a, b = c[i - 1], c[i]
        if u <= b[0]:
            t = start if i == 1 and start is not None else a[1]
            return t + (b[1] - t) * np.clip((u - a[0]) / (b[0] - a[0]), 0, 1)
    return c[-1][1]


def blend(a, b, k):
    o = a + (b - a) * k
    for j in range(15):
        s = slice(j * 4, j * 4 + 4)
        q = a[s] + ((b[s] if a[s] @ b[s] >= 0 else -b[s]) - a[s]) * k
        o[s] = q / np.linalg.norm(q)
    return o


def fk(row):
    w = {"HumanoidRootPart": rt.CF()}
    for i, j in enumerate(rt.JOINT_ORDER):
        p, c = rt.JOINTS[j]
        t = rt.CF(quat_to_mat(row[i * 4:i * 4 + 4]), row[60:63] if j == "Root" else None)
        w[c] = w[p] * rt.CF(None, rt.att(p, j)) * t * rt.CF(None, -rt.att(c, j))
    return w


def play(S, rows, fps, attacks, guard):
    """attacks: (time, "light" | "heavy", combo). Returns rows, root travel, events."""
    def at(t):
        x = np.clip(t * fps, 0, len(rows) - 1.001)
        return blend(rows[int(x)], rows[int(x) + 1], x - int(x))
    end = attacks[-1][0] + 2.0
    out, zs, ev = [], [], []
    shown, frm, fade0, dur, key = guard, guard, -9, 0.1, "idle"
    cur, prev_t, last, z, linger = None, 0.0, None, 0.0, -9
    todo = list(attacks)
    for f in range(int(end * FPS)):
        now = f / FPS
        if todo and now >= todo[0][0] - 1e-6:
            t0, kind, combo = todo.pop(0)
            strike = int(S["heavy"] or S["strikes"][-1]) if kind == "heavy" else S["strikes"][combo - 1]
            chained = strike in S["chains"] and last == strike - 1 and combo > 1 and (cur or now < linger)
            w, r, lunge = HEAVY if kind == "heavy" else LIGHT
            cur = dict(t0=t0, w=w, r=r, s=strike, start=prev_t if chained else None, lunge=lunge * (2 if kind == "light" and combo == 5 else 1), n=combo, hit=False)
            frm, fade0, dur, linger = shown, now, S["chain"] if chained else S["fade"], -9
        if cur and now - cur["t0"] > cur["w"] + cur["r"]:
            linger, lin0, lint, cur = now + 0.35, now, prev_t, None
            frm, fade0, dur, key = shown, now, 0.12, "linger"
        if cur:
            e = now - cur["t0"]
            wind, rec = S["timing"][cur["s"] - 1]
            prev_t = curve_at(wind, e / cur["w"], cur["start"]) if e < cur["w"] else curve_at(rec, (e - cur["w"]) / cur["r"])
            target, last, key = at(prev_t), cur["s"], "attack"
            if 0.6 * cur["w"] < e <= cur["w"] + 1e-6:
                z -= cur["lunge"] / (0.4 * cur["w"]) / FPS
            if not cur["hit"] and e >= cur["w"] - 1e-6:
                cur["hit"] = True
                ev.append((f, "H" if cur["w"] > 0.5 else cur["n"]))
        elif now < linger:
            prev_t = lint + (now - lin0) * 0.5
            target = at(prev_t)
        else:
            if key != "idle":
                frm, fade0, dur, key = shown, now, 0.4, "idle"
            target = guard
        k = np.clip((now - fade0) / dur, 0, 1)
        shown = blend(frm, target, k * k * (3 - 2 * k))
        out.append(shown)
        zs.append(z)
    return np.array(out), np.array(zs), ev


def measure(rows, zs, ev, grip):
    W = [fk(r) for r in rows]
    blade = []
    for w in W:
        s = w["RightHand"] * grip
        a, b = (s.p - s.r[:, 1] * g for g in rt.GAME_BLADE)
        blade.append((a, b))
    bad = [i for i, (a, b) in enumerate(blade) if any(rt.seg_box_hits(a, b, W[i][p], h) for p, h in BOXES.items())]
    for p, h in LIMBS.items():
        cut = [i for i, (a, b) in enumerate(blade) if rt.seg_box_hits(a, b, W[i][p], np.array(h))]
        if cut:
            print("blade in %s: %d frames at %s s" % (p, len(cut), ", ".join("%.2f" % (i / FPS) for i in cut[:10])))
    yaw = [np.degrees(np.arctan2(w["UpperTorso"].r[0, 2], w["UpperTorso"].r[2, 2])) for w in W]
    head = [np.degrees(np.arctan2(w["Head"].r[0, 2], w["Head"].r[2, 2])) for w in W]
    print("blade in torso/head: %d of %d frames %s" % (len(bad), len(W), bad[:12]))
    print("chest yaw %.0f..%.0f, head yaw %.0f..%.0f, hip height range %.2f..%.2f" % (min(yaw), max(yaw), min(head), max(head), min(rows[:, 61]), max(rows[:, 61])))
    for f, n in ev:
        print("  contact %s: tip %s, front foot %.2f ahead, blade seen from behind %.1f degrees" % (
            n, np.round(blade[f][1], 2), -W[f]["RightFoot"].p[2], shown_from_behind(W[f], *blade[f])))
    hips = np.array([np.degrees(np.arctan2(w["LowerTorso"].r[0, 2], w["LowerTorso"].r[2, 2])) for w in W])
    for (f, n), nxt in zip(ev, ev[1:]):
        v = np.maximum(np.abs(np.diff(hips[f:nxt[0]])), np.abs(np.diff(np.array(yaw)[f:nxt[0]])))
        run = best = 0
        for x in v:
            run = run + 1 if x < 0.5 else 0
            best = max(best, run)
        print("  after hit %s hips and chest both stand still for at most %d frames" % (n, best))
    for s in ("Right", "Left"):
        p = np.array([w[s + "LowerLeg"].point(rt.att(s + "LowerLeg", s + "Ankle")) + [0, 0, z] for w, z in zip(W, zs)])
        d = [np.hypot(*(p[i + 1] - p[i])[[0, 2]]) for i in range(len(p) - 1) if max(p[i][1], p[i + 1][1]) < -2.86]
        worst = ["%.2f s" % (i / FPS) for i in range(len(p) - 1) if max(p[i][1], p[i + 1][1]) < -2.86 and np.hypot(*(p[i + 1] - p[i])[[0, 2]]) > 0.08]
        print("  %s foot slides %.2f studs in total while down (body travels %.1f), fastest %.1f studs/s, over 5 studs/s at %s" % (s, sum(d), -zs[-1], max(d) * FPS, " ".join(worst)))
    q = rows[:, :60].reshape(len(rows), 15, 4)
    ang = 2 * np.degrees(np.arccos(np.clip(np.abs((q[1:] * q[:-1]).sum(2)), 0, 1)))
    for k in np.argsort(-ang.ravel())[:3]:
        i, j = np.unravel_index(k, ang.shape)
        print("  fast joint: %s %.0f degrees in one 1/60 s frame at %.2f s" % (rt.JOINT_ORDER[j], ang[i, j], i / FPS))
    return W


def main():
    name, out = sys.argv[1:3]
    mode = sys.argv[3] if len(sys.argv) > 3 else "all"
    slow = next((int(a) for a in sys.argv[4:] if a.isdigit()), 1)
    if "--no-lunge" in sys.argv:  # an enemy is already in reach: the game skips the lunge
        global LIGHT, HEAVY
        LIGHT, HEAVY = (*LIGHT[:2], 0.0), (*HEAVY[:2], 0.0)
    S = load_set(name)
    rows, fps = load_clip(S["clip"])
    grip = rt.grip_from_module(S["clip"])
    guard = rows[0]
    plans = {"fast": [(0.3 + i * 25 / 60, "light", i + 1) for i in range(5)], "slow": [(0.3 + i * 0.9, "light", i + 1) for i in range(5)], "heavy": [(0.3, "heavy", 0)]}
    P, R, Z, L = [], [], [], []
    for m in (["fast", "heavy"] if mode == "all" else [mode]):
        r, z, ev = play(S, rows, fps, plans[m], guard)
        print("== %s, %s" % (name, m))
        W = measure(r, z, ev, grip)
        parts = ["HumanoidRootPart"] + [rt.JOINTS[j][1] for j in rt.JOINT_ORDER]
        for i, w in enumerate(W):
            hit = [n for f, n in ev if f <= i < f + 4]
            for _ in range(slow):
                c = [w[p] for p in parts] + [w["RightHand"] * grip]
                P.append([x.p + [0, 0, z[i]] for x in c])
                R.append([x.r for x in c])
                Z.append(z[i])
                L.append("%s %.2f%s" % (m, i / FPS, " HIT %s" % hit[0] if hit else ""))
    np.savez(out, p=np.array(P), r=np.array(R), z=np.array(Z), names=np.array(parts + ["Sword"]), labels=np.array(L))


if __name__ == "__main__":
    main()

"""T-092. A held strike (ActHold): the wind-up stops at its peak, trembles more and more, and then hits as fast as ever, on ActAt.

    python tools/luau/test_held_strike.py [another DragonActs.luau, to compare strikes without a hold]
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mini  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
FILE = os.path.join(HERE, "..", "..", "src", "Shared", "Modules", "DragonActs.luau")
HIT = 100.0
HELD = ((1.5, 0.4), (1.4, 0.5), (1.35, 0.55), (1.3, 0.6), (1.25, 0.7), (1.2, 0.8))  # moving time and pause, docs/balance/block-rhythm.md


def play(acts, act, windup, held, fps):
    """[(seconds to the hit, pose)] from before the wind-up until after the strike"""
    state, out = acts["newState"](), []
    n = round((windup + 0.4) * fps)
    acts["sample"](state, "", None, None, HIT - windup - 1)
    for i in range(-n, round(1.2 * fps)):
        t = i / fps
        go = t >= -windup
        args = (state, act if go else "", HIT if go else None, windup if go else None, HIT + t)
        pose = acts["sample"](*args) if held is None else acts["sample"](*args, held)
        out.append((t, dict(pose) if pose else {}))
    return out


def off(a, b):
    """largest difference between two poses, trembling left out"""
    return max([abs(a.get(k, 0) - b.get(k, 0)) for k in set(a) | set(b) if k != "shake"] or [0])


def main():
    acts = mini.world({"DragonActs": FILE})[0]("DragonActs")
    old = mini.world({"DragonActs": sys.argv[1]})[0]("DragonActs") if len(sys.argv) > 1 else acts
    bad = 0
    for act, key in (("Swipe", "pitch"), ("Sweep", "yaw")):
        for windup in (0.95, 1.2, 1.8, 2.4):
            for held in (None, 0):
                a, b = play(old, act, windup, None, 60), play(acts, act, windup, held, 60)
                same = max(max(off(p, q), abs(p.get("shake", 0) - q.get("shake", 0))) for (_, p), (_, q) in zip(a, b))
                if same > 0:
                    bad += 1
                    print("%s %.2f without a hold differs by %.4f <--" % (act, windup, same))
        for move, pause in HELD:
            for fps in (30, 60):
                held, plain = play(acts, act, move + pause, pause, fps), play(acts, act, move, 0, fps)
                peak = min(plain, key=lambda x: abs(x[0] + 0.35))[1][key]
                hit = min(plain, key=lambda x: abs(x[0]))[1]
                still = [p for t, p in held if -(0.35 + pause) + 1e-6 <= t <= -0.18]
                drift = max(abs(p[key] - peak) for p in still)
                shake = [p["shake"] for p in still]
                strike = max(off(p, q) for (t, p), (_, q) in zip([x for x in held if x[0] >= -0.1], [x for x in plain if x[0] >= -0.1]))
                early = min(abs(p[key] - hit[key]) for p in still)
                there = min((abs(t) for t, p in held if off(p, hit) < 0.01), default=9)
                last = [t for t, p in held if p and abs(p[key] - peak) > 12 and t > -(0.35 + pause)][0]
                ok = drift < 9 and early > 35 and strike < 1e-6 and there < 0.5 / fps and shake[-1] > 1.5 and shake[0] < 0.2 and all(b >= a - 1e-9 for a, b in zip(shake, shake[1:]))
                bad += not ok
                print("%s move %.2f hold %.2f %d fps: peak kept %.2f s (moves %.1f deg), trembling %.1f to %.1f, leaves %.2f s before the hit, hits on time%s"
                      % (act, move, pause, fps, len(still) / fps, drift, shake[0], shake[-1], -last, "" if ok else " <--"))
    print("all passed" if not bad else "%d failed" % bad)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()

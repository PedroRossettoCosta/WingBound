"""T-086 review 1. The landing camera's search comes in small parts, far dragons are posed less often and not all at once,
a slow rate does not slow the motion down, and bones that streamed out and in move again.

    python tools/luau/test_dragon_load.py [standin.glb]
"""
import math
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402
import mini  # noqa: E402
import test_dragon_motion as motion  # noqa: E402

CLOCK = motion.CLOCK


def apart(a, b):
    return max(math.degrees(math.acos(max(-1.0, min(1.0, (np.trace(a[n].T @ b[n]) - 1) / 2)))) for n in a)


def turns(d):
    return {n: b.p["Transform"].r.copy() for n, b in d.bone.items()}


def camera(path):
    d = motion.load(path)
    asked, calls, eyes = [0], [], []
    home, goal = mini.CF(), mini.CF(mini.axis(1, 1.0))

    def fly(left):
        asked[0] += 1
        return mini.CF(None, [30 * math.sin(left), 10 + left * 5, 30 * math.cos(left)])
    s = d.shots["start"](goal, fly)
    for _ in range(100):
        asked[0], turn = 0, s["turn"]
        done = d.shots["search"](s)
        calls.append(asked[0])
        eyes.append((s["turn"] - turn) / 15 * 4)
        if done:
            break
    ok = done and max(calls) <= 4 and max(eyes) <= 12 and sum(eyes) == 96
    return "camera search: %d parts, at most %d flight points and %d places in one, %d places in all" % (len(calls), max(calls), max(eyes), sum(eyes)), ok


def due(path):
    d = motion.load(path)
    ask, lines, good = d.rig["due"], [], True
    for away, seen, own, least, most in ((30, True, False, 60, 60), (100, True, False, 29, 31), (200, True, False, 11, 13), (30, False, False, 5, 7), (200, False, True, 60, 60)):
        herd = []
        for _ in range(6):
            m = mini.Inst("Model")
            m.attr["DragonScale"] = 1
            herd.append(m)
        for m in herd:
            ask(m, CLOCK, away, seen, own)
        each, frame = [0] * 6, []
        for i in range(1, 121):
            hit = [bool(ask(m, CLOCK + i / 60 + 1e-5, away, seen, own)) for m in herd]
            each = [a + b for a, b in zip(each, hit)]
            frame.append(sum(hit))
        rates = [n / 2 for n in each]
        ok = least <= min(rates) and max(rates) <= most and (least == 60 or max(frame) <= 4)
        good = good and ok
        lines.append("%d studs%s%s: %.0f to %.0f a second, at most %d of 6 on one frame" % (away, "" if seen else " unseen", " own" if own else "", min(rates), max(rates), max(frame)))
    m = herd[0]
    ask(m, CLOCK + 5, 200, False, False)
    back = ask(m, CLOCK + 5.001, 30, True, False)
    return "due: " + "; ".join(lines) + "; comes into view: %s" % ("at once" if back else "LATE"), good and bool(back)


def slow(path):
    """The same flight, then standing, at 60 and at 6 poses a second: as many beats, and the same pose in the end."""
    found = []
    for fps in (60, 6):
        d = motion.load(path)
        d.pose(CLOCK - 1, False, mini.CF())
        for i in range(8 * fps + 1):
            d.pose(CLOCK + i / fps, True, mini.CF(None, [0, 40 + 8 * i / fps, -30 * i / fps]))
        beats = d.rig["beats"](d.model)
        for i in range(1, 4 * fps + 1):
            d.pose(CLOCK + 8 + i / fps, False, mini.CF())
        found.append((beats, turns(d)))
    (a, still), (b, still2) = found
    off = apart(still, still2)
    # beats are counted for wild dragons only: without a count the pose alone is compared
    ok = (a is None or abs(a - b) <= 1) and off < 6
    return "6 poses a second against 60: beats %s and %s, standing pose %.1f degrees apart" % (b, a, off), ok


def streamed(path):
    lines, good = [], True
    for pieces in (1, 2):  # all bones at once, or the tail 0.4 s later
        d, twin = motion.load(path), motion.load(path)
        at = lambda i: mini.CF(None, [0, 40, -i * 0.6])  # noqa: E731
        for x in (d, twin):
            for i in range(-30, 30):
                x.pose(CLOCK + i / 30, True, at(i))
        old = dict(d.bone)
        for b in old.values():
            b.set("Parent", None)
        d.model.set("PrimaryPart", None)
        for i in range(30, 36):
            d.pose(CLOCK + i / 30, True, at(i))
            twin.pose(CLOCK + i / 30, True, at(i))
        d.model.set("PrimaryPart", d.root)

        def bring(names):
            for n in names:
                b = mini.Inst("Bone")
                b.set("Name", n)
                b.set("WorldCFrame", d.root.p["CFrame"] * d.rest[n])
                b.set("Parent", d.root)
                d.bone[n] = b
        late = [n for n in d.names if n.startswith("Tail")] if pieces == 2 else []
        bring([n for n in d.names if n not in late])
        for i in range(36, 150):
            if i == 48:
                bring(late)
            for x in (d, twin):
                x.pose(CLOCK + i / 30, True, at(i))
        moved = sum(1 for n in d.names if np.abs(d.bone[n].p["Transform"].r - np.eye(3)).max() > 1e-4)
        should = sum(1 for n in d.names if np.abs(twin.bone[n].p["Transform"].r - np.eye(3)).max() > 1e-4)
        ok = moved == should
        good = good and ok
        lines.append("in %d piece%s: %d of %d bones move again, %.1f degrees from a dragon that stayed" % (pieces, "s" * (pieces > 1), moved, should, apart(turns(d), turns(twin))))
    return "streamed out and in, " + "; ".join(lines), good


def run(job):
    try:
        return globals()[job[0]](job[1])
    except Exception as e:  # noqa: BLE001 any error is the finding
        return "%s FAILS: %s" % (job[0], str(e)[-300:]), False


def main():
    with tempfile.TemporaryDirectory() as tmp:
        path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(tmp, "standin_Red.glb")
        if len(sys.argv) < 2:
            subprocess.run([sys.executable, os.path.join(motion.REPO, "tools", "blender", "dragon_standin.py"), os.path.join(motion.MODELS, "WB_DragonV2_Medium_Red.glb"), path], check=True, stdout=subprocess.DEVNULL)
        with ProcessPoolExecutor(4) as pool:
            bad = 0
            for text, ok in pool.map(run, [(n, path) for n in ("camera", "due", "slow", "streamed")]):
                print(text + ("" if ok else "  <--"), flush=True)
                bad += not ok
    print("all passed" if not bad else "%d failed" % bad)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()

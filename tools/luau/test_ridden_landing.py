"""T-086 faults 4 and 5: a ridden dragon that lands, and one whose rider breaks the landing off.

    python tools/luau/test_ridden_landing.py [--model standin_Red.glb] [--src <src/Shared>] [--jobs 8] [--only low,off]
low  no wing in the ground, on all six sizes, with the wing beat at five different moments (one moment can pass by luck)
off  landing broken off at 1.0, 0.5, 0.2 and 0.05 s before the touch, and asked for close to the ground: no joint faster than 25 degrees a frame at 30 fps, nothing in the ground after breaking off
Without --model it makes the 48-bone stand-in from the 3D Artist's V2 Red, like test_dragon_motion.py. Exit code 1 if a check fails.
"""
import argparse
import math
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_dragon_motion as M  # noqa: E402

SIZES = ("Brown", "Green", "Navy", "Red", "White", "Black")
MOMENTS, OFF = (0.0, 0.35, 0.7, 1.05, 1.4), (1.0, 0.5, 0.2, 0.05)
GROUND, JOINT, FPS = 0.0, 25.0, 30


def source(shared):
    for n in M.FILES:
        M.FILES[n] = os.path.join(shared, "ConfigDragon.luau") if n == "ConfigDragon" else os.path.join(shared, "Modules", n + ".luau")


def low(job):
    """the lowest place of a wing"""
    model, shared, size, moment = job
    source(shared)
    d = M.load(model + "@" + size)
    M.WARM = 2.5 + moment
    worst = (99.0, 0.0)
    for t, cf, air, _ in M.frames(d, "land", "ridden", FPS):
        worst = min(worst, (cf.p[1] + d.skin()[d.wing > 0.5][:, 1].min(), t))
    return worst


def off(job):
    """the fastest joint while it lands from `high` and turns away again `at` seconds before the touch (None: it lands)"""
    model, shared, size, at, high = job
    source(shared)
    d = M.load(model + "@" + size)
    ride, dt, last, worst, away, lowest = M.Ride(d.config, high), 1 / FPS, None, (0.0, "", 0.0), None, 99.0
    for i in range(int(6.5 * FPS)):
        t = i * dt - 2.5
        if t >= 0 and ride.mode == "Fly" and away is None:
            ride.mode = "Land"
        if ride.mode == "Land" and at is not None and ride.left() <= at:
            ride.mode, away = "Fly", t
        if ride.mode == "Ground":
            break
        ride.step([0.0, 1.0 if away is not None else 0.0, -1.0 if t < -0.2 or away is not None else 0.0], dt)
        if ride.mode == "Ground":
            break
        drive = M.mini.Table(velocity=M.mini.V3(ride.velocity + [0, ride.climb, 0]), turn=0.0, left=ride.left()) if ride.mode == "Land" else None
        d.pose(M.CLOCK + t, True, ride.cframe(), drive)
        if t > -0.3:
            lowest = min(lowest, ride.cframe().p[1] + d.skin()[:, 1].min())
        now = {n: d.bone[n].p["Transform"].r for n in d.names}
        if last and t > -0.3:
            for n in d.names:
                a = math.degrees(math.acos(max(-1.0, min(1.0, (np.trace(now[n].T @ last[n]) - 1) / 2))))
                worst = max(worst, (a, n, t - away if away is not None else t))
        last = now
    return worst + (lowest,)


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--model")
    a.add_argument("--src", default=M.SHARED)
    a.add_argument("--jobs", type=int, default=8)
    a.add_argument("--only", default="low,off")
    o = a.parse_args()
    bad = 0
    with tempfile.TemporaryDirectory() as tmp, ProcessPoolExecutor(o.jobs) as pool:
        if not o.model:
            o.model = os.path.join(tmp, "standin_Red.glb")
            subprocess.run([sys.executable, os.path.join(HERE, "..", "blender", "dragon_standin.py"), os.path.join(M.MODELS, "WB_DragonV2_Medium_Red.glb"), o.model],
                           check=True, stdout=subprocess.DEVNULL)
        if "low" in o.only:
            jobs = [(o.model, o.src, s, m) for s in SIZES for m in MOMENTS]
            r = dict(zip([j[2:] for j in jobs], pool.map(low, jobs)))
            for s in SIZES:
                w = [r[(s, m)][0] for m in MOMENTS]
                fail = min(w) < GROUND
                bad += fail
                print("%-4s %-5s lowest wing with the beat at five moments: %s" % ("FAIL" if fail else "ok", s, "  ".join("%.1f" % x for x in w)))
        if "off" in o.only:
            jobs = [(o.model, o.src, s, at, high) for s in ("Brown", "Red", "Black") for at, high in [(x, 26.0) for x in OFF] + [(None, 5.0), (None, 1.5)]]
            for j, (v, n, t, y) in zip(jobs, pool.map(off, jobs)):
                # flying low before a landing is asked for nobody knows the ground, so there the depth is shown, not judged
                fail = v > JOINT or (j[3] is not None and y < M.GROUND)
                bad += fail
                what = "broken off at %.2f s" % j[3] if j[3] is not None else "landing asked for %.1f studs up" % j[4]
                print("%-4s %-5s %s: fastest %s %.0f degrees a frame, %.2f s after it, lowest place %.2f" % ("FAIL" if fail else "ok", j[2], what, n, v, t, y))
    print("%d checks failed" % bad if bad else "all passed")
    sys.exit(bool(bad))


if __name__ == "__main__":
    main()

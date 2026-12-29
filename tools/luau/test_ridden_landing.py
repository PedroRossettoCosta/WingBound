"""T-086 fault 4: a ridden dragon that lands puts no wing in the ground.

    python tools/luau/test_ridden_landing.py [--model standin_Red.glb] [--src <src/Shared>] [--jobs 8]
low  no wing in the ground, on all six sizes, with the wing beat at five different moments (one moment can pass by luck)
Without --model it makes the 48-bone stand-in from the 3D Artist's V2 Red, like test_dragon_motion.py. Exit code 1 if a check fails.
"""
import argparse
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_dragon_motion as M  # noqa: E402

SIZES = ("Brown", "Green", "Navy", "Red", "White", "Black")
MOMENTS = (0.0, 0.35, 0.7, 1.05, 1.4)
GROUND, FPS = 0.0, 30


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


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--model")
    a.add_argument("--src", default=M.SHARED)
    a.add_argument("--jobs", type=int, default=8)
    o = a.parse_args()
    bad = 0
    with tempfile.TemporaryDirectory() as tmp, ProcessPoolExecutor(o.jobs) as pool:
        if not o.model:
            o.model = os.path.join(tmp, "standin_Red.glb")
            subprocess.run([sys.executable, os.path.join(HERE, "..", "blender", "dragon_standin.py"), os.path.join(M.MODELS, "WB_DragonV2_Medium_Red.glb"), o.model],
                           check=True, stdout=subprocess.DEVNULL)
        jobs = [(o.model, o.src, s, m) for s in SIZES for m in MOMENTS]
        r = dict(zip([j[2:] for j in jobs], pool.map(low, jobs)))
        for s in SIZES:
            w = [r[(s, m)][0] for m in MOMENTS]
            fail = min(w) < GROUND
            bad += fail
            print("%-4s %-5s lowest wing with the beat at five moments: %s" % ("FAIL" if fail else "ok", s, "  ".join("%.1f" % x for x in w)))
    print("%d checks failed" % bad if bad else "all passed")
    sys.exit(bool(bad))


if __name__ == "__main__":
    main()

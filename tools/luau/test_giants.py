"""T-095. A giant's leap and landing, offline (tools/luau/giants.py: a test copy with today's flight and path enlarged).

    python tools/luau/test_giants.py --model standin_Red.glb [--sizes 3.69 6.68 8.3] [--only leap,land,off,ridden] [--jobs 6]
leap, land   a wild giant, 60 and 30 poses a second: joints, ground, feet on the ground, knees
off          a ridden landing broken off before, during and after the moment the legs begin to reach, 30, 12 and 6 poses a second
ridden       a ridden landing with a known time but no known place
Distances and slide are given in studs of the giant. Exit code 1 if a check fails.
"""
import argparse
import math
import os
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mini  # noqa: E402
import test_dragon_motion as motion  # noqa: E402

JOINT = 25.0  # degrees a frame at 30 a second, as test_dragon_motion
GROUND, SLIDE = -0.15, 0.9  # for Red at 1.08; both grow with the giant (SLIDE with its speed: the root of it)
KNEE = 15, 172  # degrees between the two bones: never folded shut, never straight
WAY = 0.0  # a knee must stay on its side of the line from hip to ankle


def angle(a, b):
    return math.degrees(math.acos(max(-1.0, min(1.0, float(a @ b) / (np.linalg.norm(a) * np.linalg.norm(b))))))


def turned(a, b):
    return math.degrees(math.acos(max(-1.0, min(1.0, (np.trace(a.T @ b) - 1) / 2))))


def knee(d, now, leg):
    """The angle in the knee, and how far it stands out on its own side (share of the leg): > 0 is the right way."""
    hip, mid, end = now[leg].p, now[leg + "_Shin"].p, now[leg + "_Foot"].p
    rest = [d.rest[leg + k].p for k in ("", "_Shin", "_Foot")]
    axis = now[leg].r @ d.rest[leg].r.T @ np.cross(rest[1] - rest[0], rest[2] - rest[1])
    bend = np.cross(mid - hip, end - mid)
    return angle(hip - mid, end - mid), float(bend @ axis) / (np.linalg.norm(axis) * np.linalg.norm(mid - hip) * np.linalg.norm(end - mid))


def ball(d, now, foot):
    at = d.rest[foot].p + [0, 0.12 * d.scale - d.rest[foot].p[1], -0.45 * d.scale / 0.626]
    return now[foot] * (d.rest[foot].get("Inverse")() * mini.V3(at))


def ridden(d, fps, off=None):
    """Down from 26 studs a size over flat ground. off: broken off this many seconds before the touch."""
    ride = motion.Ride(d.config, 26.0)
    ride.velocity *= 0
    ride.mode = "Fly"
    for k in ("SkyAt", "SkyHome", "LandAt", "LandCF", "Act", "ActAt", "ActFor"):
        d.model.attr.pop(k, None)
    d.pose(motion.CLOCK - 9, False, mini.CF())
    broken = None
    for i in range(-2 * fps, 9 * fps):
        t = i / fps
        if i >= 0 and ride.mode == "Fly" and broken is None:
            ride.mode = "Land"
        left = ride.left()
        if off is not None and left is not None and left <= off and broken is None:
            broken, ride.mode, ride.altitude, left = t, "Fly", 60.0, None
        ride.step([0.0, 0.0, 0.0], 1 / fps)
        left = ride.left()
        air = ride.mode != "Ground"
        drive = mini.Table(velocity=mini.V3(ride.velocity + [0, ride.climb, 0]), turn=0.0, left=left) if air else None
        d.pose(motion.CLOCK + t, air, ride.cframe(), drive)
        yield t, ride.cframe(), air, 0.0
        if broken is not None and t > broken + 5:
            return


def measure(job):
    path, size, clip, fps, off = job
    d = motion.load("%s@%g" % (path, size))
    grow, slow = d.grow, d.slow
    frames = motion.frames(d, "takeoff", "wild", fps) if clip == "leap" else motion.frames(d, "land", "wild", fps) if clip == "land" else ridden(d, fps, off)
    fast, last, low, slide, knees, way, feet = (0, "", 0), None, (9e9, 0, ""), (0, "", 0), [999, 0], 9.0, {}
    touch = {}
    for k, (t, cf, air, _) in enumerate(frames):
        now = d.places()
        turn = {n: b.p["Transform"].r for n, b in d.bone.items()}
        when = t - (d.touch or 0) if clip in ("leap", "land") else t
        if last and t > 0:
            fast = max(fast, max((turned(last[n], turn[n]), n, when) for n in turn))
        last = turn
        for leg in ("LegFL", "LegFR", "LegBL", "LegBR"):
            a, side = knee(d, now, leg)
            knees, way = [min(knees[0], a), max(knees[1], a)], min(way, side)
            here = (cf * ball(d, now, leg + "_Foot")).v
            before = feet.get(leg)
            # on the ground: neither this place of the foot nor the last one is higher than it stands at rest
            down = here[1] < 0.3 * d.scale / 0.626
            if down and leg not in touch:
                touch[leg] = when
            if before is not None and down and before[1] < 0.3 * d.scale / 0.626:
                slide = max(slide, (float(np.hypot(*(here - before)[[0, 2]])) * fps, leg, when))
            feet[leg] = here
        if clip != "off" and k % max(1, fps // 15) == 0:
            y = (d.skin(now) @ cf.r.T + cf.p)[:, 1]
            q = int(y.argmin())
            low = min(low, (float(y[q]), when, d.names[d.joints[q][d.weights[q].argmax()]]))
    out, bad = [], 0

    def note(text, fails):
        nonlocal bad
        out.append(text + (" <--" if fails else ""))
        bad += bool(fails)
    limit = JOINT * 30 / min(fps, 60) if clip != "off" or fps >= 30 else None
    note("fastest %s %.0f deg a frame at %+.2f s" % (fast[1], fast[0], fast[2]), limit and fast[0] > limit)
    note("knees %.0f to %.0f deg" % tuple(knees), knees[0] < KNEE[0] or knees[1] > KNEE[1] or way < WAY)
    if clip != "off":
        note("lowest %.2f at %+.2f s (%s)" % low, low[0] < GROUND * grow)
        note("feet slide %.2f studs a second (%s, %+.2f s)" % slide, slide[0] > SLIDE * slow)
    if clip == "land":
        hind, front = min(touch.get("LegBL", 9), touch.get("LegBR", 9)), min(touch.get("LegFL", 9), touch.get("LegFR", 9))
        note("hind feet %+.2f s, front feet %+.2f s" % (hind, front), front < hind + 0.08 * slow)
    return "%-6s size %-5g %2d%s  %s" % (clip, size, fps, " off at %.2f" % off if off else "", " | ".join(out)), bad


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--model", required=True)
    p.add_argument("--sizes", type=float, nargs="+", default=[3.69, 6.68, 8.3])
    p.add_argument("--only", default="leap,land,off,ridden")
    p.add_argument("--jobs", type=int, default=6)
    o = p.parse_args()
    want, jobs = o.only.split(","), []
    for size in o.sizes:
        slow = math.sqrt(size / 1.08)
        jobs += [(o.model, size, c, fps, None) for c in ("leap", "land", "ridden") if c in want for fps in (60, 30)]
        if "off" in want:
            begins = 0.62 * slow  # DragonRig GIANT.ReachFrom
            jobs += [(o.model, size, "off", fps, begins + x) for fps in (30, 12, 6) for x in (0.1, -0.1, -0.5 * begins, 0.12 - begins)]
    bad = 0
    with ProcessPoolExecutor(o.jobs) as pool:
        for line, n in pool.map(measure, jobs):
            print(line, flush=True)
            bad += n
    print("all passed" if not bad else "%d checks failed (<--)" % bad)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()

"""Measures the wild dragon's flight (LandingPath.luau, the real file) over many dives.

    python tools/flight/wild_flight_check.py
For 24 start times and 8 landing directions: fastest turn of the body, clearance over the woods, touch-down speed, jumps.
The woods are the worst case WoodsBuilder allows: a 42-stud pine cone everywhere from 43 studs off the clearing's middle.
"""
import math
import os
import sys
from concurrent.futures import ProcessPoolExecutor

REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(REPO, "tools", "luau"))
import mini  # noqa: E402
import numpy as np  # noqa: E402

SHARED = os.path.join(REPO, "src", "Shared")


EARLY = [0.0, 0.3, 0.8, 1.2, 1.5, 2.2, 3.0]  # the player leaves right after picking


def woods(away):
    return 42 * min(1, max(0, (away - 34) / 9))


def angle(a, b):
    return math.degrees(math.acos(max(-1, min(1, (np.trace(a.T @ b) - 1) / 2))))


def track(f, times):
    h = times[1] - times[0]
    cf = [f(float(t)) for t in times]
    turn = max(angle(a.r, b.r) / h for a, b in zip(cf, cf[1:]))
    yaws = [math.atan2(c.r[0, 2], c.r[2, 2]) for c in cf]
    yaw = max(abs(math.degrees((b - a + math.pi) % (2 * math.pi) - math.pi)) / h for a, b in zip(yaws, yaws[1:]))
    move = [np.linalg.norm(b.p - a.p) / h for a, b in zip(cf, cf[1:])]
    clear = min(c.p[1] - woods(math.hypot(c.p[0], c.p[2])) for c in cf if math.hypot(c.p[0], c.p[2]) > 34) if any(math.hypot(c.p[0], c.p[2]) > 34 for c in cf) else 99
    return dict(turn=turn, yaw=yaw, fast=max(move), clear=clear, wide=max(math.hypot(c.p[0], c.p[2]) for c in cf), low=min(c.p[1] for c in cf),
                push=max(np.linalg.norm(c.p - 2 * b.p + a.p) / h / h for a, b, c in zip(cf, cf[1:], cf[2:])), touch=(cf[-2].p[1] - cf[-1].p[1]) / h)


def dives(began):
    require, _ = mini.world({"LandingPath": os.path.join(SHARED, "Modules", "LandingPath.luau"), "ConfigDragon": os.path.join(SHARED, "ConfigDragon.luau")})
    path, dive = require("LandingPath"), require("ConfigDragon")["Landing"]["Dive"]
    home, out = mini.CF(), []
    if began is None:
        return [("sky", 0, track(lambda t: path["sky"](home, t), np.arange(0, 30, 1 / 30)))]
    for k in range(8):
        goal = mini.CF(mini.axis(1, k * math.pi / 4))
        # an early dive finishes its leap first: measured from the take-off
        times = dive - np.arange(int((dive + 0.2) * 30), -1, -1) / 30
        out.append((began, k * 45, track(lambda s: path["sky"](home, max(0, began + s)) if s < 0 else path["dive"](home, goal, began, dive - s), times)))
    return out


if __name__ == "__main__":
    with ProcessPoolExecutor(6) as pool:
        every = [r for group in pool.map(dives, [None] + EARLY + [4 + i * 1.3 for i in range(24)]) for r in group]
    print("sky   ", {k: round(float(v), 1) for k, v in every[0][2].items()})
    late = [r for r in every[1:] if r[0] > 3.5]
    print("early dives, start after take-off: worst turn", {b: round(max(r[2]["turn"] for r in every[1:] if r[0] == b)) for b in EARLY},
          "clear", {b: round(min(float(r[2]["clear"]) for r in every[1:] if r[0] == b), 1) for b in EARLY})
    for key in ("turn", "yaw", "fast", "push", "wide", "touch", "clear", "low"):
        v = sorted((float(r[2][key]), r[0], r[1]) for r in late)
        if key in ("clear", "low"):
            v.reverse()
        print("%-6s middle %6.1f  worst %6.1f (dive after %.1f s, facing %d)  over 180: %d of %d" % (key, v[len(v) // 2][0], v[-1][0], v[-1][1], v[-1][2], sum(x[0] > 180 for x in v), len(v)))
        if key == "turn":
            print("       worst dives:", ", ".join("%.0f at %.1f s/%d" % x for x in v[-16:]))

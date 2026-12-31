"""T-089. Is there always a free place for the low camera of the landing scene? Plants many random woods by the rules of WoodsBuilder
(82 pines, 9 studs outside each clearing, 14 apart; trails left out, so there are more pines than in the game), puts the player all
round each clearing and lets LandingShots choose. A place counts as free by the rules of LandingController.roomFor.

    python tools/luau/test_landing_camera.py [--woods 32] [--jobs 4]
"""
import argparse
import collections
import math
import os
import random
import sys
from concurrent.futures import ProcessPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402
import mini  # noqa: E402

SHARED = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "src", "Shared"))
CLEAR = {1: (196, -68, 34), 2: (206, 76, 34), 3: (318, -124, 36), 4: (326, 118, 36), 5: (444, -56, 38), 6: (448, 64, 38)}


def ring(first, step, count, half, tall):
    return lambda r: [((r - 4) * math.cos(w), (r - 4) * math.sin(w), half, tall) for w in np.radians([first + k * step for k in range(count)])]


# landmarks as in WoodsBuilder.buildClearingLandmark: x, z, half width
MARKS = {1: ring(20, 60, 6, 3, False), 2: lambda r: [(r - 3, dz, 3, False) for dz in (-18, 0, 18)], 3: ring(15, 60, 6, 2.1, True),
         4: ring(10, 60, 6, 3.5, False), 5: ring(-68, 34, 5, 4.2, True), 6: lambda r: [(r - 8, -8, 2.5, True), (r - 8, 8, 2.5, True), (r - 10, -14, 1.5, False), (r - 10, 14, 1.5, False)]}
X, Z = (96, 524), (-205, 205)  # the cliffs


def away(p, a, b):
    """studs from point p to the line a b on the map"""
    k = np.clip((p - a) @ (b - a) / max((b - a) @ (b - a), 1e-6), 0, 1)
    return np.linalg.norm(a + (b - a) * k - p)


def wood(rng):
    trees = []
    for _ in range(82 * 14):
        p = np.array([rng.uniform(X[0] + 18, X[1] - 18), rng.uniform(Z[0] + 18, Z[1] - 18)])
        if len(trees) < 82 and all(np.hypot(*(p - c[:2])) >= c[2] + 9 for c in CLEAR.values()) and all(np.hypot(*(p - t)) >= 14 for t, _ in trees):
            trees.append((p, rng.uniform(0.95, 1.55)))
    return trees


def woods(numbers):
    require, _ = mini.world({"LandingShots": os.path.join(SHARED, "Modules", "LandingShots.luau"), "ConfigDragon": os.path.join(SHARED, "ConfigDragon.luau")})
    low, room = require("LandingShots")["lowEye"], require("ConfigDragon")["Landing"]["Shots"]["LandRoom"]
    taken, wall, branch, goal = collections.Counter(), 999, 999, mini.CF()
    for n in numbers:
        trees = wood(random.Random(n))
        for spot, (x, z, radius) in CLEAR.items():
            c = np.array([x, z], float)
            near = [(t - c, s) for t, s in trees if np.hypot(*(t - c)) < 90]
            stones = [(np.array(m[:2]), m[2], m[3]) for m in MARKS[spot](radius)]
            for deg in range(0, 360, 15):
                w = math.radians(deg)
                player = mini.V3(18 * math.sin(w), 3, 18 * math.cos(w))
                me, tries = np.array([player.v[0], player.v[2]]), []

                def free(eye):
                    e = np.array([eye.v[0], eye.v[2]])
                    ok = all(np.hypot(*(t - e)) - s > room for t, s in near) and all(np.hypot(*(p - e)) - r > 3 for p, r, _ in stones)
                    ok = ok and X[0] + 4 < e[0] + x < X[1] - 4 and Z[0] + 4 < e[1] + z < Z[1] - 4
                    ok = ok and all(away(p, e, to) > r for p, r in [m[:2] for m in stones] + near for to in (me, np.zeros(2)))
                    tries.append(ok)
                    return ok
                eye = low(goal, mini.V3(player.v[0], 0, player.v[2]), free)
                e = np.array([eye.v[0], eye.v[2]])
                taken[spot, len(tries) if tries[-1] else "none"] += 1
                wall = min(wall, e[0] + x - X[0], X[1] - e[0] - x, e[1] + z - Z[0], Z[1] - e[1] - z)
                branch = min([branch] + [np.hypot(*(t - e)) - 6 * k for t, k in near])
    return taken, wall, branch


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--woods", type=int, default=32)
    a.add_argument("--jobs", type=int, default=4)
    o = a.parse_args()
    with ProcessPoolExecutor(o.jobs) as pool:
        parts = list(pool.map(woods, [range(k, o.woods, o.jobs) for k in range(o.jobs)]))
    taken = sum((p[0] for p in parts), collections.Counter())
    for spot in CLEAR:
        c = {k[1]: n for k, n in taken.items() if k[0] == spot}
        print("clearing %d: %d of %d without a free place; place taken: %s" % (spot, c.get("none", 0), sum(c.values()), ", ".join("%s x%d" % i for i in sorted(c.items(), key=lambda i: (str(type(i[0])), i[0])))))
    bad = sum(n for k, n in taken.items() if k[1] == "none")
    print("nearest branch to the lens %.1f studs, nearest cliff %.0f studs; %s" % (min(p[2] for p in parts), min(p[1] for p in parts), "all passed" if not bad else "%d without a free place" % bad))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()

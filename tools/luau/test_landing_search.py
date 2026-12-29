"""T-086 faults 1 and 2: what choosing the flight of a dive costs (LandingPath), counted in interpreter steps.

    python tools/luau/test_landing_search.py [--shared <folder with ConfigDragon.luau>]
The old search took 4,989,107 steps in one frame. Exit code 1 if a check fails.
"""
import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import mini  # noqa: E402

OLD, SLICE, AGAIN = 4989107, 100000, 5000


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--shared", default=os.path.join(HERE, "..", "..", "src", "Shared"))
    o = a.parse_args()
    steps, kind = [0], next(k for k in vars(mini).values() if isinstance(k, type) and hasattr(k, "ev"))
    ev = kind.ev

    def counted(self, *x):
        steps[0] += 1
        return ev(self, *x)
    kind.ev = counted
    files = {"LandingPath": os.path.join(o.shared, "Modules", "LandingPath.luau"), "ConfigDragon": os.path.join(o.shared, "ConfigDragon.luau")}

    def fresh():
        return mini.world(files)[0]("LandingPath")

    def cost(f, *x):
        steps[0] = 0
        v = f(*x)
        return steps[0], v
    bad = []

    def check(name, good, text):
        print("%-4s %s: %s" % ("ok" if good else "FAIL", name, text))
        if not good:
            bad.append(name)
    home = mini.CF()
    goal = mini.CF(mini.axis(1, 1.0), home.p)
    path = fresh()
    first, at_once = cost(path["dive"], home, goal, 16.0, 5.0)
    check("whole search in one call", first <= OLD / 10, "%d steps, %.1f %% of the old one (limit 10)" % (first, 100 * first / OLD))
    again, _ = cost(path["dive"], home, goal, 16.0, 4.9)
    check("the same dive in the next frame", again <= AGAIN, "%d steps" % again)

    far = mini.CF(mini.axis(1, 0.5), mini.V3(300, 0, 40).v)
    far_goal = mini.CF(mini.axis(1, 2.0), far.p)
    for h, g in ((home, goal), (far, far_goal)):  # both are asked for right after the take-off, so both begin at 1.5
        path["dive"](h, g, 0.7, 5.0)
    worst = max(cost(path["dive"], h, g, 0.7, 5.0)[0] for h, g in ((home, goal), (far, far_goal), (home, goal)))
    check("two early dives in two clearings, every next frame", worst <= AGAIN, "%d steps" % worst)

    other = fresh()
    if other.get("prepare") is None:
        check("prepared in slices", False, "there is no LandingPath.prepare")
    else:
        slices = []
        while len(slices) < 200:
            n, ready = cost(other["prepare"], home, goal, 16.0)
            slices.append(n)
            if ready:
                break
        check("prepared in slices", ready and max(slices) <= SLICE, "%d calls, largest %d steps (limit %d)" % (len(slices), max(slices), SLICE))
        n, prepared = cost(other["dive"], home, goal, 16.0, 5.0)
        check("the dive after preparing", n <= AGAIN and abs(prepared.p - at_once.p).max() == 0, "%d steps, same flight as without preparing" % n)
        half = fresh()
        for _ in range(4):
            half["prepare"](home, goal, 16.0)
        check("the dive when only half prepared", abs(half["dive"](home, goal, 16.0, 5.0).p - at_once.p).max() == 0, "same flight")
    print("%d checks failed" % len(bad) if bad else "all passed")
    sys.exit(bool(bad))


if __name__ == "__main__":
    main()

"""T-089. Flies the real LandingPath from many places on the circle and measures the whole scene, without Studio.

    python tools/luau/test_landing_path.py [--starts 24] [--ways 8] [--fps 60] [--draw <png>]
Per flight: distance to the player at the pass and when it was closest, speed at the top, the fastest and hardest moments, jumps between
the parts, and how much room the largest dragon's wings keep to trees, ground and the outer cliffs. Ends with the worst of all.
"""
import argparse
import math
import os
import sys
from concurrent.futures import ProcessPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402
import mini  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
FILES = {"LandingPath": os.path.join(ROOT, "src", "Shared", "Modules", "LandingPath.luau"), "ConfigDragon": os.path.join(ROOT, "src", "Shared", "ConfigDragon.luau")}
WING = 13.8  # studs from the middle to the wing tip of Black, the largest
# clearing, where it looks, wall: axis and place (as in tools/blender/dragon_flight_preview.py)
CLEAR = {1: ((196, -68), (148, -24)), 2: ((206, 76), (152, 24)), 3: ((318, -124), (258, -64)), 4: ((326, 118), (262, 58)), 5: ((444, -56), (380, -28)), 6: ((448, 64), (380, 32))}
WALLS = {3: (1, -202), 4: (1, 202), 5: (0, 521), 6: (0, 521)}


def angles(r):
    """yaw, pitch, bank of a turn made as yaw, then pitch, then bank"""
    return math.atan2(r[0, 2], r[2, 2]), math.asin(max(-1, min(1, -r[1, 2]))), math.atan2(r[1, 0], r[1, 1])


def fly(a):
    began, way, fps, spot = a
    require, _ = mini.world(FILES)
    path, land = require("LandingPath"), require("ConfigDragon")["Landing"]
    c, to = CLEAR[spot]
    home = mini.look_at(mini.V3(c[0], 0, c[1]), mini.V3(to[0], 0, to[1]))
    goal = mini.CF(mini.axis(1, way), home.p)
    long, dt = land["Dive"], 1 / fps
    player = goal.p + goal.r @ np.array([0, 3, -land["PlayerAt"]])
    t = np.arange(-0.5, long + 1e-6, dt)
    cf = [path["sky"](home, began + s) if s < 0 else path["dive"](home, goal, began, long - s) for s in t]
    p, r = np.array([q.p for q in cf]), np.array([q.r for q in cf])
    left = long - t
    v = np.diff(p, axis=0) / dt
    speed = np.linalg.norm(v, axis=1)
    acc = np.linalg.norm(np.diff(v, axis=0), axis=1) / dt
    turn = np.array([math.degrees(math.acos(max(-1, min(1, (np.trace(x.T @ y) - 1) / 2)))) for x, y in zip(r, r[1:])]) * fps
    body = p + r @ np.array([0, 3.3, 0])
    gap = np.linalg.norm(body - player, axis=1)
    early = left > land["TopAt"]
    k = int(np.where(early, gap, 99).argmin())
    top = int(np.abs(left - land["TopAt"]).argmin())
    out = {"began": began, "way": math.degrees(way), "spot": spot, "closest": gap[k], "closest left": left[k], "bank at pass": math.degrees(angles(r[k])[2]),
           "speed at pass": speed[k], "top height": p[top, 1], "speed at top": speed[min(top, len(speed) - 1)], "fastest": speed.max(), "fastest left": left[speed.argmax()],
           "push": acc.max(), "push left": left[acc.argmax()], "turn": turn.max(), "turn left": left[turn.argmax()]}
    # wings: straight out, and 25 degrees up and down
    tips = [body + r @ np.array([s * WING * math.cos(e), WING * math.sin(e), 0.5]) for s in (-1, 1) for e in (-0.45, 0, 0.45)] + [body + r @ np.array([0, -1, z]) for z in (-6, 13)]
    room = lambda name, g: out.update({name: min(out.get(name, 99), float(g.min()))})
    rad, edge, tall = land["ClearRadius"], land["TreeEdge"], 42.0  # the tallest pine: 27 x 1.55
    fly_ = left > 0.9  # below that the wings are held up by the pose
    for q in tips:
        away = np.linalg.norm((q - home.p)[:, [0, 2]], axis=1)
        room("trees", (q[:, 1] - tall * np.clip((away - rad) / edge, 0, 1))[fly_ & (away > rad)] if (fly_ & (away > rad)).any() else np.array([99.0]))
        room("ground", q[fly_, 1])
        room("player", np.linalg.norm(q - player, axis=1)[fly_])
        if spot in WALLS:
            i, wall = WALLS[spot]
            room("wall", (wall - q[:, 2 if i else 0]) * (1 if wall > c[i] else -1))
    # how much of the pass is in front of the player (they look at the landing place)
    out["yaw jump"] = 0
    return out, p - home.p, left


def real(a):
    """the same flight with the whole dragon in its real pose: every joint and finger end against trees, player and ground"""
    began, way, fps, spot, glb, size = a
    import preview_flight as F
    if glb:
        F.load_glb(glb, size)
    d = F.Dragon(size)
    land = d.require("ConfigDragon")["Landing"]
    c, to = CLEAR[spot]
    home = mini.look_at(mini.V3(c[0], 0, c[1]), mini.V3(to[0], 0, to[1]))
    goal = mini.CF(mini.axis(1, way), home.p)
    player = goal.p + goal.r @ np.array([0, 3, -land["PlayerAt"]])
    begin, down = 1000.0, began + land["Dive"]
    d.model.attr.update(SkyAt=begin, SkyHome=home, Airborne=True)
    worst = {"began": began, "way": math.degrees(way), "spot": spot, "trees": 99.0, "player": 99.0, "ground": 99.0}
    for i in range(int((began - 2) * fps), int(down * fps)):
        t = i / fps
        left = down - t
        if t >= began:
            d.model.attr.update(LandAt=begin + down)
        cf = d.path["dive"](home, goal, began, left) if t >= began else d.path["sky"](home, t)
        w = d.frame(begin + t, cf, True)["w"]
        if t < began:
            continue
        q = {n: j.p for n, j in w.items()}
        for n, e in F.ENDS.items():
            for one in ([n] if n in w else ["WingL_" + n, "WingR_" + n]):
                m = -1 if one.startswith("WingL_") else 1
                q[one + "_end"] = (w[one] * mini.V3(*(np.array(e) * (m * d.k, d.k, d.k) - d.at[one]))).v
        for n, x in q.items():
            away = np.hypot(*(x - home.p)[[0, 2]])
            for name, gap in (("trees", x[1] - 42.0 * min(1, (away - land["ClearRadius"]) / land["TreeEdge"]) if away > land["ClearRadius"] else 99.0),
                              ("player", float(np.linalg.norm(x - player))), ("ground", x[1])):
                if gap < worst[name]:
                    worst.update({name: float(gap), name + " at": "%s left %.1f" % (n, left)})
    return worst


def picture(flights, path):
    import test_parapet as P
    img = np.ones((620, 1240, 3))

    def dot(x, y, c, n=1):
        x, y = int(x), int(y)
        if 0 <= x < 1238 and 0 <= y < 618:
            img[y:y + n, x:x + n] = c
    for w in np.linspace(0, 2 * math.pi, 400):
        dot(310 + 34 * 4 * math.cos(w), 310 + 34 * 4 * math.sin(w), (0.2, 0.6, 0.2), 2)
    for (out, p, left) in flights:
        for q, l in zip(p, left):
            c = (0.6, 0.6, 0.6) if l > 7.1 else (0.1, 0.3, 0.9) if l > 4.6 else (0.9, 0.5, 0) if l > 2.9 else (0.85, 0, 0) if l > 1.35 else (0.5, 0, 0.6)
            dot(310 + q[0] * 4, 310 + q[2] * 4, c, 2)
            dot(930 + q[0] * 4, 600 - q[1] * 6, c, 2)
    P.write(img, 8, 8, "FROM ABOVE", 2)
    P.write(img, 640, 8, "FROM THE SIDE", 2)
    P.save(path, img)


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--starts", type=int, default=24)
    a.add_argument("--ways", type=int, default=8)
    a.add_argument("--fps", type=int, default=60)
    a.add_argument("--spots", type=int, nargs="*", default=[3])
    a.add_argument("--first", type=float, default=14.0)
    a.add_argument("--one", type=float, nargs=2, help="began, direction in degrees: draws only this flight")
    a.add_argument("--real", nargs="?", const="", help="measures the whole posed dragon; optional: a .glb with its joints")
    a.add_argument("--size", type=float, default=1.24)
    a.add_argument("--jobs", type=int, default=8)
    a.add_argument("--draw")
    a.add_argument("--list", action="store_true")
    o = a.parse_args()
    jobs = [(o.first + i * 10.6 / o.starts, w * 2 * math.pi / o.ways, o.fps, s) for s in o.spots for i in range(o.starts) for w in range(o.ways)]
    if o.one:
        jobs = [(o.one[0], math.radians(o.one[1]), o.fps, o.spots[0])]
    if o.real is not None:
        with ProcessPoolExecutor(o.jobs) as pool:
            rows = list(pool.map(real, [j + (o.real, o.size) for j in jobs]))
        for q in rows:
            if o.list or q["trees"] < 0 or q["player"] < 6:
                print("began %.1f way %.0f spot %d" % (q["began"], q["way"], q["spot"]), *("| %s %.1f %s" % (n, q[n], q.get(n + " at", "")) for n in ("trees", "player", "ground")))
        print("%d real flights, size %.2f: trees %.1f, player %.1f, ground %.1f; in the trees %d, closer than 6 to the player %d" % (
            len(rows), o.size, *(min(q[n] for q in rows) for n in ("trees", "player", "ground")), sum(q["trees"] < 0 for q in rows), sum(q["player"] < 6 for q in rows)))
        return
    with ProcessPoolExecutor(o.jobs) as pool:
        flights = list(pool.map(fly, jobs, chunksize=2))
    rows = [f[0] for f in flights]
    if o.list:
        for q in rows:
            print("  ".join("%s %.1f" % kv for kv in q.items()))
    print("%d flights" % len(rows))
    for name, how in (("closest", min), ("closest", max), ("closest left", min), ("closest left", max), ("speed at pass", max), ("bank at pass", min), ("bank at pass", max), ("speed at top", max), ("top height", min),
                      ("fastest", max), ("push", max), ("turn", max), ("trees", min), ("ground", min), ("player", min), ("wall", min)):
        have = [q for q in rows if name in q]
        if have:
            w = how(have, key=lambda q: q[name])
            print("%-14s %s %7.2f   median %7.2f   (spot %d, began %.2f, way %.0f)%s" % (name, how.__name__, w[name], np.median([q[name] for q in have]), w["spot"], w["began"], w["way"],
                  "  at left %.2f" % w[name + " left"] if name + " left" in w else ""))
    print("flights with a wing in the space where a tree may stand: %d; closer than 3 studs to the player: %d" % (sum(q["trees"] < 0 for q in rows), sum(q["player"] < 3 for q in rows)))
    if o.draw:
        picture(flights, o.draw)


if __name__ == "__main__":
    main()

"""How each sword style carries its blade, on the real AnimController (see test_guard.py): standing, walking, jogging and
sprinting in eight directions, then draw, sheathe, first swings, block and style switches.

    python tools/luau/test_carry.py move|change|after [style ...] [body size ...] [walk|jog|sprint, for after]     (start one per style and size to go faster)
"""
import sys

import numpy as np

import test_guard as T
from test_guard import G, P, block, rt, swing

LABEL = dict(Wild="Tempest", Handmade="Duelist", Weight="Heavy Guard", Current="Classic")
SPEEDS = dict(walk=5.0, jog=11.25, sprint=20.0)


def sword(w, g):
    s = w["RightHand"] * g.grip
    return s.p, -s.r[:, 1]


def look(rows, g, up=0.0):
    """what the sword touches, lowest point above the ground, most level-and-ahead moment, blade directions"""
    W = [P.fk(r) for r in rows]
    cut, low, ahead, dirs = [], 9.0, 0, []
    for w in W:
        p, d = sword(w, g)
        low = min(low, (p + d * 4.73)[1] - g.floor(), (p - d * 0.92)[1] - g.floor())
        pitch, side = np.degrees(np.arcsin(np.clip(d[1], -1, 1))), np.degrees(np.arctan2(d[0], -d[2]))
        ahead += abs(pitch) < 15 and abs(side) < 20
        cut.append(G.hits(w, g.grip, g.boxes))
        dirs.append(d)
    mean = np.mean(dirs, 0)
    mean /= np.linalg.norm(mean)
    swing_ = max(np.degrees(np.arccos(np.clip(d @ mean, -1, 1))) for d in dirs)
    return cut, low, ahead, mean, swing_


def fastest(r):
    """the quickest arm joint in one frame, and how many frames are over 60 degrees"""
    a = G.turns(r)[:, 3:9]
    i, j = np.unravel_index(a.argmax(), a.shape)
    return "arm at most %3.0f deg/frame (%s, frame %d), over 60: %d" % (a.max(), rt.JOINT_ORDER[j + 3], i, (a.max(1) > 60).sum())


def names(cut):
    c = {}
    for x in cut:
        for h in x:
            c[h] = c.get(h, 0) + 1
    return ", ".join("%s %d" % (k.replace("Right", "R").replace("Left", "L"), v) for k, v in sorted(c.items())) or "nothing"


def going(g, how, deg):
    a = np.radians(deg)
    g.vel = SPEEDS[how] * np.array([np.sin(a), 0, -np.cos(a)]) if how in SPEEDS else np.zeros(3)
    g.model.attr["Sprinting"] = how == "sprint"


def move(g, style):
    g.play({}, 1.0)
    r = g.play({}, 1.5)
    cut, low, ahead, d, sw = look(r, g)
    L = np.array([G.legs(P.fk(x), 0) for x in r])
    print("  stand   sword touches %-40s | tip and pommel %.2f above ground | level and ahead %d | blade points %s, moves %.0f deg | right ankle %.1f right of left | left fist %.2f" % (
        names(cut), low, ahead, np.round(d, 2), sw, L[:, 1].min(), max(G.miss(x, 0.6) for x in r)), flush=True)
    for how in SPEEDS:
        for deg in range(0, 360, 45):
            going(g, how, deg)
            g.play({}, 0.7)
            r = g.play({}, 2.0)
            print("  %-6s %3d %s" % (how, deg, fastest(r)), flush=True)
            cut, low, ahead, d, sw = look(r, g)
            print("  %-6s %3d touches %-40s | low %.2f | level and ahead %d | points %s, moves %.0f | left fist %.2f" % (how, deg, names(cut), low, ahead, np.round(d, 2), sw, max(G.miss(x, 0.6) for x in r)), flush=True)
    going(g, "stand", 0)


def sheath(g, draw):
    """what the server does: the event first, the weld and HasSword when the hand is there"""
    g.fx("Sheath", g.model, None, T.Table(draw=draw, t=g.t))


def in_hand(g, yes):
    g.weld.p["Part0"] = g.parts["RightHand" if yes else "UpperTorso"]
    g.model.attr["HasSword"] = yes


def change(g, style):
    def show(label, r, skip=0, hand=None):
        r = r[skip:]
        cut, low, _, _, _ = look(r, g)
        if hand is not None:
            cut = cut[hand]
        a = G.turns(r)[:, 3:9]
        tip = np.array([np.add(*[k * v for k, v in zip((1, 4.73), sword(P.fk(x), g))]) for x in r])
        i, j = np.unravel_index(a.argmax(), a.shape)
        print("  %-26s sword touches %-46s | low %5.2f | fastest arm joint %3.0f deg/frame (%s, frame %d) | tip %.1f studs/frame" % (
            label, names(cut), low, a.max(), rt.JOINT_ORDER[j + 3], i, np.linalg.norm(np.diff(tip, axis=0), axis=1).max()), flush=True)
        return r
    g.play({}, 1.0)
    for how in ("stand", "jog"):
        for kind, combo, w in (("PlayerLight", 1, 0.25), ("PlayerHeavy", 1, 0.63)):
            going(g, how, 0)
            g.play({}, 0.8)
            r = g.play({0.05: swing(kind, combo)}, 2.4)
            hit = int((0.05 + w) * 60)
            show("%s, %s windup" % (how, kind[6:].lower()), r[:hit + 1])
            show("%s, %s back to carry" % (how, kind[6:].lower()), r[int((0.05 + w + (0.32 if combo and w < .5 else 0.58)) * 60):])
    going(g, "stand", 0)
    g.play({}, 0.6)
    r = g.play({0.1: block(True), 0.8: block(False)}, 1.6)
    show("carry to block", r[:42])
    show("block to carry", r[42:])
    r = g.play({0.0: lambda g: sheath(g, False), 0.36: lambda g: in_hand(g, False)}, 0.8)
    show("sheathe, until it is in", r[:21])
    r = g.play({0.0: lambda g: sheath(g, True), 0.24: lambda g: in_hand(g, True)}, 1.2)
    show("draw, from the grab", r[14:])
    for other in LABEL:
        if other != style:
            r = g.play({0.05: lambda g: g.model.attr.__setitem__("SwordStyle", other)}, 0.8)
            show("switch to " + LABEL[other], r)
            g.play({0: lambda g: g.model.attr.__setitem__("SwordStyle", style)}, 0.8)


def after(g, style):
    """a light, then off in every direction at different moments while the arm is still on its way back to the carry"""
    for how in [a for a in sys.argv if a in SPEEDS] or SPEEDS:
        for deg in range(0, 360, 45):
            worst = []
            for wait in np.arange(0, 0.8, 0.1):
                going(g, "stand", 0)
                g.play({}, 0.4)
                g.play({0: swing("PlayerLight", 1)}, 0.55 + wait)
                going(g, how, deg)
                r = g.play({}, 0.6)
                worst.append((G.turns(r)[:, 3:9].max(), "%s, off %.1f s after the light" % (fastest(r), wait)))
            print("  %-6s %3d %s" % (how, deg, max(worst)[1]), flush=True)


def main():
    T.patch()
    what = sys.argv[1]
    for size in [a for a in sys.argv[2:] if a in G.BODIES] or ["normal"]:
        for style in [a for a in sys.argv[2:] if a in LABEL] or LABEL:
            g = T.Game(G.BODIES[size])
            g.style(style)
            print("== %s, %s, %s" % (LABEL[style], size, what), flush=True)
            dict(move=move, change=change, after=after)[what](g, style)


if __name__ == "__main__":
    main()

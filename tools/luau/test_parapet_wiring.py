"""The way in and out of the parapet on the real AnimController (see test_guard.py), with a made-up ParapetPoses and server:
is its pose shown exactly as it comes, does nothing of the Animator get through, does no joint jump, does nothing error.
How the walk itself looks is not tested here (test_parapet.py).

    python tools/luau/test_parapet_wiring.py [body size ...] [60|30]
"""
import sys

import numpy as np

import test_guard as T
from test_guard import CF, G, P, Table, V3, rt

POSES = [("Set", 0.2), ("Reach", 0.4), ("Hover", 0.3), ("Plant", 0.4)]
MAX = 60  # degrees a joint may turn in one frame


def turn(x, y, z):
    x, y, z = np.radians([x, y, z])
    X = np.array([[1, 0, 0], [0, np.cos(x), -np.sin(x)], [0, np.sin(x), np.cos(x)]])
    Y = np.array([[np.cos(y), 0, np.sin(y)], [0, 1, 0], [-np.sin(y), 0, np.cos(y)]])
    Z = np.array([[np.cos(z), -np.sin(z), 0], [np.sin(z), np.cos(z), 0], [0, 0, 1]])
    return X @ Y @ Z


class StandIn:
    """same interface as ParapetPoses: arms out, knees bent, a slow sway; every joint is far from a run and from a straight body"""
    def __init__(self):
        self.made, self.calls = 0, []

    def new(self, model):
        if model.m_FindFirstChild("LeftAnkleRigAttachment", True) is None:
            return None
        self.made += 1
        t = [0.0]

        def pose(_, a, root, dt):
            assert isinstance(root, CF) and isinstance(a["Balance"], float | int) and -1 <= a["Balance"] <= 1
            assert a["ParapetPose"] in ("Set", "Reach", "Hover", "Plant", "Edge", "Leap", "Land")
            assert isinstance(a["ParapetStep"], int) and 0 <= a["ParapetPhase"] <= 1
            t[0] += dt
            s, b = np.sin(2 * t[0]), a["Balance"]
            out = Table({j: CF(turn(20 + 6 * s, 12 * b, 9)) for j in rt.JOINT_ORDER})
            out.update(Root=CF(turn(-4, 20, 6 * b), (0.1 * b, -0.5 + 0.05 * s, 0)), RightShoulder=CF(turn(0, 20 * s, 95)), LeftShoulder=CF(turn(0, 20 * s, -95)),
                       RightHip=CF(turn(35, 0, 5)), RightKnee=CF(turn(-50, 0, 0)), LeftHip=CF(turn(-20, 0, 0)), LeftKnee=CF(turn(-35, 0, 0)))
            self.calls.append((dict(a), out))
            return out
        return Table(pose=pose)


class Game(T.Game):
    def __init__(self, size):
        super().__init__(size)
        self.stand_in = StandIn()
        self.cache["ParapetPoses"] = Table(new=self.stand_in.new)
        self.quiet = False
        self.model.attr["HasSword"] = False
        self.model.m_FindFirstChildOfClass("Humanoid").m_GetState = lambda: self.any
        self.rows = []

    def frame(self, animator=True):
        # the Animator plays a wild run on all 15 joints: anything of it that gets through shows
        for i, (n, j) in enumerate(self.joints.items()):
            if not self.quiet:
                j.p["Transform"] = CF(turn(50 * np.sin(9 * self.t + i), 10, 15 * np.cos(7 * self.t + i)))
        n = len(self.stand_in.calls)
        row = super().frame(False)
        self.rows.append((row, self.stand_in.calls[-1] if len(self.stand_in.calls) > n else None))
        return row

    def put(self, step=1, pose="Set", phase=0.0, balance=0.0):
        self.model.attr.update(Balance=balance, ParapetStep=step, ParapetPose=pose, ParapetPhase=phase)

    def off(self):
        for k in ("Balance", "ParapetStep", "ParapetPose", "ParapetPhase"):
            self.model.attr[k] = None

    def walk(self, steps, stop=None):
        """the made-up server; stop = (step, pose): leave the attributes there and return"""
        self.vel = np.zeros(3)
        for n in range(1, steps + 1):
            for pose, long in POSES:
                for i in range(round(long / T.DT)):
                    phase = i * T.DT / long
                    self.put(n, pose, phase, float(0.8 * np.sin(1.7 * self.t)))
                    if pose in ("Reach", "Plant"):
                        self.pos = self.pos + np.array([0, 0, -1.6 * (0.15 if pose == "Reach" else 0.85) * T.DT / long])
                    self.frame()
                    if stop == (n, pose) and phase > 0.5:
                        return


def off_by(row, pose):
    """largest difference between what is shown and what the module asked for, degrees and studs"""
    d = [np.degrees(np.arccos(np.clip((np.trace(G.getj(row, j).T @ pose[j].r) - 1) / 2, -1, 1))) for j in rt.JOINT_ORDER]
    return max(d), np.linalg.norm(row[60:63] - pose["Root"].p)


def judge(label, g, own):
    """own = the module must have made at least this many frames; 0 = none; None = the way out, after a walk"""
    rows = np.array([r for r, _ in g.rows])
    assert np.isfinite(rows).all(), label
    a = G.turns(rows)
    # only frames the wiring is responsible for: the made-up Animator and the normal layers have their own speed
    mine = [i for i in range(len(rows) - 1) if g.rows[i + 1][1] or any(g.rows[k][1] for k in range(max(0, i - round(0.25 / T.DT)), i + 1))]
    k, j = max(((i, int(a[i].argmax())) for i in mine), key=lambda x: a[x[0]].max()) if mine else (0, 0)
    fast = a[k, j] if mine else 0
    n, worst, run, partial = 0, (0, 0), 0, 0
    for r, call in g.rows:
        run = run + 1 if call else 0
        n += bool(call)
        if run * T.DT >= 0.2 - 1e-6:
            worst = tuple(np.maximum(worst, off_by(r, call[1])))
    ok = fast <= MAX and worst[0] < 1e-3 and worst[1] < 1e-6 and (own is None or (n >= own if own else n == 0))
    print("  %-44s %s | fastest joint %3.0f deg/frame (%s) | module made %d of %d frames | once in, off by %.4f deg, %.6f studs" % (
        label, "ok  " if ok else "FAIL", fast, rt.JOINT_ORDER[j], n, len(rows), *worst), flush=True)
    g.rows = g.rows[-1:]  # the next case starts from what is on screen
    return ok


def main():
    T.patch()
    bad = 0
    for size in [a for a in sys.argv[1:] if a in G.BODIES] or G.BODIES:
        for fps in [int(a) for a in sys.argv[1:] if a in ("60", "30")] or (60, 30):
            T.DT = 1 / fps
            print("== %s, %d frames a second" % (size, fps), flush=True)
            checks = []

            def case(label, g, own=1):
                checks.append(judge(label, g, own))

            def begin(speed=0.0):
                g = Game(G.BODIES[size])
                g.vel = np.array([0, 0, -speed])
                g.play({}, 0.8)
                g.rows = g.rows[-2:]
                return g

            g = begin(14)
            g.walk(3)
            case("in from a run, three steps", g)
            checks.append(g.stand_in.made == 1)
            g.off()
            g.play({}, 0.8)
            case("out onto a stand", g, None)
            g.walk(1)
            case("a second crossing", g)
            checks.append(g.stand_in.made == 2)
            g.walk(2, (2, "Reach"))
            g.off()
            g.vel = np.array([0, -40.0, 0])
            g.play({}, 0.6)
            case("fall in the middle of a step", g)
            g.walk(1, (1, "Reach"))
            g.off()
            g.play({}, 0.1)
            g.walk(1)
            case("back on 0.1 s after leaving", g)

            g = begin()
            for wrong in (dict(pose="Dance"), dict(pose=None), dict(pose=7), dict(phase="x"), dict(phase=float("nan")), dict(phase=float("inf")), dict(phase=9.0), dict(step=None),
                          dict(step="two"), dict(step=2.7), dict(balance="left"), dict(balance=float("nan")), dict(balance=float("inf")), dict(balance=-5.0)):
                g.put(**{**dict(step=3, pose="Reach", phase=0.4, balance=0.2), **wrong})
                g.play({}, 0.3)
                sent = g.stand_in.calls[-1][0]
                held = sent["ParapetPose"] == "Set" or "balance" in wrong or wrong in (dict(phase=9.0), dict(step=2.7))
                if not held:
                    print("  not held at Set:", wrong, sent)
                checks.append(held)
            checks.append(sent["ParapetStep"] == 3)
            case("odd attributes", g)
            g.put()
            g.model.attr.update(ParapetStep=None, ParapetPose=None, ParapetPhase=None)
            g.play({}, 0.3)
            case("only Balance set", g)

            g = begin(14)
            g.walk(1)
            for k, v in (("HasSword", True),):
                g.model.attr[k] = v
            g.play({}, 0.6)
            case("sword drawn on the parapet", g)
            n = len(g.stand_in.calls)
            g.play({}, 0.5)
            checks.append(len(g.stand_in.calls) == n)
            g.rows = []
            g.model.attr["HasSword"] = False
            g.walk(1)
            case("sword away again", g)

            g = begin()
            g.model.attr["HasSword"] = True
            g.style("Current")
            g.play({}, 0.5)
            g.rows = []
            g.walk(1)
            case("on the parapet with the sword out", g, 0)
            g.model.attr["HasSword"] = False
            g.off()

            g = begin()
            g.quiet = True
            g.walk(1)
            g.off()
            g.play({}, 0.6)
            case("no animation playing at all", g)

            g = begin()
            hum = g.model.m_FindFirstChildOfClass("Humanoid")
            g.walk(1, (1, "Reach"))
            hum.p["Health"] = 0
            g.play({}, 0.3)
            checks.append(g.rows[-1][1] is None)
            old, g.rows = g.stand_in.made, []
            hum.p["Health"] = 100  # respawn: the controller has dropped everything about the old body
            g.off()
            g.play({}, 0.3)
            checks.append(g.stand_in.made == old)
            g.rows = []
            g.walk(1)
            case("after a respawn", g)

            g = begin()
            for part in ("LeftFoot", "LeftLowerLeg"):
                for a in [k for k in g.parts[part].kids if k.p["Name"] == "LeftAnkleRigAttachment"]:
                    a.set("Parent", None)
            g.walk(1)
            g.off()
            g.play({}, 0.4)
            case("a body without all attachments", g, 0)

            g = begin()
            del g.cache["ParapetPoses"]
            g.walk(1)
            g.off()
            g.play({}, 0.4)
            case("ParapetPoses not in the place yet", g, 0)
            bad += checks.count(False)
            print("  %d of %d checks ok" % (checks.count(True), len(checks)), flush=True)
    print("FAILED %d" % bad if bad else "all passed")
    sys.exit(bool(bad))


if __name__ == "__main__":
    main()

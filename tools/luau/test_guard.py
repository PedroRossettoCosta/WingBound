"""Runs the real AnimController, FootLock, MocapPlayer, ArmIK and Poses offline on a stand-in R15 figure and holds block:
idle -> guard -> idle, out of a swing, into a parry and into a posture break. Finds crashes and jumps; the clips that the
Roblox Animator plays (parry, stagger) are stood in for by a straight body, so their own movement is not tested.

    python tools/luau/test_guard.py [body size from check_guard.py ...] [sword style ...]     (start one per size and style to go faster)
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..", "..")
sys.path[:0] = [HERE, os.path.join(HERE, "..", "mocap")]
import check_guard as G  # noqa: E402
import mini  # noqa: E402
import play_sword_set as P  # noqa: E402
import retarget as rt  # noqa: E402
from mini import CF, V3, Inst, Table, np  # noqa: E402

DT = 1 / 60
sys.setrecursionlimit(20000)


def clip_file(path):
    """licensed clips are not in git: WB_MOCAP may name a folder that has the ones missing here (only read)"""
    here = os.path.join(ROOT, path)
    there = os.path.join(os.environ.get("WB_MOCAP", ""), os.path.basename(path))
    return here if os.path.exists(here) or "Shared/Mocap/" not in path or not os.path.exists(there) else there


class Any:
    """anything this test does not look at"""
    def get(self, k): return self
    def set(self, k, v): pass
    def __call__(self, *a): return self


def load(path, glob):
    src = re.sub(r"`[^`\n]*`", '"text"', open(clip_file(path), encoding="utf-8").read())
    run = mini.Run(path, glob)
    try:
        run.block(mini.Parser(src, path).block("<eof>"), mini.Env())
    except mini.Return as r:
        return r.args[0][0] if r.args[0] else None
    except Exception as e:
        raise RuntimeError("%s:%d: %s: %s" % (path, run.line, type(e).__name__, e)) from e


def mat(c, x, y, z=None):
    return CF(np.stack([x.v, y.v, np.cross(x.v, y.v) if z is None else z.v], 1), c.v)


def about(a, b):
    a = a.v / np.linalg.norm(a.v)
    K = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]])
    return CF(np.eye(3) + np.sin(b) * K + (1 - np.cos(b)) * K @ K)


def axis_angle(r):
    ang = np.arccos(np.clip((np.trace(r) - 1) / 2, -1, 1))
    ax = np.array([r[2, 1] - r[1, 2], r[0, 2] - r[2, 0], r[1, 0] - r[0, 1]])
    n = np.linalg.norm(ax)
    return V3(ax / n if n > 1e-9 else (1, 0, 0)), float(ang)


def cf_new(*a):
    return CF(np.array(a[3:], float).reshape(3, 3), a[:3]) if len(a) == 12 else mini.cf_new(*a)


def patch():
    v, c = V3.get, CF.get

    def vget(s, k):
        if k == "Angle":
            return lambda o: float(np.arccos(np.clip(s.v @ o.v / np.linalg.norm(s.v) / np.linalg.norm(o.v), -1, 1)))
        return V3(s.v / max(np.linalg.norm(s.v), 1e-12)) if k == "Unit" else v(s, k)

    def cget(s, k):
        if k in ("XVector", "YVector", "ZVector"):
            return V3(s.r[:, "XYZ".index(k[0])])
        if k in ("X", "Y", "Z"):
            return float(s.p["XYZ".index(k)])
        return (lambda: axis_angle(s.r)) if k == "ToAxisAngle" else c(s, k)
    V3.get, CF.get = vget, cget
    V3.__eq__ = lambda a, b: isinstance(b, V3) and np.array_equal(a.v, b.v)
    CF.__eq__ = lambda a, b: isinstance(b, CF) and np.array_equal(a.r, b.r) and np.array_equal(a.p, b.p)


class Game:
    def __init__(self, size):
        self.boxes, self.grip = G.body(size)
        self.t, self.step, self.fx, self.pos, self.vel = 100.0, None, None, np.zeros(3), np.zeros(3)
        self.rot = np.eye(3)  # how the root is turned
        mini.CLASSES.update(Motor6D=(), Model=(), Humanoid=(), Weld=(), Trail=())
        any_ = Any()
        self.input = Table(isDefending=False)
        self.net = Table(get=lambda n: Table(OnClientEvent=Table(Connect=lambda s, f: setattr(self, "fx", f))), FX=Table({k: k for k in "Dash Sheath Windup Parry Hit Block Stagger PostureBreak".split()}))
        fx = Table(emit=lambda *a: None, sampleReaction=lambda *a: (None, 0), direction=lambda *a: V3(0, 0, 1))
        self.build()
        players = Table(LocalPlayer=Table(Character=self.model), GetPlayers=lambda s: Table({1: s["LocalPlayer"]}))
        players["LocalPlayer"]["GetAttribute"] = lambda s, n: None
        players["GetPlayerFromCharacter"] = lambda s, m: s["LocalPlayer"]
        services = {"Players": players, "RunService": Table(PreSimulation=Table(Connect=lambda s, f: setattr(self, "step", f))),
                    "Workspace": Table(GetServerTimeNow=lambda s: self.t), "CollectionService": Table(HasTag=lambda *a: False, GetTagged=lambda *a: Table()), "ReplicatedStorage": any_}
        cache = {"Net": self.net, "InputController": self.input, "FXController": fx, }
        self.cache, self.any = cache, any_  # a test may put its own module in cache (test_parapet_wiring.py)
        folder = "src/Shared/"

        class Node:
            def __init__(s, path): s.path = path
            def get(s, k):
                if k == "Parent":
                    return Node(os.path.dirname(s.path))
                if k == "IsA":
                    return lambda c: c == "ModuleScript"
                return lambda n, *a: next((Node(s.path + "/" + n) for e in (".luau", "") if cache.get(n, n in cache) or n not in cache and os.path.exists(clip_file(s.path + "/" + n + e))), None)

        class Script(Node):
            pass

        def glob(path):
            g = dict(base)
            g["script"] = Script(path)
            return g

        def require(n):
            name = os.path.basename(n.path)
            if name not in cache:
                cache[name] = load(n.path + ".luau", glob(n.path))
            return cache[name]
        req, _ = mini.world({})
        base = next(c.cell_contents for c in req.__closure__ if isinstance(c.cell_contents, dict) and "CFrame" in c.cell_contents)
        services["ReplicatedStorage"] = Node("src")
        base["game"] = Table(GetService=lambda s, n: services[n])
        base["require"], base["os"], base["warn"] = require, Table(clock=lambda: self.t), print
        base["task"] = Table(spawn=lambda f, *a: None, wait=lambda *a: None, delay=lambda *a: None)
        base["typeof"] = lambda v: "CFrame" if isinstance(v, CF) else "Vector3" if isinstance(v, V3) else base["type"](v)
        base["tonumber"] = float
        base["Vector3"].update(xAxis=V3(1, 0, 0), zAxis=V3(0, 0, 1))
        base["CFrame"].update(new=cf_new, fromMatrix=mat, fromAxisAngle=about, fromRotationBetweenVectors=lambda a, b: CF(P.between(a.v / np.linalg.norm(a.v), b.v / np.linalg.norm(b.v))),
                              fromOrientation=lambda x, y, z: base["CFrame"]["Angles"](x, y, z))
        base["math"].update(round=lambda v: int(np.floor(v + .5)), random=lambda *a: 0.5)
        base["table"].update(find=lambda t, v: next((k for k, x in t.seq() if x == v), None), create=lambda n, v=None: Table({k: v for k in range(1, int(n) + 1)} if v is not None else {}))
        for n in "NumberSequence NumberSequenceKeypoint ColorSequence NumberRange Color3 UDim2 Vector2 Enum RaycastParams".split():
            base[n] = any_
        self.ctl = require(Node("src/Client/Controllers/AnimController"))
        self.ctl["Start"](self.ctl)
        self.clips = require(Node("src/Shared/Modules/MocapPlayer"))

    def style(self, name):
        """pick a sword style; its hand roll comes from play_sword_set.py (the same sum, much faster than here)"""
        self.model.attr["SwordStyle"] = name
        clip = P.load_set(name)["clip"]
        if not os.path.exists(clip_file("src/Shared/Mocap/" + clip + ".luau")):
            return print("  (clip %s is not here: the game shows the Classic swings)" % clip)
        got, repo = self.clips["get"](clip), rt.REPO
        if not os.path.exists(os.path.join(repo, "src/Shared/Mocap", clip + ".luau")):
            rt.REPO = os.path.abspath(os.path.join(os.environ["WB_MOCAP"], "../../.."))
        rows, rt.REPO = P.load_clip(clip)[0], repo
        for f, row in enumerate(rows, 1):
            got["frames"][f][P.WRIST // 4 + 1] = CF(P.quat_to_mat(row[P.WRIST:P.WRIST + 4]))

    def build(self):
        def inst(cls, name, parent, **p):
            o = Inst(cls)
            o.p.update(Name=name, **p)
            o.set("Parent", parent)
            return o
        m = self.model = inst("Model", "Me", None)
        world = Inst("Workspace")
        m.set("Parent", world)
        self.parts = {n: inst("Part", n, m, CFrame=CF(), Size=V3(self.boxes.get(n, np.array([1, 1, 1])) * 2)) for n in ["HumanoidRootPart"] + [c for _, c in rt.JOINTS.values()]}
        self.parts["HumanoidRootPart"].p["AssemblyLinearVelocity"] = V3(0, 0, 0)
        for (part, joint), v in rt.ATT.items():
            inst("Attachment", joint + "RigAttachment", self.parts[part], Position=V3(v), CFrame=CF(None, v))
        self.joints = {j: inst("Motor6D", j, self.parts[c]) for j, (_, c) in rt.JOINTS.items()}
        h = inst("Humanoid", "Humanoid", m, Health=100, HipHeight=-self.floor() - 1, FloorMaterial="Grass")
        h.p.update(RootPart=self.parts["HumanoidRootPart"])
        m.m_FindFirstChildOfClass = lambda c: next((k for k in m.kids if k.p["ClassName"] == c), None)
        h.m_GetState = lambda: "Running"
        h.m_FindFirstChildOfClass = lambda c: None
        m.attr["HasSword"] = True
        sword = inst("Model", "WB_Sword", m)
        g = self.grip * rt.CF(None, (0, 0.3, 0))
        sword.attr["HandC0"] = CF(g.r, g.p)
        self.handle = inst("Part", "Handle", sword, CFrame=CF())
        self.weld = inst("Weld", "GripWeld", self.handle, Part0=self.parts["RightHand"], Part1=self.handle, C0=CF(g.r, g.p))
        blade = inst("Part", "Blade", sword, Size=V3(0.1, 4, 0.4), CFrame=CF())
        self.tip = inst("Attachment", "WB_TrailTip", blade, WorldPosition=V3(0, 0, 0), Position=V3(0, -2, 0))
        inst("Attachment", "WB_TrailBase", blade, WorldPosition=V3(0, 0, 0), Position=V3(0, 0, 0))
        inst("Trail", "WB_Trail", blade, Attachment1=self.tip).m_Clear = lambda: None

    @staticmethod
    def floor():
        """underside of the feet, seen from the HumanoidRootPart"""
        w = P.fk(np.array([0, 0, 0, 1.0] * 15 + [0, 0, 0]))
        return w["LeftFoot"].p[1] + rt.ATT[("LeftFoot", "LeftAnkle")][1] - 0.256 * rt.ATT[("LeftFoot", "LeftAnkle")][1] / 0.106

    def row(self):
        r = np.zeros(63)
        for i, j in enumerate(rt.JOINT_ORDER):
            t = self.joints[j].p["Transform"]
            r[i * 4:i * 4 + 4] = P.mat_to_quat(t.r)
            if j == "Root":
                r[60:63] = t.p
        return r

    def frame(self, animator=True):
        self.pos = self.pos + self.vel * DT
        self.t += DT
        if animator:  # the Animator writes every joint first; here it plays a straight body
            for j in self.joints.values():
                j.p["Transform"] = CF()
        self.parts["HumanoidRootPart"].p.update(CFrame=CF(self.rot, self.pos), Position=V3(self.pos), AssemblyLinearVelocity=V3(self.vel))
        self.step(DT)
        row = self.row()
        w = P.fk(row)
        for n, p in self.parts.items():
            p.p["CFrame"] = CF(self.rot @ w[n].r, self.rot @ w[n].p + self.pos)
            p.p["Position"] = V3(p.p["CFrame"].p)
            for a in p.kids:
                if a.p["ClassName"] == "Attachment":
                    a.p["WorldPosition"] = V3(self.rot @ w[n].point(a.p["Position"].v) + self.pos)
        c0 = self.weld.p["C0"]
        hand = w["RightHand"] * rt.CF(c0.r, c0.p)
        self.handle.p.update(CFrame=CF(self.rot @ hand.r, self.rot @ hand.p + self.pos), Position=V3(self.rot @ hand.p + self.pos))
        self.tip.p["WorldPosition"] = V3(self.rot @ (hand.p - hand.r[:, 1] * 4.4) + self.pos)
        return row

    def play(self, script, seconds):
        """script: {time: action}. Returns the pose of every frame."""
        todo, out, start = sorted(script.items(), key=lambda x: x[0]), [], self.t
        while self.t - start < seconds:
            while todo and self.t - start >= todo[0][0] - 1e-6:
                todo.pop(0)[1](self)
            out.append(self.frame())
        return np.array(out)


STYLES = ("Wild", "Handmade", "Current", "Weight")  # Weight's clip is not on every machine


def block(on):
    return lambda g: g.input.__setitem__("isDefending", on)


def swing(name, combo):
    return lambda g: g.fx("Windup", g.model, None, Table(attack=name, combo=combo, t=g.t))


def broken(on):
    return lambda g: g.model.attr.__setitem__("Broken", on)


def tell(label, rows, g, held=None):
    a = G.turns(rows)
    arms, legs = a[:, [i for i, j in enumerate(rt.JOINT_ORDER) if "Shoulder" in j or "Elbow" in j or "Wrist" in j or j in ("Waist", "Neck", "Root")]], a[:, 9:]
    W = [P.fk(r) for r in rows]
    cut = [[h for h in G.hits(w, g.grip, g.boxes)] for w in W]
    blade = [i for i, c in enumerate(cut) if any("pommel" not in h for h in c)]
    i, j = np.unravel_index(a[:, :9].argmax(), a[:, :9].shape)
    print("  %-34s body/arm at most %3.0f deg in a frame (%s, frame %d), legs %3.0f | blade in the body: %s | pommel: %d of %d frames%s" % (
        label, arms.max(), rt.JOINT_ORDER[j], i, legs.max(), ["%d %s" % (k, cut[k]) for k in blade[:3]] or "never", sum(bool(c) for c in cut), len(cut),
        "" if held is None else " | held: left fist %.3f off" % max(G.miss(r, G.GUARD["along"]) for r in rows[held])), flush=True)


def swings(g):
    for name in [a for a in sys.argv[1:] if a in STYLES]:
        if not os.path.exists(clip_file("src/Shared/Mocap/" + P.load_set(name)["clip"] + ".luau")):
            print("  %s: its clip is not here, not tested" % name)
            continue
        g.style(name)
        for kind, combo, windup in [("PlayerLight", n, 0.25) for n in range(1, 6)] + [("PlayerHeavy", 1, 0.63)]:
            for after in (0.02, 0.2):  # seconds into the recovery
                t = g.play({0.0: swing(kind, combo), windup + after: block(True), windup + after + 0.5: block(False)}, windup + after + 1.0)
                cut = int((windup + after) * 60)
                tell("%s %s %d, block %.2f s after" % (name, kind[6:], combo, after), t[cut - 1:cut + 30], g)


def main():
    patch()
    names = [a for a in sys.argv[1:] if a in G.BODIES] or ["normal"]
    for name in names:
        g = Game(G.BODIES[name])
        print("== " + name)
        if any(a in STYLES for a in sys.argv[1:]):
            swings(g)
            continue
        r = g.play({0.4: block(True), 1.4: block(False)}, 2.2)
        tell("idle, block, idle", r, g, slice(48, 84))
        want = G.guard()
        got = r[80]
        worst = max(np.degrees(np.arccos(np.clip((np.trace(G.getj(want, j).T @ G.getj(got, j)) - 1) / 2, -1, 1))) for j in rt.JOINT_ORDER if j not in ("Waist",) and "Hip" not in j and "Knee" not in j and "Ankle" not in j)
        print("  the game's guard and check_guard.py differ by at most %.2f degrees (arms, hips, head), hips height %.3f" % (worst, abs(want[61] - got[61])))
        t = g.play({0.3: block(True), 0.6: lambda g: g.fx("Parry", g.model, None, None), 1.4: block(False)}, 2)
        tell("block, parry, block", t, g)
        t = g.play({0.3: block(True), 0.7: broken(True), 1.5: broken(False), 2.0: block(False)}, 2.5)
        tell("block, posture broken, block", t, g)


if __name__ == "__main__":
    main()

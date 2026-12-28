"""The parapet walk offline: runs the real ParapetPoses.luau against a made-up server, measures it and draws contact sheets.

    python tools/luau/test_parapet.py                       numbers for all cases, bodies and frame rates, plus the sheets
    python tools/luau/test_parapet.py --case hover jump --body normal --fps 60 --no-sheets
    python tools/luau/test_parapet.py --module <path to ParapetPoses.luau> --out <folder>
    python tools/luau/test_parapet.py --clips               also moving pictures (GIF, real time)
    python tools/luau/test_parapet.py --case fall --at 1.2 1.4 1.6      one large picture row per moment (seconds)

Without ParapetPoses.luau it runs parapet_standin.luau. Plan and interface: docs/animation/parapet-walk.md.
The GAME view is the real ParapetCamera.luau (place, direction, field of view), past the opening shot of the stretch.
Not the game: no blend in or out, no Animator, no physics. The path is the real ParapetPath.luau on the real
sizes, with the real step lengths before and after the gap.
"""
import argparse
import math
import os
import random
import re
import struct
import sys
import time
import zlib
from concurrent.futures import ProcessPoolExecutor

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")  # one thread each: the work is already split over processes
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path[:0] = [HERE]
import test_guard as T  # noqa: E402
from test_guard import CF, G, Inst, Table, V3, mini, np, rt  # noqa: E402

MODULES = os.path.join(ROOT, "src", "Shared", "Modules")
# Sizes, times and step lengths are the real ones, read from ConfigParapet and worked out as in ParapetPath.leg.
# WB_STRETCH=1..4 picks the stretch, WB_BEFORE_GAP=10 tries another number of steps before the gap.
_c = open(os.path.join(ROOT, "src", "Shared", "ConfigParapet.luau"), encoding="utf-8").read()
_v = lambda name: float(re.search(r"\b%s = ([\d.]+)" % name, _c).group(1))
STRETCH, LENGTH = int(os.environ.get("WB_STRETCH", 2)), 30.0  # studs from pier to pier (T-078)
WIDTH, GAP, MARGIN, HEIGHT = _v("Width"), _v("Gap"), _v("Margin"), _v("Height")  # studs; MARGIN: root to the edge
SET, REACH, PLANT, EDGE, LEAP, LAND, REACH_PART = (_v(k) for k in ("SetTime", "ReachTime", "PlantTime", "Lead", "Leap", "LandTime", "ReachShare"))
BEFORE = int(os.environ.get("WB_BEFORE_GAP", _v("BeforeGap")))
STEPS = [int(n) for n in re.search(r"Steps = \{([^}]*)\}", _c).group(1).split(",")][STRETCH - 1]
HOLE = LENGTH * _v("GapFraction") if STRETCH > 1 else math.inf  # where the gap starts
STEP = (LENGTH + _v("ExitInset")) / STEPS if STRETCH == 1 else (HOLE - MARGIN) / BEFORE
STEP2 = STEP if STRETCH == 1 else (LENGTH + _v("ExitInset") - HOLE - GAP - MARGIN) / (STEPS - BEFORE)  # after the gap
SIDES = ("Right", "Left")
# full size of every part, as in the game's blocky R15 (LIMBS in play_sword_set.py is slightly smaller, for touch checks)
SIZES = {"Head": (1.2, 1.2, 1.2), "UpperTorso": (2, 1.6, 1), "LowerTorso": (2, 0.4, 1)}
for _s in SIDES:
    SIZES.update({_s + "UpperArm": (1, 1.17, 1), _s + "LowerArm": (1, 1.05, 1), _s + "Hand": (1, 0.3, 1),
                  _s + "UpperLeg": (1, 1.22, 1), _s + "LowerLeg": (1, 1.19, 1), _s + "Foot": (1, 0.3, 1)})


# ---------------------------------------------------------------- the made-up server
def ease(t):
    return t * t * (3 - 2 * t)


class Show:
    """a list of poses with their times; balance runs smoothly through keys (seconds inside the step, value)"""

    def __init__(self, steps=2):
        """starts this many steps into the stretch"""
        self.parts, self.keys, self.t, self.d, self.n, self.holes = [], [(0.0, 0.0)], 0.0, STEP * steps, 0, [] if STRETCH == 1 else [(HOLE, HOLE + GAP)]
        self.long = STEP

    def add(self, pose, dur, move=0.0, how=ease, lift=0.0):
        self.parts.append((self.t, dur, pose, self.n, self.d, move, how, lift))
        self.t, self.d = self.t + dur, self.d + move

    def balance(self, keys):
        self.keys += [(self.t + a, v) for a, v in keys]

    def step(self, keys, hover=0.0):
        self.n += 1
        self.balance(keys)
        self.add("Set", SET)
        self.add("Reach", REACH, self.long * REACH_PART)
        if hover:
            self.add("Hover", hover)
        self.add("Plant", PLANT, self.long * (1 - REACH_PART))

    def jump(self):
        self.balance([(0.3, 0.08), (0.9, -0.06), (EDGE, 0.0), (EDGE + LEAP, 0.0), (EDGE + LEAP + 0.25, 0.45), (EDGE + LEAP + 0.6, -0.15), (EDGE + LEAP + LAND, 0)])
        self.add("Edge", EDGE)
        self.add("Leap", LEAP, GAP + 2 * MARGIN, lambda t: t, HEIGHT)
        self.add("Land", LAND)
        self.long = STEP2

    def at(self, t):
        a, dur, pose, n, d, move, how, lift = next(p for p in reversed(self.parts) if t >= p[0] - 1e-9)
        k = min(max((t - a) / dur, 0), 1)
        i = max(j for j, (x, _) in enumerate(self.keys) if x <= t + 1e-9)
        (x0, v0), (x1, v1) = self.keys[i], self.keys[min(i + 1, len(self.keys) - 1)]
        b = v0 + (v1 - v0) * (ease((t - x0) / (x1 - x0)) if x1 > x0 else 0)
        return dict(t=t, pose=pose, phase=min(max(t - a, 0), 1) if pose == "Hover" else k, step=n, balance=b,
                    d=d + move * how(k), lift=4 * lift * k * (1 - k))

    def find(self, pose, n, k):
        """the time at part k of a pose in step n"""
        a, dur = next((p[0], p[1]) for p in self.parts if p[2] == pose and p[3] == n)
        return a + dur * k


def tip(v):
    return [(0.15, 0.0), (0.42, v), (0.6, v * 0.35), (0.95, 0.0)]


def steps():
    s = Show()
    for v in (0.12, -0.2, 0.28, -0.24, 0.16, -0.3):
        s.step(tip(v))
    return s, [s.find(p, n, k) for n in (3, 4) for p, k in (("Set", 0.6), ("Reach", 0.3), ("Reach", 0.7), ("Reach", 0.98), ("Plant", 0.4), ("Plant", 0.8))]


def hover():
    s = Show()
    s.step(tip(0.12))
    s.step([(0.2, -0.05), (0.6, -0.5), (0.95, -0.55), (1.3, -0.47), (1.65, -0.52), (2.05, -0.1), (2.4, 0.0)], 1.5)
    s.step([(0.2, 0.05), (0.6, 0.5), (0.95, 0.45), (1.3, 0.55), (1.65, 0.48), (2.05, 0.1), (2.4, 0.0)], 1.5)
    s.step(tip(-0.15))
    return s, [s.find(p, n, k) for n in (2, 3) for p, k in (("Reach", 0.5), ("Hover", 0.02), ("Hover", 0.35), ("Hover", 0.65), ("Hover", 0.98), ("Plant", 0.6))]


def fall(free=False):
    """falls away from the leg in the air, or towards it"""
    s = Show()
    s.step(tip(0.12))
    keys = [(0.2, 0.05), (0.6, 0.5), (1.05, 0.95), (1.3, 0.95), (1.85, 0.3), (2.1, 0.0)]
    for way in ((-1, 1) if free else (1, -1)):
        s.step([(t, v * way) for t, v in keys], 1.5)
    s.step(tip(-0.15))
    return s, [s.find(p, n, k) for n in (2, 3) for p, k in (("Reach", 0.9), ("Hover", 0.15), ("Hover", 0.35), ("Hover", 0.6), ("Hover", 0.85), ("Plant", 0.7))]


def cross():
    """the whole stretch: every step, the leap, tips and waits of all kinds, near-falls both ways"""
    s, r = Show(0), random.Random(STRETCH)
    for i in range(STEPS):
        if i == BEFORE and STRETCH > 1:
            s.jump()
        way = r.choice((1, -1))
        kind = r.random()
        if kind < 0.6:
            s.step(tip(way * r.uniform(0.1, 0.43)))
        elif kind < 0.8:
            s.step([(0.2, 0.05 * way), (0.6, 0.5 * way), (0.95, 0.45 * way), (1.2, 0.1 * way), (1.4, 0)], 0.5)
        else:
            s.step([(0.2, 0.05 * way), (0.55, 0.8 * way), (0.9, 0.95 * way), (1.5, 0.3 * way), (1.8, 0)], 1.0)
    return s, [s.find("Plant", n, 0.8) for n in (1, 2, STEPS // 2, STEPS - 1, STEPS)]


def jump():
    s = Show(BEFORE - 2)
    s.step(tip(0.12))
    s.step(tip(-0.15))
    s.jump()
    s.step(tip(0.3))
    s.step(tip(-0.25))
    at = (("Edge", 0.2), ("Edge", 0.5), ("Edge", 0.96), ("Leap", 0.1), ("Leap", 0.3), ("Leap", 0.5), ("Leap", 0.7), ("Leap", 0.9),
          ("Land", 0.08), ("Land", 0.3), ("Land", 0.65), ("Land", 0.98))
    return s, [s.find(p, 2, k) for p, k in at]


CASES = dict(steps=steps, hover=hover, fall=fall, fallfree=lambda: fall(True), jump=jump, cross=cross)
if STRETCH == 1:  # no gap
    del CASES["jump"]


# ---------------------------------------------------------------- running the module
class Node:
    """a script or folder on disk; a file that is not next to the module is looked for in src/Shared"""

    def __init__(self, path):
        self.path = path

    def child(self, n, *_):
        for base in (self.path, MODULES, os.path.dirname(MODULES)):
            p = os.path.join(base, n)
            if os.path.exists(p + ".luau") or os.path.isdir(p):
                return Node(p)
        return None

    def get(self, k):
        if k == "Parent":
            return Node(os.path.dirname(self.path))
        if k in ("WaitForChild", "FindFirstChild"):
            return self.child
        if k == "Name":
            return os.path.basename(self.path)
        return (lambda c: c == "ModuleScript") if k == "IsA" else self.child(k)


def look_along(at, way, *_):
    return mini.look_at(at, at + way)


def set_meta(t, m):
    """enough for objects: the methods of __index are put into the table itself"""
    for k, v in ((m or {}).get("__index") or {}).items():
        if not str(k).startswith("__"):
            t.setdefault(k, v)
    return t


def patch():
    """the CFrame functions that mini.py and test_guard.py do not have; once per process"""
    if getattr(CF, "parapet", None):
        return
    T.patch()
    CF.parapet, old = True, CF.get
    turned = lambda r: (math.asin(max(-1, min(1, -r[1, 2]))), math.atan2(r[0, 2], r[2, 2]), math.atan2(r[1, 0], r[1, 1]))
    more = {"ToObjectSpace": lambda s: lambda o: CF(s.r.T @ o.r, s.r.T @ (o.p - s.p)), "ToWorldSpace": lambda s: lambda o: s * o,
            "Orthonormalize": lambda s: lambda: CF(np.linalg.qr(s.r)[0] * np.sign(np.diag(np.linalg.qr(s.r)[1])), s.p),
            "ToEulerAnglesYXZ": lambda s: lambda: turned(s.r), "ToOrientation": lambda s: lambda: turned(s.r)}
    CF.get = lambda s, k: more[k](s) if k in more else old(s, k)


class Walk(T.Game):
    """the stand-in R15 figure of test_guard.py, moved by Show instead of the game"""

    def __init__(self, size, module):
        patch()
        self.boxes, self.grip = G.body(size)
        self.build()
        w, h, d, head = size
        self.half = {n: np.array(s) / 2 * (head if n == "Head" else np.array([w, h, d])) for n, s in SIZES.items()}
        for n, s in self.half.items():
            self.parts[n].p["Size"] = V3(s * 2)
        sword = self.model.m_FindFirstChild("WB_Sword")
        sword.set("Parent", None)
        self.model.attr["HasSword"] = False
        self.up = -self.floor()  # root centre above the ground: HipHeight + half the root
        self.clock, self.line, self.camera = 0.0, None, None
        self.path, self.poses, self.cameras = self.modules(module)
        self.walker = self.poses["new"](self.model)
        if self.walker is None:
            raise RuntimeError("ParapetPoses.new gave nil for a complete R15 figure")

    def modules(self, module):
        any_ = T.Any()
        ends = self.ends = [Table(name="P%d" % i, topCenter=V3(0, y, z), size=V3(*size)) for i, (y, z, size) in enumerate(
            ((32, 262, (22, 6, 20)), (33, 218, (9, 6, 8)), (35, 180, (9, 6, 8)), (34, 142, (9, 6, 8)), (32, 99, (28, 6, 18))))]  # ConfigWorld
        req, _ = mini.world({})
        base = next(c.cell_contents for c in req.__closure__ if isinstance(c.cell_contents, dict) and "CFrame" in c.cell_contents)
        cache = {"ConfigWorld": Table(Bridge=Table(PLATFORMS=Table(enumerate(ends, 1))))}

        def glob(path):
            return dict(base, script=Node(path))

        def require(n):
            if n is None:
                raise RuntimeError("require of a module that is not on disk")
            name = os.path.basename(n.path)
            if name not in cache:
                cache[name] = T.load(n.path + ".luau", glob(n.path))
            return cache[name]
        services = {"ReplicatedStorage": Node(os.path.join(ROOT, "src")), "GuiService": Table(ReducedMotionEnabled=False),
                    "Players": Table(LocalPlayer=Table(CameraMinZoomDistance=0.5, CameraMaxZoomDistance=128))}
        base.update(require=require, warn=print, game=Table(GetService=lambda s, n: services.get(n, any_)), setmetatable=set_meta,
                    os=Table(clock=lambda: self.clock), tonumber=float, pairs=lambda t: t, ipairs=lambda t: Table(t.seq()))
        base["typeof"] = lambda v: "CFrame" if isinstance(v, CF) else "Vector3" if isinstance(v, V3) else "Instance" if isinstance(v, Inst) else base["type"](v)
        base["Vector3"].update(xAxis=V3(1, 0, 0), zAxis=V3(0, 0, 1))
        base["CFrame"].update(new=T.cf_new, fromMatrix=T.mat, fromAxisAngle=T.about, lookAlong=look_along,
                              fromRotationBetweenVectors=lambda a, b: CF(T.P.between(a.v / np.linalg.norm(a.v), b.v / np.linalg.norm(b.v))),
                              fromOrientation=lambda x, y, z: CF(mini.axis(1, y) @ mini.axis(0, x) @ mini.axis(2, z)),
                              fromEulerAnglesYXZ=lambda x, y, z: CF(mini.axis(1, y) @ mini.axis(0, x) @ mini.axis(2, z)))
        base["math"].update(round=lambda v: math.floor(v + 0.5), ceil=math.ceil, pow=pow, fmod=math.fmod, tanh=math.tanh, log=math.log,
                            lerp=lambda a, b, t: a + (b - a) * t, map=lambda x, a, b, c, d: c + (x - a) * (d - c) / (b - a),
                            noise=lambda *a: 0.45 * math.sin(2.1 * a[0] + 1.3 * sum(a[1:])), random=lambda *a: 0.5)
        config = T.load(os.path.join(ROOT, "src/Shared/ConfigParapet.luau"), glob("ConfigParapet"))
        config = Table(config)
        config["BeforeGap"] = BEFORE
        cache["ConfigParapet"] = config
        for n in "NumberSequence NumberSequenceKeypoint ColorSequence NumberRange Color3 UDim2 RaycastParams RunService".split():
            base[n] = any_
        base["Enum"] = Table(RenderPriority=Table(Camera=Table(Value=200)), CameraType=Table(Custom="Custom"))
        base["table"]["clear"] = lambda t: t.clear()
        return [require(Node(q)) for q in (os.path.join(MODULES, "ParapetPath"), module[:-5], os.path.join(MODULES, "ParapetCamera"))]

    def film(self, dt, root, s):
        """the game camera for this frame: rotation, place, field of view"""
        state = lambda: Table(span=STRETCH, step=s["step"], pose=s["pose"], phase=s["phase"], balance=s["balance"], lean=0, distance=s["d"],
                              height=s["lift"], gust=0, pushing=False, wet=False)
        if self.camera is None:
            behind = CF(None, root.p + root.r @ np.array([0, 3, 11]))
            self.camera = Table(CFrame=mini.look_at(V3(behind.p), V3(root.p)), FieldOfView=70, CameraType="Custom")
            self.shots = self.cameras["new"](self.camera)
            for _ in range(80):  # she has stood here for 4 s: the way in and the opening shot of the stretch are over
                self.shots["update"](self.shots, 0.05, root, state())
        else:
            self.shots["update"](self.shots, dt, root, state())
        c = self.camera["CFrame"]
        return c.r, c.p, float(self.camera["FieldOfView"])

    def frame_at(self, d):
        return self.path["frame"](STRETCH, d)

    def on_path(self, p):
        """world points (n, 3) as: right of the line, above the stone, along the line. The path is sampled every 0.1 studs: close to 0.0001."""
        if self.line is None:
            at = np.arange(0, self.path["length"](STRETCH) + 0.1, 0.1)
            fr = [self.frame_at(d) for d in at]
            self.start = self.path["bounds"](STRETCH)[0].v[2]
            self.line = at, np.array([f.p for f in fr]), np.array([f.r[:, 0] for f in fr])
        d, (at, mid, right) = self.start - p[:, 2], self.line
        x, y, rx = (np.interp(d, at, c) for c in (mid[:, 0], mid[:, 1], right[:, 0]))
        return np.stack([(p[:, 0] - x) * rx, p[:, 1] - y, d], 1)

    def run(self, show, fps):
        out = []
        for i in range(int(show.t * fps + 1e-6) + 1):
            s = show.at(min(i / fps, show.t - 1e-6))
            self.clock = 100 + i / fps
            f = self.frame_at(s["d"])
            root = CF(f.r, f.p + np.array([0, self.up + s["lift"], 0]))
            self.parts["HumanoidRootPart"].p.update(CFrame=root, Position=V3(root.p))
            names = dict(Balance=s["balance"], ParapetStep=s["step"], ParapetPose=s["pose"], ParapetPhase=s["phase"])
            self.model.attr.update(names)
            pose = self.walker["pose"](self.walker, Table(names), root, 1 / fps)
            lost = [j for j in rt.JOINT_ORDER if not isinstance(pose.get(j), CF)]
            extra = [j for j in pose if j not in rt.JOINT_ORDER]
            bad = [j for j, c in pose.items() if isinstance(c, CF) and not (np.isfinite(c.r).all() and np.isfinite(c.p).all() and abs(np.linalg.det(c.r) - 1) < 1e-3)]
            w = {"HumanoidRootPart": rt.CF(root.r, root.p)}
            tf = {}
            for j in rt.JOINT_ORDER:
                a, b = rt.JOINTS[j]
                t = tf[j] = pose.get(j) or CF()
                w[b] = w[a] * rt.CF(None, rt.att(a, j)) * rt.CF(t.r, t.p) * rt.CF(None, -rt.att(b, j))
                self.parts[b].p.update(CFrame=CF(w[b].r, w[b].p), Position=V3(w[b].p))
            out.append(dict(s, w=w, tf=tf, lost=lost, extra=extra, bad=bad, camera=self.film(1 / fps, root, s)))
        return out


# ---------------------------------------------------------------- numbers
YZX, ZXY = [1, 2, 0], [2, 0, 1]


SHELL = np.array([(x, y, z) for x in np.linspace(-1, 1, 7) for y in np.linspace(-1, 1, 9) for z in np.linspace(-1, 1, 7) if 1 in (abs(x), abs(y), abs(z))])


def deep(a, ha, b, hb):
    """how deep two boxes are in each other (0 = apart)"""
    axes = [a.r[:, i] for i in range(3)] + [b.r[:, i] for i in range(3)]
    c = (a.r[YZX][:, :, None] * b.r[ZXY][:, None] - a.r[ZXY][:, :, None] * b.r[YZX][:, None]).reshape(3, 9).T  # every edge x every edge
    n = np.linalg.norm(c, axis=1)
    A, d = np.vstack([axes, c[n > 1e-4] / n[n > 1e-4, None]]), b.p - a.p
    return max(0.0, float((np.abs(A @ a.r) @ ha + np.abs(A @ b.r) @ hb - np.abs(A @ d)).min()))


def down(f, side):
    """is this foot meant to stand still?"""
    if f["pose"] == "Leap" or f["pose"] == "Land" and f["phase"] < 0.15:
        return False
    return f["pose"] in ("Set", "Edge", "Land") or side != ("Right" if f["step"] % 2 else "Left")


def measure(g, fr, show):
    m = dict(slide=(0, ""), low=(9, ""), float=(-9, ""), out=(-9, ""), thigh=(0, ""), shin=(0, ""), full=(0, ""), joint=(0, ""), root=(0, ""), knee=(9, ""), ankle=(9, ""), head=(0, ""), chest=(0, ""), many={}, cross=0, straight=0)
    where = lambda f: "%.2f s %s %d" % (f["t"], f["pose"], f["step"])

    def note(k, v, text, sign=1):
        if v * sign > m[k][0] * sign:
            m[k] = (float(v), text)
    for s in SIDES:
        h = g.half[s + "Foot"]
        grid = np.array([(x, -h[1], z) for x in np.linspace(-h[0], h[0], 5) for z in np.linspace(-h[2], h[2], 5)])
        spots = np.array([(0, -h[1], z) for z in (h[2] * 0.9, 0, -h[2] * 0.6, -h[2] * 0.95)])  # heel, middle, ball, toe
        reach = sum(np.linalg.norm(rt.att(s + p, s + a) - rt.att(s + p, s + b)) for p, a, b in (("UpperLeg", "Hip", "Knee"), ("LowerLeg", "Knee", "Ankle")))
        first = None
        for f in fr:
            w, foot = f["w"], f["w"][s + "Foot"]
            sole = g.on_path(foot.p + grid @ foot.r.T)
            stone = (np.abs(sole[:, 0]) <= WIDTH / 2) & np.array([not any(a < z < b for a, b in show.holes) for z in sole[:, 2]])
            if stone.any():
                note("low", sole[stone, 1].min(), s + " " + where(f), -1)
            if down(f, s):
                pts = foot.p + spots @ foot.r.T
                if first is None:
                    first, far = pts, np.zeros(len(spots))
                far = np.maximum(far, np.linalg.norm(pts - first, axis=1))
                note("slide", far.min(), s + " " + where(f))
                note("float", sole[:, 1].min(), s + " " + where(f))
                note("out", np.abs(sole[:, 0]).max() - WIDTH / 2, s + " " + where(f))
            else:
                first = None
            hip = w["LowerTorso"].point(rt.att("LowerTorso", s + "Hip"))
            k = np.linalg.norm(w[s + "LowerLeg"].point(rt.att(s + "LowerLeg", s + "Ankle")) - hip) / reach
            m["straight"] += k > 0.995
            note("full", k, s + " " + where(f))
    legs = ("UpperLeg", "LowerLeg", "Foot")
    for f in fr:
        worst = 0
        for a in legs:
            for b in legs:
                if a == b == "UpperLeg" or np.linalg.norm(f["w"]["Left" + a].p - f["w"]["Right" + b].p) < 2.2:
                    v = deep(f["w"]["Left" + a], g.half["Left" + a], f["w"]["Right" + b], g.half["Right" + b])
                    note("thigh" if "UpperLeg" in (a, b) else "shin", v, "%s-%s %s" % (a, b, where(f)))
                    worst = max(worst, v if "UpperLeg" not in (a, b) else 0)
        m["cross"] += worst > 0.1
        for k, body, arm in (("head", ("Head",), ("UpperArm", "LowerArm", "Hand")), ("chest", ("UpperTorso", "LowerTorso"), ("LowerArm", "Hand"))):
            v, a = max((deep(f["w"][b], g.half[b], f["w"][s + p], g.half[s + p]), s + p) for s in SIDES for p in arm for b in body)
            note(k, v, a + " " + where(f))
            m["many"][k] = m["many"].get(k, 0) + (v > 0.1)
        for k, parts, half in (("knee", ("UpperLeg", "LowerLeg"), 1), ("ankle", ("LowerLeg",), -1)):
            under = 9
            for part in (s + p for s in SIDES for p in parts):
                spots = SHELL if "Upper" in part else SHELL[SHELL[:, 1] * half >= 0]  # the shin has a knee end and an ankle end
                q = g.on_path(f["w"][part].p + spots * g.half[part] @ f["w"][part].r.T)
                q = q[(np.abs(q[:, 0]) <= WIDTH / 2) & np.array([not any(a < z < b for a, b in show.holes) for z in q[:, 2]])]
                if len(q):
                    note(k, q[:, 1].min(), part + " " + where(f), -1)
                    under = min(under, q[:, 1].min())
            m["many"][k] = m["many"].get(k, 0) + (under < -0.05)
        note("root", np.linalg.norm(f["tf"]["Root"].p), "%s %s" % (np.round(f["tf"]["Root"].p, 2), where(f)))
    for a, b in zip(fr, fr[1:]):
        for j in rt.JOINT_ORDER:
            note("joint", T.axis_angle(a["tf"][j].r.T @ b["tf"][j].r)[1] * 57.2958, j + " " + where(b))
    m["frames"] = len(fr)
    m["wrong"] = sorted({"no " + j for f in fr for j in f["lost"]} | {"extra " + str(j) for f in fr for j in f["extra"]} | {"not a rotation: " + j for f in fr for j in f["bad"]})
    return m


LINES = (("slide", "planted foot moves (steadiest spot of the sole)", "%.3f"), ("low", "lowest sole point over the stone", "%+.3f"),
         ("knee", "lowest thigh or knee over the stone", "%+.3f"), ("ankle", "lowest ankle end of a shin over the stone", "%+.3f"),
         ("float", "planted foot off the stone", "%+.3f"), ("out", "planted foot past the edge of the stone", "%+.2f"),
         ("thigh", "legs in each other, with a thigh", "%.2f"), ("shin", "legs in each other, shins and feet", "%.2f"), ("full", "leg length used (1 = straight)", "%.3f"),
         ("head", "arm or hand in the head", "%.2f"), ("chest", "forearm or hand in the chest or hips", "%.2f"),
         ("joint", "fastest joint in one frame, degrees", "%.1f"), ("root", "body moved off the root", "%.2f"))


def job(a):
    case, body, fps, module, draw = a  # draw: None, or the moments to draw (empty = those of the case)
    started = time.time()
    try:
        g = Walk(G.BODIES[body], module)
        show, at = CASES[case]()
        fr = g.run(show, fps)
        scenes = [] if draw is None else [scene(g, show, fr[min(int(round(t * fps)), len(fr) - 1)]) for t in (np.arange(0, show.t, 1 / 30) if draw == "all" else draw or at)]
        return a, measure(g, fr, show), time.time() - started, scenes
    except Exception as e:
        return a, "%s: %s" % (type(e).__name__, e), time.time() - started, []


# ---------------------------------------------------------------- pictures
FONT = {c: bytes.fromhex(h) for c, h in (p.split("=") for p in """0=3E5149453E 1=00427F4000 2=7249494946 3=2141494D33 4=1814127F10 5=2745454539 6=3C4A494931
7=4121110907 8=3649494936 9=464949291E A=7C1211127C B=7F49494936 C=3E41414122 D=7F4141413E E=7F49494941 F=7F09090901 G=3E41415173 H=7F0808087F I=00417F4100
J=2040413F01 K=7F08142241 L=7F40404040 M=7F021C027F N=7F0408107F O=3E4141413E P=7F09090906 Q=3E4151215E R=7F09192946 S=2649494932 T=03017F0103 U=3F4040403F
V=1F2040201F W=3F4038403F X=6314081463 Y=0304780403 Z=6159494D43 .=0000606000 -=0808080808 +=08083E0808 :=0000140000 /=2010080402""".split())}
SKY, TEXT = np.array([0.80, 0.84, 0.88]), (0.1, 0.12, 0.16)
COLOR = {"Head": (0.93, 0.76, 0.62), "UpperTorso": (0.45, 0.48, 0.55), "LowerTorso": (0.33, 0.35, 0.42)}
for _s, _c in (("Right", ((0.90, 0.47, 0.30), (0.96, 0.62, 0.42), (0.99, 0.82, 0.62))), ("Left", ((0.25, 0.50, 0.82), (0.42, 0.65, 0.92), (0.66, 0.84, 0.99)))):
    for _i, _n in enumerate(("Upper", "Lower")):
        COLOR[_s + _n + "Leg"] = COLOR[_s + _n + "Arm"] = _c[_i]
    COLOR[_s + "Hand"] = COLOR[_s + "Foot"] = _c[2]
SUN = np.array([0.55, 0.78, -0.30]) / np.linalg.norm([0.55, 0.78, -0.30])  # from the front right
VIEWS = (("FRONT", 0.72, 0.16), ("SIDE", 1.5708, 0.02), ("BEHIND", 3.14159, 0.22), ("GAME", 0, 0))  # turn round the figure (its right side), height


def write(img, x, y, text, size=2, color=TEXT):
    for c in text.upper():
        for i, bits in enumerate(FONT.get(c, b"\0" * 5)):
            for j in range(8):
                if bits >> j & 1:
                    img[y + j * size:y + (j + 1) * size, x + i * size:x + (i + 1) * size] = color
        x += 6 * size
    return x


def save(path, img):
    a = (np.clip(img, 0, 1) * 255 + 0.5).astype(np.uint8)
    h, w, _ = a.shape
    raw = np.hstack([np.zeros((h, 1), np.uint8), a.reshape(h, w * 3)]).tobytes()
    chunk = lambda k, d: struct.pack(">I", len(d)) + k + d + struct.pack(">I", zlib.crc32(k + d))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b""))


def figure(g, f):
    """boxes: rotation, centre, half size, colour"""
    out = [(f["w"][n].r, f["w"][n].p, h, np.array(COLOR[n])) for n, h in g.half.items()]

    def extra(part, at, half, color):
        w = f["w"][part]
        out.append((w.r, w.point(np.array(at)), np.array(half), np.array(color)))
    h = g.half["Head"]
    for x in (-0.42, 0.42):
        extra("Head", (x * h[0], 0.12 * h[1], -h[2]), (0.09 * h[0], 0.16 * h[1], 0.03), (0.08, 0.08, 0.1))
    extra("Head", (0, -0.45 * h[1], -h[2]), (0.3 * h[0], 0.05 * h[1], 0.02), (0.45, 0.15, 0.15))
    extra("Head", (0, 0.72 * h[1], 0.06), (h[0] * 1.03, 0.34 * h[1], h[2] * 1.03), (0.3, 0.2, 0.14))
    for s in SIDES:
        c = np.array(COLOR[s + "Foot"])
        h = g.half[s + "Foot"]
        extra(s + "Foot", (0, 0.004, -h[2] * 0.7), (h[0] * 1.02, h[1] * 0.92, h[2] * 0.33), c * 0.5)  # the toes
        h = g.half[s + "Hand"]
        extra(s + "Hand", (0, 0, -h[2] - 0.09), (0.14, h[1] * 0.9, 0.09), c * 0.75)  # the thumb
    return out


def stones(g, show, d, back=9, ahead=13):
    out, z = [], d - back
    z = math.floor(z / 2) * 2
    long = g.path["length"](STRETCH)
    while z < min(d + ahead, long):
        a, b = max(z, 0.0), min(z + 1.92, long)
        for lo, hi in show.holes:
            if a < hi and b > lo:
                a, b = (hi, b) if b > hi else (a, lo)
        if b - a > 0.05:
            p, q = g.frame_at(a), g.frame_at(b)
            mid, way = (p.p + q.p) / 2, q.p - p.p
            r = mini.look_at(V3(0, 0, 0), V3(way)).r
            out.append((r, mid - r[:, 1] * 0.7, np.array([WIDTH / 2, 0.7, np.linalg.norm(way) / 2]), np.array([0.62, 0.60, 0.57])))
        z += 2
    return out


def slab(p, d, h):
    """rays into a box, one axis at a time (p, d, h: 3 items each, in the box's own axes): distance and the axis that is hit"""
    t0, t1, ax = -np.inf, np.inf, 0
    for i in range(3):
        inv = 1 / d[i]
        mid, half = -p[i] * inv, np.abs(h[i] * inv)
        near = mid - half
        ax = np.where(near > t0, np.int8(i), ax)
        t0, t1 = np.maximum(t0, near), np.minimum(t1, mid + half)
    return np.where((t0 <= t1) & (t0 > 1e-3), t0, np.inf), ax


def picture(boxes, casters, axes, eye, tall, res, over=2):
    """axes: right, up and back of the camera; tall: height of the view one stud ahead"""
    F, tiny = np.float32, 1e-7  # tiny: no ray is exactly along a side
    W, H = res[0] * over, res[1] * over
    (x, y, z), scale = axes, tall / H
    px, py = ((np.arange(W) + 0.5 - W / 2) * scale).astype(F), ((H / 2 - np.arange(H) - 0.5) * scale).astype(F)
    dist, who, side = np.full((H, W), np.inf, F), np.full((H, W), -1, np.int16), np.zeros((H, W), np.int8)
    for n, (r, c, h, _) in enumerate(boxes):
        k = c + np.array([[i, j, l] for i in (-1, 1) for j in (-1, 1) for l in (-1, 1)]) * h @ r.T - eye
        depth = -k @ z
        if depth.max() <= 0.1:
            continue
        x0, x1, y0, y1 = 0, W, 0, H
        if depth.min() > 0.1:  # else it is partly behind the camera: look everywhere
            u, v = k @ x / depth / scale + W / 2, H / 2 - k @ y / depth / scale
            x0, x1, y0, y1 = max(int(u.min()) - 1, 0), min(int(u.max()) + 2, W), max(int(v.min()) - 1, 0), min(int(v.max()) + 2, H)
        if x0 >= x1 or y0 >= y1:
            continue
        rx, ry, rz = x @ r, y @ r, z @ r
        d = [px[x0:x1] * F(rx[i]) + (py[y0:y1, None] * F(ry[i]) - F(rz[i] + tiny)) for i in range(3)]
        t, ax = slab([F(q) for q in (eye - c) @ r], d, [F(q) for q in h])
        win = t < dist[y0:y1, x0:x1]
        for whole, part in ((dist, t), (side, ax), (who, np.int16(n))):
            np.copyto(whole[y0:y1, x0:x1], part, where=win)
    img = np.empty((H, W, 3), F)
    img[:] = SKY
    for n in np.unique(who[who >= 0]):  # shade only what is seen
        r, c, h, color = boxes[n]
        iy, ix = np.nonzero(who == n)
        far, ax = dist[iy, ix], side[iy, ix]
        pts = eye - c + np.multiply.outer(px[ix] * far, x) + np.multiply.outer(py[iy] * far, y) - np.multiply.outer(far, z)
        local = pts @ r
        gap = h - np.abs(local)
        lo, hi = np.minimum(gap[:, 0], gap[:, 1]), np.maximum(gap[:, 0], gap[:, 1])
        edge = np.maximum(lo, np.minimum(hi, gap[:, 2])) < 0.022  # the middle one of the three
        face = ax * 2 + (local[np.arange(len(ax)), ax] > 0)
        normals = np.array([r[:, i] * q for i in range(3) for q in (-1, 1)])
        lit = np.maximum(normals @ SUN, 0)[face]
        rest = np.nonzero(lit > 0)[0]
        world = pts + c + normals[face] * 0.01
        for br, bc, bh, _ in casters:
            if len(rest):
                off = world[rest] - bc
                along = off @ SUN
                near = np.nonzero((off * off).sum(1) - along * along < bh @ bh)[0]
                if len(near):
                    p, d = off[near] @ br, SUN @ br + tiny
                    t, _ = slab(p.T, d, bh)
                    lit[rest[near[np.isfinite(t)]]] = 0
                    rest = rest[lit[rest] > 0]
        soft = (0.40 + 0.12 * normals[:, 1] + 0.16 * (normals @ z))[face]
        img[iy, ix] = np.multiply.outer((soft + 0.62 * lit) * np.where(edge, 0.55, 1.0), color)
    return img.reshape(res[1], over, res[0], over, 3).mean((1, 3))


def stands(g):
    """the checkpoint stands at both ends of the stretch"""
    return [(np.eye(3), p["topCenter"].v - np.array([0, 3, 0]), p["size"].v / 2, np.array([0.55, 0.54, 0.53])) for p in g.ends[STRETCH - 1:STRETCH + 1]]


def scene(g, show, f):
    """all a picture needs, without Luau functions, so that it can go to another process"""
    root = f["w"]["HumanoidRootPart"]
    focus = root.p - np.array([0, 0.45 + (0.35 * f["lift"] if f["pose"] == "Leap" else 0), 0])
    return dict({k: f[k] for k in ("t", "step", "pose", "phase", "balance")}, body=figure(g, f), stones=stones(g, show, f["d"]), turn=root.r, focus=focus,
                camera=f["camera"], world=stones(g, show, f["d"], 14, 40) + stands(g))


def cell(a):
    f, view, tall, res, head = a
    name, turn, high = VIEWS[view]
    if name == "GAME":  # the field of view is the height of the picture, as in Roblox
        r, eye, fov = f["camera"]
        img = picture(f["body"] + f["world"], f["body"][:15], r.T, eye, 2 * math.tan(math.radians(fov) / 2), res)
        name += " %.0f DEG" % fov
    else:  # a long lens from far away, so sizes stay true
        z = f["turn"] @ np.array([math.sin(turn) * math.cos(high), math.sin(high), -math.cos(turn) * math.cos(high)])
        x = np.cross([0, 1, 0], z)
        x /= np.linalg.norm(x)
        img = picture(f["body"] + f["stones"], f["body"][:15], (x, np.cross(z, x), z), f["focus"] + z * 26, tall / 26, res)
    write(img, 8, res[1] - 22, name, 2)
    if not head:
        return img
    top = np.ones((96, res[0], 3))
    write(top, 8, 6, "%s %.2f" % (f["pose"], f["phase"]), 4)
    write(top, 8, 46, "%.2fS STEP %d BALANCE %+.2f" % (f["t"], f["step"], f["balance"]))
    x0, x1, y = 8, res[0] - 8, 72
    mid, half = (x0 + x1) // 2, (x1 - x0) // 2
    top[y:y + 12, x0:x1] = (0.84, 0.86, 0.88)
    for v in (-0.65, -0.45, 0.45, 0.65):
        top[y:y + 12, mid + int(v * half)] = (0.45, 0.45, 0.45)
    at = mid + int(f["balance"] * (half - 4))
    top[y - 3:y + 15, at - 4:at + 5] = (0.85, 0.15, 0.12) if abs(f["balance"]) > 0.65 else (0.1, 0.45, 0.2)
    return np.vstack([top, img])


def sheet(pool, name, scenes, tall, res, out):
    """starts the pictures; the function it returns waits for them and writes the file"""
    jobs = [[pool.submit(cell, (f, v, tall, res if v < 3 else (res[0], res[0] * 9 // 16), v == 0)) for v in range(4)] for f in scenes]

    def finish():
        cols = [np.pad(np.vstack([j.result() for j in c]), ((2, 8), (2, 2), (0, 0)), constant_values=1.0) for c in jobs]
        rows = [cols[i:i + 6] for i in range(0, len(cols), 6)]
        blank = [np.ones_like(cols[0])]
        path = os.path.join(out, name + ".png")
        save(path, np.vstack([np.hstack(r + blank * (len(rows[0]) - len(r))) for r in rows]))
        return path
    return finish


def clip_frames(a):
    """small pictures from the game camera for the moving picture"""
    scenes = a
    out = []
    for f in scenes:
        img = cell((f, 3, 0, (480, 270), True))
        out.append((np.clip(img, 0, 1) * 255 + 0.5).astype(np.uint8))
    return np.array(out)


def colors(sample):
    """255 colours or fewer that fit these pixels (median cut), and a table from 5 bits per channel to the nearest one"""
    key, n = np.unique((sample.reshape(-1, 3) >> 3).astype(np.int32) @ (1024, 32, 1), return_counts=True)
    rgb = np.stack([key >> 10, key >> 5 & 31, key & 31], 1) * 8.0 + 4
    boxes = [np.arange(len(key))]
    while len(boxes) < 255:
        wide = [np.ptp(rgb[b], axis=0).max() * n[b].sum() ** 0.35 if len(b) > 1 else 0 for b in boxes]
        i = int(np.argmax(wide))
        if wide[i] <= 0:
            break
        b = boxes.pop(i)
        b = b[np.argsort(rgb[b][:, np.ptp(rgb[b], axis=0).argmax()])]
        cut = min(max(int(np.searchsorted(np.cumsum(n[b]), n[b].sum() / 2)), 1), len(b) - 1)
        boxes += [b[:cut], b[cut:]]
    pal = np.array([np.average(rgb[b], axis=0, weights=n[b]) for b in boxes])
    every = np.stack(np.meshgrid(*[np.arange(32) * 8.0 + 4] * 3, indexing="ij"), -1).reshape(-1, 3)
    near = np.concatenate([((e[:, None] - pal) ** 2).sum(-1).argmin(1) for e in np.array_split(every, 32)])
    return np.vstack([pal, np.zeros((256 - len(pal), 3))]).astype(np.uint8), near.astype(np.uint8)


def squeeze(a):
    """GIF picture data (LZW) of some frames"""
    frames, near = a
    out = []
    for img in frames:
        data = near[(img >> 3).astype(np.int32) @ (1024, 32, 1)].tobytes()
        table, size, top = {(-1, c): c for c in range(256)}, 9, 258
        bits, held, buf, word = 256, 9, bytearray(), -1
        for c in data:
            k = table.get((word, c))
            if k is not None:
                word = k
                continue
            bits |= word << held
            held += size
            if top < 4096:
                table[(word, c)] = top
                top += 1
                if top > 1 << size and size < 12:
                    size += 1
            else:
                bits |= 256 << held
                held += size
                table, size, top = {(-1, x): x for x in range(256)}, 9, 258
            while held >= 8:
                buf.append(bits & 255)
                bits >>= 8
                held -= 8
            word = c
        bits |= word << held
        held += size
        if top == 1 << size and size < 12:  # the reader has one more entry by now
            size += 1
        bits |= 257 << held
        held += size
        while held > 0:
            buf.append(bits & 255)
            bits >>= 8
            held -= 8
        out.append(b"\x08" + b"".join(bytes([len(buf[i:i + 255])]) + buf[i:i + 255] for i in range(0, len(buf), 255)) + b"\0")
    return out


def clip(pool, name, scenes, out):
    """starts a GIF in real time (30 pictures a second); the function it returns waits for it"""
    jobs = [pool.submit(clip_frames, scenes[i:i + 12]) for i in range(0, len(scenes), 12)]

    def finish():
        parts = [j.result() for j in jobs]
        pal, near = colors(np.concatenate([q[::6] for q in parts]))
        packed = [x for q in pool.map(squeeze, [(q, near) for q in parts]) for x in q]
        h, w = parts[0].shape[1:3]
        path = os.path.join(out, name + ".gif")
        os.makedirs(out, exist_ok=True)
        with open(path, "wb") as fh:
            fh.write(b"GIF89a" + struct.pack("<HHBBB", w, h, 0xF7, 0, 0) + pal.tobytes() + b"\x21\xff\x0bNETSCAPE2.0\x03\x01\0\0\0")
            for i, q in enumerate(packed):  # 3, 3 and 4 hundredths: 30 a second
                fh.write(b"\x21\xf9\x04\x04" + struct.pack("<H", 60 if i == len(packed) - 1 else 4 if i % 3 == 2 else 3) + b"\0\0,"
                         + struct.pack("<HHHHB", 0, 0, w, h, 0) + q)
            fh.write(b";")
        return path
    return finish


def main():
    p = argparse.ArgumentParser()
    real = os.path.join(MODULES, "ParapetPoses.luau")
    p.add_argument("--case", nargs="+", default=list(CASES), choices=list(CASES))
    p.add_argument("--body", nargs="+", default=list(G.BODIES), choices=list(G.BODIES))
    p.add_argument("--fps", nargs="+", type=int, default=[60, 30])
    p.add_argument("--module", default=real if os.path.exists(real) else os.path.join(HERE, "parapet_standin.luau"))
    p.add_argument("--out", default=os.path.join(ROOT, "art", "mocap", "captures", "t076"))
    p.add_argument("--at", nargs="+", type=float)
    p.add_argument("--sheet-body", default="normal", choices=list(G.BODIES))
    p.add_argument("--no-sheets", action="store_true")
    p.add_argument("--clips", action="store_true", help="also a moving picture (GIF, real time) per case")
    a = p.parse_args()
    module = os.path.abspath(a.module)
    print("module: %s" % module + ("  (STAND-IN, not the real poses)" if "standin" in module else ""))
    failed, sheets = False, []
    wanted = [(c, b, f) for c in a.case for b in a.body for f in a.fps]
    if not a.no_sheets:
        wanted = [(c, a.sheet_body, 60) for c in a.case] + [w for w in wanted if w[1:] != (a.sheet_body, 60)]
    with ProcessPoolExecutor(max_workers=min(9, max(1, (os.cpu_count() or 2) - 3))) as pool:
        runs = {w: pool.submit(job, (*w, module, (a.at or []) if not a.no_sheets and w[1:] == (a.sheet_body, 60) else None)) for w in wanted}
        for c in [] if a.no_sheets else a.case:
            scenes = runs[(c, a.sheet_body, 60)].result()[3]
            if scenes:
                name = "%s_%s%s" % (c, a.sheet_body.replace(" ", "_"), "_closeup" if a.at else "")
                sheets.append(sheet(pool, name, scenes, 9.4 if c == "jump" else 7.4, (900, 900) if a.at else (540, 540), a.out))
        if a.clips:
            films = {c: pool.submit(job, (c, a.sheet_body, 60, module, "all")) for c in a.case}
            for c, film in films.items():
                if film.result()[3]:
                    sheets.append(clip(pool, "%s_%s" % (c, a.sheet_body.replace(" ", "_")), film.result()[3], a.out))
        worst = {}
        for c, b, f in sorted(runs, key=lambda w: (list(CASES).index(w[0]), list(G.BODIES).index(w[1]), -w[2])):
            m, took = runs[(c, b, f)].result()[1:3]
            print("== %s, %s, %d fps" % (c, b, f), end="")
            if isinstance(m, str):
                print(": ERROR " + (m if m != failed else "the same"))
                failed = m
                continue
            print(" (%d frames, %.0f s)%s" % (m["frames"], took, "  WRONG: " + ", ".join(m["wrong"]) if m["wrong"] else ""))
            failed = failed or bool(m["wrong"])
            for k, text, form in LINES:
                more = "  (past %s in %d frames)" % ("-0.05" if k in ("knee", "ankle") else "0.1", m["many"][k]) if k in m["many"] else "  (over 0.1 in %d frames)" % m["cross"] if k == "shin" else "  (over 0.995 in %d leg frames)" % m["straight"] if k == "full" else ""
                print("    %-48s %8s  %s%s" % (text, form % m[k][0], m[k][1], more))
                sign = -1 if k in ("low", "knee", "ankle") else 1
                if k not in worst or m[k][0] * sign > worst[k][0] * sign:
                    worst[k] = (m[k][0], "%s, %s, %d fps: %s" % (c, b, f, m[k][1]))
        if worst:
            print("== worst of all")
            for k, text, form in LINES:
                print("    %-48s %8s  %s" % (text, form % worst[k][0], worst[k][1]))
        for finish in sheets:
            print("sheet", finish(), flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())

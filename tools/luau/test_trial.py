"""Plays the bonding trials offline: the real TrialService, ConfigQuest, TrialController and the press rules of CombatService,
with stand-ins for Roblox and a bot as the player. Finds crashes, unfair rules and wrong messages; shows nothing about looks.

python -I tools/luau/test_trial.py [seeds] [dragon ...] [mode ...]   (start one per dragon and mode to go faster)
"""
import collections
import math
import os
import re
import sys
import threading

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True
import mini
from mini import CF, V3, Inst, Run, Table, cf_new, truth, np

class Any:
    """Anything the test does not look at: every field and every call gives another one."""
    def get(self, k): return self
    def set(self, k, v): pass
    def __call__(self, *a): return self
    def __init__(self, n=""): pass


mini.CLASSES.update(WedgePart=("BasePart",), Highlight=(), Model=())
threading.stack_size(64 * 1024 * 1024)
sys.setrecursionlimit(20000)


# ---- syntax and statements mini.py does not know
class Parser(mini.Parser):
    def stat(self):
        if self.cur() == "repeat":
            self.i += 1
            b = self.block("until")
            self.need("until")
            return ("while", ("const", True), b + [(0, ("if", [(self.expr(), [(0, ("break",))])], []))])
        return super().stat()


def load(path, glob, src=None):
    src = src or open(os.path.join(ROOT, path), encoding="utf-8").read()
    src = re.sub(r"`[^`\n]*`", '"text"', src)
    src = re.sub(r"\\u\{(\w+)\}", lambda m: chr(int(m[1], 16)), src)
    p = Parser(src, path)
    run = Run(path, glob)
    try:
        run.block(p.block("<eof>"), mini.Env())
    except mini.Return as r:
        return r.args[0][0] if r.args[0] else None
    except Exception as e:
        raise RuntimeError("%s:%d: %s" % (path, run.line, e)) from e


# ---- coroutines on threads, one running at a time
class Killed(BaseException):
    pass


class Co:
    now = None

    def __init__(self, f):
        self.f, self.go, self.back, self.status, self.kill = f, threading.Semaphore(0), threading.Semaphore(0), "suspended", False
        self.err = None
        self.t = threading.Thread(target=self.main, daemon=True)
        self.started = False

    def main(self):
        self.go.acquire()
        try:
            if not self.kill:
                self.f()
        except Killed:
            pass
        except BaseException as e:
            self.err = e
        self.status = "dead"
        self.back.release()

    def resume(self):
        if self.status == "dead":
            return (False, "dead")
        if not self.started:
            self.started = True
            self.t.start()
        before, Co.now = Co.now, self
        self.status = "running"
        self.go.release()
        self.back.acquire()
        Co.now = before
        return (False, self.err) if self.err else (True,)

    def close(self):
        if self.started and self.status == "suspended":
            self.kill = True
            self.go.release()
            self.back.acquire()
        self.status = "dead"


def co_yield(*_):
    me = Co.now
    me.status = "suspended"
    me.back.release()
    me.go.acquire()
    if me.kill:
        raise Killed()
    return ()


class Part(Inst):
    alive = 0

    def __init__(self, cls):
        super().__init__(cls)
        self.p.update(Position=V3(0, 0, 0), CFrame=CF(), Transparency=0, Text="")
        self.gone = False

    def set(self, k, v):
        if self.gone and k == "Parent":
            raise RuntimeError("Parent of a destroyed instance is locked")
        if k == "Parent" and v is not None and not hasattr(v, "kids"):
            v = None
        super().set(k, v)
        if k == "CFrame":
            self.p["Position"] = V3(v.p)

    def m_Destroy(self, *_):
        if self.gone:
            return
        self.set("Parent", None)
        self.gone = True
        for k in list(self.kids):
            k.m_Destroy()

    def m_GetPivot(self): return self.p["CFrame"]
    def m_PivotTo(self, cf): self.set("CFrame", cf); self.p["PrimaryPart"] and self.p["PrimaryPart"].set("CFrame", cf)
    def m_WaitForChild(self, n): return self.m_FindFirstChild(n) or Any(n)
    def m_GetAttributeChangedSignal(self, n): return Signal(self.watch.setdefault(n, [])) if hasattr(self, "watch") else Signal([])

    def m_SetAttribute(self, n, v):
        old = self.attr.get(n)
        self.attr[n] = v
        if old != v and hasattr(self, "watch"):
            for f in self.watch.get(n, []):
                f()


class Signal:
    def __init__(self, fs): self.fs = fs
    def get(self, k): return self.fs.append


class CF3(CF):
    pass


def look(a, b, *_):
    back = (a.v - b.v) / np.linalg.norm(a.v - b.v)
    x = np.cross([0, 1, 0], back)
    x = x / np.linalg.norm(x)
    return CF(np.stack([x, np.cross(back, x), back], 1), a.v)


base_get = CF.get
CF.get = lambda s, k: {"LookVector": lambda: V3(-s.r[:, 2])}[k]() if k == "LookVector" else base_get(s, k)
CF.__sub__ = lambda s, o: CF(s.r, s.p - o.v)
v_get = V3.get


def vget(s, k):
    if k == "Dot": return lambda o: float(s.v @ o.v)
    if k == "Cross": return lambda o: V3(np.cross(s.v, o.v))
    if k == "Lerp": return lambda o, t: V3(s.v + (o.v - s.v) * t)
    return v_get(s, k)


V3.get = vget
V3.__eq__ = lambda s, o: isinstance(o, V3) and bool((s.v == o.v).all())


def tab(**k): return Table(k)
def arr(xs): return Table(enumerate(xs, 1))


class Game:
    """One player, one dragon, one attempt."""

    def __init__(self, index, seed, bot):
        self.t, self.rng, self.later, self.log = 100.0, np.random.default_rng(seed), [], []
        self.index, self.bot, self.render = index, bot, []
        self.client_marks = 0
        g = self.g = self.globals()
        shared = lambda n, **k: load("src/Shared/%s.luau" % n, g, **k)
        self.C = shared("ConfigQuest")
        self.dragons = shared("ConfigDragon")
        self.modules.update(ConfigQuest=self.C, ConfigDragon=self.dragons, Net=tab(get=lambda n: tab(FireAllClients=lambda q, kind, *a: self.fx.append((self.t, kind))), FX=tab(Hit="Hit", Dodge="Dodge", Parry="Parry")))
        self.lags = {}
        self.fx, self.rootmoves, self.strikes = [], [], []
        self.combat()
        self.player = Part("Player")
        self.player.watch = {}
        self.char, self.root = Part("Model"), Part("Part")
        self.root.p.update(Name="HumanoidRootPart", Parent=self.char)
        self.char.kids.append(self.root)
        self.player.p["Character"] = self.char
        self.world = tab(getMarker=self.marker, whenReady=lambda: None)
        self.modules.update(WorldService=self.world, DragonService=tab(spawnWild=self.spawn, giveDragon=lambda *a: None))
        self.Trial = load("src/Server/Services/TrialService.luau", g)
        self.Trial["Start"](self.Trial)
        self.pos = np.array([0.0, 0.0, 0.0])

    def marker(self, name):
        return CF(None, [0, 0, 0]) if name == "WoodsEntrance" else CF(None, [40 * int(name[-1]), 0, 0])

    def spawn(self, id_, spot):
        d, r = Part("Model"), Part("Part")
        d.p["PrimaryPart"] = r
        self.bodies.append(r)
        r.set("Parent", d)  # without a parent the game thinks the dragon is gone and skips its lunge, slashes and fireballs
        d.set("Parent", self.workspace)
        d.m_PivotTo(spot)
        return d

    def combat(self):
        src = open(os.path.join(ROOT, "src/Server/Services/CombatService.luau"), encoding="utf-8").read()
        def cut(a): i = src.index(a); return src[i:src.index("\nend\n", i) + 5]
        code = "local CombatService = {}\n" + cut("local function recordTrialDefense") + "".join(
            cut("function CombatService." + n + "(") for n in ("armTrialSwipe", "trialPress", "avoidTrialSwipe")) + "CombatService.press = recordTrialDefense\nreturn CombatService"
        self.ent = Table(swipe=None)
        self.g.update(_entities=self, now=lambda: self.t, current=lambda e: True, QuestConfig=self.C)
        self.modules["CombatService"] = self.Combat = load("CombatService (press rules)", self.g, src=code)

    def get(self, k): return self.ent  # _entities[model]

    def delay(self, s, f, *a): self.later.append((self.t + s, len(self.later) + self.rng.random(), f, a))

    def spawn_task(self, f, *a):
        co = Co(lambda: f(*a))
        def step():
            r = co.resume()
            if r[0] is False: raise co.err
            if co.status == "suspended": self.later.append((self.t + 0.03, self.rng.random(), step, ()))
        step()

    def globals(self):
        s = self
        self.modules, self.labels, self.bodies = {}, [], []
        self.workspace = Part("Workspace")
        self.workspace.m_GetServerTimeNow = lambda: s.t + 5000
        self.workspace.m_Raycast = lambda o, d, p=None: tab(Position=V3(o.v[0], 0, o.v[2]), Normal=V3(0, 1, 0))
        class Path:
            def __init__(p, n="", up=None): p.n, p.up = n, up
            def get(p, k):
                if k in ("WaitForChild", "FindFirstChild"): return lambda n: Path(n)
                return Path(k)
        class Tw:
            def get(p, k): return lambda o, info, goal: tab(Play=lambda self_: [s.rootmoves.append(s.t) if o in s.bodies else None] + [o.set(a, b) for a, b in goal.items()])
        class Remote(Part):
            def m_FireAllClients(r, *a): s.event(*a)
            def m_FireClient(r, _, *a): s.event(*a)
        services = {"HttpService": tab(JSONEncode=lambda self_, t: s.labels.append([v for _, v in t.seq()]) or "[]"), "RunService": tab(IsStudio=lambda x: True, RenderStepped=Signal(self.render)),
                    "TweenService": Tw(), "Debris": tab(AddItem=lambda *a: None), "CollectionService": tab(GetTagged=lambda *a: Table()),
                    "Players": Pl(self), "ReplicatedStorage": RS(self, Path), "Workspace": self.workspace}
        vec = tab(new=lambda *a: V3(*(list(a) + [0, 0, 0])[:3]), zero=V3(0, 0, 0), one=V3(1, 1, 1), xAxis=V3(1, 0, 0), yAxis=V3(0, 1, 0), zAxis=V3(0, 0, 1))
        rot = lambda x, y, z: CF(mini.axis(0, x) @ mini.axis(1, y) @ mini.axis(2, z))
        rng = lambda *_: tab(NextNumber=lambda q, a=0, b=1: a + (b - a) * float(s.rng.random()), NextInteger=lambda q, a, b: int(s.rng.integers(a, b + 1)))
        def remove(t, i=None):
            n = sum(1 for _ in t.seq()); i = i or n
            v = t.get(i)
            for k in range(i, n): t[k] = t[k + 1]
            t.pop(n, None); return v
        def insert(t, *a):
            n = sum(1 for _ in t.seq())
            if len(a) == 1: t[n + 1] = a[0]; return ()
            for k in range(n, a[0] - 1, -1): t[k + 1] = t[k]
            t[a[0]] = a[1]; return ()
        def require(p):
            n = p.n
            if n not in s.modules: raise RuntimeError("require " + n)
            return s.modules[n]
        m = tab(huge=math.inf, pi=math.pi, abs=abs, sin=math.sin, cos=math.cos, rad=math.radians, floor=math.floor, random=lambda *a: 0.5,
                max=max, min=min, clamp=lambda x, a, b: max(a, min(b, x)))
        return {"game": tab(GetService=lambda self_, n: services[n]), "workspace": self.workspace, "Vector3": vec, "math": m,
                "CFrame": tab(new=lambda *a: CF(None, a if len(a) == 3 else a[0].v if a else None), lookAt=look, Angles=rot, identity=CF(),
                              fromMatrix=lambda p, x, y, z: CF(np.stack([x.v, y.v, z.v], 1), p.v)),
                "Color3": tab(fromRGB=lambda *a: list(a), new=lambda *a: list(a)), "Enum": Any("Enum"), "UDim2": Any("U"), "UDim": Any("U"), "Vector2": Any("U"),
                "NumberSequence": Any("N"), "TweenInfo": tab(new=lambda *a: a), "RaycastParams": tab(new=lambda: Table()),
                "Instance": tab(new=lambda c: Remote(c) if c == "RemoteEvent" else Part(c)), "Random": tab(new=rng),
                "os": tab(clock=lambda: s.t), "typeof": self.typeof, "type": self.typeof, "require": require, "warn": lambda *a: s.log.append(("warn",) + a),
                "coroutine": tab(create=Co, resume=lambda c: c.resume(), status=lambda c: c.status, close=lambda c: c.close(), **{"yield": co_yield}),
                "task": tab(delay=lambda t, f, *a: s.delay(t, f, *a), spawn=lambda f, *a: s.spawn_task(f, *a), wait=lambda *a: co_yield()),
                "table": tab(find=lambda t, v, i=1: next((n for n, x in t.seq() if n >= i and x == v), None), insert=insert, remove=remove, freeze=lambda t: t, clone=lambda t: Table(t)), "tostring": str, "tonumber": float,
                "string": tab(sub=lambda s, i, j: s[i-1:j], format=lambda f, *a: f % a), "script": Path("script")}

    @staticmethod
    def typeof(v):
        return "nil" if v is None else "boolean" if isinstance(v, bool) else "number" if isinstance(v, (int, float)) else "string" if isinstance(v, str) else "table" if isinstance(v, dict) else "Instance"

    def check_timing(self):
        """Every blow is decided at most SwipeDelay + one quest tick after the claw lands, before the next attack starts,
        and nothing of an old strike moves the dragon while the next one winds up."""
        late, frame = self.C["SwipeDelay"], 1 / 60 + 1e-6
        real = [s for s in self.strikes if s[3] is None]
        for start, hit, window, _, hold in real:
            nexts = [s[0] for s in self.strikes if s[0] > start]
            end = min(nexts + [hit + 9])
            got = [(t, k) for t, k in self.fx if hit - frame <= t <= min(end, hit + 0.6)]
            if got: self.lags.setdefault("miss" if got[0][1] == "Hit" else "good", []).append(got[0][0] - hit)
            if hit > self.t - 0.5: continue
            assert end >= hit + late - frame, ("next attack before this one was decided", start, hit, end)
            lunge = min(0.18, (hit - start) * 0.3)
            stray = [t - start for t in self.rootmoves if start + frame < t < hit - lunge - frame]
            if hold:
                release = hit - window - self.C["Rhythm"]["HoldAt"]
                stray = [dt for dt in stray if abs(start + dt - release) > frame]
            assert not stray, ("an old strike moved the dragon", start, hit, stray)
        for k, v in self.lags.items(): assert max(v) <= late + 0.08 + 2 * frame, (k, max(v))

    # ---- what the client gets
    def event(self, owner, kind, data=None):
        if kind == "Strike": self.strikes.append([self.t, data["at"] - 5000, data["window"], None, data["hold"]])
        if kind == "Stop": self.strikes[-1][3] = self.t
        self.bot.event(self, kind, data)
        if hasattr(self, "client"):
            before = len(self.log)
            self.client(owner, kind, data)
            if kind == "Strike" and owner == self.player:
                shown = [e for e in self.log[before:] if e[0] == "danger"]
                heard = [e for e in self.log[before:] if e[0] == "sound" and e[2] == "Danger"]
                assert len(shown) == len(heard) == int(data["dash"])
                if shown:
                    assert shown[0][1] is data["attacker"] and abs(self.t + 5000 + shown[0][2] - data["at"]) < 1e-6

    def start_client(self):
        noop = lambda *a: None
        self.ring_until, self.words = 0, None
        def ring(_, c):
            self.ring_until = c["at"] - 5000 + 0.6
            self.log.append(("ring", self.t, c["kind"]))
        def verdict(_, o, txt=None):
            self.ring_until = self.t + 0.7
            self.log.append(("ringresult", self.t, o, txt))
        timing = open(os.path.join(ROOT, "src/Shared/Modules/TimingRing.luau"), encoding="utf8").read()
        body = timing[timing.index("function TimingRing.share"):timing.index("local function circle")]
        share = load("TimingRing.share", dict(self.g, R=self.C["Rhythm"], TimingRing=Table()), body+"return TimingRing.share")
        self.modules["TimingRing"] = tab(share=share, new=lambda g: tab(show=ring, hide=lambda r: setattr(self, "ring_until", 0), result=verdict))
        def words(card, icon, text):
            assert len(text.split()) <= 6, text
            self.log.append(("card", self.t, text))
        self.modules["UISkin"] = tab(trialRow=lambda g: tab(show=noop, set=noop), taskCard=lambda g: tab(show=words, hide=noop),
                                      placeCue=lambda label, g: setattr(self, "words", label))
        self.modules["SoundController"] = tab(play=lambda n, src=None: self.log.append(("sound", self.t, n)))
        self.modules["ConfigUI"] = tab(Colors=tab(Outline=0), Danger=tab(Color=[235, 25, 65]))
        self.modules["DangerSign"] = tab(show=lambda model, left: self.log.append(("danger", model, left)),
                                         hide=lambda model: self.log.append(("hidden", model)))
        ctl = load("src/Client/Controllers/TrialController.luau", self.g)
        ctl["Start"](ctl)

    # ---- time
    def attr(self, n): return self.player.attr.get(n)

    def tick(self, dt=1 / 60):
        self.t += dt
        due = [x for x in self.later if x[0] <= self.t]
        self.later = [x for x in self.later if x[0] > self.t]
        for x in sorted(due, key=lambda x: x[:2]): x[2](*x[3])
        self.root.set("CFrame", CF(None, self.pos + [0, 3, 0]))
        for f in list(self.render): f(dt)
        if hasattr(self, "client") and self.words.p.get("Visible") is True:
            assert self.t >= self.ring_until, "words over the ring: %s" % self.words.p["Text"]

    def play(self, limit=300, bond=False):
        T = self.Trial
        near = V3(0, 0, 0)
        T["step"](self.player, self.char, near)
        self.player.attr["TrialChoosing"] = True
        T["input"](self.player, "Pick", self.index, near)
        self.center = np.array([40.0 * self.index, 0, 0])
        self.pos = self.center + [0, 0, -8.0]
        start, nxt, out = self.t, 0, None
        while self.t - start < limit:
            self.tick()
            self.bot.move(self)
            if self.t >= nxt:
                nxt = self.t + 0.08
                out = T["step"](self.player, self.char, V3(self.pos + [0, 3, 0]))
                bad = [x for x in self.log if x[0] == "warn"]
                if bad: raise RuntimeError(bad[0])
                if self.attr("TrialWarning"): T["input"](self.player, "Ready", None, V3(self.pos)); self.began = self.t
                if self.attr("BondReady") and not out:
                    if not bond: out = "Passed"
                    elif not hasattr(self, "holding"):
                        self.holding = True
                        T["input"](self.player, "BeginBond", None, V3(self.pos))
                if out: break
        hearts = self.attr("TrialHearts")
        self.check_timing()
        T["clear"](self.player)
        left = [k.p["Name"] for k in self.workspace.kids if k.p["Name"] in ("TrialMark", "Beam")]
        self.tick(); self.tick()
        assert not left or hasattr(self, "client"), left
        assert not [k for k in self.workspace.kids if k.p["Name"] in ("TrialMark", "Beam")], "marks left behind"
        return out or "TIMEOUT", hearts, self.t - self.began


class Pl:
    def __init__(self, s): self.s = s
    def get(self, k): return self.s.player if k == "LocalPlayer" else lambda *a: Table({1: self.s.player})


class RS:
    def __init__(self, s, path): self.s, self.path, self.kids = s, path, []
    def get(self, k):
        s = self.s
        if k == "WaitForChild":
            return lambda n: tab(OnClientEvent=Signal2(s)) if n == "TrialShow" else self.path(n)
        return None


class Signal2:
    def __init__(self, s): self.s = s
    def get(self, k): return lambda f: setattr(self.s, "client", f)


class Bot:
    """Late by `react` seconds to everything, presses `aim` seconds before the hit, walks 16 studs/s."""

    def __init__(self, react=0.3, aim=0.2, mode="good", skill=1.0, seed=0):
        self.react, self.aim, self.mode, self.skill = react, aim, mode, skill
        self.r = np.random.default_rng(seed + 999)
        self.strike = self.fires = self.goal = None
        self.fires, self.cue, self.cue_at, self.order, self.lit, self.results = [], None, 0, [], "", []
        self.again, self.lessons, self.practising = 0, [], False
        self.last = self.nextmash = 0
        self.seen = collections.Counter()

    def event(self, g, kind, d):
        if kind == "Strike":
            self.strike = dict(d, hit=d["at"] - 5000, dash=d["dash"])
            self.strike["press"] = self.strike["hit"] - self.aim + (float(self.r.normal(0, 0.1 / self.skill)) if self.mode != "late" else 0)
        elif kind == "Stop": self.strike = None
        elif kind == "Fire": self.fires.append((g.t + self.react, d["at"] - 5000 + g.C["FireDelay"], [p.v for _, p in d["points"].seq()]))
        elif kind == "Result": self.results.append((g.t, d["result"], d.get("text"), bool(g.attr("TrialPractice"))))

    def check_stones(self, g, stones, text):
        """Done stones stay green with a number, a stone that comes again does not, a wrong one is red with an X."""
        green = [k.p["Color"] == [90, 255, 140] for k in stones]
        for k, t, on in zip(stones, text, green):
            assert (k.p["Color"] == [255, 50, 40]) == (t == "X") and (not on or t.isdigit()), t
        if g.attr("TrialCue") != "Walk": self.last = 0
        if g.attr("TrialCue") != "Walk" or "X" in text or not (any(green) or self.last): return
        step = max([int(t) for t, on in zip(text, green) if on] + [0])
        step = self.last = max(step, self.last)  # the newest stone may be dark: it comes again
        for i in set(self.order[:step]):
            away = np.linalg.norm((g.pos - stones[i].p["Position"].v)[[0, 2]]) > 6
            again = i in self.order[step:]
            if away: assert green[i] != again, ("stone", i, "after step", step, self.order, text)
            self.seen["again" if again else "done"] += away

    def walk(self, g, to):
        d = (to - g.pos) * [1, 0, 1]
        n = np.linalg.norm(d)
        if n > 0.05: g.pos = g.pos + d / n * min(n, 16 / 60)

    def move(self, g):
        cue = g.attr("TrialCue")
        practising = g.attr("TrialPractice") is True
        if practising and not self.practising: self.again = 0
        if cue == "Again" and self.cue != "Again":
            assert practising
            self.again += 1
        if self.practising and not practising: self.lessons.append(self.again)
        self.practising = practising
        if cue != self.cue: self.cue, self.cue_at = cue, g.t
        # "learn" does everything wrong in practice until it was told to try again
        clumsy = self.mode == "learn" and practising and self.again == 0
        if self.mode == "idle": return
        if self.mode == "mash":
            if g.t >= self.nextmash:
                self.nextmash = g.t + 0.35
                g.Combat["press"](g.ent, g.t, False)
            return
        s = self.strike
        if s and g.t >= s["press"]:
            dash = s["dash"] if self.mode != "wrong" and not clumsy else not s["dash"]
            g.Combat["press"](g.ent, g.t + 0.04, dash)
            self.strike = None
        if clumsy and cue == "Freeze":
            self.walk(g, g.pos + np.array([5.0, 0, 0]))
            return
        if clumsy and cue == "Run": return
        beams = [k for k in g.workspace.kids if k.p["Name"] == "Beam"]
        self.fires = [f for f in self.fires if f[1] > g.t - 0.1]
        R = g.C["FireRadius"] + 1
        burning = [p for f in self.fires if f[0] <= g.t for p in f[2]]
        inside = any(np.linalg.norm((g.pos - p)[[0, 2]]) < R for p in burning)
        free = lambda q: all(np.linalg.norm((q - p)[[0, 2]]) >= R for p in burning) and np.linalg.norm(q - g.center) < 24
        target = None
        if cue in ("Go", "Stir", "Freeze"):
            moving = cue == "Go" if g.t - self.cue_at > self.react else cue != "Go"
            scales = [k for k in g.workspace.kids if k.p["ClassName"] == "Part" and k.p["Transparency"] == 0 and k.p.get("Color") == [90, 255, 140] and k.p["Name"] == "Part"]
            if moving and scales: target = min((k.p["Position"].v for k in scales), key=lambda q: np.linalg.norm(q - g.pos))
        elif beams:
            stones = [k for k in g.workspace.kids if any(x.p["ClassName"] == "BillboardGui" for x in k.kids)]
            text = [k.kids[0].kids[0].p["Text"] for k in stones]
            if cue == "Watch":
                now = "".join(text)
                if now == "1" and self.lit != "1": self.order = []
                if now and now != self.lit: self.order.append(text.index(now))
                self.lit = now
            elif cue == "Walk" and self.order:
                done = g.attr("TrialDone") if not g.attr("TrialPractice") else sum(1 for _ in [t for t in text if t])
                n = max([int(t) for t in text if t.isdigit()] + [getattr(self, "n", 0) if not getattr(self, "fresh", True) else 0])
                self.fresh, self.n = False, n
                if n < len(self.order): target = stones[self.order[n]].p["Position"].v
                if self.mode == "wrong" or clumsy: target = stones[(self.order[0] + 1) % 5].p["Position"].v
            if cue != "Walk": self.fresh = True
            self.check_stones(g, stones, text)
        elif g.t > 0 and not burning and np.linalg.norm(g.pos - g.center) > 12:
            target = g.center + (g.pos - g.center) * 0.5
        if inside:
            best = [q for d in (4, 7, 10, 14, 18) for a in np.linspace(0, 2 * math.pi, 24, endpoint=False) for q in [g.pos + d * np.array([math.cos(a), 0, math.sin(a)])] if free(q)]
            if best: target = min(best, key=lambda q: np.linalg.norm(q - g.pos))
        elif target is not None and burning:
            d = target - g.pos
            if not free(g.pos + d / max(np.linalg.norm(d), 1e-6)): target = None
        if target is not None: self.walk(g, target)


def one(index, seed, client=False, **bot):
    b = Bot(seed=seed, **bot)
    g = Game(index, seed, b)
    if client: g.start_client()
    return g, b, g.play()


def main():
    seeds = int(sys.argv[1]) if len(sys.argv) > 1 else 3
    names, modes = ["Brown", "Green", "Navy", "Red", "White", "Black"], ("good", "late", "learn", "idle", "mash", "wrong")
    picked, only = [a for a in sys.argv[2:] if a in names], [a for a in sys.argv[2:] if a in modes]
    for i, name in enumerate(names, 1):
        if picked and name not in picked:
            continue
        for mode in only or modes:
            n = seeds if mode == "good" else 1
            runs = [one(i, s, client=s == 0 and mode in ("good", "learn", "idle"), mode=mode, aim=-0.12 if mode == "late" else 0.2) for s in range(n)]
            for g, b, r in runs:
                level = ["Easy", "Easy", "Medium", "Medium", "Hard", "Very hard"][i - 1]
                assert "%s / %s" % (name, level) in g.labels[-1], g.labels[-1]
                entries = 2 if name not in ("Brown", "Green") else 1
                assert all(x <= 2 * entries for x in b.lessons), b.lessons
                if mode == "late": assert r[0] == "Passed", r  # presses 0.12 s after zero, 0.04 s on the way
                if mode == "learn": assert r[0] == "Passed" and b.lessons and set(b.lessons) == {1}, (r, b.lessons)
            seen = sum((r[1].seen for r in runs), collections.Counter())
            res = collections.Counter(r[2][0] for r in runs)
            lost = collections.Counter(x[2] for r in runs for x in r[1].results if x[1] != "Good" and not x[3])
            prac = collections.Counter(x[1] for r in runs for x in r[1].results if x[3])
            if seen: print("       stones seen from outside: %d times green and done, %d times dark because they come again" % (seen["done"], seen["again"]))
            print("%-6s %-5s %s  hearts %s  %3.0f s  try again %s  practice %s  misses %s  lag %s" % (name, mode, dict(res), [r[2][1] for r in runs], np.mean([r[2][2] for r in runs]), [r[1].lessons for r in runs], dict(prac), dict(lost), {k: "%.2f-%.2f" % (min(v), max(v)) for k, v in sorted(collections.ChainMap(*[r[0].lags for r in runs]).items())}), flush=True)


def guarded():
    try:
        main()
    except BaseException:
        import traceback
        traceback.print_exc()
        sys.stdout.flush()
        os._exit(1)


if __name__ == "__main__":
    t = threading.Thread(target=guarded)
    t.start()
    t.join()

"""T-084. Flies the real DragonRig (with DragonFlight, DragonGround, LandingPath, ConfigDragon) without Studio or Blender.

    python tools/luau/test_dragon_motion.py [--model x.glb] [--only beat,land,Roar,scene,...] [--size Brown|Black] [--jobs 6]
Measures every clip, wild and ridden, the scene and the acts at 60 and 30 frames a second: head against chest, fastest joint,
lowest place, wing against rider, stretched skin (judged on finished models only), sliding feet; and that missing bones and the old skeleton still work.
Without --model it makes the 48-bone stand-in from the 3D Artist's V2 Red. Exit code 1 if a check fails.

    from test_dragon_motion import Dragon, frames   # tools/blender/dragon_film.py does
A Dragon is a .glb with its bones, sized and turned as in the game. frames() moves it through a clip:
wild = LandingPath, ridden = the server's flight rules (DragonService.step) with a level root.
Roblox axes everywhere: x right, y up, head at -z, studs.
"""
import json
import math
import os
import struct
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)
import mini  # noqa: E402

SHARED = os.path.join(REPO, "src", "Shared")
FILES = {n: os.path.join(SHARED, "Modules", n + ".luau") for n in ("DragonRig", "DragonActs", "DragonPoses", "DragonFlight", "DragonGround", "LandingPath", "LandingShots")}
FILES["ConfigDragon"] = os.path.join(SHARED, "ConfigDragon.luau")
MODELS = os.path.join(REPO, "..", "wingbound--artist-3d", "art", "models", "dragons")
CLIPS = ("glide", "beat", "climb", "bank", "dive", "land")
CLOCK = 1000.0  # the server's time at take-off


def turn_of(q):
    return mini.cf_new(0, 0, 0, *q).r


HIPS_LOW = 1.0  # the underside of the sitting rider's hips below the root (rider.py)
HIPS = HIPS_LOW + 0.1  # what ConfigDragon.SeatHeight adds to the saddle

SEAT_V4 = {"Black": (41.7, 15.0)}  # rider height and forward at the base of the neck, studs: measured on the model


class Dragon:
    def __init__(self, path, rig, service, config, like=""):
        raw = open(path, "rb").read()
        size = struct.unpack("<I", raw[12:16])[0]
        j, blob = json.loads(raw[20:20 + size]), raw[28 + size:]
        nodes, skin = j["nodes"], j["skins"][0]
        up = {c: i for i, n in enumerate(nodes) for c in n.get("children", [])}

        def view(i):
            a = j["accessors"][i]
            v = j["bufferViews"][a["bufferView"]]
            kind = {5126: np.float32, 5121: np.uint8, 5123: np.uint16, 5125: np.uint32}[a["componentType"]]
            wide = {"SCALAR": 1, "VEC3": 3, "VEC4": 4}[a["type"]]
            return np.frombuffer(blob, kind, a["count"] * wide, v.get("byteOffset", 0) + a.get("byteOffset", 0)).reshape(-1, wide)

        def world(i):
            n = nodes[i]
            here = mini.CF(turn_of(n.get("rotation", [0, 0, 0, 1])), n.get("translation", [0, 0, 0]))
            return world(up[i]) * here if i in up else here
        dragons = {d["id"]: d["size"] for _, d in config["Dragons"].seq()}
        self.id = next((n for n in dragons if n in os.path.basename(path)), "Red")
        self.size = dragons[like or self.id]
        seat = (config["SeatHeight"][self.id] - HIPS) * self.size / dragons[self.id] + HIPS  # the rider does not grow
        ahead = config["SeatForward"]
        self.scale = config["ModelScale"] * self.size  # as DragonRig.buildFromModel
        if "V4" in os.path.basename(path):  # these files are in studs already
            self.scale = 1.0
            seat, ahead = SEAT_V4[self.id]
        about = np.diag([-1.0, 1, -1])  # the files look to +z
        self.rig, self.config = rig, config
        self.model, self.root = mini.Inst("Model"), mini.Inst("Part")
        self.root.set("Parent", self.model)
        self.root.set("CFrame", mini.CF())
        self.model.set("PrimaryPart", self.root)
        self.model.attr.update(HasDragonBones=True, DragonPose=self.id, DragonScale=self.size, RiderHeight=seat, RiderForward=ahead)
        self.model.set("Parent", service)
        self.names, self.bone, self.rest, self.up = [], {}, {}, {}
        for i in skin["joints"]:
            n = nodes[i]["name"]
            w = world(i)
            self.rest[n] = mini.CF(about @ w.r, about @ w.p * self.scale)
            b = mini.Inst("Bone")
            b.set("Name", n)
            b.set("WorldCFrame", self.rest[n])
            b.set("Parent", self.root)
            self.names.append(n)
            self.bone[n] = b
            self.up[n] = nodes[up[i]]["name"] if i in up else None
        self.order = []
        while len(self.order) < len(self.names):
            self.order += [n for n in self.names if n not in self.order and (self.up[n] not in self.rest or self.up[n] in self.order)]
        self.offset = {n: self.rest[self.up[n]].get("Inverse")() * self.rest[n] if self.up[n] in self.rest else self.rest[n] for n in self.names}
        # left and right by where a joint is, as DragonRig does: name in the game -> name in the file
        self.own = {}
        for n in self.names:
            side = "L" if self.rest[n].p[0] < 0 else "R"
            self.own[n[:4] + side + n[5:] if n.startswith(("Wing", "Leg")) else n] = n
        points, tris, joints, weights, part = [], [], [], [], []
        total = 0
        for k, p in enumerate(j["meshes"][0]["primitives"]):
            at = p["attributes"]
            q = view(at["POSITION"]) @ about.T * self.scale
            points.append(q)
            tris.append(view(p["indices"]).reshape(-1, 3).astype(int) + total)
            joints.append(view(at["JOINTS_0"]).astype(int))
            weights.append(view(at["WEIGHTS_0"]).astype(float))
            part += [k] * len(tris[-1])
            total += len(q)
        self.points, self.tris, self.part = np.concatenate(points), np.concatenate(tris), np.array(part)
        self.joints, self.weights = np.concatenate(joints), np.concatenate(weights)
        self.weights /= self.weights.sum(1, keepdims=True)
        wings = np.array([n.startswith("Wing") for n in self.names])
        self.wing = (self.weights * wings[self.joints]).sum(1)  # how much of a point hangs on a wing
        if not self.part.any():  # one mesh for everything: the wing skin is what hangs on a wing
            self.part = (self.wing[self.tris].min(1) > 0.8).astype(int)
        self.whole = "Chest" in self.rest and "Hips" in self.rest

    def pose(self, time, airborne, cframe, drive=None):
        self.model.set("Airborne", airborne)
        self.model.attr["Airborne"] = airborne
        self.root.set("CFrame", cframe)
        self.rig["pose"](self.model, time, airborne, drive)

    def places(self):
        """Every joint now, measured from the root."""
        now = {}
        for n in self.order:
            base = now[self.up[n]] * self.offset[n] if self.up[n] in now else self.offset[n]
            now[n] = base * self.bone[n].p["Transform"]
        return now

    def skin(self, now=None):
        """Every point of the mesh now, measured from the root."""
        now = now or self.places()
        r = np.array([now[n].r @ self.rest[n].r.T for n in self.names])
        p = np.array([now[n].p for n in self.names]) - np.einsum("nij,nj->ni", r, np.array([self.rest[n].p for n in self.names]))
        out = np.zeros_like(self.points)
        for k in range(4):
            i = self.joints[:, k]
            out += self.weights[:, k, None] * (np.einsum("nij,nj->ni", r[i], self.points) + p[i])
        return out

    def seat(self):
        return self.rig["seat"](self.model)

    def saddle(self):
        """Places on the skin under the seated rider's hips, at rest: [(triangle's points, their shares)]."""
        t, found = self.points[self.tris], []
        a, b, c = t[:, 0], t[:, 1], t[:, 2]
        whole = (b[:, 2] - c[:, 2]) * (a[:, 0] - c[:, 0]) + (c[:, 0] - b[:, 0]) * (a[:, 2] - c[:, 2])
        whole = np.where(np.abs(whole) < 1e-9, np.inf, whole)
        for x in (-0.3, 0.0, 0.3):
            for z in (-0.3, 0.0, 0.3):
                x0, z0 = x + 0.011, z - self.config["SeatForward"]
                u = ((b[:, 2] - c[:, 2]) * (x0 - c[:, 0]) + (c[:, 0] - b[:, 0]) * (z0 - c[:, 2])) / whole
                v = ((c[:, 2] - a[:, 2]) * (x0 - c[:, 0]) + (a[:, 0] - c[:, 0]) * (z0 - c[:, 2])) / whole
                hit = np.where((u >= 0) & (v >= 0) & (u + v <= 1) & np.isfinite(whole) & (self.part[:] == 0))[0]
                q = hit[(u[hit] * a[hit, 1] + v[hit] * b[hit, 1] + (1 - u[hit] - v[hit]) * c[hit, 1]).argmax()]
                found.append((self.tris[q], np.array([u[q], v[q], 1 - u[q] - v[q]])))
        return found

    def sits(self, skin, saddle):
        """How far the rider's hips are above the saddle now (below 0: in it), and how far off sideways or lengthways."""
        seat = self.seat()
        q = (np.array([share @ skin[t] for t, share in saddle]) - seat.p) @ seat.r
        return -HIPS_LOW - float(np.median(q[:, 1])), float(np.hypot(q[:, 0].mean() - 0.011, q[:, 2].mean()))


def load(path):
    """path may end in @Brown: the same shape at the size of that dragon (its rider height grows with it)."""
    path, _, like = path.partition("@")
    if like[:1].isdigit():
        return load_giant(path, float(like))
    require, service = mini.world(FILES)
    d = Dragon(path, require("DragonRig"), service, require("ConfigDragon"), like)
    d.path, d.flight, d.ground = require("LandingPath"), require("DragonFlight"), require("DragonGround")
    d.shots = require("LandingShots")
    return d


def load_giant(path, size):
    """The dragon at a giant's size, with the test copies of tools/luau/giants.py and today's path enlarged."""
    import giants
    name = next((n for n in ("Brown", "Green", "Navy", "Red", "White", "Black") if n in os.path.basename(path)), "Red")
    made, grow, slow = giants.files(FILES, name, size)
    require, service = mini.world(made)
    d = Dragon(path, require("DragonRig"), service, require("ConfigDragon"))
    small, _ = mini.world(FILES)
    way = small("LandingPath")

    def large(cf):
        return mini.CF(cf.r, cf.p * grow)
    d.path = {"sky": lambda home, t: large(way["sky"](home, t / slow)),
              "dive": lambda home, goal, began, left: large(way["dive"](home, goal, began / slow, left / slow))}
    d.flight, d.ground, d.grow, d.slow = require("DragonFlight"), require("DragonGround"), grow, slow
    return d


class Ride:
    """DragonService.step over flat open ground at height 0: speed, turn and climb of a ridden dragon."""

    def __init__(self, c, height):
        self.c, self.pos, self.velocity = c, np.array([0.0, height, 0]), np.array([0.0, 0, -c["Speed"]])
        self.yaw, self.climb, self.altitude, self.mode = 0.0, 0.0, height, "Fly"

    def step(self, steer, dt):
        c = self.c
        if self.mode == "Ground":
            return
        if steer[1]:
            self.altitude = self.pos[1] + self.climb / c["ClimbEase"]
        self.velocity = self.velocity + (np.array([steer[0], 0, steer[2]]) * c["Speed"] - self.velocity) * (1 - math.exp(-c["Accel"] * dt))
        if np.linalg.norm(self.velocity) > 1:
            off = wrap(math.atan2(-self.velocity[0], -self.velocity[2]) - self.yaw)
            self.yaw += max(-c["TurnRate"], min(c["TurnRate"], off * c["TurnEase"])) * dt
        goal = 0.0 if self.mode == "Land" else self.altitude
        if self.mode == "Fly" and steer[1]:
            goal = 1e4 if steer[1] > 0 else -1e4  # the clips end before the ceiling and the ground
        left = goal - self.pos[1]
        fastest = c["Climb"] * (abs(steer[1]) if steer[1] else 1)
        wanted = max(-fastest, min(fastest, left * c["ClimbEase"] + (left > 0) * 0.5 - (left < 0) * 0.5))
        self.climb += (wanted - self.climb) * (1 - math.exp(-c["ClimbAccel"] * dt))
        dy = self.climb * dt
        if left == 0 or (dy * left > 0 and abs(dy) >= abs(left)):
            dy, self.climb = left, 0.0
        move = self.velocity * dt + [0, dy, 0]
        far = np.linalg.norm(move)
        if far > c["Speed"] * dt:
            move *= c["Speed"] * dt / far
        self.pos = self.pos + move
        if self.mode == "Land" and self.pos[1] < 0.01:
            self.mode, self.velocity, self.climb = "Ground", np.zeros(3), 0.0

    def left(self):
        """Seconds until the feet touch while it lands: sinks at full speed, then slower and slower (ClimbEase)."""
        if self.mode != "Land":
            return None
        ease, fast = self.c["ClimbEase"], self.c["Climb"]
        slow = (fast - 0.5) / ease  # from this height on the sinking eases out
        return max(0, self.pos[1] - slow) / fast + math.log(1 + ease * min(self.pos[1], slow) / 0.5) / ease

    def cframe(self):
        return mini.CF(mini.axis(1, self.yaw), self.pos)


def wrap(a):
    return (a + math.pi) % (2 * math.pi) - math.pi


LENGTH = {"glide": 3.5, "beat": 3.5, "climb": 3.5, "bank": 3.5, "dive": 3.0, "land": 3.6, "hover": 3.5}
WARM = 2.5  # seconds flown before a clip, so that nothing is fading in


def heading_of(cf):
    return math.atan2(cf.r[0, 2], cf.r[2, 2])


def wild_window(d, clip, home):
    """Where in the wild flight a clip begins: seconds after take-off."""
    land, long = d.config["Landing"], LENGTH[clip]
    if clip == "climb":
        return land["Crouch"] + 0.7
    if clip == "dive":
        return 16.0 + 0.1
    if clip == "land":
        return 16.0 + land["Dive"] - 1.7
    t = np.arange(9.0, 26.0, 0.1)
    cfs = [d.path["sky"](home, float(x)) for x in t]
    height = np.array([cf.p[1] for cf in cfs])
    rolls = np.array([abs(math.asin(cf.r[1, 0])) for cf in cfs])
    n = round(long * 10)
    best = {}
    for i in range(len(t) - n):
        rise = (height[i + n] - height[i]) / long
        score = {"glide": rise, "beat": -rise, "bank": -rolls[i:i + n].mean()}[clip]
        if clip not in best or score < best[clip][0]:
            best[clip] = (score, float(t[i]))
    return best[clip][1]


def scene(d, fps=60, before=0.0):
    """The scene before a trial, from the dive to the end of the roar, as LandingController shows it.
    Yields like frames(); d.view holds the camera (eye, aim, fov, shot), d.player the player's root."""
    dt, attr, land = 1 / fps, d.model.attr, d.config["Landing"]
    for k in ("SkyAt", "SkyHome", "LandAt", "LandCF", "Act", "ActAt", "ActFor"):
        attr.pop(k, None)
    d.pose(CLOCK - 5, False, mini.CF())
    home, goal, began = mini.CF(), mini.CF(mini.axis(1, 1.0)), 16.0
    down = began + land["Dive"]
    d.player, d.touch = goal * mini.V3(0, 3, -17), land["Dive"] + before
    d.rig["gaze"](d.model, None)
    attr.update(SkyAt=CLOCK, SkyHome=home)
    high = d.shots["start"](goal, lambda left: d.path["dive"](home, goal, began, left) if left > 0 else goal)
    while not d.shots["search"](high):
        pass
    camera, last = d.shots["new"](goal, d.player, d.config["TurnHeight"][d.id], d.size, high), None
    d.low = camera["low"].v
    for i in range(-round((before + WARM) * fps), round((land["Dive"] + land["Settle"]) * fps)):
        t = began + i * dt
        left = down - t
        if i >= 0:
            attr.update(LandAt=CLOCK + down, LandCF=goal)
            if left > 0.6 - land["RoarAt"]:
                attr.update(Act="Land", ActAt=CLOCK + down, ActFor=land["LegsOut"])
            else:
                attr.update(Act="Roar", ActAt=CLOCK + down + land["RoarAt"], ActFor=0.6)
            d.rig["gaze"](d.model, d.player + mini.V3(0, 1.5, 0))
        cf = d.path["sky"](home, t) if i < 0 else d.path["dive"](home, goal, began, left) if left > 0 else goal
        d.pose(CLOCK + t, left > 0, cf)
        if i >= -round(before * fps):
            d.view = d.shots["view"](camera, left, cf, dt)
            yield i * dt + before, cf, left > 0, (cf.p[1] - last) / dt if last is not None else 0.0
        last = cf.p[1]
    d.rig["gaze"](d.model, None)


BEFORE = 0.8  # seconds of standing before the server's take-off in the clip "takeoff"


def takeoff(d, fps=60):
    """A wild dragon leaves its clearing: from BEFORE the server's take-off to 3 s after it. d.view is a held camera low behind
    the player, who stands 19 studs in front; d.touch is the server's take-off (seconds in the clip)."""
    dt, attr = 1 / fps, d.model.attr
    for k in ("SkyAt", "SkyHome", "LandAt", "LandCF", "Act", "ActAt", "ActFor"):
        attr.pop(k, None)
    d.pose(CLOCK - 5, False, mini.CF())
    home, last = mini.CF(), None
    d.touch, d.player = BEFORE, mini.V3(0, 3, -19)
    d.view = {"eye": mini.V3(9, 1.4, -27), "aim": mini.V3(0, 14, 0), "fov": 58}
    d.low = d.view["eye"].v  # the film leaves out trees around this place
    for i in range(-round((BEFORE + 1) * fps), round(3 * fps) + 1):
        t = i * dt
        if i >= 0:
            attr.update(SkyAt=CLOCK, SkyHome=home)
        cf, air = d.path["sky"](home, t), t > d.config["Landing"]["Crouch"]
        d.pose(CLOCK + t, air, cf)
        if i >= -round(BEFORE * fps):
            yield t + BEFORE, cf, air, (cf.p[1] - last) / dt if last is not None else 0.0
        last = cf.p[1]


def giant(d, clip, fps=60):
    """A giant's leap or landing on its own: d.view is a held camera from the side, d.player stands beside it. d.touch as in the others."""
    dt, attr, slow, grow = 1 / fps, d.model.attr, d.slow, d.grow
    for k in ("SkyAt", "SkyHome", "LandAt", "LandCF", "Act", "ActAt", "ActFor"):
        attr.pop(k, None)
    d.pose(CLOCK - 9, False, mini.CF())
    home, last = mini.CF(), None
    crouch, dive = d.config["Landing"]["Crouch"], 7.1 * slow
    d.player, d.low = mini.V3(-6 * grow * 0.8, 3, -4 * grow), np.full(3, 1e4)
    if clip == "takeoff":
        began, end, d.touch = -0.3 * slow, crouch + 1.0 * slow, 0.3 * slow + crouch
        d.view = {"eye": mini.V3(np.array([-31, 2.2, -5]) * grow), "aim": mini.V3(np.array([0, 9.2, -5]) * grow), "fov": 44}
    elif clip == "paw":  # a held paw strike: 1.5 s of moving, 0.6 s held
        began, end, d.touch = -2.6, 2.4, 2.6
        d.player = mini.V3(4, 3, -8 * grow)
        d.view = {"eye": mini.V3(np.array([17, 3, -19]) * grow), "aim": mini.V3(np.array([0, 3.6, -3]) * grow), "fov": 44}
    else:
        began, end, d.touch = -1.1 * slow, 2.2 * slow, 1.1 * slow
        d.view = {"eye": mini.V3(np.array([-27, 2.2, 0]) * grow), "aim": mini.V3(np.array([0, 6.2, 0]) * grow), "fov": 40}
    for i in range(round((began - 1.2 * slow) * fps), round(end * fps) + 1):
        t = i * dt
        if clip == "takeoff":
            if t >= 0:
                attr.update(SkyAt=CLOCK, SkyHome=home)
            cf, air = d.path["sky"](home, t), t > crouch
        elif clip == "paw":
            attr.update(Act="Swipe", ActAt=CLOCK, ActFor=2.1, ActHold=0.6)
            cf, air = home, False
        else:
            attr.update(SkyAt=CLOCK - 60, SkyHome=home, LandAt=CLOCK, LandCF=home, Act="Land", ActAt=CLOCK, ActFor=0.2 * slow)
            cf, air = (d.path["dive"](home, home, 16 * slow, -t) if t < 0 else home), t < 0
        d.pose(CLOCK + t, air, cf)
        if t >= began:
            yield t - began, cf, air, (cf.p[1] - last) / dt if last is not None else 0.0
        last = cf.p[1]


def frames(d, clip, who, fps=60):
    """Flies a clip. Yields for every frame: seconds in the clip, the root's CFrame, airborne, climb speed.
    The rider sits on d.seat(); touch-down of "land" is d.touch (seconds in the clip)."""
    if getattr(d, "grow", 1) > 1 and who == "wild" and clip in ("takeoff", "land", "paw"):
        yield from giant(d, clip, fps)
        return
    if clip == "scene":
        yield from scene(d, fps)
        return
    if clip == "takeoff":
        yield from takeoff(d, fps)
        return
    dt, attr = 1 / fps, d.model.attr
    for k in ("SkyAt", "SkyHome", "LandAt", "LandCF", "Act", "ActAt", "ActFor"):
        attr.pop(k, None)
    d.pose(CLOCK - 5, False, mini.CF())  # the rig learns the resting pose here
    d.touch = None
    long, last = LENGTH[clip], None
    if who == "wild":
        land = d.config["Landing"]
        home, goal, dive = mini.CF(), mini.CF(mini.axis(1, 1.0)), 16.0
        begin = wild_window(d, clip, home)
        attr.update(SkyAt=CLOCK, SkyHome=home)
        down = dive + land["Dive"]
        for i in range(-round(min(WARM, begin) * fps), round(long * fps) + 1):
            t = begin + i * dt
            left = down - t
            if clip in ("dive", "land") and t >= dive:
                attr.update(LandAt=CLOCK + down, LandCF=goal, Act="Land", ActAt=CLOCK + down, ActFor=land["LegsOut"])
                cf, air = (d.path["dive"](home, goal, dive, left) if left > 0 else goal), left > land["LegsOut"]
                d.touch = down - begin
            else:
                cf, air = d.path["sky"](home, t), t > land["Crouch"]
            d.pose(CLOCK + t, air, cf)
            if i >= 0:
                yield i * dt, cf, air, (cf.p[1] - last) / dt if last is not None else 0.0
            last = cf.p[1]
        return
    ride = Ride(d.config, {"land": 26.0, "dive": 200.0}.get(clip, 100.0))
    for i in range(-round(WARM * fps), round(long * fps) + 1):
        t, steer = i * dt, [0.0, 0.0, -1.0]
        if clip == "climb":
            steer[1] = 1.0 if t > -1 else 0.0
        elif clip == "dive":
            steer[1] = -1.0 if t > 0.3 else 0.0
        elif clip == "glide":
            steer[1] = -0.25
        elif clip == "bank" and t > 0.3:
            a = 1.3 * (t - 0.3)
            steer = [-math.sin(a), 0.0, -math.cos(a)]
        elif clip == "hover" or clip == "land":
            steer = [0.0, 0.0, -1.0 if t < (-0.2 if clip == "land" else -1.5) else 0.0]
            if clip == "land" and t >= 0 and ride.mode == "Fly":
                ride.mode = "Land"
        ride.step(steer, dt)
        cf, air = ride.cframe(), ride.mode != "Ground"
        if not air and d.touch is None:
            d.touch = t
        drive = None
        if ride.mode == "Land":  # what the flight controller will pass
            drive = mini.Table(velocity=mini.V3(ride.velocity + [0, ride.climb, 0]), turn=0.0, left=ride.left())
        d.pose(CLOCK + t, air, cf, drive)
        if i >= 0:
            yield t, cf, air, (cf.p[1] - last) / dt if last is not None else 0.0
        last = cf.p[1]


# ---- measuring
ACTS = ("Idle", "Crouch", "Roar", "Breath", "Swipe", "Sweep", "Sleep", "Watch", "Bow")
STRIKES = ("Crouch", "Roar", "Breath", "Swipe", "Sweep")  # they last a tenth of a second: shown, not judged
SEAT = -0.3, 0.3, 0.3  # studs: hips in the saddle, over it, aside of it
JOINT, HEAD, STRETCH, GROUND, RIDER, SLIDE, PUSH = 25.0, 0.5, 2.5, -0.15, 0.0, 0.9, 250.0  # PUSH: studs a second gained per second while it leaps. SLIDE: 0.8 after a ridden landing was accepted by the Lead Animator, 2026-12-28


def acting(d, act, fps):
    """An act on the ground from two seconds before its hit to two after it."""
    d.pose(CLOCK - 5, False, mini.CF())
    if act == "Crouch":
        d.model.attr.update(SkyAt=CLOCK)
    elif act != "Idle":
        d.model.attr.update(Act=act, ActAt=CLOCK, ActFor=1.2)
    for i in range(-2 * fps, round((d.config["Landing"]["Crouch"] - 0.01 if act == "Crouch" else 2) * fps)):
        d.pose(CLOCK + i / fps, False, mini.CF())
        yield i / fps, mini.CF(), False, 0.0


def measure(job):
    path, clip, who, fps, strict = job
    d = load(path)
    grown = d.size / 1.08  # GROUND and SLIDE are Red's: the same pose on a larger dragon goes as much further
    a, b = d.tris[:, [0, 1, 2]].ravel(), d.tris[:, [1, 2, 0]].ravel()
    rest = np.linalg.norm(d.points[a] - d.points[b], axis=1)
    edges = (a < b) & (rest > 0.12)  # tiny edges stretch by a lot and nobody sees it
    a, b, rest = a[edges], b[edges], rest[edges]
    skin_part = np.repeat(d.part, 3)[edges] == 1
    wing = d.wing > 0.8
    saddle, up, off = d.saddle() if who == "ridden" else None, [], 0.0
    fast, last, feet, height = {}, None, None, {"Head": [], "Chest": []}
    low, deep, near, slide, stretch = (9.0, 0), (9.0, 0, None), (9.0, 0), 0.0, {True: (0, 0, None), False: (0, 0, None)}
    middle, speed, push = None, None, (0.0, 0)
    for k, (t, cf, air, climb) in enumerate(acting(d, clip, fps) if who == "act" else frames(d, clip, who, fps)):
        now = d.places()
        turn = {n: bone.p["Transform"].r for n, bone in d.bone.items()}
        if last and not (clip == "scene" and t > d.touch + 1.25):  # then it roars
            for n, r in turn.items():
                w = math.degrees(math.acos(max(-1.0, min(1.0, (np.trace(last[n].T @ r) - 1) / 2))))
                if w > fast.get(n, (0, 0))[0]:
                    fast[n] = (w, t)
        last = turn
        for n in height:
            if n in now:
                height[n].append(now[n].p[1])
        if not air:
            here = {}
            for n in now:
                if n.endswith("_Foot") and not (clip == "takeoff" and n.startswith("LegF")):  # the ball of the foot, not the ankle: the heel may rise
                    ball = d.rest[n].p + [0, 0.12 * d.scale - d.rest[n].p[1], -0.45 * d.scale / 0.626]
                    here[n] = cf * (now[n] * (d.rest[n].get("Inverse")() * mini.V3(ball)))
                    here[n] = here[n].v
            settled = clip == "takeoff" or who != "act" and (d.touch or 0) + 0.35 < t < (d.touch or 0) + 1.25 or clip in ("Idle", "Sleep", "Watch", "Bow")
            if feet and settled:
                slide = max(slide, max((np.linalg.norm(p - feet[n]) * fps for n, p in here.items()), default=0))
            feet = here
        if clip == "takeoff":
            was, middle = middle, (cf.p + cf.r @ (now["Chest"].p + now["Hips"].p) / 2)
            if was is not None:
                before, speed = speed, float(np.linalg.norm(middle - was)) * fps
                if before is not None:
                    push = max(push, ((speed - before) * fps, t - d.touch))
        if k % (fps // (30 if clip == "takeoff" else 10)):
            continue  # the skin ten times a second, in the short leap thirty
        p = d.skin(now)
        long = np.linalg.norm(p[a] - p[b], axis=1) / rest
        for part in (True, False):
            m = np.where(skin_part == part)[0]
            q = m[long[m].argmax()]
            if long[q] > stretch[part][0]:
                stretch[part] = (float(long[q]), t, d.names[d.joints[a[q]][d.weights[a[q]].argmax()]])
        if who == "act" or clip in ("land", "scene", "takeoff"):
            y = float((p[wing] @ cf.r.T + cf.p)[:, 1].min())
            low = min(low, (y, t))
            y = (p @ cf.r.T + cf.p)[:, 1]
            q = int(y.argmin())
            deep = min(deep, (float(y[q]), t, d.names[d.joints[q][d.weights[q].argmax()]]))
        if who == "ridden":
            q = p @ np.eye(3)
            seat = d.seat()
            q = (q[wing] - seat.p) @ seat.r  # measured from the rider: a body 2 wide, 1 deep, 3.2 high
            gap = np.maximum(np.abs(q - [0, 0.4, 0]) - [1, 1.8, 0.5], 0)
            near = min(near, (float(np.linalg.norm(gap, axis=1).min()), t))
            above, aside = d.sits(p, saddle)
            up.append(above)
            off = max(off, aside)
    top = max((v, n) for n, v in fast.items())
    swing = {n: np.ptp(np.array(h) - np.linspace(h[0], h[-1], len(h))) if h else 0 for n, h in height.items()}
    out, bad = [], []

    def note(text, fails=False):
        out.append(text + (" <--" if fails else ""))
        if fails:
            bad.append(text)
    note("fastest %s %.0f deg a frame at %.2f s" % (top[1], top[0][0], top[0][1]), clip not in STRIKES and top[0][0] > JOINT * 30 / fps)
    if clip in ("glide", "beat", "climb", "hover"):
        share = swing["Head"] / swing["Chest"] if swing["Chest"] > 0.05 else 0
        note("head moves %.2f, chest %.2f studs" % (swing["Head"], swing["Chest"]), clip == "beat" and share > HEAD)
    if low[0] < 9:
        note("lowest wing %.2f at %.2f s" % low, low[0] < GROUND * grown)
        note("lowest of all %.2f at %.2f s (%s)" % deep, deep[0] < GROUND * grown)
    if clip == "takeoff":
        note("hardest push %.0f at %.2f s after take-off" % push, push[0] > PUSH * grown)
    if near[0] < 9:
        note("wing to rider %.2f at %.2f s" % near, near[0] <= RIDER)
        note("hips over saddle %.2f to %.2f, aside %.2f" % (min(up), max(up), off), min(up) < SEAT[0] or max(up) > SEAT[1] or off > SEAT[2])
    if feet and slide:
        note("feet slide %.2f studs a second" % slide, slide > SLIDE * grown)
    for part, name in ((True, "wing"), (False, "body")):
        note("%s skin x%.1f (%s, %.2f s)" % (name, stretch[part][0], stretch[part][2], stretch[part][1]), strict and stretch[part][0] > STRETCH)
    return "%-6s %-6s %d  %s" % (clip, who, fps, " | ".join(out)), len(bad)


def missing(path):
    """Bones that are not there must be skipped: the pose still runs."""
    lines = []
    for gone in (("Neck2", "Neck3"), ("Tail5", "Tail6"), ("WingL_Finger3", "WingL_Finger3_Tip"), ("LegFL_Foot",), ("Jaw",)):
        d = load(path)
        for n in gone:
            d.bone[n].set("Parent", None)
        try:
            for i in range(-20, 40):
                d.pose(CLOCK + i / 30, i > 10, mini.CF(None, [0, 0, -i * 1.0]))
            lines.append(("without %-26s runs" % " and ".join(gone), 0))
        except Exception as e:  # noqa: BLE001 any error is the finding
            lines.append(("without %-26s FAILS: %s" % (" and ".join(gone), str(e)[-160:]), 1))
    return lines


def main():
    import argparse
    import subprocess
    import tempfile
    from concurrent.futures import ProcessPoolExecutor
    p = argparse.ArgumentParser()
    p.add_argument("--model")
    p.add_argument("--only")
    p.add_argument("--size", default="", help="Brown = the smallest, Black = the largest: the same shape at that size")
    p.add_argument("--jobs", type=int, default=6)
    o = p.parse_args()
    strict = o.model is not None and "standin" not in os.path.basename(o.model)  # the stand-in's skin is rough: shown, not judged
    with tempfile.TemporaryDirectory() as tmp:
        if not o.model:
            o.model = os.path.join(tmp, "standin_Red.glb")
            subprocess.run([sys.executable, os.path.join(REPO, "tools", "blender", "dragon_standin.py"), os.path.join(MODELS, "WB_DragonV2_Medium_Red.glb"), o.model], check=True, stdout=subprocess.DEVNULL)
        cases = [(c, w) for w in ("wild", "ridden") for c in CLIPS] + [("hover", "ridden"), ("scene", "wild"), ("takeoff", "wild")] + [(c, "act") for c in ACTS]
        if o.only:
            cases = [c for c in cases if c[0] in o.only.split(",")]
        if o.size:
            o.model += "@" + o.size
        bad = 0
        with ProcessPoolExecutor(o.jobs) as pool:
            gaps = None if o.only else pool.submit(missing, o.model)
            for line, n in pool.map(measure, [(o.model, c, w, fps, strict) for c, w in cases for fps in (60, 30)]):
                print(line, flush=True)
                bad += n
            for line, n in gaps.result() if gaps else ():
                print(line)
                bad += n
    print("all passed" if not bad else "%d checks failed (<--)" % bad)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()

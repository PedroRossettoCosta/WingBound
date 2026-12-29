"""T-084. Flies the real DragonRig (with DragonFlight, DragonGround, LandingPath, ConfigDragon) without Studio or Blender.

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
FILES = {n: os.path.join(SHARED, "Modules", n + ".luau") for n in ("DragonRig", "DragonActs", "DragonPoses", "DragonFlight", "DragonGround", "LandingPath")}
FILES["ConfigDragon"] = os.path.join(SHARED, "ConfigDragon.luau")
MODELS = os.path.join(REPO, "..", "wingbound--artist-3d", "art", "models", "dragons")
CLIPS = ("glide", "beat", "climb", "bank", "dive", "land")
CLOCK = 1000.0  # the server's time at take-off


def turn_of(q):
    return mini.cf_new(0, 0, 0, *q).r


class Dragon:
    def __init__(self, path, rig, service, config):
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
        self.size = dragons[self.id]
        self.scale = config["ModelScale"] * self.size  # as DragonRig.buildFromModel
        about = np.diag([-1.0, 1, -1])  # the files look to +z
        self.rig, self.config = rig, config
        self.model, self.root = mini.Inst("Model"), mini.Inst("Part")
        self.root.set("Parent", self.model)
        self.root.set("CFrame", mini.CF())
        self.model.set("PrimaryPart", self.root)
        self.model.attr.update(HasDragonBones=True, DragonPose=self.id, DragonScale=self.size, RiderHeight=config["SeatHeight"][self.id], RiderForward=config["SeatForward"])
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
        self.whole = "Chest" in self.rest and "Hips" in self.rest

    def pose(self, time, airborne, cframe):
        self.model.set("Airborne", airborne)
        self.model.attr["Airborne"] = airborne
        self.root.set("CFrame", cframe)
        self.rig["pose"](self.model, time, airborne)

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


def load(path):
    require, service = mini.world(FILES)
    d = Dragon(path, require("DragonRig"), service, require("ConfigDragon"))
    d.path, d.flight, d.ground = require("LandingPath"), require("DragonFlight"), require("DragonGround")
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


def frames(d, clip, who, fps=60):
    """Flies a clip. Yields for every frame: seconds in the clip, the root's CFrame, airborne, climb speed.
    The rider sits on d.seat(); touch-down of "land" is d.touch (seconds in the clip)."""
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
        d.pose(CLOCK + t, air, cf)
        if i >= 0:
            yield t, cf, air, (cf.p[1] - last) / dt if last is not None else 0.0
        last = cf.p[1]

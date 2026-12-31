"""Quick look at DragonFlight.luau without Blender: the real DragonRig and LandingPath, the dragon drawn as boxes along its bones.

    python tools/luau/preview_flight.py [--clip beat climb ...] [--no-wings] [--out <folder>] [--sheet] [--numbers] [--size 1.08] [--glb <file>]
Writes <clip>.gif (side | three-quarter behind), <clip>_sheet.png = one wing beat in 8 pictures. --numbers prints head against chest,
the fastest joint and the lowest wing. Without --glb the joints are Red V2's, with the new ones placed by hand.
The film with the real skin is tools/blender/dragon_film.py; this one is for tuning.
"""
import argparse
import json
import os
import struct
import sys
from concurrent.futures import ProcessPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_parapet as P  # noqa: E402  the picture and GIF writer
from test_guard import CF, V3, mini, np  # noqa: E402

math = P.math
MOD = P.MODULES
FILES = {n: os.path.join(MOD, n + ".luau") for n in ("DragonRig", "DragonActs", "DragonPoses", "DragonFlight", "DragonGround", "LandingPath")}
FILES["ConfigDragon"] = os.path.join(P.ROOT, "src", "Shared", "ConfigDragon.luau")

# Red, studs in the game (x right, y up, -z forward). Only the right side; the left is its mirror.
MID = {"Body": (0, 3.16, 1.47), "Chest": (0, 3.4, -0.3), "Hips": (0, 3.3, 0.7), "Neck": (0, 3.73, -2.41), "Neck2": (0, 4.65, -2.75), "Neck3": (0, 5.6, -2.9),
       "Head": (0, 6.55, -2.98), "Jaw": (0, 6.22, -3.09), "Tail1": (0, 3.16, 1.47), "Tail2": (0, 2.07, 5.42), "Tail3": (0, 2.13, 7.55),
       "Tail4": (0, 2.79, 9.43), "Tail5": (0, 3.3, 10.4), "Tail6": (0, 3.65, 11.3)}
RIGHT = {"Shoulder": (0.89, 3.54, -0.72), "Forearm": (2.45, 5.75, -0.2), "Outer": (3.66, 8.33, -0.09),
         "Finger1": (3.9, 8.4, -0.1), "Finger1_Tip": (8.2, 9.5, 0.0), "Finger2": (3.9, 8.3, 0), "Finger2_Tip": (7.0, 7.4, 1.9),
         "Finger3": (3.8, 8.2, 0.05), "Finger3_Tip": (5.8, 6.6, 2.2), "Finger4": (3.7, 8.1, 0.1), "Finger4_Tip": (4.4, 6.4, 1.8)}
LEGS = {"LegF": ((1.22, 3.04, -1.53), (1.35, 1.75, -1.2), (1.4, 0.5, -1.7)), "LegB": ((1.1, 3.0, 1.44), (1.25, 1.9, 0.6), (1.25, 0.75, 1.7))}
UP = {"Body": None, "Chest": "Body", "Hips": "Body", "Neck": "Chest", "Neck2": "Neck", "Neck3": "Neck2", "Head": "Neck3", "Jaw": "Head", "Tail1": "Hips"}
UP.update({"Tail%d" % i: "Tail%d" % (i - 1) for i in range(2, 7)})
AT = {k: np.array(v, float) for k, v in MID.items()}
for _s, _m in (("L", -1), ("R", 1)):
    for _n, _v in RIGHT.items():
        AT["Wing%s_%s" % (_s, _n)] = np.array(_v) * (_m, 1, 1)
        UP["Wing%s_%s" % (_s, _n)] = "Chest" if _n == "Shoulder" else "Wing%s_%s" % (_s, {"Forearm": "Shoulder", "Outer": "Forearm"}.get(_n, _n[:-4] if _n.endswith("_Tip") else "Outer"))
    for _n, _p in LEGS.items():
        for _k, _v in zip(("", "_Shin", "_Foot"), _p):
            AT[_n + _s + _k] = np.array(_v) * (_m, 1, 1)
        UP[_n + _s], UP[_n + _s + "_Shin"], UP[_n + _s + "_Foot"] = ("Chest" if _n == "LegF" else "Hips"), _n + _s, _n + _s + "_Shin"
ENDS = {"Head": (0, 6.35, -4.4), "Tail6": (0, 4.1, 12.1), "Finger1_Tip": (12, 8.6, 1.0), "Finger2_Tip": (10.3, 6.2, 3.5), "Finger3_Tip": (7.8, 4.8, 4.2), "Finger4_Tip": (5.1, 4.4, 4.0)}
RED, DARK, SKIN, BONE = (0.72, 0.16, 0.12), (0.45, 0.08, 0.08), (0.85, 0.42, 0.25), (0.93, 0.85, 0.7)


def load_glb(path, size):
    """the joints of a real model instead of the ones above"""
    raw = open(path, "rb").read()
    nodes = json.loads(raw[20:20 + struct.unpack("<I", raw[12:16])[0]])["nodes"]
    up = {c: i for i, n in enumerate(nodes) for c in n.get("children", [])}

    def world(i):
        here = mini.cf_new(*nodes[i].get("translation", [0, 0, 0]), *nodes[i].get("rotation", [0, 0, 0, 1]))
        return world(up[i]) * here if i in up else here
    at = {n["name"]: world(i).p * (-1, 1, -1) * 0.58 * size for i, n in enumerate(nodes)}
    for name in AT:
        own = name
        if name[:3] in ("Win", "Leg"):  # by where it is, as DragonRig does
            kind = 4 if name[0] == "W" else 4
            other = name[:kind] + ("L" if name[kind] == "R" else "R") + name[kind + 1:]
            own = name if name in at and (at[name][0] < 0) == (name[kind] == "L") else other
        if own in at:
            AT[name] = at[own]
        else:
            print("not in the model:", name)


class Dragon:
    def __init__(self, size):
        P.patch()
        self.require, service = mini.world(FILES)
        self.rig, self.path = self.require("DragonRig"), self.require("LandingPath")
        self.size, k = size, size / 1.08
        self.model, root = mini.Inst("Model"), mini.Inst("Part")
        root.set("Parent", self.model)
        root.set("CFrame", CF())
        self.root = root
        self.model.set("PrimaryPart", root)
        self.model.attr.update(HasDragonBones=True, DragonPose="Red", DragonScale=size, RiderHeight=6.6 * k, RiderForward=0.8)
        self.model.set("Parent", service)
        self.at = {n: v * k for n, v in AT.items()}
        self.k, self.bone = k, {}
        for n, v in self.at.items():
            b = mini.Inst("Bone")
            b.set("Name", n)
            b.set("WorldCFrame", CF(None, v))
            b.set("Parent", root)
            self.bone[n] = b
        self.rig["pose"](self.model, 0.0, False)

    def frame(self, t, cf, air, drive=None):
        self.root.set("CFrame", cf)
        self.rig["pose"](self.model, t, air, drive)
        out = {}

        def place(n):
            if n not in out:
                u = UP[n]
                here = CF(None, self.at[n] - (self.at[u] if u else 0))
                out[n] = (place(u) if u else cf) * here * self.bone[n].p["Transform"]
            return out[n]
        for n in self.at:
            place(n)
        turns = {n: self.bone[n].p["Transform"].r for n in self.at}
        return {"root": cf, "w": out, "turn": turns, "seat": cf * self.rig["seat"](self.model)}

    def boxes(self, f, wings):
        out, k = [], self.k

        def bar(name, end, wide, high, color, start=None):
            """from a joint to a place given at rest"""
            w = f["w"][name]
            a = (self.at[name] if start is None else np.array(start) * k)
            b = np.array(end)
            z = a - b
            long = np.linalg.norm(z)
            z = z / long
            x = np.cross([0, 1, 0] if abs(z[1]) < 0.95 else [0, 0, 1], z)
            x /= np.linalg.norm(x)
            r = np.stack([x, np.cross(z, x), z], 1)
            out.append((w.r @ r, w.r @ ((a + b) / 2 - self.at[name]) + w.p, np.array([wide * k, high * k, long / 2 + 0.05]), np.array(color)))
        e = lambda v: np.array(v) * k
        bar("Chest", e((0, 3.3, -2.6)), 1.0, 1.05, RED, (0, 3.25, 0.1))
        bar("Hips", e((0, 3.1, 2.4)), 0.85, 0.85, RED, (0, 3.25, 0.1))
        bar("Neck", self.at["Neck2"], 0.6, 0.65, RED)
        bar("Neck2", self.at["Neck3"], 0.48, 0.5, RED)
        bar("Neck3", self.at["Head"], 0.4, 0.42, RED)
        bar("Head", e((0, 6.5, -4.5)), 0.42, 0.4, DARK, (0, 6.75, -2.6))
        for s in (-1, 1):
            bar("Head", e((s * 0.75, 7.9, -1.5)), 0.1, 0.1, BONE, (s * 0.3, 6.9, -2.7))
        wide = (0.6, 0.42, 0.34, 0.28, 0.22, 0.16)
        for i in range(1, 7):
            end = self.at["Tail%d" % (i + 1)] if i < 6 else e(ENDS["Tail6"])
            bar("Tail%d" % i, end, wide[i - 1], wide[i - 1], RED if i % 2 else DARK)
        for s, m in (("L", -1), ("R", 1)):
            near = 1.0 if m > 0 else 0.7
            for leg, x in (("LegF", 0.3), ("LegB", 0.4)):
                n = leg + s
                bar(n, self.at[n + "_Shin"], x, x, np.array(RED) * near)
                bar(n + "_Shin", self.at[n + "_Foot"], x * 0.65, x * 0.65, np.array(DARK) * near)
                foot = self.at[n + "_Foot"]
                bar(n + "_Foot", (foot[0], 0.12, foot[2] - 0.9 * k), x * 0.8, 0.14, np.array(BONE) * near)
            if wings:
                w = "Wing" + s + "_"
                bar(w + "Shoulder", self.at[w + "Forearm"], 0.26, 0.26, RED)
                bar(w + "Forearm", self.at[w + "Outer"], 0.2, 0.2, DARK)
                for i in range(1, 5):
                    base, tip = w + "Finger%d" % i, w + "Finger%d_Tip" % i
                    c = BONE if i == 1 else SKIN
                    bar(base, self.at[tip], 0.1, 0.1, c)
                    bar(tip, e(np.array(ENDS["Finger%d_Tip" % i]) * (m, 1, 1)), 0.06, 0.06, c)
        r = f["seat"]
        if f["ridden"]:
            out.append((r.r, r.p, np.array([0.5, 1.0, 0.4]), np.array([0.2, 0.35, 0.75])))
        return out


def level(yaw, at):
    return CF(mini.axis(1, yaw), at)


FLAT = {  # ridden: speed, climb, turn of a level root, as functions of the seconds
    "beat": lambda t: (36, 0, 0), "glide": lambda t: (36, 0, 0), "cruise": lambda t: (36, 0, 0), "climb": lambda t: (31, 18, 0), "hover": lambda t: (2, 0, 0),
    "bank": lambda t: (34, 0, 0 if t < 2.5 else 1.1 if t < 5.5 else -1.1), "dive": lambda t: (36, 0, 0) if t < 2.5 else (31, -18, 0),
    "start": lambda t: (36 * (1 - math.exp(-4 * t)), 18 * (1 - math.exp(-8 * t)), 0), "brake": lambda t: (36, 0, 0) if t < 2.5 else (36 * math.exp(-1.6 * (t - 2.5)), 0, 0),
}
SPAN = {"beat": (3, 7), "glide": (3, 7), "start": (0, 3), "cruise": (3, 13), "climb": (2, 7), "hover": (2, 7), "bank": (2, 9), "dive": (2, 7), "brake": (2, 6), "leap": (0.3, 4.5), "sky": (6, 14), "land": (11.5, 19.6)}
BEATING = ("beat",)


def film(name, size, fps=60, step=1):
    d = Dragon(size)
    t0, t1 = SPAN[name]
    frames, at, yaw = [], np.array([0.0, 60, 0]), 0.0
    wild = name in ("leap", "sky", "land")
    if name in BEATING:
        d.require("ConfigDragon")["Fly"]["SailTime"] = 0  # only beats, no sailing
    if name == "glide":
        d.require("ConfigDragon")["Fly"].update(SailTime=1e9, BeatsInRow=0)
    begin, home = 1000.0, CF()
    if wild:
        d.model.attr.update(SkyAt=begin, SkyHome=home, Airborne=True)
    dive, long = 12.0, d.require("ConfigDragon")["Landing"]["Dive"]
    for i in range(0 if not wild else int(max(0, t0 - 6) * fps), int(t1 * fps) + 1):
        t = i / fps
        if wild:
            air = True
            if name == "land" and t >= dive:
                left = dive + long - t
                d.model.attr.update(LandAt=begin + dive + long)
                cf, air = (d.path["dive"](home, home, dive, left) if left > 0 else home), left > 0
            else:
                cf = d.path["sky"](home, t)
            f = d.frame(begin + t, cf, air)
        else:
            v, c, w = FLAT[name](t)
            yaw += w / fps
            at = at + np.array([-math.sin(yaw) * v, c, -math.cos(yaw) * v]) / fps
            f = d.frame(begin + t, level(yaw, at), True)
        f.update(t=t, ridden=not wild)
        if t >= t0 and i % step == 0:
            frames.append(f)
    return d, frames


def look(f, turn, high):
    """axes of a camera that goes with the dragon's direction but stays upright"""
    r = f["root"].r
    yaw = math.atan2(r[0, 2], r[2, 2])
    z = mini.axis(1, yaw) @ np.array([math.sin(turn) * math.cos(high), math.sin(high), math.cos(turn) * math.cos(high)])
    x = np.cross([0, 1, 0], z)
    x /= np.linalg.norm(x)
    return x, np.cross(z, x), z


def draw(a):
    out = []
    for t, boxes, focus, views, marks, res, tall in a:
        row = []
        for label, axes in views:
            eye = focus + axes[2] * 70
            row.append(P.picture(boxes + marks, [], axes, eye, tall / 70, res))
            P.write(row[-1], 6, 6, "%s %.2fS" % (label, t), 2)
        out.append((np.clip(np.hstack(row), 0, 1) * 255 + 0.5).astype(np.uint8))
    return np.array(out)


def scenes(d, frames, wings, res, tall=None):
    out = []
    for f in frames:
        focus = f["root"].p + np.array([0, 3.6 * d.k, 0])
        fwd = look(f, 0, 0)[2]
        marks = []
        for i in range(-3, 4):  # posts every 10 studs in the air, to see the speed and the heave
            s = (focus @ fwd) % 10
            q = focus - fwd * s + fwd * 10 * i + look(f, 0, 0)[0] * -16 * (1 if wings else 0.6)
            marks.append((np.eye(3), q, np.array([0.12, 0.12, 0.12]) * (2 if wings else 1.2), np.array([0.6, 0.66, 0.74])))
        views = [("SIDE", look(f, math.pi / 2, 0.03)), ("BEHIND", look(f, 0.6, 0.32))]
        out.append((f["t"], d.boxes(f, wings), focus, views, marks, res, tall or (26 if wings else 17) * d.k))
    return out


def gif(pool, d, frames, wings, path):
    s = scenes(d, frames, wings, (400, 300))
    parts = list(pool.map(draw, [s[i:i + 10] for i in range(0, len(s), 10)]))
    pal, near = P.colors(np.concatenate([q[::5] for q in parts]))
    packed = [x for q in pool.map(P.squeeze, [(q, near) for q in parts]) for x in q]
    h, w = parts[0].shape[1:3]
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(b"GIF89a" + struct.pack("<HHBBB", w, h, 0xF7, 0, 0) + pal.tobytes() + b"\x21\xff\x0bNETSCAPE2.0\x03\x01\0\0\0")
        for i, q in enumerate(packed):
            fh.write(b"\x21\xf9\x04\x04" + struct.pack("<H", 4 if i % 3 == 2 else 3) + b"\0\0," + struct.pack("<HHHHB", 0, 0, w, h, 0) + q)
        fh.write(b";")
    print("wrote", path)


def sheet(pool, d, frames, wings, path, count=8):
    pick = [frames[round(i * (len(frames) - 1) / (count - 1))] for i in range(count)]
    cells = [q[0] / 255 for q in pool.map(draw, [[s] for s in scenes(d, pick, wings, (360, 270))])]
    os.makedirs(os.path.dirname(path), exist_ok=True)
    P.save(path, np.vstack([np.hstack(cells[i:i + 2]) for i in range(0, count, 2)]))
    print("wrote", path)


def angle(a, b):
    return math.degrees(math.acos(max(-1, min(1, (np.trace(a.T @ b) - 1) / 2))))


def rider_gap(d, fr):
    """studs between the upper arm and forearm of the wing (0.3 thick) and a seated rider: body 2 wide, and with arms hanging 4 wide"""
    out = {}
    for f in fr:
        for w in ("WingL_", "WingR_"):
            j = [f["seat"].r.T @ (f["w"][w + n].p - f["seat"].p) for n in ("Shoulder", "Forearm", "Outer")]
            for a, b, n in ((j[0], j[1], "upper arm"), (j[1], j[2], "forearm")):
                for k in np.linspace(0, 1, 9):
                    p = a + (b - a) * k
                    for wide in (1.0, 2.0):
                        g = float(np.linalg.norm(np.maximum(np.abs(p - (0, 0.65, 0)) - (wide, 2.25, 0.6), 0))) - 0.3 * d.k
                        out[wide] = min(out.get(wide, (99,)), (g, n, round(f["t"], 2)))
    return "rider gap: body %.2f (%s, %.2f s), with arms %.2f (%s, %.2f s)" % (*out[1.0], *out[2.0])


def numbers(name, size, fps):
    d, fr = film(name, size, fps)
    up = lambda f, n: (f["w"][n].p - f["root"].p)[1]
    chest, head, neck = ([up(f, n) for f in fr] for n in ("Chest", "Head", "Neck"))
    fast = max((angle(a["turn"][n], b["turn"][n]), n, b["t"]) for a, b in zip(fr, fr[1:]) for n in d.at)
    tips = [(min((f["w"][w + "_Finger%d_Tip" % i] * V3(np.array(ENDS["Finger%d_Tip" % i]) * (m * d.k, d.k, d.k) - d.at[w + "_Finger%d_Tip" % i])).v[1]
                 for w, m in (("WingL", -1), ("WingR", 1)) for i in range(1, 5)), f["t"]) for f in fr]
    seat = [angle(a["seat"].r.T @ a["root"].r, np.eye(3)) for a in fr]
    return "%-7s %d fps size %.2f | up-down: chest %.2f neck root %.2f head %.2f | fastest %.1f deg %s at %.2f s | lowest wing end %.2f at %.2f s | body tilt %.0f to %.0f | seat off its rest place %.2f | %s" % (
        name, fps, size, np.ptp(chest), np.ptp(neck), np.ptp(head), *fast, *min(tips), min(seat), max(seat), max(float(np.linalg.norm(f['root'].r.T @ (f['seat'].p - f['root'].p) - (0, 6.6 * d.k, -0.8))) for f in fr), rider_gap(d, fr))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--clip", nargs="*", default=["beat", "climb", "bank", "dive", "brake", "leap", "land"])
    p.add_argument("--size", type=float, default=1.08)
    p.add_argument("--span", type=float, nargs=2)
    p.add_argument("--no-wings", action="store_true")
    p.add_argument("--sheet", action="store_true")
    p.add_argument("--no-gif", action="store_true")
    p.add_argument("--numbers", action="store_true")
    p.add_argument("--glb")
    p.add_argument("--out", default=os.path.join(P.ROOT, "art", "mocap", "captures", "t084"))
    a = p.parse_args()
    if a.glb:
        load_glb(a.glb, 1.08)
    if a.span:
        SPAN.update({c: a.span for c in a.clip})
    with ProcessPoolExecutor(8) as pool:
        if a.numbers:
            for line in pool.map(numbers, *zip(*[(c, a.size, f) for c in a.clip for f in (60, 30)])):
                print(line)
            return
        for c, (d, frames) in zip(a.clip, map(lambda c: film(c, a.size, 60, 2), a.clip)):
            end = "" if not a.no_wings else "_body"
            if a.sheet:
                sheet(pool, d, frames, not a.no_wings, os.path.join(a.out, c + end + "_sheet.png"))
            if not a.no_gif:
                gif(pool, d, frames, not a.no_wings, os.path.join(a.out, c + end + ".gif"))


if __name__ == "__main__":
    main()

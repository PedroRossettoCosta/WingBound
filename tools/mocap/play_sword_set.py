"""Play a sword set offline the way AnimController.stepMocap does (curves, chains, crossfades, the player's lunge)
and FootLock's feet, print the swarm's measurements and save the frames for tools/blender/render_set.py.

    python tools/mocap/play_sword_set.py <SetName> <out.npz> [fast|slow|heavy|all] [slow-motion factor]
        [--lunge 0.5] [--no-lunge] [--walk 10] [--side] [--lag 1] [--raw-feet] [--compare]

fast = clicks as early as a cancel allows (25 frames apart), slow = a click every 0.9 s.
--lunge = share of the full lunge that runs (the game shortens it near an enemy), --walk = studs/s forward (--side: to the
right) with no lunge, --lag = frames the body moves late (1 = own player, 6 = about an NPC or another player).
--raw-feet = the clip's feet as they are. --compare = foot slide, raw against FootLock, for all these cases.
Not simulated: hit stop, edge roll, turning, the run clip while walking, the built-in thrust.
"""
import os
import re
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import retarget as rt  # noqa: E402
import sword_paths  # noqa: E402
from ue_math import frame_y_z, mat_to_quat, quat_to_mat, unit  # noqa: E402

FPS = 60
LIGHT, HEAVY = (0.25, 0.32, 1.5), (0.63, 0.58, 4.0)
BOXES = {p: np.array(h) for p, h in rt.BODY_BOXES.items()}
# arms and legs as drawn by the renderer, slightly shrunk (the sword arm itself is left out: the hand holds the blade)
LIMBS = {"LeftUpperArm": (0.36, 0.53, 0.36), "LeftLowerArm": (0.34, 0.5, 0.34), "LeftHand": (0.34, 0.15, 0.34), "RightUpperArm": (0.36, 0.53, 0.36),
         "LeftUpperLeg": (0.4, 0.58, 0.4), "LeftLowerLeg": (0.38, 0.55, 0.38), "RightUpperLeg": (0.4, 0.58, 0.4), "RightLowerLeg": (0.38, 0.55, 0.38)}
SOLID = {"UpperTorso": (0.95, 0.82, 0.48), "LowerTorso": (0.95, 0.22, 0.48), "Head": (0.55, 0.57, 0.55), **LIMBS, "RightLowerArm": (0.37, 0.55, 0.37)}
CAMERA = np.array([2.2, 3.2, 11.0])  # the renderer's "game" view, behind and above

# someone 3.2 studs ahead (LUNGE_STOP_DISTANCE), facing you: (centre, half size) of torso, legs, head and arms
TARGET = [(np.array(c), np.array(h)) for c, h in (((0, 0, -3.2), (1, 1, 0.5)), ((0, -2, -3.2), (1, 1, 0.5)), ((0, 1.5, -3.2), (0.6, 0.6, 0.6)),
                                                 ((1.5, 0, -3.2), (0.5, 1, 0.5)), ((-1.5, 0, -3.2), (0.5, 1, 0.5)))]
STOP_FRAMES = 6  # the hit reaches the screen up to this many frames after contact, and hit stop then holds that pose


def shown_from_behind(w, a, b, target=False):
    """How long the blade looks from the game camera, in degrees of view, counting only what the body (and the target) does not hide."""
    pts = [a + (b - a) * k for k in np.linspace(0, 1, 21)]
    ok = [not any(rt.seg_box_hits(CAMERA, p, w[n], np.array(h)) for n, h in SOLID.items()) for p in pts]
    if target:
        ok = [o and not any(rt.seg_box_hits(CAMERA, p, rt.CF(None, c), h) for c, h in TARGET) for o, p in zip(ok, pts)]
    d = [(p - CAMERA) / np.linalg.norm(p - CAMERA) for p in pts]
    return sum(np.degrees(np.arccos(np.clip(x @ y, -1, 1))) for x, y, i, j in zip(d, d[1:], ok, ok[1:]) if i and j)


def load_clip(name):
    t = open(os.path.join(rt.REPO, "src/Shared/Mocap", name + ".luau")).read()
    rows = [[float(x) for x in m.split(",") if x.strip()] for m in re.findall(r"\{([^{}]*)\}", t[t.index("frames = {") + 10:])]
    rows, grip = np.array(rows), rt.grip_from_module(name)
    blade = -grip.r[:, 1]
    fps = float(re.search(r"fps = ([\d.]+)", t).group(1))
    if -blade[2] > 0.5:
        rolled = close_fist([quat_to_mat(r[WRIST:WRIST + 4]) for r in rows], blade)
        if name in sword_paths.paths():  # as MocapPlayer.luau: blade straight, then the path, then the recorded hand's roll
            straight = [quat_to_mat(r[WRIST:WRIST + 4]) @ between(np.array([0, 0, -1.0]), blade) for r in rows]
            rows[:, WRIST:WRIST + 4] = [mat_to_quat(m) for m in straight]
            rows = sword_paths.apply(name, rows, fps, CLIP_ARMS, quat_to_mat, mat_to_quat)
            rolled = [quat_to_mat(r[WRIST:WRIST + 4]) @ s.T @ m for r, s, m in zip(rows, straight, rolled)]
        rows[:, WRIST:WRIST + 4] = [mat_to_quat(m) for m in rolled]
    return rows, fps


WRIST = rt.JOINT_ORDER.index("RightWrist") * 4
SWORD = (0.66, 4.73)  # WB_StraightSword from the grip point: guard, tip
HAND_DEPTH = 1.0  # the Sparring Partner's; the game fits the sword to every hand


def fist_grip(depth=HAND_DEPTH):
    """gripInFist (CombatService.luau) and FIST_GRIP (MocapPlayer.luau): blade along the hand's -Z, guard on the front of the fist"""
    return rt.CF(np.array([[1.0, 0, 0], [0, 0, -1], [0, 1, 0]]), np.array([0, 0, 0.714 - depth / 2 - 0.05]))


def between(a, b):
    v, c = np.cross(a, b), a @ b
    K = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + K + K @ K / (1 + c)


def close_fist(wrists, blade, steps=48, reach=8, calm=5):
    """closeFist (MocapPlayer.luau): turn the hand until the blade leaves it straight ahead, rolled so the wrist bends least"""
    base = [w @ between(np.array([0, 0, -1.0]), blade) for w in wrists]
    step, idx = 2 * np.pi / steps, np.arange(steps)
    cost, back, twist = np.zeros(steps), [], []
    for f, b in enumerate(base):
        if f:
            d = base[f - 1].T @ b
            spin = np.arctan2(d[1, 0] - d[0, 1], d[0, 0] + d[1, 1])
            moves = int(np.floor(spin / step + 0.5)) + np.arange(-reach, reach + 1)
            total = cost[(idx[:, None] + moves) % steps] + calm * (spin - moves * step) ** 2
            pick = total.argmin(1)
            cost = total[idx, pick]
            back.append(moves[pick])
            twist.append(spin)
        cost = cost + np.arccos(np.clip(b[1, 1] * np.cos(idx * step) - b[1, 0] * np.sin(idx * step), -1, 1)) ** 2
    at = cost.argmin()
    rolls = [at * step]
    for b in back[::-1]:
        rolls.append(rolls[-1] + b[at] * step)
        at = (at + b[at]) % steps
    rolls, twist = np.array(rolls[::-1]), np.array(twist)
    for _ in range(3):
        rolls[1:-1] = rolls[1:-1] / 2 + (rolls[:-2] - twist[:-1] + rolls[2:] + twist[1:]) / 4
    return [b @ rot(0, x) for b, x in zip(base, rolls)]


# ---- ArmIK.luau; everything in UpperTorso space
def arm(side):
    s = rt.att("UpperTorso", side + "Shoulder")
    return dict(s=s, u=rt.att(side + "UpperArm", side + "Elbow") - rt.att(side + "UpperArm", side + "Shoulder"),
                f=rt.att(side + "LowerArm", side + "Wrist") - rt.att(side + "LowerArm", side + "Elbow"), c=-rt.att(side + "Hand", side + "Wrist"))


ARMS = {"Right": arm("Right"), "Left": arm("Left")}
CLIP_ARMS = {side: dict(a) for side, a in ARMS.items()}  # the size the clips were made for; body() changes ARMS


def arm_reach(a, bend):
    return np.linalg.norm(a["u"] + rot(bend, 0) @ a["f"])


def across(v, to, other):
    p = v - to * (v @ to)
    return unit(p if np.linalg.norm(p) >= 1e-3 else other - to * (other @ to))


def arm_solve(a, target, blade, pole):
    to = target - a["s"]
    d = np.clip(np.linalg.norm(to), arm_reach(a, np.radians(150)) + 0.01, arm_reach(a, 0) - 0.005)
    lo, hi = 0, np.pi * 0.85
    for _ in range(18):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if arm_reach(a, mid) > d else (lo, mid)
    elbow = rot((lo + hi) / 2, 0)

    def frame(p, s):
        return np.stack([p, s, np.cross(p, s)], 1)
    a1, b1 = unit(a["u"] + elbow @ a["f"]), unit(to)
    shoulder = frame(b1, across(pole, b1, unit(np.array([0, -1, 0.3])))) @ frame(a1, across(a["u"], a1, np.array([0, 0, 1.0]))).T
    z = -unit(blade)
    y = across(-unit(shoulder @ elbow @ a["f"]), z, np.array([0, 1.0, 0]))
    return shoulder, elbow, (shoulder @ elbow).T @ np.stack([np.cross(y, z), y, z], 1)


def fist(a, s, e, w):
    """middle of the hand and how it is turned"""
    return a["s"] + s @ (a["u"] + e @ a["f"]) + s @ e @ w @ a["c"], s @ e @ w


ARM_JOINTS = {s: [rt.JOINT_ORDER.index(s + j) * 4 for j in ("Shoulder", "Elbow", "Wrist")] for s in ("Right", "Left")}


def hold_handle(row, memo, first=0.45, last=0.8, near=0.4, far=0.7):
    """holdHandle (AnimController.luau): the left fist closes around the handle when the clip brings it near"""
    right, (s, e, w) = ([quat_to_mat(row[i:i + 4]) for i in ARM_JOINTS[n]] for n in ("Right", "Left"))
    a, (p, h), (q, hand) = ARMS["Left"], fist(ARMS["Right"], *right), fist(ARMS["Left"], s, e, w)
    back, wrist = h[:, 2], q - hand @ a["c"]
    goal = p + back * np.clip((q - p) @ back, first, last)
    k = memo["hold"] = memo.get("hold", 0) + (smooth((far - np.linalg.norm(q - goal)) / (far - near)) - memo.get("hold", 0)) * 14 / FPS
    if k < 0.01:
        memo.pop("side", None)
        return row
    palm = hand[:, 2]
    side = memo.setdefault("side", -1 if palm @ back < 0 else 1)
    hand = turn(np.eye(3), between(palm, back * side), k) @ hand
    to = wrist + (goal - hand @ a["c"] - wrist) * k - a["s"]
    fore, L1, L2 = e @ a["f"], np.linalg.norm(a["u"]), np.linalg.norm(a["f"])
    ax = np.cross(a["u"], fore)
    ax = unit(ax) if np.linalg.norm(ax) > 1e-3 else np.array([1.0, 0, 0])
    b = np.arccos(np.clip((to @ to - L1 ** 2 - L2 ** 2) / (2 * L1 * L2), -0.85, 0.999)) - np.arccos(np.clip(a["u"] @ fore / L1 / L2, -1, 1))
    K = np.array([[0, -ax[2], ax[1]], [ax[2], 0, -ax[0]], [-ax[1], ax[0], 0]])
    e = (np.eye(3) + np.sin(b) * K + (1 - np.cos(b)) * K @ K) @ e
    s = between(unit(s @ (a["u"] + e @ a["f"])), unit(to)) @ s
    row = row.copy()
    for i, m in zip(ARM_JOINTS["Left"], (s, e, (s @ e).T @ hand)):
        row[i:i + 4] = mat_to_quat(m)
    return row


def load_set(name):
    t = open(os.path.join(rt.REPO, "src/Shared/Modules/SwordSets.luau")).read()
    b = re.search(r"\n\t" + name + r" = \{\n(.*?)\n\t\},", t, re.S).group(1)
    curves = [[[float(x) for x in p.split(",")] for p in re.findall(r"\{\s*([\d.]+\s*,\s*[\d.]+)\s*\}", c)]
              for c in re.findall(r"(?:wind|rec) = \{(.*?\})\s*\}", b)]

    def num(k):
        m = re.search(k + r" = ([\d.]+)", b)
        return float(m.group(1)) if m else None
    return dict(clip=re.search(r'clip = "(\w+)"', b).group(1), timing=list(zip(curves[::2], curves[1::2])),
                strikes=[int(x) for x in re.search(r"strikes = \{([^}]*)\}", b).group(1).split(",")],
                chains={int(x) for x in re.findall(r"\[(\d+)\] = true", b)}, heavy=num("heavyStrike"), fin=num("finisherStrike"),
                fade=num("attackFade"), chain=num("chainFade"), clip_feet="clipFeet = true" in b)


def clip_feet_config():
    t = open(os.path.join(rt.REPO, "src/Shared/Config.luau")).read()
    b = re.search(r"Config\.ClipFeet = table\.freeze\(\{(.*?)\n\}\)", t, re.S).group(1)
    return {k: float(v) for k, v in re.findall(r"(\w+) = (-?[\d.]+)", b)}


def rot(x, z):
    """CFrame.Angles(x, 0, z)"""
    cx, sx, cz, sz = np.cos(x), np.sin(x), np.cos(z), np.sin(z)
    return np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]]) @ np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]])


def smooth(k):
    k = np.clip(k, 0, 1)
    return k * k * (3 - 2 * k)


def flat(v):
    return np.array([v[0], 0, v[2]])


def turn(a, b, k):
    """a turned toward b by k"""
    m = a.T @ b
    ang = np.arccos(np.clip((np.trace(m) - 1) / 2, -1, 1))
    if ang < 1e-4 or ang > 3.13:
        return b if k >= 0.5 else a
    ax = np.array([m[2, 1] - m[1, 2], m[0, 2] - m[2, 0], m[1, 0] - m[0, 1]]) / (2 * np.sin(ang))
    K = np.array([[0, -ax[2], ax[1]], [ax[2], 0, -ax[0]], [-ax[1], ax[0], 0]])
    return a @ (np.eye(3) + np.sin(ang * k) * K + (1 - np.cos(ang * k)) * K @ K)


HOP = 0.22  # FootLock STEP_HEIGHT
AIR = 0.12  # FootLock STEP_EDGE


class Feet:
    """FootLock.step (Shared/Modules/FootLock.luau). Keep the two in step. The character always faces -Z here."""
    SIDES = ("Left", "Right")

    def __init__(self):
        self.C = clip_feet_config()
        self.leg = {s: dict(planted=None, prot=None, frm=None, frot=None, to=None, t=0.0, shown=None, pin=None, off=None, offt=0.0, lift=0.0, hop=None, hopt=0.0, srot=None, rfrom=None, rt=0.0) for s in self.SIDES}
        self.sink, self.lean = 0.0, np.zeros(3)
        self.mode, self.lt = "step", 0.0
        self.len = {s: (np.linalg.norm(rt.att(s + "UpperLeg", s + "Knee") - rt.att(s + "UpperLeg", s + "Hip")),
                        np.linalg.norm(rt.att(s + "LowerLeg", s + "Ankle") - rt.att(s + "LowerLeg", s + "Knee"))) for s in self.SIDES}
        rest = fk(np.array([0, 0, 0, 1.0] * 15 + [0, 0, 0]))
        self.rest = rest["LeftLowerLeg"].point(rt.att("LeftLowerLeg", "LeftAnkle"))[1]

    def chain(self, row, pos):
        w = fk(row)
        return {s: dict(hip=w["LowerTorso"].point(rt.att("LowerTorso", s + "Hip")) + pos, knee=w[s + "UpperLeg"].point(rt.att(s + "UpperLeg", s + "Knee")) + pos,
                        ankle=w[s + "LowerLeg"].point(rt.att(s + "LowerLeg", s + "Ankle")) + pos,
                        ul=w[s + "UpperLeg"].r, ll=w[s + "LowerLeg"].r, ft=w[s + "Foot"].r) for s in self.SIDES}, w["LowerTorso"].r

    def step(self, row, pos, vel, dt, clip, walking):
        """clip = None or (error limit, "before" | "lunge" | "after")"""
        speed = np.linalg.norm(vel)
        raw, _ = self.chain(row, pos)
        use, C, target, rots = clip is not None, self.C, {}, {}
        if use:
            limit, phase = clip
            walk = vel if phase != "lunge" and speed > C["WALK_SPEED"] else np.zeros(3)
            for s, g in self.leg.items():
                c, ft, other = raw[s]["ankle"], raw[s]["ft"], self.leg["Right" if s == "Left" else "Left"]
                if g["off"] is None:
                    g["off"], g["offt"], g["pin"], g["hop"] = (g["shown"] - c if g["shown"] is not None else np.zeros(3)), 0.0, None, None
                    g["rfrom"], g["rt"] = g["srot"], 0.0
                if g["rfrom"] is not None:
                    g["rt"] += dt
                    ft = turn(g["rfrom"], ft, smooth(g["rt"] / C["BLEND"]))
                    if g["rt"] >= C["BLEND"]:
                        g["rfrom"] = None
                g["offt"] += dt
                left = g["off"] * (1 - smooth(g["offt"] / C["BLEND"]))
                down = c[1] - pos[1] - self.rest < C["DOWN_HEIGHT"]
                if g["hop"] is None and down:
                    if g["pin"] is None:
                        g["pin"] = flat(c + left)
                        left = np.array([0, left[1], 0])
                        g["off"], g["offt"] = left, 0.0
                    miss = np.linalg.norm(g["pin"] - flat(c))
                    if miss > limit and (other["hop"] is None or miss > limit * C["BOTH_STEP"]):
                        g["hop"], g["hopt"], g["aim"], g["pin"] = g["pin"], 0.0, None, None
                if g["hop"] is not None:
                    g["hopt"] += dt
                    k = min(g["hopt"] / C["STEP_TIME"], 1)
                    lead = unit(walk) * min(speed * C["LEAD_TIME"], limit * 0.8) if walk.any() else walk
                    spot = flat(c) + lead + walk * C["STEP_TIME"] * (1 - k)
                    # the landing spot settles while the foot comes down; the foot travels only while it is off the ground
                    spot = g["aim"] = spot if g["aim"] is None else g["aim"] + (spot - g["aim"]) * (1 - k)
                    e = smooth((k - AIR) / (1 - 2 * AIR))
                    target[s] = g["hop"] * (1 - e) + spot * e + [0, c[1] + left[1] + HOP * np.sin(np.pi * k), 0]
                    if k >= 1:
                        g["hop"], g["pin"] = None, spot
                elif down:
                    target[s] = g["pin"] + [0, c[1] + left[1], 0]
                else:
                    if g["pin"] is not None:
                        left = g["pin"] - flat(c) + [0, left[1], 0]
                        g["off"], g["offt"], g["pin"] = left, 0.0, None
                    target[s] = c + left
                rots[s] = ft
                g["planted"], g["prot"] = flat(target[s]), ft
                g["frm"] = g["to"] = g["frot"] = None
        else:
            for g in self.leg.values():
                g["pin"] = g["off"] = g["rfrom"] = g["hop"] = None
        goal = 0 if use else min(speed / 6, 1) * 0.22
        self.sink += (goal - self.sink) * min(1, dt * 8)
        self.lean = self.lean + (np.array([vel[2], 0, -vel[0]]) * np.radians(6) / 7 - self.lean) * min(1, dt * 6)
        sink = self.sink
        if walking:
            sink += max([0.05 * np.sin(np.pi * 3 * g["t"]) for g in self.leg.values() if g["to"] is not None and g["t"] < 1 / 3] + [0])
        row = row.copy()
        L = rot(self.lean[0], self.lean[2])
        row[:4] = mat_to_quat(L @ quat_to_mat(row[:4]))
        row[60:63] = L @ row[60:63] - [0, sink, 0]
        f, lt = self.chain(row, pos)
        feet = {}
        if use:
            for s in self.SIDES:
                feet[s] = (target[s], rots[s], self.knee_hint(f[s], target[s], rots[s]))
        else:
            feet = self.planted(f, vel, speed, dt, {s: raw[s]["ankle"][1] for s in raw}, walking)
        # changing between the two ways of standing eases the height, so the foot does not pop
        mode = "clip" if use else "step"
        if mode != self.mode:
            for s, g in self.leg.items():
                g["lift"] = g["shown"][1] - feet[s][0][1] if g["shown"] is not None else 0.0
            self.mode, self.lt = mode, 0.0
        self.lt += dt
        ease = 1 - smooth(self.lt / self.C["BLEND"])
        if mode != "clip":
            feet = {s: (t + [0, self.leg[s]["lift"] * ease, 0], a, b) for s, (t, a, b) in feet.items()}
        for s, (tgt, ft, hint) in feet.items():
            a, (L1, L2) = f[s], self.len[s]
            knee, ank = rt.two_bone(a["hip"], tgt, hint - a["hip"], L1, L2)
            ul, ll = frame_y_z(a["hip"] - knee, a["ul"][:, 2]), frame_y_z(knee - ank, a["ll"][:, 2])
            for j, m in ((s + "Hip", lt.T @ ul), (s + "Knee", ul.T @ ll), (s + "Ankle", ll.T @ ft)):
                i = rt.JOINT_ORDER.index(j) * 4
                row[i:i + 4] = mat_to_quat(m)
            self.leg[s]["shown"], self.leg[s]["srot"] = ank, ft
        return row

    def knee_hint(self, a, target, ft):
        """the clip's knee, turned toward the toes as far as the foot is held away from the clip's spot"""
        w = min(np.linalg.norm(flat(target - a["ankle"])) / 0.4, 1)
        return a["knee"] * (1 - w) + (a["hip"] + (a["knee"] - a["hip"]) * 0.5 + unit(flat(-ft[:, 2])) * 0.6) * w

    def planted(self, f, vel, speed, dt, stand, walking):
        leg, time = self.leg, 0.3 - 0.09 * min(speed / 10, 1)
        dirn = vel / speed if speed > 0.5 else None
        stepping = any(g["to"] is not None for g in leg.values())
        best, side = -1e9, None
        for s, g in leg.items():
            if g["planted"] is None or g["to"] is not None:
                continue
            o = f["Right" if s == "Left" else "Left"]
            err = np.linalg.norm(flat(g["planted"]) - flat(f[s]["ankle"]))
            if g["prot"] is not None:
                a, b = flat(-g["prot"][:, 2]), flat(-f[s]["ft"][:, 2])
                t = np.arccos(np.clip(unit(a) @ unit(b), -1, 1))
                if t > np.radians(30):
                    err = max(err, 0.55 * 1.01 + t)
            lead = flat(f[s]["ankle"] - o["ankle"]) @ dirn if dirn is not None else 0
            trig = 0.55 * (2.2 if stepping else 1) * (0.6 if lead > 0.1 else 1)
            if err > trig and err + (10 if lead > 0.1 else 0) > best:
                best, side = err + (10 if lead > 0.1 else 0), s
        if side:
            g = leg[side]
            g.update(frm=g["planted"], frot=g["prot"], to=f[side]["ankle"] + vel * time * 0.6, t=0.0, lead=None)
        out = {}
        for s, g in leg.items():
            a = f[s]
            if g["planted"] is None:
                g["planted"] = a["ankle"]
            if g["prot"] is None:
                g["prot"] = a["ft"]
            y, ft = stand[s], g["prot"]
            if g["to"] is not None:
                g["t"] += dt / time
                to = a["ankle"] + vel * time * 0.6 * (1 - min(g["t"], 1))
                o = "Right" if s == "Left" else "Left"
                op = leg[o]["to"] if leg[o]["to"] is not None else leg[o]["planted"]
                if dirn is not None and op is not None:
                    gap = flat(to - op) @ dirn
                    ahead = flat(a["ankle"] - f[o]["ankle"]) @ dirn
                    if g["lead"] is None or abs(ahead) > 0.35:
                        g["lead"] = ahead > 0
                    if leg[o]["to"] is not None and leg[o]["lead"] == g["lead"]:
                        g["lead"] = not g["lead"]
                    if g["lead"]:
                        to = to + dirn * max(0, 0.35 - gap)
                    else:
                        to = to - dirn * max(0, gap + 0.35)
                g["to"] = to
                k = min(g["t"], 1)
                e = smooth(k)
                tgt = flat(g["frm"]) * (1 - e) + flat(to) * e + [0, y + (0.28 if walking else 0.22) * np.sin(np.pi * k), 0]
                ft = turn(g["frot"], a["ft"], e)
                if g["t"] >= 1:
                    g.update(planted=to, prot=a["ft"], frm=None, to=None, frot=None)
            else:
                tgt = flat(g["planted"]) + [0, y, 0]
            toes = flat(-ft[:, 2])
            out[s] = (tgt, ft, a["hip"] + (a["knee"] - a["hip"]) * 0.5 + unit(toes) * 0.6)
        return out


def curve_at(c, u, start=None):
    for i in range(1, len(c)):
        a, b = c[i - 1], c[i]
        if u <= b[0]:
            t = start if i == 1 and start is not None else a[1]
            return t + (b[1] - t) * np.clip((u - a[0]) / (b[0] - a[0]), 0, 1)
    return c[-1][1]


def blend(a, b, k):
    o = a + (b - a) * k
    for j in range(15):
        s = slice(j * 4, j * 4 + 4)
        q = a[s] + ((b[s] if a[s] @ b[s] >= 0 else -b[s]) - a[s]) * k
        o[s] = q / np.linalg.norm(q)
    return o


def blend_turn(a, b, w, spin, memo):
    """MocapPlayer.blendTurn for two root quaternions"""
    A, B = quat_to_mat(a), quat_to_mat(b)
    q = mat_to_quat(A.T @ B)
    q = q if q[3] >= 0 else -q
    n = np.linalg.norm(q[:3])
    if n < 1e-5:
        return b if w >= 0.5 else a
    axis, ang = q[:3] / n, 2 * np.arctan2(n, q[3])
    if "axis" in memo:
        flip = axis @ memo["axis"] < 0 and (ang > np.pi / 2 or memo["long"])
    else:
        flip = ang > np.radians(135) and axis[1] * spin < 0
    if flip:
        axis, ang = -axis, 2 * np.pi - ang
    memo["axis"], memo["long"] = axis, ang > np.pi
    return mat_to_quat(A @ quat_to_mat(np.append(axis * np.sin(ang * w / 2), np.cos(ang * w / 2))))


def yaw(q):
    m = quat_to_mat(q)
    return np.degrees(np.arctan2(m[0, 2], m[2, 2]))


def fk(row):
    w = {"HumanoidRootPart": rt.CF()}
    for i, j in enumerate(rt.JOINT_ORDER):
        p, c = rt.JOINTS[j]
        t = rt.CF(quat_to_mat(row[i * 4:i * 4 + 4]), row[60:63] if j == "Root" else None)
        w[c] = w[p] * rt.CF(None, rt.att(p, j)) * t * rt.CF(None, -rt.att(c, j))
    return w


def play(S, rows, fps, attacks, guard, move=None):
    """attacks: (time, "light" | "heavy", combo). move: dict(lunge, walk, side, lag, raw). Returns rows, body position, events."""
    move = {**dict(lunge=1.0, walk=0.0, side=False, lag=1, raw=False, stop=None, plain=False), **(move or {})}
    feet = None if move["raw"] else Feet()
    way = np.array([1.0, 0, 0]) if move["side"] else np.array([0, 0, -1.0])
    LAG = clip_feet_config()["LAG"]
    def at(t):
        x = np.clip(t * fps, 0, len(rows) - 1.001)
        return blend(rows[int(x)], rows[int(x) + 1], x - int(x))
    end = attacks[-1][0] + 2.0
    out, zs, ev = [], [], []
    shown, frm, fade0, dur, key = guard, guard, -9, 0.1, "idle"
    cur, prev_t, last, linger = None, 0.0, None, -9
    pos, queue = np.zeros(3), [np.zeros(3)] * int(move["lag"])
    todo = list(attacks)
    held = {}
    memo, turn_from, spin, turn_spin, last_yaw, limit_spin = {}, None, 0, 0, None, clip_feet_config()["SPIN_SPEED"]
    for f in range(int(end * FPS)):
        now = f / FPS
        if todo and now >= todo[0][0] - 1e-6:
            t0, kind, combo = todo.pop(0)
            strike = int(S["heavy"] or S["strikes"][-1]) if kind == "heavy" else S["strikes"][combo - 1]
            chained = strike in S["chains"] and last == strike - 1 and combo > 1 and (cur or now < linger)
            w, r, lunge = HEAVY if kind == "heavy" else LIGHT
            cur = dict(t0=t0, w=w, r=r, s=strike, start=prev_t if chained else None, lunge=lunge * (2 if kind == "light" and combo == 5 else 1), n=combo, hit=False)
            frm, fade0, dur, linger = shown, now, S["chain"] if chained else S["fade"], -9
        if cur and move["stop"] and now >= move["stop"]:  # cut off by a block, dash or stagger
            cur, linger = None, -9
        if cur and now - cur["t0"] > cur["w"] + cur["r"]:
            linger, lin0, lint, cur = now + 0.35, now, prev_t, None
            frm, fade0, dur, key = shown, now, 0.12, "linger"
        if cur:
            e = now - cur["t0"]
            wind, rec = S["timing"][cur["s"] - 1]
            prev_t = curve_at(wind, e / cur["w"], cur["start"]) if e < cur["w"] else curve_at(rec, (e - cur["w"]) / cur["r"])
            target, last, key = at(prev_t), cur["s"], "attack"
            if not cur["hit"] and e >= cur["w"] - 1e-6:
                cur["hit"] = True
                ev.append((f, "H" if cur["w"] > 0.5 else cur["n"]))
        elif now < linger:
            prev_t = lint + (now - lin0) * 0.5
            target = at(prev_t)
        else:
            if key != "idle":
                frm, fade0, dur, key = shown, now, 0.4, "idle"
            target = guard
        k = np.clip((now - fade0) / dur, 0, 1)
        k = k * k * (3 - 2 * k)
        if turn_from is not frm:
            turn_from, memo, turn_spin = frm, {}, spin if abs(spin) > limit_spin else 0
        shown = blend(frm, target, k)
        if k < 1 and not move["plain"]:
            shown[:4] = blend_turn(frm[:4], target[:4], k, turn_spin, memo)
        y = yaw(shown[:4])
        spin = ((y - (y if last_yaw is None else last_yaw) + 180) % 360 - 180) * FPS
        last_yaw = y
        vel, limit, phase = way * move["walk"], 0, "after"
        if cur:
            e, fast = now - cur["t0"], cur["lunge"] / (0.4 * cur["w"])
            if 0.6 * cur["w"] < e <= cur["w"] + 1e-6 and cur["lunge"] * move["lunge"] >= 0.3 and not move["walk"]:
                vel = np.array([0, 0, -fast * move["lunge"]])
            phase = "before" if e < 0.6 * cur["w"] else "lunge" if e <= cur["w"] + 2 * LAG else "after"
            limit = fast * LAG if phase == "lunge" else 0
        queue.append(vel)
        vel = queue.pop(0)
        if feet:
            clip = (feet.C["MAX_ERROR"] + limit, phase) if S["clip_feet"] and key != "idle" else None
            shown = feet.step(shown, pos, vel, 1 / FPS, clip, key == "idle")
        shown = hold_handle(shown, held)
        out.append(shown)
        zs.append(pos)
        pos = pos + vel / FPS
    return np.array(out), np.array(zs), ev


def measure(rows, zs, ev, grip):
    W = [fk(r) for r in rows]
    blade = []
    for w in W:
        s = w["RightHand"] * grip
        a, b = (s.p - s.r[:, 1] * g for g in SWORD)
        blade.append((a, b))
    bad = [i for i, (a, b) in enumerate(blade) if any(rt.seg_box_hits(a, b, W[i][p], h) for p, h in BOXES.items())]
    for p, h in LIMBS.items():
        cut = [i for i, (a, b) in enumerate(blade) if rt.seg_box_hits(a, b, W[i][p], np.array(h))]
        if cut:
            print("blade in %s: %d frames at %s s" % (p, len(cut), ", ".join("%.2f" % (i / FPS) for i in cut[:10])))
    yaw = [np.degrees(np.arctan2(w["UpperTorso"].r[0, 2], w["UpperTorso"].r[2, 2])) for w in W]
    head = [np.degrees(np.arctan2(w["Head"].r[0, 2], w["Head"].r[2, 2])) for w in W]
    print("blade in torso/head: %d of %d frames %s" % (len(bad), len(W), bad[:12]))
    print("chest yaw %.0f..%.0f, head yaw %.0f..%.0f, hip height range %.2f..%.2f" % (min(yaw), max(yaw), min(head), max(head), min(rows[:, 61]), max(rows[:, 61])))
    for f, n in ev:
        print("  contact %s: tip %s, front foot %.2f ahead, blade seen from behind %.1f degrees" % (
            n, np.round(blade[f][1], 2), -W[f]["RightFoot"].p[2], shown_from_behind(W[f], *blade[f])))
        print("    with a target 3.2 studs ahead, at contact and each frame after (hit stop holds one of these): %s" % (
            " ".join("%.1f" % shown_from_behind(W[i], *blade[i], True) for i in range(f, min(f + STOP_FRAMES + 1, len(W))))))
    hips = np.array([np.degrees(np.arctan2(w["LowerTorso"].r[0, 2], w["LowerTorso"].r[2, 2])) for w in W])
    for (f, n), nxt in zip(ev, ev[1:]):
        v = np.maximum(np.abs(np.diff(hips[f:nxt[0]])), np.abs(np.diff(np.array(yaw)[f:nxt[0]])))
        run = best = 0
        for x in v:
            run = run + 1 if x < 0.5 else 0
            best = max(best, run)
        print("  after hit %s hips and chest both stand still for at most %d frames" % (n, best))
    for s in ("Right", "Left"):
        p = np.array([w[s + "LowerLeg"].point(rt.att(s + "LowerLeg", s + "Ankle")) + z for w, z in zip(W, zs)])
        d = [np.hypot(*(p[i + 1] - p[i])[[0, 2]]) for i in range(len(p) - 1) if max(p[i][1], p[i + 1][1]) < -2.86]
        worst = ["%.2f s" % (i / FPS) for i in range(len(p) - 1) if max(p[i][1], p[i + 1][1]) < -2.86 and np.hypot(*(p[i + 1] - p[i])[[0, 2]]) > 0.08]
        print("  %s foot slides %.2f studs in total while down (body travels %.1f), fastest %.1f studs/s, over 5 studs/s at %s" % (s, sum(d), np.linalg.norm(zs[-1]), max(d) * FPS, " ".join(worst)))
    q = rows[:, :60].reshape(len(rows), 15, 4)
    ang = 2 * np.degrees(np.arccos(np.clip(np.abs((q[1:] * q[:-1]).sum(2)), 0, 1)))
    for k in np.argsort(-ang.ravel())[:3]:
        i, j = np.unravel_index(k, ang.shape)
        print("  fast joint: %s %.0f degrees in one 1/60 s frame at %.2f s" % (rt.JOINT_ORDER[j], ang[i, j], i / FPS))
    return W


def slide(rows, zs, first, last):
    """Studs each foot slides while down (ankle within 0.08 of the floor), biggest foot jump in one frame (pop),
    between the first click and the end of the last swing's linger."""
    out, pop = [], 0
    for s in ("Left", "Right"):
        p = np.array([fk(r)[s + "LowerLeg"].point(rt.att(s + "LowerLeg", s + "Ankle")) + z for r, z in zip(rows, zs)])[first:last]
        d = np.hypot(*(p[1:] - p[:-1])[:, [0, 2]].T)
        low = np.maximum(p[1:, 1], p[:-1, 1]) < -2.86
        out.append(d[low].sum())
        pop = max(pop, np.linalg.norm(p[1:] - p[:-1], axis=1).max())
    return out, pop


CASES = [("full lunge", dict()), ("half lunge", dict(lunge=0.5)), ("no lunge", dict(lunge=0)), ("walking 10 forward", dict(walk=10)),
         ("walking 10 sideways", dict(walk=10, side=True)), ("full lunge, body 6 frames late", dict(lag=6))]


def compare(S, rows, fps, plans):
    print("foot slide while down, studs, back / front foot (biggest foot move in one frame)")
    for m, plan in plans.items():
        for label, move in CASES:
            res = []
            for raw in (True, False):
                r, z, _ = play(S, rows, fps, plan, rows[0], dict(move, raw=raw))
                end = plan[-1][0] + sum((HEAVY if m == "heavy" else LIGHT)[:2]) + 0.35
                (b, f), pop = slide(r, z, int(plan[0][0] * FPS), int(end * FPS))
                res.append("%5.2f / %5.2f (%.2f)" % (b, f, pop))
            print("  %-6s %-31s raw clip %s   FootLock %s" % (m, label, *res))


def main():
    name, out = sys.argv[1:3]
    mode = sys.argv[3] if len(sys.argv) > 3 else "all"
    slow = int(sys.argv[4]) if len(sys.argv) > 4 and sys.argv[4].isdigit() else 1

    def opt(flag, default):
        return float(sys.argv[sys.argv.index(flag) + 1]) if flag in sys.argv else default
    move = dict(lunge=0.0 if "--no-lunge" in sys.argv else opt("--lunge", 1.0), walk=opt("--walk", 0.0), side="--side" in sys.argv,
                lag=opt("--lag", 1), raw="--raw-feet" in sys.argv)
    S = load_set(name)
    rows, fps = load_clip(S["clip"])
    grip = fist_grip()
    guard = rows[0]
    plans = {"fast": [(0.3 + i * 25 / 60, "light", i + 1) for i in range(5)], "slow": [(0.3 + i * 0.9, "light", i + 1) for i in range(5)], "heavy": [(0.3, "heavy", 0)]}
    plans = plans if mode == "all" else {mode: plans[mode]}
    if "--compare" in sys.argv:
        return compare(S, rows, fps, plans)
    P, R, Z, L = [], [], [], []
    for m in (["fast", "heavy"] if mode == "all" else [mode]):
        r, z, ev = play(S, rows, fps, plans[m], guard, move)
        print("== %s, %s" % (name, m))
        W = measure(r, z, ev, grip)
        parts = ["HumanoidRootPart"] + [rt.JOINTS[j][1] for j in rt.JOINT_ORDER]
        for i, w in enumerate(W):
            hit = [n for f, n in ev if f <= i < f + 4]
            for _ in range(slow):
                c = [w[p] for p in parts] + [w["RightHand"] * grip]
                P.append([x.p + z[i] for x in c])
                R.append([x.r for x in c])
                Z.append(z[i][2])
                L.append("%s %.2f%s" % (m, i / FPS, " HIT %s" % hit[0] if hit else ""))
    np.savez(out, p=np.array(P), r=np.array(R), z=np.array(Z), names=np.array(parts + ["Sword"]), labels=np.array(L))


if __name__ == "__main__":
    main()

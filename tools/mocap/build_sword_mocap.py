"""Build the "Mocap" sword set (src/Shared/Mocap/TCSwordMocap.luau, git-ignored: licensed sources).

    python tools/mocap/build_sword_mocap.py [folder with art/mocap]

Real strikes are cut out of three recordings, put on the R15 body, and joined so that the pose at 50% of a
hit's recovery (where a combo cancel cuts in) is where the next wind-up starts:
  1 down from the right  Mixamo one-handed sword, first cut
  2 rising backhand      the same recording, second cut
  3 flat from the right  T.C. Sword combo strike 2, mirrored
  4 overhead chop        T.C. Sword combo strike 4
  5 thrust               Unreal MM_ChargedAttack (straight right), blade held on the line of the punch
  H leaping overhead     Mixamo, third cut
From the recordings: sword hand path, blade direction, torso lean, free arm, and the timing of hip and chest turn.
Set by hand (tables below): how far hips and chest turn, hip height, and where the feet step, because the
recordings turn their back to the enemy and lead with the wrong leg. Clip seconds = game seconds at 60 fps.
Coordinates: character space, -Z forward, +X right, yaw + = turned left.
"""
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import retarget as rt  # noqa: E402
from ue_math import frame_y_z, quat_to_mat, unit  # noqa: E402

FPS = 60
W, CANCEL = 0.25, 0.16  # light windup; contact -> combo cancel (Config.Attacks.PlayerLight)
SWING = 0.55 * W  # coil -> contact
TRANS = 0.40  # end of a hit -> next coil, in clip seconds (a combo rushes it, a slow click drifts through it)
HEAVY_W = 0.63
MOCAP = sys.argv[1] if len(sys.argv) > 1 else "C:/Users/USER/Documents/GitHub/WingBound/art/mocap"
LOCAL = os.path.join(rt.REPO, "art", "mocap")


def ry(deg):
    a = np.radians(deg)
    c, s = np.cos(a), np.sin(a)
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])


def rx(deg):
    a = np.radians(deg)
    c, s = np.cos(a), np.sin(a)
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])


def yaw_of(m):
    """Turn about the vertical once the lean (shortest way from upright) is taken off; steady even when bent over."""
    f = -(between(np.array([0.0, 1, 0]), m[:, 1]).T @ m)[:, 2]
    return np.degrees(np.arctan2(-f[0], -f[2]))


def rot_vec(m):
    w = np.array([m[2, 1] - m[1, 2], m[0, 2] - m[2, 0], m[1, 0] - m[0, 1]])
    s, c = np.linalg.norm(w) / 2, (np.trace(m) - 1) / 2
    a = np.arctan2(s, c)
    return np.zeros(3) if s < 1e-9 else w / (2 * s) * a


def rot_exp(v):
    a = np.linalg.norm(v)
    if a < 1e-9:
        return np.eye(3)
    k = v / a
    K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
    return np.eye(3) + np.sin(a) * K + (1 - np.cos(a)) * K @ K


def between(a, b):
    a, b = unit(a), unit(b)
    ax = np.cross(a, b)
    n = np.linalg.norm(ax)
    return np.eye(3) if n < 1e-9 else rot_exp(ax / n * np.arctan2(n, a @ b))


def lerp_rot(a, b, k):
    return a @ rot_exp(rot_vec(a.T @ b) * k)


def slerp_dir(a, b, k):
    return rot_exp(rot_vec(between(a, b)) * k) @ unit(a)


def smooth(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


GRIP = rt.grip_from_module("TCSwordCombo")
BLADE_IN_HAND = -GRIP.r[:, 1]
GRIP_FROM_WRIST = GRIP.p - rt.att("RightHand", "RightWrist")
FLIP = np.diag([-1.0, 1, 1])


class Source:
    """A recording on the R15 skeleton, sampled at any time."""

    def __init__(self, path, mirror=False, socket=False):
        d = json.load(open(path))
        src = dict(rt.SOURCE)
        if "spine_05" in d["bones"]:
            src["UpperTorso"] = ("spine_05", None)
        _, (rp, rr), frames = rt.convert(d)
        off = {p: rr[src[p][0]].T @ rt.aligned_rest(p, rp) for p in src}
        self.fps, self.f = d["fps"], []
        for pos, rot in frames:
            rots = {p: rot[src[p][0]] @ off[p] for p in src}
            w = rt.fk(rots, pos["pelvis"] - rp["pelvis"])
            chest = w["UpperTorso"]
            o = {"hips": w["LowerTorso"].r, "chest": chest.r, "hand": w["RightHand"].point(GRIP.p) - chest.p,
                 "blade": w["RightHand"].r @ BLADE_IN_HAND,
                 "lua": chest.r.T @ w["LeftUpperArm"].r, "lla": w["LeftUpperArm"].r.T @ w["LeftLowerArm"].r}
            if mirror:
                o = {k: FLIP @ v @ FLIP if v.ndim == 2 else FLIP @ v for k, v in o.items()}
            self.f.append(o)

    def at(self, t):
        x = np.clip(t * self.fps, 0, len(self.f) - 1.001)
        i, k = int(x), x - int(x)
        a, b = self.f[i], self.f[i + 1]
        return {n: lerp_rot(a[n], b[n], k) if a[n].ndim == 2 else a[n] + (b[n] - a[n]) * k for n in a}


def lean(m, limit):
    """The part of a rotation that is not yaw, about world axes, capped (degrees)."""
    v = rot_vec(between(np.array([0.0, 1, 0]), m[:, 1]))
    a = np.degrees(np.linalg.norm(v))
    return v if a <= limit else v * limit / a


# src, coil / contact / end time in the recording; chest and hips yaw and hip height at coil / contact / end;
# reach = how far the hand path is stretched; left = (source, coil, contact, end) for the free arm
STRIKES = [
    dict(src="mx", t=(0.42, 0.73, 0.92), chest=(-18, 22, 66), hips=(12, 48, 70), y=(-0.10, -0.50, -0.60), lean=22, reach=0.78, lift=0.35, arm=(30, -10, -38), side=0.45),
    dict(src="mx", t=(1.10, 1.27, 1.50), chest=(66, 42, -8), hips=(56, 24, 14), y=(-0.68, -0.40, -0.22), lean=22, reach=0.72, arm=(-38, 0, 30), side=0.6, back=0.75, **{"raise": 0.15}),
    dict(src="tcm", t=(1.42, 1.58, 1.71), chest=(-18, 20, 68), hips=(12, 46, 70), y=(-0.28, -0.62, -0.66), lean=22, reach=1.15,
         left=("mx", 0.42, 0.69, 0.86), arm=(30, -10, -38), side=-0.5),
    dict(src="tc", t=(3.80, 4.02, 4.14), chest=(38, 12, 14), hips=(52, 34, 38), y=(0.0, -0.62, -0.85), lean=48, reach=0.95,
         left=("mx", 2.20, 2.44, 2.53), arm=(38, -15, -32), side=0.55),
    dict(src="ch", t=(0.93, 1.13, 1.22), chest=(-24, 56, 62), hips=(20, 66, 70), y=(-0.50, -0.78, -0.82), lean=20, reach=1.0,
         thrust=True, arm=(28, -30, -36), side=0.75, back=0.8),
]
HEAVY = dict(src="mx", t=(2.20, 2.46, 2.60), chest=(42, 8, 2), hips=(54, 32, 36), y=(0.45, -0.75, -1.0), lean=50, reach=1.05)

# guard (matches the game's idle stance: hips 70, torso 50, straight sword arm, loose left arm)
GUARD = dict(hips=70.0, chest=50.0, hl=np.zeros(3), cl=np.zeros(3), y=-0.12,
             hand=None, blade=unit(np.array([np.sin(np.radians(20)) * np.cos(np.radians(30)), 0.5, -np.cos(np.radians(20)) * np.cos(np.radians(30))])),
             lua=rot_exp(np.array([0, 0, -np.radians(8)])), lla=rx(10))
GUARD["hand"] = ry(50) @ (rt.att("UpperTorso", "RightShoulder") + unit(np.array([0.75, -1.1, -1.05])) * 1.75)

SWAY = -0.20  # how far the hips ride forward of the root at contact
FRONT, REAR, GATHER = -1.30, 1.35, -0.10  # foot z, character space
GUARD_FEET = (-1.24, 0.95)


def three(p, v):
    """0 at coil, 1 at contact, 2 at end -> value (straight pieces; p comes from the recording's own timing)."""
    return v[0] + (v[1] - v[0]) * min(p, 1) if p <= 1 else v[1] + (v[2] - v[1]) * (p - 1)


def progress(series, i0, i1, i2):
    """How far a yaw series has gone from coil (0) through contact (1) to the end (2), never backwards."""
    a, b, c = series[i0], series[i1], series[i2]
    out = []
    for i, v in enumerate(series):
        out.append(np.clip((v - a) / (b - a), 0, 1) if i <= i1 else 1 + np.clip((v - b) / (c - b), 0, 1))
    return np.maximum.accumulate(np.array(out))


def off_face(h):
    """Keep the sword hand at least 1.45 studs out from the spine, so it never folds up against the face."""
    d = np.hypot(h[0], h[2])
    return h if d >= 1.45 else np.array([h[0] * 1.45 / d, h[1], h[2] * 1.45 / d])


def free_arm(lua, lla, swing):
    """The recording's free arm brought down to the side, swinging forward (+) or back (-) by `swing` degrees."""
    return rot_exp(rot_vec(lua) * 0.25 + np.array([np.radians(swing), 0, -np.radians(16)])), rot_exp(rot_vec(lla) * 0.6)


def swing_frames(S, src, swing, follow):
    """Body targets from coil to end of one strike, one per output frame (coil included)."""
    n1, n2 = int(round(swing * FPS)), int(round(follow * FPS))
    t0, t1, t2 = S["t"]
    # follow-through brakes gradually: the recording runs at the swing's speed at contact and slows to a stop
    ts = [t0 + (t1 - t0) * (0.75 * k + 0.25 * k * k) for k in np.arange(n1) / n1]
    ts += [t1 + (t2 - t1) * (1 - (1 - k) ** 2) for k in np.arange(n2 + 1) / n2]
    s = src[S["src"]]
    fr = [s.at(t) for t in ts]
    lead = [s.at(t + 0.045) for t in ts]
    cp = progress(np.unwrap([yaw_of(f["chest"]) for f in fr], period=360), 0, n1, n1 + n2)
    hp = progress(np.unwrap([yaw_of(f["hips"]) for f in lead], period=360), 0, n1, n1 + n2)
    tp = np.r_[np.arange(n1) / n1, 1 + np.arange(n2 + 1) / n2]
    out = []
    for i, f in enumerate(fr):
        la = f
        if "left" in S:
            ls, *lt = S["left"]
            la = src[ls].at(three(tp[i], lt))
        q = min(tp[i], 1) ** 2 if tp[i] <= 1 else 1 + (1 - (2 - tp[i]) ** 2)
        o = dict(hips=three(hp[i], S["hips"]), chest=three(cp[i], S["chest"]), hl=None, cl=None,
                 y=three(q, S["y"]), hand=f["hand"] * S["reach"], blade=unit(f["blade"]), lua=la["lua"], lla=la["lla"])
        # the lean turns with the body, so a bow stays a bow when the turn is made smaller
        o["hl"] = ry(o["hips"] - yaw_of(f["hips"])) @ lean(f["hips"], 12)
        o["cl"] = ry(o["chest"] - yaw_of(f["chest"])) @ lean(f["chest"], S["lean"])
        if "arm" in S:
            o["lua"], o["lla"] = free_arm(la["lua"], la["lla"], three(q, S["arm"]))
        if S.get("thrust"):
            # pulled back low beside the hip -> straight out in front of the shoulder
            e = q if q <= 1 else 1
            o["hand"] = np.array([1.05, -0.75, 0.95]) * (1 - e) + np.array([1.45, 0.95, -1.9]) * e
            o["blade"] = unit(np.array([-0.20 + 0.06 * e, 0.10 + 0.03 * e, -1.0]))
            o["cl"] = rot_vec(rx(-4 - 11 * e))
        else:
            o["hand"] = off_face(o["hand"])
            # "lift": hand held higher in the wind-up, so the blade passes over the head and not through it
            o["hand"] = o["hand"] + np.array([0, S.get("lift", 0) * (1 - min(tp[i], 1)), 0])
        out.append(o)
    return out, n1


def mix(a, b, k, via=None):
    """Between two targets. The hand travels around the chest (direction and distance), not through it."""
    o = {}
    for n in ("hips", "chest", "hl", "cl", "y"):
        o[n] = a[n] + (b[n] - a[n]) * k
    for n in ("lua", "lla"):
        o[n] = lerp_rot(a[n], b[n], k)

    def path(n, v):
        A, B = a[n], b[n]
        if v is None:
            d = slerp_dir(A, B, k)
        else:
            d = slerp_dir(slerp_dir(A, v, k), slerp_dir(v, B, k), k)
        return d * (np.linalg.norm(A) * (1 - k) + np.linalg.norm(B) * k)
    o["hand"] = path("hand", None if via is None else via[0])
    o["blade"] = path("blade", None if via is None else via[1])
    return o


# where hand and blade pass between hits (character space, relative to the chest)
VIA = {
    0: None,
    1: (np.array([-1.0, -0.6, -1.2]), np.array([-0.9, -0.5, -0.1])),
    2: (np.array([1.5, -0.2, -0.6]), np.array([1.0, 0.3, 0.3])),
    3: (np.array([-0.6, 0.6, -1.4]), np.array([-0.8, 0.6, -0.2])),
    4: (np.array([1.2, -0.7, -0.9]), np.array([0.25, -0.05, -1.0])),
    "H": (np.array([0.6, 1.0, -1.2]), np.array([0.3, 1.0, 0.2])),
    "G": (np.array([0.9, -0.3, -1.8]), np.array([0.2, 0.1, -1.0])),
}


BODY = ("hips", "chest", "hl", "cl", "y", "lua", "lla")
EARLY, EARLY_HAND = 7, 4  # frames before the 50% mark where body / sword start toward the next wind-up


def join(prev, coil, n, via):
    """Follow-through -> next coil. prev = the follow-through frames; the last EARLY of them already turn back.
    Returns (new follow-through frames, transition frames); the transition runs on without stopping."""
    def ease(i, early):  # i = frames after the 50% mark; starts gently, never rests
        u = np.clip((i + early) / (n + early), 0, 1)
        return 1 - (1 - u) ** 1.9 if u > 0 else 0.0

    def at(base, i):
        b, h = mix(base, coil, ease(i, EARLY)), mix(base, coil, ease(i, EARLY_HAND), via)
        return dict(h, **{k: b[k] for k in BODY})
    m = len(prev)
    tail = [at(f, j - m + 1) if j - m + 1 > -EARLY else f for j, f in enumerate(prev)]
    return tail, [at(prev[-1], k + 1) for k in range(n)]


def even_out(T, feet, lo, hi, amount=0.85):
    """Re-space frames lo..hi so the sword arm turns by about the same angle in each (no snap when played fast)."""
    for _ in range(4):
        _roll.clear()
        mats = []
        for i in range(max(0, lo - 4), hi + 1):
            r, _r = solve(dict(T[i], rate=30), *feet[i])
            if i >= lo:
                mats.append([r["UpperTorso"].T @ r["RightUpperArm"], r["RightUpperArm"].T @ r["RightLowerArm"], r["RightLowerArm"].T @ r["RightHand"]])
        cost = [max(np.linalg.norm(rot_vec(a.T @ b)) for a, b in zip(x, y)) + 0.02 for x, y in zip(mats, mats[1:])]
        c = np.r_[0, np.cumsum(cost)] / sum(cost)
        c = amount * c + (1 - amount) * np.linspace(0, 1, len(c))
        old = [dict(T[i]) for i in range(lo, hi + 1)]
        for j in range(1, len(c) - 1):
            x = np.interp(j / (len(c) - 1), c, np.arange(len(c)))
            a = int(min(x, len(old) - 2))
            m = mix(old[a], old[a + 1], x - a)
            T[lo + j] = dict(T[lo + j], hand=m["hand"], blade=m["blade"])


ARM = [("UpperTorso", "RightUpperArm"), ("RightUpperArm", "RightLowerArm"), ("RightLowerArm", "RightHand")]


def glide(sols, a, c):
    """Sword arm from frame a to frame c by its joints, the short way at an even speed. Goes straight if the blade
    stays clear of the body, else past the pose the hand path has on the way (the first one that is clear)."""
    def joints(i):
        return [sols[i][0][p].T @ sols[i][0][q] for p, q in ARM]
    A, C = joints(a), joints(c)
    best = None
    for mid in [None] + [a + round((c - a) * f) for f in (0.5, 0.4, 0.6, 0.3, 0.7, 0.2, 0.8)]:
        keys = [A, C] if mid is None else [A, joints(mid), C]
        size = [max(np.linalg.norm(rot_vec(x.T @ y)) for x, y in zip(k0, k1)) for k0, k1 in zip(keys, keys[1:])]
        at = np.r_[0, np.cumsum(size)] / sum(size)
        poses, bad = [], 0
        for i in range(a, c + 1):
            u = (i - a) / (c - a)
            j = min(int(np.searchsorted(at, u, side="right")) - 1, len(keys) - 2)
            k = (u - at[j]) / (at[j + 1] - at[j])
            r = dict(sols[i][0])
            for (p, q), x, y in zip(ARM, keys[j], keys[j + 1]):
                r[q] = r[p] @ lerp_rot(x, y, k)
            w = rt.fk(r, sols[i][1])
            bad += bool(inside(w, w["RightHand"].point(GRIP.p), w["RightHand"].r @ BLADE_IN_HAND))
            poses.append(r)
        score = (bad, sum(size))
        if best is None or score < best[0]:
            best = (score, poses, mid)
    print("join %d-%d: %d frames touch the body, arm turns %.0f degrees%s" % (a, c, best[0][0], np.degrees(best[0][1]), "" if best[2] is None else " (by way of %d)" % best[2]))
    for i, r in zip(range(a, c + 1), best[1]):
        sols[i] = (r, sols[i][1])


def clear_hands(sols):
    """Last pass on the finished poses: turn the hand the least amount that keeps the blade off the body, also
    halfway between two frames, and ease that turn in and out over the neighbours. Returns frames still touching."""
    cone = np.random.default_rng(2).normal(size=(40, 3))

    def hits(i, turn):
        r, root = sols[i]
        w = rt.fk(r, root)
        h = rot_exp(turn) @ r["RightHand"]
        wrist = w["RightHand"].point(rt.att("RightHand", "RightWrist"))
        return bool(inside(w, wrist + h @ GRIP_FROM_WRIST, h @ BLADE_IN_HAND))

    def between_hits(i):
        r0, r1 = sols[i][0], sols[i + 1][0]
        w = rt.fk({k: lerp_rot(r0[k], r1[k], 0.5) for k in r0}, (sols[i][1] + sols[i + 1][1]) / 2)
        return bool(inside(w, w["RightHand"].point(GRIP.p), w["RightHand"].r @ BLADE_IN_HAND))
    n = len(sols)
    for _ in range(10):
        bad = {i for i in range(n) if hits(i, np.zeros(3))}
        for i in range(n - 1):
            if between_hits(i):
                bad |= {i, i + 1}
        if not bad:
            return 0
        fix = np.zeros((n, 3))
        for i in bad:
            fix[i] = next((unit(c) * np.radians(a + 4) for a in range(0, 80, 4) for c in cone if not hits(i, unit(c) * np.radians(a + 4))), np.zeros(3))
        for i in range(n):
            k = np.exp(-((np.arange(n) - i) / 3.0) ** 2) * (np.linalg.norm(fix, axis=1) > 0)
            if k.max() > 0.02:
                turn = (fix * k[:, None]).sum(0) / k.sum() * k.max()
                sols[i] = (dict(sols[i][0], RightHand=rot_exp(turn) @ sols[i][0]["RightHand"]), sols[i][1])
    return len(bad)


def feet_track(n, events, start):
    """Foot z/lift per frame from (frame0, frame1, z, lift) moves."""
    z, h = np.full(n, float(start)), np.zeros(n)
    for f0, f1, to, up in events:
        f0, f1 = int(round(f0)), int(round(f1))
        a = z[f0]
        for i in range(f0, n):
            k = min((i - f0) / max(f1 - f0, 1), 1)
            z[i] = a + (to - a) * (smooth(k) if up else k)
            if i <= f1:
                h[i] = up * np.sin(np.pi * k)
    return z, h


LEG = {s: (np.linalg.norm(rt.att(s + "UpperLeg", s + "Knee") - rt.att(s + "UpperLeg", s + "Hip")),
           np.linalg.norm(rt.att(s + "LowerLeg", s + "Ankle") - rt.att(s + "LowerLeg", s + "Knee"))) for s in ("Left", "Right")}
SH = rt.att("RightUpperArm", "RightElbow") - rt.att("RightUpperArm", "RightShoulder")
ARM1, ARM2 = np.linalg.norm(SH), np.linalg.norm(rt.att("RightLowerArm", "RightWrist") - rt.att("RightLowerArm", "RightElbow"))
ANKLE_Y = -3.0 - 0.19 + 0.15 + 0.106  # floor under the root, foot half height, ankle


def turned(m, part, up_joint, low_joint, want):
    """Turn a limb part the shortest way so its bone points along `want`."""
    bone = rt.att(part, low_joint) - rt.att(part, up_joint)
    return between(m @ bone, want) @ m


def limb_rot(part, up_joint, low_joint, a, b, zhint):
    """Rotation of a limb part whose two joints must sit at a and b."""
    local = rt.att(part, low_joint) - rt.att(part, up_joint)
    fy = frame_y_z(-(b - a), zhint)
    ly = frame_y_z(-local, np.array([0.0, 0, 1]))
    return fy @ ly.T


NEAR = 1.0  # studs, closest the wrist comes to the shoulder (full reach is 1.73)
LIMIT = 95  # degrees the wrist may turn the blade away from where a straight wrist holds it
_roll = {}


def carried(part, m, pull, rate):
    """Keep a limb part's roll close to the frame before; pull (0..1) = how fast it goes to the roll in m."""
    y, z0, z = m[:, 1], m[:, 2], _roll.get(part)
    if z is None:
        z = z0
    z = unit(z - y * (z @ y))
    a = np.arctan2(np.cross(z, z0) @ y, z @ z0) * pull
    a = np.clip(a, -np.radians(rate), np.radians(rate))
    z = rot_exp(y * a) @ z
    _roll[part] = z
    return frame_y_z(y, z)


def roll_to_blade(la, blade):
    """Roll the forearm so the blade lies on the side the hand holds it; returns the arm and how clear that side is."""
    y = la[:, 1]
    have, want = la @ BLADE_IN_HAND, unit(blade)
    have, want = have - y * (have @ y), want - y * (want @ y)
    size = np.linalg.norm(want)
    if size < 1e-3:
        return la, 0.0
    return rot_exp(y * np.arctan2(np.cross(have, want) @ y, have @ want)) @ la, size


def solve(t, fz, fh, rz, rh, sway):
    """Targets -> world rotations of all 15 parts and the Root offset."""
    r = {"LowerTorso": rot_exp(t["hl"]) @ ry(t["hips"]), "UpperTorso": rot_exp(t["cl"]) @ ry(t["chest"])}
    look = np.clip(t["chest"] * 0.3, -20, 22)
    r["Head"] = rot_exp(t["cl"] * 0.35) @ ry(look)
    root = np.array([0.0, t["y"], sway])
    for p in rt.SOURCE:
        r.setdefault(p, np.eye(3))
    r["LeftUpperArm"] = r["UpperTorso"] @ t["lua"]
    r["LeftLowerArm"] = r["LeftUpperArm"] @ t["lla"]
    r["LeftHand"] = r["LeftLowerArm"]
    w = rt.fk(r, root)
    # sword arm
    ut = w["UpperTorso"]
    sh = ut.point(rt.att("UpperTorso", "RightShoulder"))
    grip = ut.p + t["hand"]
    hand_r = r["UpperTorso"]
    pole = r["UpperTorso"] @ np.array([0.7, -0.7, 0.35])
    # the elbow keeps to the side it was on, so it cannot flip when the hand passes straight in front of it
    rest = pole
    if "elbow" in _roll:
        pole = unit(_roll["elbow"] + 0.22 * rest)
    for _ in range(6):
        wrist = grip - hand_r @ GRIP_FROM_WRIST
        away = wrist - sh  # never folded up tight: the elbow would have to spin
        if np.linalg.norm(away) < NEAR:
            wrist = sh + unit(away) * NEAR
        elbow, wrist = rt.two_bone(sh, wrist, pole, ARM1, ARM2)
        ua = limb_rot("RightUpperArm", "RightShoulder", "RightElbow", sh, elbow, r["UpperTorso"][:, 2])
        la = limb_rot("RightLowerArm", "RightElbow", "RightWrist", elbow, wrist, ua[:, 2])
        la, side = roll_to_blade(la, t["blade"])
        hand_r = between(la @ BLADE_IN_HAND, t["blade"]) @ la
    axis = unit(wrist - sh)
    side_dir = (elbow - sh) - axis * ((elbow - sh) @ axis)
    if np.linalg.norm(side_dir) > 0.05:
        _roll["elbow"] = unit(side_dir)
    ua, la = carried("ua", ua, 0.35, t["rate"]), carried("la", la, 0.9 * np.clip((side - 0.3) * 1.7, 0, 1), t["rate"])
    # re-seat the elbow for the rolled upper arm (its shoulder joint sits beside the bone)
    for _ in range(4):
        sh_off = rt.att("RightUpperArm", "RightShoulder")
        el = sh + ua @ (rt.att("RightUpperArm", "RightElbow") - sh_off)
        la = turned(la, "RightLowerArm", "RightElbow", "RightWrist", wrist - el)
        got = el + la @ (rt.att("RightLowerArm", "RightWrist") - rt.att("RightLowerArm", "RightElbow"))
        miss = wrist - got
        ua = between(el - sh, el + miss - sh) @ ua
    straight = la @ BLADE_IN_HAND
    v = rot_vec(between(straight, t["blade"]))
    a = np.degrees(np.linalg.norm(v))
    t["bend"] = a
    if a > LIMIT:
        v = v * LIMIT / a
    hand_r = rot_exp(v) @ la
    t["held"] = hand_r @ BLADE_IN_HAND
    r["RightUpperArm"], r["RightLowerArm"], r["RightHand"] = ua, la, hand_r
    # legs: right in front, left behind, toes and knees along the stance
    for s, z, h, x, toe in (("Right", fz, fh, 0.30, min(t["hips"] * 0.35, 22)), ("Left", rz, rh, -0.38, 35 + t["hips"] * 0.4)):
        hip = w["LowerTorso"].point(rt.att("LowerTorso", s + "Hip"))
        ankle = np.array([x, ANKLE_Y + h, z])
        toes = ry(toe) @ np.array([0, 0, -1.0])
        knee, got = rt.two_bone(hip, ankle, toes + np.array([0.12 if s == "Right" else -0.12, 0, 0]), *LEG[s])
        # roll from the knee's hinge, which stays level: a thigh pointing straight ahead must not flip
        hinge = ry(toe)[:, 0]
        r[s + "UpperLeg"] = limb_rot(s + "UpperLeg", s + "Hip", s + "Knee", hip, knee, np.cross(hinge, hip - knee))
        r[s + "LowerLeg"] = limb_rot(s + "LowerLeg", s + "Knee", s + "Ankle", knee, got, np.cross(hinge, knee - got))
        # back heel comes up when the leg is long
        heel = np.clip((z - 0.7) * 28, 0, 30) if s == "Left" else 0
        r[s + "Foot"] = ry(toe) @ rx(-heel - h * 25)
    return r, root


BOXES = {p: np.array(h) * 1.12 for p, h in rt.BODY_BOXES.items()}
for _s in ("Left", "Right"):
    BOXES[_s + "UpperArm"] = np.array([0.40, 0.56, 0.40])
BOXES["LeftLowerArm"], BOXES["LeftHand"] = np.array([0.38, 0.54, 0.38]), np.array([0.38, 0.18, 0.38])
BOXES["LeftUpperLeg"] = BOXES["RightUpperLeg"] = np.array([0.42, 0.55, 0.42])
BOXES["LeftLowerLeg"] = BOXES["RightLowerLeg"] = np.array([0.4, 0.55, 0.4])


def inside(w, a, d):
    p, q = a + d * rt.GAME_BLADE[0], a + d * rt.GAME_BLADE[1]
    return [n for n, h in BOXES.items() if rt.seg_box_hits(p, q, w[n], h)]


def clear_blade(targets, feet):
    """Turn the blade the least amount that takes it out of the body, spread over neighbouring frames."""
    n = len(targets)
    cone = [np.array(v, float) for v in np.random.default_rng(1).normal(size=(60, 3))]
    for _ in range(12):
        fix, bad = [np.zeros(3)] * n, 0
        _roll.clear()
        for i, t in enumerate(targets):
            r, root = solve(t, *feet[i])
            w = rt.fk(r, root)
            g = w["RightHand"].point(GRIP.p)
            if not inside(w, g, t["held"]):
                continue
            bad += 1
            best = None
            for ang in range(4, 90, 4):
                for c in cone:
                    ax = unit(np.cross(t["held"], c))
                    if not inside(w, g, rot_exp(ax * np.radians(ang)) @ t["held"]):
                        best = ax * np.radians(ang + 3)
                        break
                if best is not None:
                    break
            fix[i] = best if best is not None else np.zeros(3)
        if not bad:
            break
        for i in range(n):
            wsum, v = 0.0, np.zeros(3)
            for j in range(max(0, i - 6), min(n, i + 7)):
                k = np.exp(-((i - j) / 2.5) ** 2)
                v, wsum = v + k * fix[j], wsum + k
            v = v / wsum
            if np.linalg.norm(fix[i]) > np.linalg.norm(v):
                v = fix[i]
            targets[i] = dict(targets[i], blade=unit(rot_exp(v) @ targets[i]["blade"]))
    return bad


TIP = 5.85  # studs in front at contact


def set_reach(frames, n1, side, back, raise_max):
    """Bring the tip to TIP studs ahead and `side` studs to the right (seen past the shoulder) at contact: first by
    pulling the hand back at most `back` studs, the rest by raising the point, as if the cut landed a moment earlier."""
    base = [(f["hand"], f["blade"]) for f in frames]
    pull = turn = pitch = 0.0
    for _ in range(25):
        t = dict(frames[n1], rate=180)
        _roll.clear()
        r, root = solve(t, FRONT, 0, REAR, 0, SWAY)
        w = rt.fk(r, root)
        tip = w["RightHand"].point(GRIP.p) + t["held"] * rt.GAME_BLADE[1]
        over = -TIP - tip[2]  # > 0: too far
        new = np.clip(pull + 0.5 * over, 0, back)
        pitch = np.clip(pitch + 0.12 * (over - (new - pull)), 0, raise_max)
        pull = new
        turn -= 0.5 * np.arctan2(side - tip[0], -tip[2])
        for i, (f, (h, d)) in enumerate(zip(frames, base)):
            k = np.exp(-((i - n1) / (4.0 if i < n1 else 5.0)) ** 2)
            right = unit(np.array([-d[2], 0, d[0]]))
            f["hand"] = ry(np.degrees(turn) * k * 0.5) @ h + np.array([0, 0, pull * k])
            f["blade"] = rot_exp(right * pitch * k) @ ry(np.degrees(turn) * k) @ d


def aim(frames, n1, yaw_fix=True):
    """Turn the whole sword path about the vertical so the tip is in front of the body at contact."""
    for _ in range(4):
        t = dict(frames[n1], rate=180)
        _roll.clear()
        r, root = solve(t, FRONT, 0, REAR, 0, SWAY)
        w = rt.fk(r, root)
        g = w["RightHand"].point(GRIP.p)
        tip = g + t["blade"] * rt.GAME_BLADE[1]
        a = np.degrees(np.arctan2(tip[0], -tip[2]))
        for f in frames:
            f["hand"], f["blade"] = ry(a) @ f["hand"], ry(a) @ f["blade"]


def main():
    src = {"mx": Source(os.path.join(LOCAL, "mixamo", "mixamo_slash.json")),
           "tc": Source(os.path.join(MOCAP, "tc_sword/json/KBS_Sword_ATK_Combo_01_001_IP.json")),
           "tcm": Source(os.path.join(MOCAP, "tc_sword/json/KBS_Sword_ATK_Combo_01_001_IP.json"), mirror=True),
           "ch": Source(os.path.join(MOCAP, "ue_unarmed/json/MM_ChargedAttack.json"))}
    ntr = int(round(TRANS * FPS))
    T, marks = [], []
    fe, re_ = [], []  # foot moves: (frame0, frame1, z, lift)
    prev = GUARD
    for i, S in enumerate(STRIKES):
        sw, n1 = swing_frames(S, src, SWING, CANCEL)
        if not S.get("thrust"):
            aim(sw, n1)
        set_reach(sw, n1, S.get("side", 0.0), S.get("back", 0.45), S.get("raise", 0.6))
        f0 = len(T)
        if i == 0:
            T += [mix(prev, sw[0], k / ntr, VIA[i]) for k in range(ntr)]
        else:
            c = marks[-1]["contact"]
            tail, go = join(T[c + 1:], sw[0], ntr, VIA[i])
            T[c + 1:] = tail
            T += go
        coil = len(T)
        T += sw
        contact, end = coil + n1, len(T) - 1
        marks.append(dict(start=f0, coil=coil, contact=contact, end=end))
        re_ += [(max(f0 - 5, 0), f0 + 15, GATHER, 0.28), (coil + 2, contact, REAR if i < 4 else 1.6, 0 if i < 4 else 0.3)]  # the thrust hops into the lunge
        land = (FRONT if i < 4 else -1.6)
        step = (1.5 if i < 4 else 3.0) / (0.4 * W) / FPS  # body travel per frame during the lunge
        fe += [(coil - 9, contact - 2, land - 2 * step, 0.35), (contact - 2, contact, land, 0)]
        prev = sw[-1]
    # after the thrust: draw the blade back and settle into the guard, then stand in it
    f0 = len(T)
    for k in range(1, 30):
        T.append(mix(prev, GUARD, smooth(k / 29), VIA["G"]))
    T += [dict(GUARD)] * 6
    re_ += [(f0 + 2, f0 + 16, GUARD_FEET[1], 0.18)]
    fe += [(f0 + 14, f0 + 26, GUARD_FEET[0], 0.12)]
    # heavy: guard -> gather -> leap -> chop
    h0 = len(T)
    follow = 0.24
    hs, n1 = swing_frames(HEAVY, src, 0.23, follow)
    aim(hs, n1)
    h_sway = len(T)
    nw = int(round((HEAVY_W - 0.23) * FPS))
    for k in range(nw):
        o = mix(GUARD, hs[0], smooth(k / nw), VIA["H"])
        u = k / nw
        o["y"] = -0.12 - 0.55 * np.sin(np.pi * min(u / 0.7, 1)) * (u < 0.7) + (0.57 * smooth((u - 0.7) / 0.3))
        T.append(o)
    coil = len(T)
    T += hs
    contact, end = coil + n1, len(T) - 1
    heavy = dict(start=h0, coil=coil, contact=contact, end=end)
    for k in range(1, 40):
        T.append(mix(hs[-1], GUARD, smooth(k / 39), VIA["G"]))
    T += [dict(GUARD)] * 8
    re_ += [(h0, h0 + 1, GUARD_FEET[1], 0), (h0 + 4, h0 + 18, 0.1, 0.2), (coil - 3, contact + 1, 1.25, 0.55), (end + 6, end + 22, GUARD_FEET[1], 0.15)]
    fe += [(h0, h0 + 1, GUARD_FEET[0], 0), (coil - 5, contact - 1, -1.35, 0.75), (end + 20, end + 32, GUARD_FEET[0], 0.12)]

    n = len(T)
    fz, fh = feet_track(n, fe, GUARD_FEET[0])
    rz, rh = feet_track(n, re_, GUARD_FEET[1])
    # hips ride between the feet, a little toward the front one
    sway = 0.55 * fz + 0.45 * rz
    sway = np.where(np.arange(n) < h_sway, np.clip(sway, SWAY, 0.2), np.clip(sway, -0.28, 0.2))
    sway = np.convolve(np.pad(sway, 4, mode="edge"), np.ones(9) / 9, mode="valid")
    feet = [(fz[i], fh[i], rz[i], rh[i], sway[i]) for i in range(n)]
    # degrees per frame an arm may roll: slow between hits, because a combo plays those frames about 3 times faster
    marks.append(heavy)
    if "--debug" in sys.argv:
        _roll.clear()
        for i in range(n):
            r, root = solve(dict(T[i], rate=28), *feet[i])
            w = rt.fk(r, root)
            if 24 <= i <= 36 or 110 <= i <= 120:
                d = r["UpperTorso"].T @ (w["RightHand"].point(rt.att("RightHand", "RightWrist")) - w["UpperTorso"].point(rt.att("UpperTorso", "RightShoulder")))
                print(i, "wrist from shoulder", np.round(d, 2), "%.2f" % np.linalg.norm(d), "elbow side", np.round(r["UpperTorso"].T @ _roll["elbow"], 2))
    for i in range(n):
        near = any(m["coil"] - 2 <= i <= m["end"] for m in marks)
        T[i] = dict(T[i], rate=28 if near else 12)
    for m in marks[:5]:
        even_out(T, feet, m["start"], m["coil"])
        even_out(T, feet, m["coil"], m["contact"])
        even_out(T, feet, m["contact"], m["end"], 0.6)
    left = clear_blade(T, feet)
    rows, info = [], []
    _roll.clear()
    sols = []
    for i in range(n):
        if i in [m["coil"] for m in marks[:5]]:
            _roll.clear()  # each cut starts from the arm's natural roll, not from what the last cut left behind
        sols.append(solve(T[i], *feet[i]))
    for m in marks[:5]:
        glide(sols, m["start"] - 1 if m["start"] else 0, m["coil"])
    left = clear_hands(sols)
    for i in range(n):
        r, root = sols[i]
        w = rt.fk(r, root)
        rows.append(rt.joint_row(w, root))
        g = w["RightHand"].point(GRIP.p)
        info.append((g + w["RightHand"].r @ BLADE_IN_HAND * rt.GAME_BLADE[1], w))
    for a, b in zip(rows, rows[1:]):  # keep neighbouring quaternions on the same side
        for j in range(15):
            if np.dot(a[j * 4:j * 4 + 4], b[j * 4:j * 4 + 4]) < 0:
                b[j * 4:j * 4 + 4] = [-v for v in b[j * 4:j * 4 + 4]]
    bend = [t["bend"] for t in T]
    print("wrist turned past %d degrees in %d frames: %s" % (LIMIT, sum(b > LIMIT for b in bend), [(i, round(b)) for i, b in enumerate(bend) if b > LIMIT][::4]))
    write(rows, marks)
    print("frames %d, blade still inside the body in %d" % (n, left))
    for i, m in enumerate(marks):
        c = m["contact"]
        print("hit %s start %.3f coil %.3f contact %.3f end %.3f tip %s chest %.0f hips %.0f" % (
            i + 1 if i < 5 else "H", m["start"] / FPS, m["coil"] / FPS, c / FPS, m["end"] / FPS, np.round(info[c][0], 2), T[c]["chest"], T[c]["hips"]))


def write(rows, marks):
    L = ["--!strict", "-- GENERATED by tools/mocap/build_sword_mocap.py (T.C. Sword, Mixamo and Unreal template sources: licensed, keep out of git).",
         "-- Per frame: 15 joint Transforms as quaternions (x, y, z, w) in `joints` order, then the Root offset (x, y, z).",
         "return {", '\tsource = "SwordMocap",', "\tfps = %d," % FPS, "\tlength = %.4f," % ((len(rows) - 1) / FPS),
         "\tjoints = { %s }," % ", ".join('"%s"' % j for j in rt.JOINT_ORDER),
         next(line for line in open(os.path.join(rt.REPO, "src/Shared/Mocap/TCSwordCombo.luau")).read().split("\n") if line.startswith("\tgrip = ")),
         "\tstrikes = { %s }," % ", ".join("%.3f" % (m["contact"] / FPS) for m in marks), "\tstrikeLimbs = {  },", "\tframes = {"]
    L += ["\t\t{ " + ", ".join("%g" % v for v in r) + " }," for r in rows] + ["\t},", "}", ""]
    with open(os.path.join(rt.REPO, "src/Shared/Mocap/TCSwordMocap.luau"), "w", newline="\n") as f:
        f.write("\n".join(L))


if __name__ == "__main__":
    main()

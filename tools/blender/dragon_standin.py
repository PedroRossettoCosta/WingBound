"""T-084. Adds the 48-bone skeleton of docs/dragon-v3-plan.md to a copy of the V2 Red, to animate on until Red V3 is there.

    python tools/blender/dragon_standin.py <WB_DragonV2_Medium_Red.glb> <out.glb>
No Blender needed. Mesh, textures and old joint places stay; the bones, the weights and the (dropped) old poses change.
Do not commit the output. Red only: the places below are Red's (3D Artist's build_dragon_v2.py), in its axes:
x to the side, y to the back, z up, head at -y. The file's own L is at -x.
"""
import json
import struct
import sys

import numpy as np

V = lambda *p: np.array(p, float)  # noqa: E731
SIDES = (("L", -1.0), ("R", 1.0))
CHEST, HIPS = V(0, -0.48, 5.43), V(0, 1.12, 5.27)
NECK = [V(0, -3.85, 5.95), V(0, -4.45, 7.95), V(0, -4.15, 9.75), V(0, -4.75, 10.45)]
TAIL = [V(0, 2.35, 5.05), V(0, 8.65, 3.30), V(0, 12.05, 3.40), V(0, 15.05, 4.45), V(0, 16.25, 5.20), V(0, 17.45, 5.95)]
FORE = [V(1.95, -2.45, 4.85), V(2.10, -1.85, 3.05), V(1.95, -2.55, 1.05), V(2.00, -2.95, 0.38)]
HIND = [V(1.75, 2.30, 4.80), V(1.95, 1.45, 3.15), V(1.88, 2.85, 1.65), V(1.92, 2.20, 0.38)]
ARM = [V(1.42, -1.15, 5.65), V(3.45, 0.55, 8.15), V(5.85, -0.15, 13.30)]
MIDS = [V(12.0, -0.15, 15.55), V(11.3, 2.10, 12.95), V(9.4, 3.05, 11.10), V(7.1, 2.95, 9.60)]
TIPS = [V(18.3, 1.45, 13.85), V(15.9, 5.20, 10.10), V(12.1, 6.45, 8.20), V(8.1, 6.15, 7.45)]
FLANK = [V(1.32, -1.0, 5.45), V(1.22, 0.55, 5.20), V(1.20, 2.50, 4.95)]


def smooth(x, a, b):
    k = np.clip((x - a) / (b - a), 0, 1)
    return k * k * (3 - 2 * k)


def along(p, line):
    """For every point: how far along the bent line its nearest place is (1.5 = middle of the second piece), and the gap."""
    best, at = np.full(len(p), 1e9), np.zeros(len(p))
    for i, (a, b) in enumerate(zip(line, line[1:])):
        t = np.clip((p - a) @ (b - a) / ((b - a) @ (b - a)), 0, 1)
        d = np.linalg.norm(p - a - t[:, None] * (b - a), axis=1)
        near = d < best
        best[near], at[near] = d[near], i + t[near]
    return at, best


def chain(at, names, soft):
    """Shares for a row of joints: names[i] takes over around at = i, over +-soft."""
    on = [np.ones(len(at))] + [smooth(at, i - soft, i + soft) for i in range(1, len(names))] + [np.zeros(len(at))]
    return {n: on[i] - on[i + 1] for i, n in enumerate(names)}


def curve(points, steps):
    """The wing builder's own finger curve (Catmull-Rom)."""
    q, out = [points[0], *points, points[-1]], []
    for i in range(len(points) - 1):
        for s in range(steps + (i == len(points) - 2)):
            t, (a, b, c, d) = s / steps, q[i:i + 4]
            out.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    return np.array(out)


def on_curve(c, u):
    f = u * (len(c) - 1)
    i = min(len(c) - 2, int(f))
    return c[i] + (c[i + 1] - c[i]) * (f - i)


def sheet():
    """Points of the right wing's skin, as built: place, span 0..3 (3 = last finger to flank), v across it, u outward."""
    curves = [curve([ARM[2], m, t], 6) for m, t in zip(MIDS, TIPS)] + [curve(FLANK, 6)]
    normal = np.cross(curves[0][-1] - curves[0][0], curves[-1][-1] - curves[0][0])
    normal *= np.sign(normal[2]) / np.linalg.norm(normal)
    place, info = [], []
    for u in np.linspace(0, 1, 9):
        thick = 0.068 * (1 - u) + 0.036 * u
        for s in range(4):
            a, b = curves[s], curves[s + 1]
            for v in np.linspace(0, 1, 13):
                arc = np.sin(v * np.pi)
                length = 0.5 * (np.linalg.norm(a[-1] - a[0]) + np.linalg.norm(b[-1] - b[0]))
                pull = min(0.46, 0.18 * np.linalg.norm(b[-1] - a[-1]) / max(1, length))
                e = u * (1 - pull * max(arc, 0) ** 0.9 * u ** 1.35)
                p = on_curve(a, e) * (1 - v) + on_curve(b, e) * v + normal * 0.38 * np.sin(u * np.pi) * arc
                for half in (0.5, -0.5):
                    place.append(p + normal * thick * half)
                    info.append((s, v, e))
    return np.array(place), np.array(info), curves


def add(into, more, share):
    for n, w in more.items():
        into[n] = into.get(n, 0) + w * share


def trunk(p):
    """Body, Chest and Hips by place. The saddle on the back stays on Body."""
    chest, hips = 1 - smooth(p[:, 1], -1.9, 0.5), smooth(p[:, 1], 0.4, 2.3)
    seat = smooth(p[:, 2], 5.7, 6.3) * (1 - smooth(np.abs(p[:, 0]), 1.2, 1.9)) * smooth(p[:, 1], -3.1, -2.5) * (1 - smooth(p[:, 1], 0.5, 1.2))
    chest, hips = chest * (1 - seat), hips * (1 - seat)
    return {"Chest": chest, "Hips": hips, "Body": 1 - chest - hips}


def finger(i, u, side):
    """Shares along finger i, u from wrist (0) to tip (1)."""
    name = "Wing%s_Finger%d" % (side, i + 1)
    out, tip = smooth(u, 0.0, 0.16), smooth(u, 0.38, 0.62)
    return {"Wing%s_Outer" % side: 1 - out, name: out * (1 - tip), name + "_Tip": out * tip}


def arm(p, side):
    at, _ = along(p, ARM)
    share = chain(at, ["Wing%s_Shoulder" % side, "Wing%s_Forearm" % side], 0.3)
    hand = smooth(at, 1.78, 2.0)
    share["Wing%s_Forearm" % side] = share["Wing%s_Forearm" % side] * (1 - hand)
    share["Wing%s_Outer" % side] = hand
    return share


def split_old(p, old):
    """Points of the body mesh: every old joint's share goes on to its new neighbours in the same limb."""
    new, both = {}, np.abs(p) * [1, 0, 0] + p * [0, 1, 1]
    # the V2 file mixes neighbours that only stand close together: claws of front and hind feet, the chest and one leg
    old = {n: w.copy() for n, w in old.items()}
    legs = [n for n in old if n.startswith("Leg")]
    low = (p[:, 2] < 1.5) | ((p[:, 2] < 2.4) & (np.abs(p[:, 0]) > 0.9))  # nothing but legs down here
    for n in old:
        old[n][low] = 0
    for n in legs:
        old[n][low & ((p[:, 1] < -0.75) == (n[3] == "F")) & ((p[:, 0] < 0) == (n[4] == "L"))] = 1
        middle = old[n] * (1 - smooth(np.abs(p[:, 0]), 0.35, 1.2)) * smooth(p[:, 2], 1.6, 2.4)
        old[n] -= middle
        old["Body"] += middle
    add(new, trunk(p), old["Body"] + old["Root"])
    line = np.array(NECK)
    step = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))])
    at = along(p, NECK)[0]
    third = np.interp(at, range(4), step) / step[-1] * 3
    add(new, chain(third, ["Neck", "Neck2", "Neck3"], 0.4), old["Neck"])
    add(new, {"Head": 1.0}, old["Head"])
    add(new, {"Jaw": 1.0}, old["Jaw"])
    hips = smooth(p[:, 1], 2.0, 4.8)  # the root of the tail grows out of the hips
    add(new, {"Hips": 1 - hips, "Tail1": hips}, old["Tail1"])
    for n in ("Tail2", "Tail3"):
        add(new, {n: 1.0}, old[n])
    add(new, chain(along(p, TAIL[3:] + [V(0, 19.4, 7.0)])[0], ["Tail4", "Tail5", "Tail6"], 0.35), old["Tail4"])
    near = 1 - smooth(along(both, ARM)[1], 0.75, 1.15)  # the V2 file ties the top of the haunch to the wing: undo that
    for s, _ in SIDES:
        wings = old["Wing%s_Shoulder" % s] + old["Wing%s_Outer" % s]
        add(new, arm(both, s), wings * near)
        haunch = 0.5 * smooth(p[:, 1], 0.5, 1.2)
        add(new, {"LegB" + s: haunch}, wings * (1 - near))
        add(new, trunk(p), wings * (1 - near) * (1 - haunch))
        for leg, line in (("LegF" + s, FORE), ("LegB" + s, HIND)):
            add(new, chain(along(both, line)[0], [leg, leg + "_Shin", leg + "_Foot"], 0.3), old[leg])
    return new


def wing(p):
    """Points of the wing mesh: skin between two fingers follows both, inner skin arm, trunk and last finger."""
    place, info, curves = sheet()
    new, kinds = {}, {"skin": 0, "finger": 0, "thumb": 0}
    names = {}
    for side, sign in SIDES:
        mine = np.where(p[:, 0] * sign > 0)[0]
        q = p[mine] * [sign, 1, 1]
        gap = np.linalg.norm(q[:, None] - place[None], axis=2)
        near, off, tube = gap.argmin(1), gap.min(1), np.full(len(q), 9.0)
        skin = off < 0.004
        for c in curves[:4]:
            tube = np.minimum(tube, along(q, list(c) + [c[-1] * 2 - c[-2]])[1])
        skin |= (tube > 0.45) & (off < 0.6) & ~((q[:, 2] > ARM[2][2]) & (q[:, 0] < 7))  # the rim of the skin, not a finger
        kinds["skin"] += int(skin.sum())
        s, v, u = info[near].T
        for k in range(len(q)):
            w = {}
            if skin[k] and s[k] < 3:
                add(w, finger(int(s[k]), u[k], side), 1 - v[k])
                add(w, finger(int(s[k]) + 1, u[k], side), v[k])
            elif skin[k]:
                held = (1 - u[k]) ** 4 * smooth(v[k], 0, 0.15) * (1 - smooth(v[k], 0.85, 1))  # near the arm
                a = {n: float(x[0]) for n, x in arm((q[k])[None], side).items()}
                body = {n: float(x[0]) for n, x in trunk(q[k][None]).items()}
                add(w, a, held)
                add(w, finger(3, u[k], side), (1 - held) * (1 - smooth(v[k], 0, 1)))
                add(w, body, (1 - held) * smooth(v[k], 0, 1))
            else:
                found = []
                for i, c in enumerate(curves[:4]):
                    out = (c[-1] - c[-2]) / np.linalg.norm(c[-1] - c[-2])
                    at, d = along(q[k][None], list(c) + [c[-1] + out * 1.2])
                    found.append((d[0], i, min(1, at[0] / 12)))
                d, i, at = min(found)
                if d > 0.36 and q[k][2] > ARM[2][2] and q[k][0] < 7:
                    w = {"Wing%s_Outer" % side: 1.0}
                    kinds["thumb"] += 1
                else:
                    w = finger(i, at, side)
                    kinds["finger"] += 1
            names[mine[k]] = w
    for k, w in names.items():
        for n, x in w.items():
            new.setdefault(n, np.zeros(len(p)))[k] = x
    print("wing points:", kinds)
    return new


def main():
    source, target = sys.argv[1:3]
    raw = open(source, "rb").read()
    size = struct.unpack("<I", raw[12:16])[0]
    j, blob = json.loads(raw[20:20 + size]), bytearray(raw[28 + size:])
    data = bytes(blob)  # reads come from here, writes go to blob
    if "Red" not in source:
        sys.exit("Red only: the joint places in this file are Red's")
    nodes = j["nodes"]
    index = {n["name"]: i for i, n in enumerate(nodes)}
    up = {c: i for i, n in enumerate(nodes) for c in n.get("children", [])}

    def local(n):
        x, y, z, w = n.get("rotation", [0, 0, 0, 1])
        m = np.eye(4)
        m[:3, :3] = [[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]
        m[:3, 3] = n.get("translation", [0, 0, 0])
        return m

    def world(i):
        return world(up[i]) @ local(nodes[i]) if i in up else local(nodes[i])
    old_names = [nodes[i]["name"] for i in j["skins"][0]["joints"]]
    rest = {n: world(index[n]) for n in old_names}
    parent = {n: nodes[up[index[n]]]["name"] for n in old_names}
    for n in ("Body", "Neck", "Head", "Tail1", "LegFR", "LegBR", "WingR_Shoulder", "WingR_Outer"):  # are these really Red's places?
        want = {"Body": TAIL[0], "Neck": NECK[0], "Head": NECK[3], "Tail1": TAIL[0], "LegFR": FORE[0], "LegBR": HIND[0], "WingR_Shoulder": ARM[0], "WingR_Outer": ARM[2]}[n]
        assert np.abs(rest[n][:3, 3] - [want[0], want[2], -want[1]]).max() < 0.02, (n, rest[n][:3, 3], want)

    def joint(name, at, above):
        m = np.eye(4)
        m[:3, 3] = at[0], at[2], -at[1]
        rest[name], parent[name] = m, above
    length = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(np.array(NECK), axis=0), axis=1))])
    third = [np.array([np.interp(length[-1] * k / 3, length, np.array(NECK)[:, a]) for a in range(3)]) for k in (1, 2)]
    joint("Chest", CHEST, "Body")
    joint("Hips", HIPS, "Body")
    joint("Neck2", third[0], "Neck")
    joint("Neck3", third[1], "Neck2")
    joint("Tail5", TAIL[4], "Tail4")
    joint("Tail6", TAIL[5], "Tail5")
    parent.update(Neck="Chest", Head="Neck3", Tail1="Hips")
    for s, sign in SIDES:
        side = [sign, 1, 1]
        joint("Wing%s_Forearm" % s, ARM[1] * side, "Wing%s_Shoulder" % s)
        parent.update({"Wing%s_Shoulder" % s: "Chest", "Wing%s_Outer" % s: "Wing%s_Forearm" % s, "LegF" + s: "Chest", "LegB" + s: "Hips"})
        for i in range(4):
            f = "Wing%s_Finger%d" % (s, i + 1)
            joint(f, ARM[2] * side, "Wing%s_Outer" % s)
            joint(f + "_Tip", MIDS[i] * side, f)
        for leg, line in (("LegF" + s, FORE), ("LegB" + s, HIND)):
            joint(leg + "_Shin", line[1] * side, leg)
            joint(leg + "_Foot", line[2] * side, leg + "_Shin")
    names = list(rest)
    assert len(names) == 49, len(names)  # 48 and Root

    # ---- weights
    def view(i):
        a = j["accessors"][i]
        v = j["bufferViews"][a["bufferView"]]
        kind = {5126: np.float32, 5121: np.uint8}[a["componentType"]]
        return np.frombuffer(data, kind, a["count"] * {"VEC3": 3, "VEC4": 4}[a["type"]], v.get("byteOffset", 0) + a.get("byteOffset", 0)).reshape(a["count"], -1)
    parts = j["meshes"][0]["primitives"]
    points, shares, sizes, tris = [], [], [], []
    for k, part in enumerate(parts):
        at = part["attributes"]
        q = view(at["POSITION"]).astype(float)
        p = np.stack([q[:, 0], -q[:, 2], q[:, 1]], 1)
        a = j["accessors"][part["indices"]]
        v = j["bufferViews"][a["bufferView"]]
        kind = {5123: np.uint16, 5125: np.uint32}[a["componentType"]]
        tris.append(np.frombuffer(data, kind, a["count"], v.get("byteOffset", 0) + a.get("byteOffset", 0)).reshape(-1, 3).astype(int) + sum(sizes))
        if k == 1:
            new = wing(p)
        else:
            old = {n: np.zeros(len(p)) for n in old_names}
            for slot, w in zip(view(at["JOINTS_0"]).T, view(at["WEIGHTS_0"]).T):
                for i, n in enumerate(old_names):
                    old[n] += w * (slot == i)
            new = split_old(p, old)
        table = np.zeros((len(p), len(names)))
        for n, w in new.items():
            table[:, names.index(n)] = w
        points.append(p)
        shares.append(table)
        sizes.append(len(p))
    p, table, tri = np.concatenate(points), np.concatenate(shares), np.concatenate(tris)
    # one round of smoothing over the surface; points at the same place (texture seams) stay together
    _, same = np.unique(np.round(p, 3), axis=0, return_inverse=True)
    same = same.ravel()
    count = same.max() + 1
    mean = np.zeros((count, len(names)))
    np.add.at(mean, same, table)
    mean /= np.bincount(same)[:, None]
    edge = np.unique(np.sort(np.concatenate([same[tri[:, [0, 1]]], same[tri[:, [1, 2]]], same[tri[:, [2, 0]]]]), axis=1), axis=0)
    edge = edge[edge[:, 0] != edge[:, 1]]

    def four(w):
        w = np.where(w >= np.sort(w, axis=1)[:, -4:-3], w, 0)
        w[w < 0.004] = 0
        return w / w.sum(1, keepdims=True)
    for _ in range(2):
        near = np.zeros_like(mean)
        np.add.at(near, edge[:, 0], mean[edge[:, 1]])
        np.add.at(near, edge[:, 1], mean[edge[:, 0]])
        n = np.bincount(edge.ravel(), minlength=count)[:, None]
        mean = np.where(n > 0, 0.6 * mean + 0.4 * near / np.maximum(n, 1), mean)
    lost = 1 - np.sort(mean, axis=1)[:, -4:].sum(1)
    table = four(mean)[same]
    print("weight cut off by the limit of 4: worst %.3f, average %.4f" % (lost.max(), lost.mean()))
    order = np.argsort(-table, axis=1)[:, :4]
    start = 0
    for part, n in zip(parts, sizes):
        idx, at = order[start:start + n], part["attributes"]
        w = np.take_along_axis(table[start:start + n], idx, 1)
        w = (w / w.sum(1, keepdims=True)).astype(np.float32)  # equal shares left and right can be five
        idx = np.where(w > 0, idx, 0).astype(np.uint8)
        for key, data in (("JOINTS_0", idx), ("WEIGHTS_0", w)):
            a = j["accessors"][at[key]]
            v = j["bufferViews"][a["bufferView"]]
            o = v.get("byteOffset", 0) + a.get("byteOffset", 0)
            blob[o:o + data.nbytes] = data.tobytes()
        start += n

    # ---- skeleton
    for n in names:
        if n not in index:
            index[n] = len(nodes)
            nodes.append({"name": n})
    for n in names:
        above = rest[parent[n]] if parent[n] in rest else np.eye(4)
        m = np.linalg.inv(above) @ rest[n]
        r = m[:3, :3] / np.linalg.norm(m[:3, :3], axis=0)
        node = nodes[index[n]]
        for key in ("scale", "rotation", "translation", "children"):
            node.pop(key, None)
        node["translation"] = m[:3, 3].tolist()
        q = quaternion(r)
        if abs(q[3]) < 1 - 1e-9:
            node["rotation"] = q.tolist()
        kids = [index[c] for c in names if parent[c] == n]
        if kids:
            node["children"] = kids
    binds = b"".join(np.linalg.inv(rest[n]).T.astype(np.float32).tobytes() for n in names)
    blob += b"\0" * (-len(blob) % 4)
    j["bufferViews"].append({"buffer": 0, "byteOffset": len(blob), "byteLength": len(binds)})
    j["accessors"].append({"bufferView": len(j["bufferViews"]) - 1, "componentType": 5126, "count": len(names), "type": "MAT4"})
    blob += binds
    j["skins"][0].update(joints=[index[n] for n in names], inverseBindMatrices=len(j["accessors"]) - 1)
    j.pop("animations", None)
    j["buffers"][0]["byteLength"] = len(blob)
    text = json.dumps(j, separators=(",", ":")).encode()
    text += b" " * (-len(text) % 4)
    blob += b"\0" * (-len(blob) % 4)
    with open(target, "wb") as f:
        f.write(struct.pack("<4sII", b"glTF", 2, 28 + len(text) + len(blob)) + struct.pack("<I4s", len(text), b"JSON") + text + struct.pack("<I4s", len(blob), b"BIN\0") + bytes(blob))
    used = [n for i, n in enumerate(names) if table[:, i].max() > 0.3]
    print("bones: %d and Root; without a point of their own: %s" % (len(names) - 1, [n for n in names if n not in used and n != "Root"]))
    print("written", target)


def quaternion(m):
    k = np.array([[m[0, 0] - m[1, 1] - m[2, 2], 0, 0, 0], [m[0, 1] + m[1, 0], m[1, 1] - m[0, 0] - m[2, 2], 0, 0], [m[0, 2] + m[2, 0], m[1, 2] + m[2, 1], m[2, 2] - m[0, 0] - m[1, 1], 0], [m[2, 1] - m[1, 2], m[0, 2] - m[2, 0], m[1, 0] - m[0, 1], m[0, 0] + m[1, 1] + m[2, 2]]]) / 3
    q = np.linalg.eigh(k)[1][:, 3]
    return q if q[3] >= 0 else -q


main()

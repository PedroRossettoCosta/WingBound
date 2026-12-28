"""Films the wild dragon's take-off, sky flight and landing without Studio (LandingPath + DragonRig, the real files).

    blender -b --factory-startup -P tools/blender/dragon_flight_preview.py -- <out dir> <model.glb> <follow|scene|side|wide|check|reach> <from> <to> <frames per second> [dive starts at]
Times are seconds after take-off. follow = beside the dragon, turning with it. scene = the landing scene's first camera, behind the player.
side = level with the clearing, wide = the whole flight from outside.
check = no pictures: the fastest bone turn in one frame, and how high the lowest point is around the touch-down.
reach = no pictures: how close any part comes to the valley's straight walls from the outer clearings (real cliffs bulge a little).
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
import dragon_acts_preview as acts  # noqa: E402
import mini  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Vector  # noqa: E402


def heights():
    """How low each part reaches."""
    bpy.context.view_layer.update()
    graph, low = bpy.context.evaluated_depsgraph_get(), {}
    for o in bpy.context.scene.objects:
        if o.type == "MESH" and any(m.type == "ARMATURE" for m in o.modifiers):
            e = o.evaluated_get(graph)
            for v, moved in zip(o.data.vertices, e.data.vertices):
                part = o.vertex_groups[max(v.groups, key=lambda g: g.weight).group].name if v.groups else "?"
                low[part] = min(low.get(part, 99), (e.matrix_world @ moved.co).z)
    return low


# clearing (ConfigWorld.Woods), where it looks, and the wall: axis, position
WALLS = {
    "spot 3 north": ((318, -124), (258, -64), 1, -202), "spot 4 south": ((326, 118), (262, 58), 1, 202),
    "spot 5 east": ((444, -56), (380, -28), 0, 521), "spot 6 east": ((448, 64), (380, 32), 0, 521),
}


def reach(t, best):
    """Smallest gap to each wall so far: (studs, seconds, height)."""
    bpy.context.view_layer.update()
    graph = bpy.context.evaluated_depsgraph_get()
    for o in bpy.context.scene.objects:
        if o.type != "MESH" or not any(m.type == "ARMATURE" for m in o.modifiers):
            continue
        e = o.evaluated_get(graph)
        co = np.empty(len(e.data.vertices) * 3)
        e.data.vertices.foreach_get("co", co)
        m = np.array(e.matrix_world)
        at = (co.reshape(-1, 3) @ m[:3, :3].T + m[:3, 3]) @ np.array(acts.B)  # back to Roblox axes
        for name, (c, to, axis, wall) in WALLS.items():
            look = np.array([to[0] - c[0], to[1] - c[1]], float)
            look /= np.linalg.norm(look)
            right = np.array([-look[1], look[0]])
            world = c[axis] + at[:, 0] * right[axis] - at[:, 2] * look[axis]
            gap = (wall - world) * (1 if wall > c[axis] else -1)
            k = int(gap.argmin())
            best[name] = min(best.get(name, (99, 0, 0)), (round(float(gap[k]), 2), round(t, 2), round(float(at[k, 1]), 1)))


def words(low):
    return "  ".join("%s %.2f" % (n, z) for z, n in sorted((z, n) for n, z in low.items())[:5])


def main():
    a = sys.argv[sys.argv.index("--") + 1:]
    out, model, view, t0, t1, fps = a[0], a[1], a[2], float(a[3]), float(a[4]), float(a[5])
    dive = float(a[6]) if len(a) > 6 else 16.0
    bpy.ops.wm.read_factory_settings(use_empty=True)
    require, service = mini.world({**acts.FILES, "LandingPath": os.path.join(acts.MOD, "LandingPath.luau")})
    rig, config, path = require("DragonRig"), require("ConfigDragon"), require("LandingPath")
    land = config["Landing"]
    d = acts.Bones(rig, service, config, model)
    d.arm.scale *= 1.0
    acts.stage("side", True)
    sc = bpy.context.scene
    cam = sc.camera
    home, goal = mini.CF(), mini.CF(mini.axis(1, 1.0))
    # the clearing: a ring of tree-high posts where the woods begin
    for i in range(16):
        w = i / 16 * 2 * math.pi
        bpy.ops.mesh.primitive_cone_add(radius1=5, radius2=0, depth=30, location=(math.cos(w) * 42, math.sin(w) * 42, 15), vertices=8)
        o = bpy.context.object
        o.data.materials.append(acts.material((0.1, 0.22, 0.12)))
        o.hide_render = view == "follow"
    player = goal * mini.V3(0, 0, -17)
    bpy.ops.mesh.primitive_cube_add(size=1, location=acts.B @ player.v + [0, 0, 2.7])
    bpy.context.object.scale = (2, 1, 5.4)
    bpy.context.object.data.materials.append(acts.material((0.1, 0.25, 0.6)))
    root, at = d.model.p["PrimaryPart"], 1000.0
    rig["pose"](d.model, at - 1, False)  # the rig learns the resting pose here, before anything moves
    d.model.attr.update(SkyAt=at, SkyHome=home, Airborne=True)
    os.makedirs(out, exist_ok=True)
    d.show()
    print("CHECK at rest, lowest: %s" % words(heights())) if view == "check" else None
    was, fast, under, heads, walls = {}, [], {}, [], {}
    frame, step, aim = 0, max(1, round(60 / fps)), None
    first = round(max(0, t0 - 3) * 60)  # the pose has a memory: start early
    for i in range(first, round(t1 * 60) + 1):
        t = i / 60
        if t >= dive:
            left = dive + land["Dive"] - t
            d.model.attr.update(LandAt=at + dive + land["Dive"], LandCF=goal, Act="Land", ActAt=at + dive + land["Dive"], ActFor=land["LegsOut"])
            cf = path["dive"](home, goal, dive, left) if left > 0 else goal
            air = left > land["LegsOut"]
            if left < -0.9:
                d.model.attr.update(Act="Roar", ActAt=at + dive + land["Dive"] + land["RoarAt"], ActFor=0.6)
        else:
            cf, air = path["sky"](home, t), True
        d.model.set("Airborne", air)
        root.set("CFrame", cf)
        rig["pose"](d.model, at + t, air)
        if view == "reach":
            if i >= round(t0 * 60) and i % 4 == 0:
                d.show()
                reach(t, walls)
            continue
        if view == "check":
            for n, b in d.bone.items():
                now = b.p["Transform"].r if b.p.get("Transform") is not None else None
                if n in was and now is not None:
                    fast.append((math.degrees(math.acos(max(-1, min(1, ((was[n].T @ now).trace() - 1) / 2)))) * 60, n, round(t, 2)))
                was[n] = now
            touch = t - dive - land["Dive"]
            if (t < 2 or -0.7 < touch < 1) and i % 2 == 0:
                d.show()
                low = heights()
                for n, z in low.items():
                    under[n] = min(under.get(n, (99, 0)), (z, round(t if t < 2 else touch, 2)))
                if -0.02 < touch < 0.7:
                    heads.append((touch, low["Head"]))
                if i % 12 == 0 and touch > -0.3:
                    print("CHECK touch %+.2f lowest: %s" % (touch, words(low)))
            continue
        p = Vector((acts.B @ cf.p).tolist()) + Vector((0, 0, 3.5))
        if view == "follow":
            f = Vector((acts.B @ -cf.r[:, 2]).tolist())
            f.z = 0
            f.normalize()
            want = Vector((-f.y, f.x, 0)) * 21 + f * 7 + Vector((0, 0, 3))
            aim = want if aim is None else aim.lerp(want, 0.12)
            cam.location, look = p + aim, p
        elif view == "scene":
            toward = Vector((acts.B @ (goal.p - player.v)).tolist()).normalized()
            side = Vector((toward.y, -toward.x, 0))
            cam.location = Vector((acts.B @ player.v).tolist()) - toward * 8 + side * 9 + Vector((0, 0, 3.4))
            aim = p.copy() if aim is None else aim.lerp(p, 1 - math.exp(-7 / 60))
            look = aim
        elif view == "side":
            cam.location = Vector((acts.B @ (goal * mini.V3(38, 9, -6)).v).tolist())
            aim = p.copy() if aim is None else aim.lerp(p, 0.1)
            look = aim
        else:
            cam.location, look = Vector((150, -110, 75)), Vector((0, 0, 32))
        if i < round(t0 * 60) or (i - round(t0 * 60)) % step:
            continue
        cam.data.angle = math.radians({"scene": 72, "wide": 45}.get(view, 50))
        cam.data.clip_end = 1000
        cam.rotation_euler = (look - cam.location).to_track_quat("-Z", "Y").to_euler()
        d.show()
        r = sc.render
        r.filepath = os.path.join(out, "f%04d.png" % frame)
        r.use_stamp = r.use_stamp_note = True
        r.stamp_note_text = "%.2f s%s" % (t, "" if t < dive else "  touch %+.2f" % (t - dive - land["Dive"]))
        for k in ("date", "time", "render_time", "frame", "scene", "camera", "filename", "memory", "hostname", "lens", "marker", "sequencer_strip", "frame_range"):
            if hasattr(r, "use_stamp_" + k):
                setattr(r, "use_stamp_" + k, False)
        r.stamp_font_size = 22
        bpy.ops.render.render(write_still=True)
        frame += 1
    for name, (gap, t, high) in sorted(walls.items()):
        print("CHECK %s wall: nearest %.1f studs, %.2f s, %.0f studs up" % (name, gap, t, high))
    if view == "check":
        print("CHECK lowest of all: " + "  ".join("%s %.2f at %.2f s" % (n, z, w) for z, w, n in sorted((z, w, n) for n, (z, w) in under.items())[:6]))
        print("CHECK head height after the touch: " + " ".join("%.2f" % z for _, z in heads))
        rise = max((b[1] - a[1] for a, b in zip(heads, heads[1:]) if b[0] < 0.15), default=0)
        print("CHECK head's biggest step up in one frame, first 0.15 s: %.3f" % rise)
        seen = set()
        for v, n, t in sorted(fast, reverse=True):
            if n not in seen and len(seen) < 8:
                seen.add(n)
                print("CHECK fastest %s %.0f deg/s at %.2f s" % (n, v, t))
    print("rendered", frame, out)


main()

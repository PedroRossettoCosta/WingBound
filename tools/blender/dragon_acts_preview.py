"""Looks at DragonRig.pose without Studio: runs the real Luau files (tools/luau/mini.py) and renders what they do.

    blender -b --factory-startup -P tools/blender/dragon_acts_preview.py -- <out dir> <act> [simple|<model.glb>] [phone|side] [times, comma]
Times are seconds from ActAt. phone = the player's camera 20 studs in front of the dragon.
"""
import json
import math
import os
import struct
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(REPO, "tools", "luau"))
import mini  # noqa: E402

MOD = os.path.join(REPO, "src", "Shared", "Modules")
FILES = {n: os.path.join(MOD, n + ".luau") for n in ("DragonRig", "DragonActs", "DragonPoses", "DragonFlight", "DragonGround")}
FILES["ConfigDragon"] = os.path.join(REPO, "src", "Shared", "ConfigDragon.luau")
B = np.array([[1.0, 0, 0], [0, 0, -1.0], [0, 1.0, 0]])  # Roblox -> Blender axes
MODEL_SCALE = 0.58


def matrix(cf):
    m = np.eye(4)
    m[:3, :3] = B @ cf.r
    m[:3, 3] = B @ cf.p
    return Matrix(m.tolist())


def moved(cf):
    """The same move for something that already stands in Blender's axes."""
    return matrix(cf) @ matrix(mini.CF()).inverted()


def material(rgb):
    m = bpy.data.materials.new("m")
    m.diffuse_color = (*rgb, 1)
    return m


def parts(model):
    """World CFrame of every part, through the joints."""
    out = {model.p["PrimaryPart"]: mini.CF()}
    joints = [j for j in model.walk() if j.p["ClassName"] in ("Motor6D", "Weld")]
    while joints:
        for j in list(joints):
            if j.p["Part0"] in out:
                move = j.p["Transform"] if j.p["ClassName"] == "Motor6D" else mini.CF()
                out[j.p["Part1"]] = out[j.p["Part0"]] * j.p["C0"] * move * j.p["C1"].get("Inverse")()
                joints.remove(j)
    return out


class Simple:
    def __init__(self, rig, service, config):
        entry = next(d for _, d in config["Dragons"].seq() if d["id"] == "Red")
        self.model = rig["build"](entry["color"], entry["size"], "Red")
        self.model.set("Parent", service)
        self.obj = {}
        for p in parts(self.model):
            if p.p.get("Transparency") == 1:
                continue
            shape = p.p["Shape"].n.split(".")[-1]
            if shape == "Ball":
                bpy.ops.mesh.primitive_uv_sphere_add(segments=20, ring_count=12, radius=0.5)
            elif shape == "Cylinder":
                bpy.ops.mesh.primitive_cylinder_add(vertices=20, radius=0.5, depth=1, rotation=(0, math.pi / 2, 0))
                bpy.ops.object.transform_apply(rotation=True)
            else:
                bpy.ops.mesh.primitive_cube_add(size=1)
            o = bpy.context.object
            o.data.transform(Matrix(np.block([[B.T, np.zeros((3, 1))], [np.zeros((1, 3)), 1]]).tolist()))
            c = p.p["Color"]
            o.data.materials.append(material((c["R"] ** 2.2, c["G"] ** 2.2, c["B"] ** 2.2)))
            self.obj[p] = o

    def show(self):
        at = moved(self.model.p["PrimaryPart"].p.get("CFrame") or mini.CF())
        for p, cf in parts(self.model).items():
            if p in self.obj:
                size = p.p["Size"].v
                self.obj[p].matrix_world = at @ matrix(cf) @ Matrix.Diagonal((*size, 1))


class Bones:
    """An uploaded model: its bones, head toward -Z as DragonRig expects, scaled as in the game."""

    def __init__(self, rig, service, config, path):
        bpy.ops.import_scene.gltf(filepath=path)
        self.arm = next(o for o in bpy.context.scene.objects if o.type == "ARMATURE")
        self.arm.animation_data_clear()  # the file's own poses would win over ours
        for o in list(bpy.context.scene.objects):
            if o.type == "MESH" and o.parent != self.arm:
                bpy.data.objects.remove(o)  # the importer's bone shape
        self.size = next((d["size"] for _, d in config["Dragons"].seq() if d["id"] in os.path.basename(path)), 1.0)
        scale = MODEL_SCALE * self.size  # as DragonRig.buildFromModel
        self.flip = Matrix.Rotation(math.pi, 4, "Z") @ Matrix.Scale(scale, 4)
        self.arm.matrix_world = self.flip @ self.arm.matrix_world
        self.stand = self.arm.matrix_world.copy()
        data = open(path, "rb").read()
        nodes = json.loads(data[20:20 + struct.unpack("<I", data[12:16])[0]])["nodes"]
        up = {c: i for i, n in enumerate(nodes) for c in n.get("children", [])}
        self.model = mini.Inst("Model")
        root = mini.Inst("Part")
        root.set("Parent", self.model)
        root.set("CFrame", mini.CF())
        self.model.set("PrimaryPart", root)
        self.model.attr.update(HasDragonBones=True, DragonPose="Red", DragonScale=self.size)
        self.model.set("Parent", service)
        for o in self.arm.children:
            o.data.materials.clear()
            o.data.materials.append(material((0.55, 0.06, 0.04)))
        self.bone, self.up, self.rest = {}, {}, {}
        turn = mini.CF(np.diag([-1.0, 1, -1]))

        def world(i):
            q = nodes[i].get("rotation", [0, 0, 0, 1])
            here = mini.cf_new(*nodes[i].get("translation", [0, 0, 0]), *q)
            return world(up[i]) * here if i in up else here
        for i, n in enumerate(nodes):
            if n["name"] in self.arm.data.bones:
                w = turn * world(i)
                w.p = w.p * scale
                b = mini.Inst("Bone")
                b.set("Name", n["name"])
                b.set("WorldCFrame", w)
                b.set("Parent", root)
                self.bone[n["name"]], self.rest[n["name"]] = b, w
                self.up[n["name"]] = nodes[up[i]]["name"] if i in up else None

    def show(self):
        now = {}
        self.arm.matrix_world = self.stand

        def place(n):
            if n not in now:
                u = self.up[n]
                base = place(u) * (self.rest[u].get("Inverse")() * self.rest[n]) if u in self.rest else self.rest[n]
                now[n] = base * self.bone[n].p["Transform"]
            return now[n]
        for pb in sorted(self.arm.pose.bones, key=lambda b: len(b.parent_recursive)):
            if pb.name in self.rest:
                move = matrix(place(pb.name)) @ matrix(self.rest[pb.name]).inverted()  # how far the joint went, in the world
                rest = self.arm.matrix_world @ pb.bone.matrix_local
                pb.matrix = self.arm.matrix_world.inverted() @ move @ rest
                bpy.context.view_layer.update()
        self.arm.matrix_world = moved(self.model.p["PrimaryPart"].p["CFrame"]) @ self.stand


def stage(view, big):
    sc = bpy.context.scene
    bpy.ops.mesh.primitive_plane_add(size=300)
    bpy.context.object.data.materials.append(material((0.45, 0.62, 0.35)))
    for size, at, rgb in () if view != "phone" else (((2, 1, 2), (0, 3, 9), (0.1, 0.25, 0.6)), ((1.2, 1.2, 1.2), (0, 4.6, 9), (0.8, 0.6, 0.45)), ((2, 1, 2), (0, 1, 9), (0.1, 0.1, 0.12))):
        bpy.ops.mesh.primitive_cube_add(size=1, location=(at[0], at[2], at[1]))
        o = bpy.context.object
        o.scale = (size[0], size[1], size[2])
        o.data.materials.append(material(rgb))
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    sc.collection.objects.link(cam)
    cam.data.sensor_fit = "VERTICAL"
    cam.data.angle = math.radians(70 if view == "phone" else 45)
    eye, aim = ((-2.6, 20, 7), (-1.0, 0, 3.2)) if view == "phone" else ((-14, 7, 5) if not big else (-26, 12, 8), (0, 0.5, 2.2 if not big else 4.5))
    cam.location = eye
    cam.rotation_euler = (Vector(aim) - Vector(eye)).to_track_quat("-Z", "Y").to_euler()
    sc.camera = cam
    sc.render.engine = "BLENDER_WORKBENCH"
    sc.display.shading.light = "STUDIO"
    sc.display.shading.color_type = "MATERIAL"
    sc.display.shading.show_shadows = True
    sc.display.shading.shadow_intensity = 0.35
    sc.view_settings.view_transform = "Standard"
    sc.display.shading.show_cavity = True
    sc.render.resolution_x, sc.render.resolution_y = 733, 391
    sc.world = bpy.data.worlds.new("w")
    sc.render.image_settings.file_format = "PNG"


def main():
    a = sys.argv[sys.argv.index("--") + 1:]
    out, act = a[0], a[1]
    what, view = (a[2] if len(a) > 2 else "simple"), (a[3] if len(a) > 3 else "phone")
    times = [float(x) for x in a[4].split(",")] if len(a) > 4 else [-1.2, -0.9, -0.35, -0.12, 0, 0.14, 0.3, 0.55]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    require, service = mini.world(FILES)
    rig, config = require("DragonRig"), require("ConfigDragon")
    d = Simple(rig, service, config) if what == "simple" else Bones(rig, service, config, what)
    stage(view, what != "simple")
    d.model.attr.update(Act=act, ActAt=1000.0, ActFor=1.2)
    os.makedirs(out, exist_ok=True)
    rig["pose"](d.model, 990.0, False)
    frame, last = 0, max(times)
    want = {round(t * 60): t for t in times}
    for i in range(min(want) - 1, round(last * 60) + 1):  # every frame, as the game does: the fades remember
        rig["pose"](d.model, 1000 + i / 60, False)
        if i in want:
            d.show()
            bpy.context.scene.render.filepath = os.path.join(out, "f%03d.png" % frame)
            bpy.context.scene.render.stamp_note_text = "%s %+.2f s" % (act, want[i])
            bpy.context.scene.render.use_stamp = True
            for k in ("date", "time", "render_time", "frame", "scene", "camera", "filename", "memory", "hostname", "lens", "marker", "sequencer_strip", "frame_range"):
                if hasattr(bpy.context.scene.render, "use_stamp_" + k):
                    setattr(bpy.context.scene.render, "use_stamp_" + k, False)
            bpy.context.scene.render.use_stamp_note = True
            bpy.context.scene.render.stamp_font_size = 22
            bpy.ops.render.render(write_still=True)
            frame += 1
            deps = bpy.context.evaluated_depsgraph_get()
            for o in (d.arm.children if what != "simple" else []):
                me = o.evaluated_get(deps).to_mesh()
                v = np.empty(len(me.vertices) * 3)
                me.vertices.foreach_get("co", v)
                w = np.array(o.matrix_world)
                z = v.reshape(-1, 3) @ w[2, :3] + w[2, 3]
                near = o.vertex_groups[max(me.vertices[int(z.argmin())].groups, key=lambda g: g.weight).group].name
                print("LOWEST %s %+.2f s: %.2f (%s), %.1f%% of points under -0.2" % (act, want[i], z.min(), near, (z < -0.2).mean() * 100))
    print("rendered", frame, out)


if __name__ == "__main__":
    main()

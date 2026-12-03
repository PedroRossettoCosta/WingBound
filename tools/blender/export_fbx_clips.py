"""Headless Blender: export FBX clips to the same JSON format as tools/unreal/export_clips.py, so
tools/mocap/retarget.py can turn them into R15 clips.

    blender -b --factory-startup --python tools/blender/export_fbx_clips.py -- <fbx folder or file> <out folder> [action,action,...]

Two skeleton kinds:
  - Mixamo-style (Motifect Combat Motion Pack): Hips is the armature OBJECT, see below.
  - UE-style bone names with a real pelvis/root bone (Quaternius Universal Animation Library): one FBX with
    many actions; pass the action names to export (default: all). "root" = the real root bone, so root-motion
    files keep their travel (retarget.py --in-place strips it; the JSON keeps it for speed measurements).

The FBX root node (Hips) becomes the armature OBJECT in Blender and carries the pelvis motion; the other
bones hang off it. Bones are renamed to the UE mannequin names retarget.py expects, and positions/rotations
are written in UE space (cm, X forward, Y right, Z up): UE = (bx, -by, bz) * 100, rotations M R M.
"root" is synthetic: the pelvis' net start->end ground travel (linear), so --in-place strips the drift of a
step-in but keeps the hip sway.
"""
import json
import math
import os
import sys

import bpy
from mathutils import Euler, Matrix, Vector

SRC, OUT = sys.argv[sys.argv.index("--") + 1:][:2]
NAMES = {
    "spine_03": "Chest", "head": "Head",
    "upperarm_r": "RightArm", "lowerarm_r": "RightForeArm", "hand_r": "RightHand", "middle_01_r": "RightHandMiddle1",
    "upperarm_l": "LeftArm", "lowerarm_l": "LeftForeArm", "hand_l": "LeftHand", "middle_01_l": "LeftHandMiddle1",
    "thigh_r": "RightLeg", "calf_r": "RightShin", "foot_r": "RightFoot", "ball_r": "RightToeBase",
    "thigh_l": "LeftLeg", "calf_l": "LeftShin", "foot_l": "LeftFoot", "ball_l": "LeftToeBase",
}
FLIP = Matrix(((1, 0, 0), (0, -1, 0), (0, 0, 1)))


def ue(m):
    """Blender world matrix -> [x, y, z, qx, qy, qz, qw] in UE space."""
    loc, rot, _ = m.decompose()
    p = FLIP @ loc * 100.0
    r = FLIP @ rot.to_matrix() @ FLIP
    q = r.to_quaternion()
    return [round(p.x, 3), round(p.y, 3), round(p.z, 3), round(q.x, 5), round(q.y, 5), round(q.z, 5), round(q.w, 5)]


UE_NAMES = {u: u for u in NAMES}
UE_NAMES["head"] = "Head"  # Quaternius capitalises it


def export_ue_style(path):
    """FBX whose armature has UE mannequin bone names, a pelvis and a root bone; one JSON per action."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if path.lower().endswith((".glb", ".gltf")):
        # prefer GLB when a pack ships one: Blender's FBX import bent the Quaternius spine ~50 deg forward
        bpy.ops.import_scene.gltf(filepath=path)
    else:
        bpy.ops.import_scene.fbx(filepath=path)
    arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    wanted = set(sys.argv[sys.argv.index("--") + 3].split(",")) if len(sys.argv) > sys.argv.index("--") + 3 else None
    sc = bpy.context.scene
    fps = sc.render.fps / sc.render.fps_base
    bones = dict(UE_NAMES, pelvis="pelvis", root="root")
    # the JSON assumes the character faces -Y in Blender (toes toward -Y); turn it around if it faces +Y
    toes = (arm.matrix_world @ arm.data.bones["ball_l"].head_local) - (arm.matrix_world @ arm.data.bones["foot_l"].head_local)
    turn = Matrix.Rotation(math.pi, 4, "Z") if toes.y > 0 else Matrix.Identity(4)
    world = turn @ arm.matrix_world
    print("WBX facing %s" % ("+Y: turned 180" if toes.y > 0 else "-Y"))
    ref = {u: ue(world @ arm.data.bones[b].matrix_local) for u, b in bones.items()}
    if arm.animation_data is None:
        arm.animation_data_create()
    for act in bpy.data.actions:
        name = act.name.split("|")[-1]
        if wanted and name not in wanted:
            continue
        arm.animation_data.action = act
        try:
            if act.slots:
                arm.animation_data.action_slot = act.slots[0]
        except AttributeError:
            pass
        f0, f1 = int(act.frame_range[0]), int(act.frame_range[1])
        frames = []
        for f in range(f0, f1 + 1):
            sc.frame_set(f)
            frames.append({"time": round((f - f0) / fps, 4),
                           "world": {u: ue(world @ arm.pose.bones[b].matrix) for u, b in bones.items()}})
        r0, r1 = frames[0]["world"]["root"], frames[-1]["world"]["root"]
        travel = math.dist(r0[:2], r1[:2]) / 100.0
        data = {"clip": name, "path": os.path.basename(path), "fps": fps, "length": (f1 - f0) / fps,
                "skeleton": "UE-style", "bones": list(bones), "ref_world": ref, "frames": frames}
        with open(os.path.join(OUT, name + ".json"), "w") as fh:
            json.dump(data, fh)
        print("WBX %s: %d frames, %.2f s, root travel %.2f m (%.2f m/s)" % (name, len(frames), (f1 - f0) / fps, travel, travel / max((f1 - f0) / fps, 1e-6)))


os.makedirs(OUT, exist_ok=True)
if os.path.isfile(SRC):
    export_ue_style(SRC)
    sys.exit(0)
for fname in sorted(os.listdir(SRC)):
    if not fname.lower().endswith(".fbx"):
        continue
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=os.path.join(SRC, fname))
    arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    act = arm.animation_data.action
    f0, f1 = int(act.frame_range[0]), int(act.frame_range[1])
    sc = bpy.context.scene
    fps = sc.render.fps / sc.render.fps_base

    sc.frame_set(f0)
    start = arm.matrix_world.translation.copy()
    # rest: the FBX import's axis turn (90 deg about X) and scale, standing at the first frame's hip height
    rest_obj = Matrix.Translation((0, 0, start.z)) @ Euler((math.pi / 2, 0, 0)).to_matrix().to_4x4() @ Matrix.Diagonal((*arm.scale, 1))
    ref = {"pelvis": ue(rest_obj), "root": [0, 0, 0, 0, 0, 0, 1]}
    for u, b in NAMES.items():
        ref[u] = ue(rest_obj @ arm.data.bones[b].matrix_local)

    sc.frame_set(f1)
    end = arm.matrix_world.translation.copy()
    frames = []
    for f in range(f0, f1 + 1):
        sc.frame_set(f)
        k = (f - f0) / max(f1 - f0, 1)
        drift = start + (end - start) * k
        w = {"pelvis": ue(arm.matrix_world), "root": ue(Matrix.Translation((drift.x, drift.y, 0)))}
        for u, b in NAMES.items():
            w[u] = ue(arm.matrix_world @ arm.pose.bones[b].matrix)
        frames.append({"time": round((f - f0) / fps, 4), "world": w})
    name = os.path.splitext(fname)[0]
    data = {"clip": name, "path": fname, "fps": fps, "length": (f1 - f0) / fps, "skeleton": "Motifect",
            "bones": ["root", "pelvis"] + list(NAMES), "ref_world": ref, "frames": frames}
    with open(os.path.join(OUT, name + ".json"), "w") as fh:
        json.dump(data, fh)
    print("WBX %s: %d frames, %.2f s, travel %.2f m" % (name, len(frames), (f1 - f0) / fps, (end - start).length))

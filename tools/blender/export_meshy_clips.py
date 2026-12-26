"""Headless Blender: ForgeGUI/Meshy GLB clip -> the JSON format tools/mocap/retarget.py reads.

    blender -b --factory-startup --python tools/blender/export_meshy_clips.py -- <clip.glb> <out folder> <Name>

The rig has no finger bones, so "middle_01" is a point further along the forearm line, fixed to the hand.
The character faces -Y; the clips are in place, so "root" stays at the origin. Sampled at 30 fps.
"""
import json
import os
import sys

import bpy
from mathutils import Matrix

SRC, OUT, NAME = sys.argv[sys.argv.index("--") + 1:][:3]
FPS = 30
BONES = {
    "pelvis": "Hips", "spine_03": "Spine", "head": "Head",
    "upperarm_r": "RightArm", "lowerarm_r": "RightForeArm", "hand_r": "RightHand",
    "upperarm_l": "LeftArm", "lowerarm_l": "LeftForeArm", "hand_l": "LeftHand",
    "thigh_r": "RightUpLeg", "calf_r": "RightLeg", "foot_r": "RightFoot", "ball_r": "RightToeBase",
    "thigh_l": "LeftUpLeg", "calf_l": "LeftLeg", "foot_l": "LeftFoot", "ball_l": "LeftToeBase",
}
FLIP = Matrix(((1, 0, 0), (0, -1, 0), (0, 0, 1)))


def ue(m):
    loc, rot, _ = m.decompose()
    p = FLIP @ loc * 100.0
    q = (FLIP @ rot.to_matrix() @ FLIP).to_quaternion()
    return [round(v, 5) for v in (p.x, p.y, p.z, q.x, q.y, q.z, q.w)]


bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=SRC)
arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
sc = bpy.context.scene
scene_fps = sc.render.fps / sc.render.fps_base
rest = {b: arm.matrix_world @ arm.data.bones[b].matrix_local for b in BONES.values()}
fingers = {}
for s, side in (("r", "Right"), ("l", "Left")):
    hand, fore = rest[side + "Hand"], rest[side + "ForeArm"]
    d = (hand.translation - fore.translation).normalized() * 0.08
    tip = Matrix.Translation(hand.translation + d) @ hand.to_quaternion().to_matrix().to_4x4()
    fingers["middle_01_" + s] = (side + "Hand", hand.inverted() @ tip)


def world(get):
    w = {u: ue(get(b)) for u, b in BONES.items()}
    for u, (b, off) in fingers.items():
        w[u] = ue(get(b) @ off)
    w["root"] = [0, 0, 0, 0, 0, 0, 1]
    return w


act = arm.animation_data.action
f0, f1 = act.frame_range
length = (f1 - f0) / scene_fps
n = round(length * FPS)
frames = []
for i in range(n + 1):
    f = f0 + (f1 - f0) * i / n
    sc.frame_set(int(f), subframe=f - int(f))
    frames.append({"time": round(i / FPS, 4), "world": world(lambda b: arm.matrix_world @ arm.pose.bones[b].matrix)})
w = world(lambda b: rest[b])
data = {"clip": NAME, "path": os.path.basename(SRC), "fps": FPS, "length": n / FPS, "skeleton": "Meshy", "bones": list(w), "ref_world": w, "frames": frames}
with open(os.path.join(OUT, NAME + ".json"), "w") as fh:
    json.dump(data, fh)
low = [min(fr["world"][b][2] for b in ("ball_l", "ball_r")) for fr in frames]
sp = [abs(frames[i + 1]["world"][b][0 if False else 1] - frames[i]["world"][b][1]) * FPS / 100 for i in range(n) for b in ("ball_l", "ball_r") if frames[i]["world"][b][2] < min(low) + 2]
print("WB %s %d frames %.2f s, planted foot speed about %.2f m/s, hip height %.1f cm" % (NAME, n + 1, length, sum(sp) / max(len(sp), 1), w["pelvis"][2]))

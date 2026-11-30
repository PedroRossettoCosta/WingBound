# Runs inside Unreal (headless, -run=pythonscript). Exports every bone of every
# AnimSequence under WB_EXPORT_SRC to JSON, frame by frame, in world (component) space.
# Usage (env vars): WB_EXPORT_SRC=/Game/TC_Sword  WB_EXPORT_OUT=<folder>  WB_EXPORT_FPS=30
import json
import os

import unreal

SRC = os.environ.get("WB_EXPORT_SRC", "/Game/TC_Sword")
OUT = os.environ["WB_EXPORT_OUT"]
FPS = float(os.environ.get("WB_EXPORT_FPS", "30"))
E = unreal.AnimPoseExtensions
WORLD = unreal.AnimPoseSpaces.WORLD


def tr(t):
    p, q = t.translation, t.rotation
    return [round(p.x, 3), round(p.y, 3), round(p.z, 3),
            round(q.x, 5), round(q.y, 5), round(q.z, 5), round(q.w, 5)]


os.makedirs(OUT, exist_ok=True)
reg = unreal.AssetRegistryHelpers.get_asset_registry()
reg.scan_paths_synchronous([SRC], True)
assets = reg.get_assets_by_path(SRC, recursive=True)
clips = [a for a in assets if str(a.asset_class_path.asset_name) == "AnimSequence"]
print("WBX found %d clips under %s" % (len(clips), SRC))

for a in clips:
    clip = unreal.load_asset(str(a.package_name))
    if clip is None:
        print("WBX could not load", a.package_name)
        continue
    skel = clip.get_editor_property("skeleton")
    ref = E.get_reference_pose(skel)
    bones = [str(b) for b in E.get_bone_names(ref)]
    length = clip.get_play_length()
    total = int(round(length * FPS)) + 1
    opts = unreal.AnimPoseEvaluationOptions()
    opts.set_editor_property("extract_root_motion", False)
    try:
        opts.set_editor_property("incorporate_root_motion_into_pose", True)
    except Exception:
        pass
    ref_world = {b: tr(E.get_ref_bone_pose(ref, b, WORLD)) for b in bones}
    frames = []
    for i in range(total):
        t = min(i / FPS, length)
        pose = E.get_anim_pose_at_time(clip, t, opts)
        frames.append({"time": round(t, 4), "world": {b: tr(E.get_bone_pose(pose, b, WORLD)) for b in bones}})
    name = str(a.asset_name)
    data = {"clip": name, "path": str(a.package_name), "fps": FPS, "length": length,
            "skeleton": str(skel.get_path_name()), "bones": bones, "ref_world": ref_world, "frames": frames}
    path = os.path.join(OUT, name + ".json")
    with open(path, "w") as f:
        json.dump(data, f)
    print("WBX saved %s: %d frames, %d bones, %.1f MB" % (name, total, len(bones), os.path.getsize(path) / 1e6))
print("WBX done")

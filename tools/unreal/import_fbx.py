# Headless: import animation FBX files onto the UE5 Manny skeleton.
# Env: WB_IMPORT_FILES (";"-separated paths), WB_IMPORT_DEST (/Game/...), WB_IMPORT_SKELETON (asset path), WB_IMPORT_LOG
import os

import unreal

lines = []
try:
    files = [f for f in os.environ["WB_IMPORT_FILES"].split(";") if f]
    dest = os.environ.get("WB_IMPORT_DEST", "/Game/Mocap")
    skel = unreal.load_asset(os.environ.get("WB_IMPORT_SKELETON", "/Game/Characters/Mannequins/Meshes/SK_Mannequin"))
    if isinstance(skel, unreal.SkeletalMesh):
        skel = skel.get_editor_property("skeleton")
    lines.append("skeleton %s" % skel)
    tasks = []
    for f in files:
        ui = unreal.FbxImportUI()
        ui.set_editor_property("import_mesh", False)
        ui.set_editor_property("import_animations", True)
        ui.set_editor_property("import_as_skeletal", True)
        ui.set_editor_property("mesh_type_to_import", unreal.FBXImportType.FBXIT_ANIMATION)
        ui.set_editor_property("skeleton", skel)
        t = unreal.AssetImportTask()
        t.set_editor_property("filename", f)
        t.set_editor_property("destination_path", dest)
        t.set_editor_property("automated", True)
        t.set_editor_property("replace_existing", True)
        t.set_editor_property("save", True)
        t.set_editor_property("options", ui)
        tasks.append(t)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks(tasks)
    for t in tasks:
        lines.append("imported %s -> %s" % (t.get_editor_property("filename"), list(t.get_editor_property("imported_object_paths"))))
except Exception:
    import traceback
    lines.append("ERROR " + traceback.format_exc())
with open(os.environ["WB_IMPORT_LOG"], "w") as fh:
    fh.write("\n".join(lines))

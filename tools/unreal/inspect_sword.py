# Headless: write skeleton sockets and sword mesh info for the TC_Sword pack to WB_INSPECT_OUT.
import os

import unreal

lines = []


def out(*a):
    lines.append(" ".join(str(x) for x in a))


try:
    for path in ["/Game/TC_Sword/Character/Mesh/UE4_Mannequin_Skeleton", "/Game/TC_Sword/Character/Mesh/SK_Mannequin"]:
        a = unreal.load_asset(path)
        out("asset", path, a)
        if a is None:
            continue
        socks = []
        try:
            if hasattr(a, "num_sockets"):
                socks = [a.get_socket_by_index(i) for i in range(a.num_sockets())]
            else:
                out("methods", [m for m in dir(a) if "ocket" in m])
        except Exception as e:
            out("socket err", e)
        for s in socks:
            out("socket", s.get_editor_property("socket_name"), s.get_editor_property("bone_name"),
                s.get_editor_property("relative_location"), s.get_editor_property("relative_rotation"),
                s.get_editor_property("relative_scale"))

    sw = unreal.load_asset("/Game/TC_Sword/Character/Mesh/SK_TonySword_03")
    out("sword", sw)
    if sw:
        b = sw.get_bounds()
        out("sword bounds origin", b.origin, "extent", b.box_extent)
        ref = unreal.AnimPoseExtensions.get_reference_pose(sw.get_editor_property("skeleton"))
        for n in unreal.AnimPoseExtensions.get_bone_names(ref):
            out("sword bone", n, unreal.AnimPoseExtensions.get_ref_bone_pose(ref, n, unreal.AnimPoseSpaces.WORLD))
except Exception as e:
    import traceback
    out("ERROR", traceback.format_exc())

with open(os.environ["WB_INSPECT_OUT"], "w") as f:
    f.write("\n".join(lines))

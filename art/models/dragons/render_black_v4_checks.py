"""
WingBound — T-094 Black V4 Before/After, 5.2-Stud Player Scale, and Deform Test Renderer
========================================================================================
Renders EVERY picture requested in docs/art/black-v4-fixlist.md Section 3 using the EXACT SAME
camera, scale, and neutral studio light for BEFORE (untouched copy) and AFTER (repaired & rigged):
  1. WB_DragonV4_Black_before_after_front.png   (Before | After front)
  2. WB_DragonV4_Black_before_after_side.png    (Before | After side — shows straight tail & clean wing root)
  3. WB_DragonV4_Black_before_after_top.png     (Before | After top — shows curved vs centerline tail)
  4. WB_DragonV4_Black_before_after_details.png (2x3 sheet: Head, Wing Root, Legs — Before on left, After on right)
  5. WB_DragonV4_Black_scale_player.png         (After beside a 5.2-stud player stand-in + 36-stud back reference)
  6. WB_DragonV4_Black_deform_sheet.png         (3x2 sheet: Wings Up, Wings Down, Wings Folded,
                                                 Neck/Tail/Jaw S-Bend, Jaw-Open Close-Up, Knees/Ankles/Elbows + Ground)
"""

import math
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

DEFAULT_SRC_COPY = r"C:\Users\USER\.gemini\antigravity-cli\brain\1b67e7e2-d88d-4569-82cc-cfdf349ffa58\scratch\black_v4_copy.glb"


def setup_eevee(w=1024, h=768, samples=24):
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE"
    sc.render.resolution_x = w
    sc.render.resolution_y = h
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    if hasattr(sc.eevee, "taa_render_samples"):
        sc.eevee.taa_render_samples = samples
    sc.view_settings.view_transform = "Standard"
    try:
        sc.view_settings.look = "None"
    except Exception:
        pass
    sc.view_settings.exposure = 0.25


def setup_studio(center: Vector, rad: float, add_floor: bool = True):
    sc = bpy.context.scene
    world = bpy.data.worlds.get("V4Studio") or bpy.data.worlds.new("V4Studio")
    sc.world = world
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = (0.58, 0.58, 0.60, 1.0)
    bg.inputs["Strength"].default_value = 0.55
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    for o in list(bpy.data.objects):
        if o.name.startswith("Studio_"):
            bpy.data.objects.remove(o, do_unlink=True)

    # Neutral high-clarity studio lighting so black hide, wing roots & creases read crisply!
    for lname, off, en, col in (
        ("Studio_Key",   Vector((-rad * 1.4, -rad * 1.6, rad * 1.7)), 58.0 * rad * rad, (1.0, 0.98, 0.95)),
        ("Studio_Fill",  Vector((rad * 1.7,  -rad * 1.0, rad * 0.9)), 28.0 * rad * rad, (0.93, 0.96, 1.0)),
        ("Studio_Rim",   Vector((rad * 0.6,   rad * 1.9, rad * 1.5)), 34.0 * rad * rad, (1.0, 0.97, 0.94)),
        ("Studio_Under", Vector((0.0,        -rad * 0.3, -rad * 1.2)), 14.0 * rad * rad, (0.95, 0.96, 1.0)),
    ):
        ld = bpy.data.lights.new(lname, type="AREA")
        ld.energy = en
        ld.color = col
        ld.size = rad * 1.1
        lo = bpy.data.objects.new(lname, ld)
        bpy.context.collection.objects.link(lo)
        lo.location = center + off
        lo.rotation_euler = (center - lo.location).normalized().to_track_quat("-Z", "Y").to_euler()

    if add_floor:
        bm = bmesh.new()
        s = rad * 5.0
        v0 = bm.verts.new(Vector((-s, -s, 0.0)))
        v1 = bm.verts.new(Vector((s, -s, 0.0)))
        v2 = bm.verts.new(Vector((s, s, 0.0)))
        v3 = bm.verts.new(Vector((-s, s, 0.0)))
        bm.faces.new((v0, v1, v2, v3))
        fm = bpy.data.meshes.new("Studio_Floor_Mesh")
        bm.to_mesh(fm)
        bm.free()
        fo = bpy.data.objects.new("Studio_Floor", fm)
        bpy.context.collection.objects.link(fo)
        fmat = bpy.data.materials.new("Studio_FloorMat")
        bsdf = fmat.node_tree.nodes["Principled BSDF"]
        bsdf.inputs["Base Color"].default_value = (0.48, 0.48, 0.50, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.96
        fo.data.materials.append(fmat)

    cd = bpy.data.cameras.new("Studio_CamData")
    cd.lens = 48.0
    cd.clip_start = 0.05
    cd.clip_end = 2500.0
    cam = bpy.data.objects.new("Studio_Cam", cd)
    bpy.context.collection.objects.link(cam)
    sc.camera = cam
    return cam


def aim(cam, pos: Vector, tgt: Vector, lens=48.0):
    cam.data.lens = lens
    cam.location = pos
    cam.rotation_euler = (tgt - pos).normalized().to_track_quat("-Z", "Y").to_euler()


def load_png(path: str):
    im = bpy.data.images.load(path)
    w, h = im.size[0], im.size[1]
    arr = np.array(im.pixels[:], dtype=np.float32).reshape((h, w, 4))
    bpy.data.images.remove(im)
    return arr


def save_png(arr: np.ndarray, path: str):
    h, w = arr.shape[:2]
    im = bpy.data.images.new(os.path.basename(path), width=w, height=h, alpha=True)
    im.pixels[:] = np.clip(arr, 0.0, 1.0).flatten().tolist()
    im.filepath_raw = path
    im.file_format = "PNG"
    im.save()
    bpy.data.images.remove(im)


def stitch_grid(rows_top_to_bottom, out_path: str, border=8):
    ph, pw = rows_top_to_bottom[0][0].shape[:2]
    div_v = np.full((ph, border, 4), [0.15, 0.15, 0.17, 1.0], dtype=np.float32)
    r_imgs = []
    for row in rows_top_to_bottom:
        parts = []
        for i, p in enumerate(row):
            if i > 0:
                parts.append(div_v)
            parts.append(p)
        r_imgs.append(np.concatenate(parts, axis=1))
    div_h = np.full((border, r_imgs[0].shape[1], 4), [0.15, 0.15, 0.17, 1.0], dtype=np.float32)
    v_parts = []
    for i, r in enumerate(reversed(r_imgs)):
        if i > 0:
            v_parts.append(div_h)
        v_parts.append(r)
    comb = np.concatenate(v_parts, axis=0)
    save_png(comb, out_path)
    print(f"[SHEET_OK] {out_path} ({comb.shape[1]}x{comb.shape[0]})")


def add_player_standin_and_ruler(pos: Vector, back_h: float = 36.0):
    """Adds a clean 5.2-stud Roblox human stand-in (bright cyan-blue) + thin 36-stud height post!"""
    bm = bmesh.new()
    # Simple readable 5.2-stud Roblox R15-proportion avatar standing at pos (Z=0..5.2)
    boxes = [
        # legs (0..2.0)
        (Vector((-0.42, 0, 1.0)), Vector((0.36, 0.42, 1.0))),
        (Vector((+0.42, 0, 1.0)), Vector((0.36, 0.42, 1.0))),
        # torso (2.0..4.0)
        (Vector((0.0, 0, 3.0)), Vector((0.88, 0.48, 1.0))),
        # arms (2.0..3.9)
        (Vector((-1.25, 0, 2.95)), Vector((0.34, 0.38, 0.95))),
        (Vector((+1.25, 0, 2.95)), Vector((0.34, 0.38, 0.95))),
        # head (4.0..5.2)
        (Vector((0.0, 0, 4.6)), Vector((0.58, 0.58, 0.60))),
    ]
    for c, h in boxes:
        bmesh.ops.create_cube(bm, size=2.0, matrix=Matrix.Translation(pos + c) @ Matrix.Diagonal((h.x, h.y, h.z, 1.0)))
    pm = bpy.data.meshes.new("Studio_PlayerStandin_Mesh")
    bm.to_mesh(pm)
    bm.free()
    po = bpy.data.objects.new("Studio_PlayerStandin", pm)
    bpy.context.collection.objects.link(po)
    pmat = bpy.data.materials.new("Studio_PlayerMat")
    bsdf = pmat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (0.14, 0.65, 0.95, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.45
    po.data.materials.append(pmat)

    # Clean thin gold vertical 36-stud height bar behind player showing exact 36-stud back line!
    bm_r = bmesh.new()
    bar_pos = pos + Vector((0.0, 4.0, 0.0))
    bmesh.ops.create_cube(bm_r, size=1.0, matrix=Matrix.Translation(bar_pos + Vector((0, 0, back_h * 0.5))) @ Matrix.Diagonal((0.45, 0.45, back_h, 1.0)))
    # Tick marks every 5 studs + bold top cap at 36 studs
    for zt in (5.2, 10.0, 20.0, 30.0, 36.0):
        w_t = 3.2 if zt in (5.2, 36.0) else 1.6
        bmesh.ops.create_cube(bm_r, size=1.0, matrix=Matrix.Translation(bar_pos + Vector((0, 0, zt))) @ Matrix.Diagonal((0.5, w_t, 0.45, 1.0)))
    rm = bpy.data.meshes.new("Studio_Ruler_Mesh")
    bm_r.to_mesh(rm)
    bm_r.free()
    ro = bpy.data.objects.new("Studio_Ruler", rm)
    bpy.context.collection.objects.link(ro)
    rmat = bpy.data.materials.new("Studio_RulerMat")
    rbsdf = rmat.node_tree.nodes["Principled BSDF"]
    rbsdf.inputs["Base Color"].default_value = (0.95, 0.72, 0.12, 1.0)
    rbsdf.inputs["Roughness"].default_value = 0.35
    ro.data.materials.append(rmat)


def eval_dragon_bounds(obj):
    deps = bpy.context.evaluated_depsgraph_get()
    ev = obj.evaluated_get(deps)
    em = ev.to_mesh()
    pts = np.array([list(ev.matrix_world @ v.co) for v in em.vertices], dtype=np.float64)
    ev.to_mesh_clear()
    return pts.min(axis=0), pts.max(axis=0), pts


def render_camera_set(cam, cam_defs, out_dir, prefix):
    imgs = {}
    for name, (pos, tgt, lens, w, h) in cam_defs.items():
        setup_eevee(w, h, samples=24)
        aim(cam, Vector(pos), Vector(tgt), lens=lens)
        p = os.path.join(out_dir, f"_tmp_{prefix}_{name}.png")
        bpy.context.scene.render.filepath = p
        bpy.ops.render.render(write_still=True)
        imgs[name] = (p, load_png(p))
    return imgs


def main():
    argv = sys.argv
    extra = argv[argv.index("--") + 1 :] if "--" in argv else []
    src_copy = DEFAULT_SRC_COPY
    for i in range(len(extra)):
        if extra[i] == "--src" and i + 1 < len(extra):
            src_copy = extra[i + 1]

    blend_path = bpy.data.filepath
    dragons_dir = os.path.dirname(blend_path)
    renders_dir = os.path.join(dragons_dir, "renders")
    os.makedirs(renders_dir, exist_ok=True)

    # --- STEP 1: MEASURE AFTER (REPAIRED & RIGGED 36-STUD MODEL) & DEFINE SHARED EXACT CAMERAS ---
    bpy.context.scene.frame_set(0)
    bpy.context.view_layer.update()
    after_obj = bpy.data.objects["WB_DragonV4_Black"]
    mn_a, mx_a, pts_a = eval_dragon_bounds(after_obj)
    cen_a = Vector((0.0, float(0.5 * (mn_a[1] + mx_a[1])), float(0.5 * (mn_a[2] + mx_a[2]))))
    rad_a = float(np.linalg.norm(mx_a - mn_a) * 0.5)

    # Extract exact scale factor S and min_z so BEFORE copy is placed in the EXACT same 36-stud world frame!
    # Head tip & toes on AFTER match scaled BEFORE identically.
    after_h = float(mx_a[2] - mn_a[2])
    after_w = float(mx_a[0] - mn_a[0])

    # Fixed identical cameras for BEFORE and AFTER (wide enough on side/top to frame the entire straightened tail!)
    cam_defs = {
        "front":     ((0.0, -245.0, 42.0),  (0.0, 0.0, 34.0),   45.0, 960, 720),
        "side":      ((255.0, 28.0, 40.0),  (0.0, 28.0, 30.0),  42.0, 960, 720),
        "top":       ((0.0, 30.0, 295.0),   (0.0, 30.0, 20.0),  42.0, 960, 720),
        "head":      ((28.0, -64.0, 50.0),  (0.0, -44.0, 47.0), 58.0, 768, 576),
        "wing_root": ((-46.0, 14.0, 48.0),  (-8.0, -3.0, 38.0), 54.0, 768, 576),
        "legs":      ((72.0, -2.0, 18.0),   (0.0, 2.0, 17.0),   50.0, 768, 576),
    }

    cam_a = setup_studio(cen_a, rad_a, add_floor=True)
    after_imgs = render_camera_set(cam_a, cam_defs, renders_dir, "after")

    # Render 5.2-stud Player Scale Reference (AFTER + 5.2-stud cyan player right beside front foot & 36-stud ruler!)
    add_player_standin_and_ruler(Vector((24.0, -18.0, 0.0)), back_h=36.0)
    setup_eevee(1280, 768, samples=28)
    aim(cam_a, Vector((138.0, -108.0, 30.0)), Vector((4.0, -4.0, 28.0)), lens=46.0)
    scale_png = os.path.join(renders_dir, "WB_DragonV4_Black_scale_player.png")
    bpy.context.scene.render.filepath = scale_png
    bpy.ops.render.render(write_still=True)
    print(f"[SCALE_OK] {scale_png}")

    # Remove stand-in & ruler before deform renders
    for nm in ("Studio_PlayerStandin", "Studio_Ruler"):
        o = bpy.data.objects.get(nm)
        if o:
            bpy.data.objects.remove(o, do_unlink=True)

    # --- STEP 2: DEFORM TEST SHEET (Frames 10, 20, 30, 40 full, 40 jaw close-up, 50 crouch + ground!) ---
    deform_specs = [
        ("f10_up",     10, (175.0, -155.0, 75.0),  (0.0, 0.0, 42.0),   42.0, True),
        ("f20_dn",     20, (185.0, -170.0, 58.0),  (0.0, 0.0, 40.0),   42.0, False),
        ("f30_fold",   30, (155.0,  62.0,  46.0),  (0.0, 6.0, 30.0),   44.0, True),
        ("f40_sbend",  40, (165.0, -125.0, 95.0),  (0.0, 12.0, 32.0),  42.0, True),
        ("f40_jaw_cu", 40, (36.0,  -42.0,  58.0),  (18.0, -40.0, 48.0),55.0, True),
        ("f50_crouch", 50, (150.0, -55.0,  20.0),  (0.0, 4.0, 22.0),   46.0, True),
    ]
    # Note: for Frame 40 jaw close-up, compute actual posed Head world center dynamically!
    def_panels = []
    tmp_files = [p for p, _ in after_imgs.values()]
    for label, fr, pos, tgt, lens, show_fl in deform_specs:
        bpy.context.scene.frame_set(fr)
        bpy.context.view_layer.update()
        fl = bpy.data.objects.get("Studio_Floor")
        if fl:
            fl.hide_render = not show_fl
        setup_eevee(640, 540, samples=24)
        if label == "f40_jaw_cu":
            arm = bpy.data.objects["WB_DragonV4_Black_Rig"]
            hb = arm.pose.bones["Head"]
            hc = arm.matrix_world @ ((hb.head + hb.tail) * 0.5)
            aim(cam_a, hc + Vector((28.0, -24.0, -2.0)), hc + Vector((0.0, -3.0, -3.0)), lens=54.0)
        else:
            aim(cam_a, Vector(pos), Vector(tgt), lens=lens)
        tp = os.path.join(renders_dir, f"_tmp_def_{label}.png")
        bpy.context.scene.render.filepath = tp
        bpy.ops.render.render(write_still=True)
        tmp_files.append(tp)
        def_panels.append(load_png(tp))

    def_sheet = os.path.join(renders_dir, "WB_DragonV4_Black_deform_sheet.png")
    stitch_grid([def_panels[0:3], def_panels[3:6]], def_sheet, border=8)

    # Extra dedicated Head Close-Up Verification Sheet (Left: Rest Head After [cheek sliver check] | Right: Frame 60 Head Raised High [horn-to-neck spike check]!)
    bpy.context.scene.frame_set(60)
    bpy.context.view_layer.update()
    fl = bpy.data.objects.get("Studio_Floor")
    if fl:
        fl.hide_render = False
    setup_eevee(768, 576, samples=28)
    arm = bpy.data.objects["WB_DragonV4_Black_Rig"]
    hb = arm.pose.bones["Head"]
    hc60 = arm.matrix_world @ ((hb.head + hb.tail) * 0.5)
    aim(cam_a, hc60 + Vector((42.0, -10.0, 2.0)), hc60 + Vector((0.0, 8.0, 0.0)), lens=48.0)
    tp60 = os.path.join(renders_dir, "_tmp_def_f60_headup.png")
    bpy.context.scene.render.filepath = tp60
    bpy.ops.render.render(write_still=True)
    tmp_files.append(tp60)
    head_fix_sheet = os.path.join(renders_dir, "WB_DragonV4_Black_head_horn_fix.png")
    stitch_grid([[after_imgs["head"][1], load_png(tp60)]], head_fix_sheet, border=8)

    # --- STEP 3: RENDER BEFORE (UNTOUCHED SOURCE COPY AT EXACT SAME 36-STUD SCALE & CAMERAS!) ---
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=src_copy)
    before_obj = [o for o in bpy.data.objects if o.type == "MESH"][0]
    mn_b, mx_b, _ = eval_dragon_bounds(before_obj)
    # Match EXACT same uniform scale & Z=0 ground alignment as AFTER so cameras match pixel-for-pixel!
    scale_match = after_w / float(mx_b[0] - mn_b[0])
    for v in before_obj.data.vertices:
        v.co = Vector((v.co.x * scale_match, v.co.y * scale_match, (v.co.z - mn_b[2]) * scale_match))
    before_obj.data.update()

    cam_b = setup_studio(cen_a, rad_a, add_floor=True)
    before_imgs = render_camera_set(cam_b, cam_defs, renders_dir, "before")
    tmp_files.extend([p for p, _ in before_imgs.values()])

    # --- STEP 4: STITCH BEFORE | AFTER SIDE-BY-SIDE SHEETS ---
    stitch_grid([[before_imgs["front"][1], after_imgs["front"][1]]], os.path.join(renders_dir, "WB_DragonV4_Black_before_after_front.png"), border=8)
    stitch_grid([[before_imgs["side"][1],  after_imgs["side"][1]]],  os.path.join(renders_dir, "WB_DragonV4_Black_before_after_side.png"),  border=8)
    stitch_grid([[before_imgs["top"][1],   after_imgs["top"][1]]],   os.path.join(renders_dir, "WB_DragonV4_Black_before_after_top.png"),   border=8)
    stitch_grid([
        [before_imgs["head"][1],      after_imgs["head"][1]],
        [before_imgs["wing_root"][1], after_imgs["wing_root"][1]],
        [before_imgs["legs"][1],      after_imgs["legs"][1]],
    ], os.path.join(renders_dir, "WB_DragonV4_Black_before_after_details.png"), border=8)

    for tp in tmp_files:
        try:
            os.remove(tp)
        except OSError:
            pass
    print("[RENDER_BLACK_V4_OK]")


if __name__ == "__main__":
    main()

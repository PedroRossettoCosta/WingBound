"""
Headless Blender 5.3 renderer & side-by-side concept comparator for WingBound T-022 Review 2 fixes.
Implements exact Fix #4 lighting & render spec from docs/T-022-review-2.md:
  - Standard view transform (true deep oxblood, NOT AgX desaturated salmon!)
  - Key-to-fill 4:1, Key from upper-left relative to camera!
  - Seamless curved studio cyclorama backdrop (NO horizon line!)
  - Lit flank RGB verification against #6E2222 (~110, 34, 34)!
Renders ALL Review 2 deliverables:
  1. Matched-framing 16:9 hero + side-by-side compare (`_compare.png`)
  2. Head close-up in 3/4 (`_closeup_head_34.png`)
  3. Head close-up in side profile (`_closeup_head_side.png`)
  4. Hero/flank render WITH NORMAL MAP OFF (`_no_normal.png`) — phone fallback verification!
  5. Chest V-column & flank scale close-up (`_closeup_chest.png`)
  6. Optional full turnarounds (`--all-views`): front, side, flying, 100px silhouette.
"""

import math
import os
import sys
import numpy as np
import bpy
import bmesh
from mathutils import Vector


def setup_eevee(res_x=1024, res_y=576, samples=32):
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = res_x
    scene.render.resolution_y = res_y
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    if hasattr(scene.eevee, "taa_render_samples"):
        scene.eevee.taa_render_samples = samples
    # EXACT Fix #4 requirement: Standard view transform!
    scene.view_settings.view_transform = "Standard"
    try:
        scene.view_settings.look = "None"
    except Exception:
        pass
    scene.view_settings.exposure = 0.14


def setup_world(mode: str):
    scene = bpy.context.scene
    world = bpy.data.worlds.get("WB_V2StudioWorld") or bpy.data.worlds.new("WB_V2StudioWorld")
    scene.world = world
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")

    if mode == "silhouette":
        bg.inputs["Color"].default_value = (0.94, 0.95, 0.96, 1.0)
        bg.inputs["Strength"].default_value = 1.0
        nt.links.new(bg.outputs["Background"], out.inputs["Surface"])
        return

    if mode == "flying":
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        sep = nt.nodes.new("ShaderNodeSeparateXYZ")
        tex = nt.nodes.new("ShaderNodeTexCoord")
        nt.links.new(tex.outputs["Generated"], sep.inputs["Vector"])
        nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
        nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
        nt.links.new(bg.outputs["Background"], out.inputs["Surface"])
        elems = ramp.color_ramp.elements
        elems[0].position = 0.0
        elems[0].color = (0.18, 0.32, 0.52, 1.0)
        elems[1].position = 0.50
        elems[1].color = (0.40, 0.56, 0.76, 1.0)
        e2 = elems.new(0.90)
        e2.color = (0.14, 0.26, 0.46, 1.0)
        bg.inputs["Strength"].default_value = 0.75
        return

    # Subtle ambient neutral grey so 4:1 key-to-fill shadows stay deep oxblood while cyclorama stays bright neutral grey!
    bg.inputs["Color"].default_value = (0.56, 0.56, 0.55, 1.0)
    bg.inputs["Strength"].default_value = 0.24
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])


def get_dragon_meshes():
    return [o for o in bpy.data.objects if o.type == "MESH" and not o.name.startswith("Studio_")]


def eval_world_pts(meshes):
    deps = bpy.context.evaluated_depsgraph_get()
    pts = []
    for obj in meshes:
        ev = obj.evaluated_get(deps)
        mesh = ev.to_mesh()
        mat = ev.matrix_world
        for v in mesh.vertices:
            pts.append(mat @ v.co)
        ev.to_mesh_clear()
    min_v = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    max_v = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return (min_v + max_v) * 0.5, min_v, max_v, pts


def build_seamless_cyclorama(center: Vector, radius: float, azim_deg: float):
    """
    EXACT Fix #4 seamless studio cyclorama sweep (NO horizon line!):
    Large matte light-grey floor smoothly curving via a huge vertical fillet into a studio backdrop wall
    facing directly toward the camera!
    """
    for o in list(bpy.data.objects):
        if o.name == "Studio_Cyc":
            bpy.data.objects.remove(o, do_unlink=True)

    az = math.radians(azim_deg)
    cam_fwd = Vector((math.sin(az), -math.cos(az), 0.0)).normalized()  # vector FROM center TOWARD camera
    back_dir = -cam_fwd
    right_dir = Vector((0, 0, 1)).cross(cam_fwd).normalized()

    w_half = radius * 7.0
    front_len = radius * 4.5
    curve_start = radius * 1.4
    curve_r = radius * 3.8
    wall_h = radius * 5.0

    # Profile points (d_back, z) along floor -> smooth 90-deg curve -> tall seamless wall!
    prof = [(-front_len, 0.0), (curve_start, 0.0)]
    n_arc = 18
    for i in range(1, n_arc + 1):
        th = (math.pi * 0.5) * (i / float(n_arc))
        prof.append((curve_start + curve_r * math.sin(th), curve_r * (1.0 - math.cos(th))))
    prof.append((curve_start + curve_r, curve_r + wall_h))

    bm = bmesh.new()
    rows = []
    n_w = 16
    for db, zv in prof:
        row = []
        for wi in range(n_w + 1):
            u = -1.0 + 2.0 * (wi / float(n_w))
            p = Vector((center.x, center.y, 0.0)) + back_dir * db + right_dir * (u * w_half) + Vector((0, 0, zv))
            row.append(bm.verts.new(p))
        rows.append(row)
    for i in range(len(rows) - 1):
        for j in range(n_w):
            f = bm.faces.new((rows[i][j], rows[i][j + 1], rows[i + 1][j + 1], rows[i + 1][j]))
            f.smooth = True
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mdata = bpy.data.meshes.new("Studio_Cyc_Mesh")
    bm.to_mesh(mdata)
    bm.free()
    cyc = bpy.data.objects.new("Studio_Cyc", mdata)
    bpy.context.collection.objects.link(cyc)

    cmat = bpy.data.materials.new("Studio_CycMat")
    bsdf = cmat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (0.43, 0.43, 0.42, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.98
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.02
    cyc.data.materials.append(cmat)
    return cyc


def setup_studio_lights_and_cyc(center: Vector, radius: float, azim_deg: float, show_cyc: bool = True):
    """
    EXACT Fix #4 studio lighting:
      - Key to Fill = 4:1!
      - Key from UPPER-LEFT relative to the camera view!
      - Seamless curved cyclorama backdrop (ZERO horizon line)!
    """
    for o in list(bpy.data.objects):
        if o.name.startswith("Studio_") and o.type != "CAMERA":
            bpy.data.objects.remove(o, do_unlink=True)

    az = math.radians(azim_deg)
    cam_dir = Vector((math.sin(az), -math.cos(az), 0.0)).normalized()
    right = Vector((0, 0, 1)).cross(cam_dir).normalized()
    left = -right
    up = Vector((0, 0, 1))

    def add_light(name, pos, target, energy, color, size):
        ld = bpy.data.lights.new(name=name, type="AREA")
        ld.energy = energy
        ld.color = color
        ld.size = size
        lo = bpy.data.objects.new(name=name, object_data=ld)
        bpy.context.collection.objects.link(lo)
        lo.location = pos
        lo.rotation_euler = (target - pos).normalized().to_track_quat("-Z", "Y").to_euler()

    d = max(12.0, radius * 2.2)
    es = (d / 20.0) ** 2

    # EXACT 4:1 Key-to-Fill ratio, Key positioned cleanly UPPER-LEFT of the camera!
    key_e = 18500.0 * es
    fill_e = key_e * 0.25   # EXACT 4:1 ratio!
    rim_e = key_e * 0.30    # subtle crisp back-rim separation without washing out dark oxblood undersides!

    add_light("Studio_Key", center + cam_dir * (d * 0.85) + left * (d * 0.85) + up * (d * 1.10), center, key_e, (1.0, 0.97, 0.94), d * 0.65)
    add_light("Studio_Fill", center + cam_dir * (d * 0.70) + right * (d * 1.05) + up * (d * 0.45), center, fill_e, (0.94, 0.96, 1.0), d * 1.15)
    add_light("Studio_Rim", center - cam_dir * (d * 1.05) + right * (d * 0.35) + up * (d * 0.95), center, rim_e, (1.0, 0.96, 0.92), d * 0.75)

    cyc = build_seamless_cyclorama(center, radius, azim_deg)
    cyc.hide_render = not show_cyc
    return cyc


def create_camera():
    cd = bpy.data.cameras.new("Studio_CamData")
    cd.lens = 48.0
    cd.clip_start = 0.1
    cd.clip_end = 500.0
    co = bpy.data.objects.new("Studio_Camera", cd)
    bpy.context.collection.objects.link(co)
    bpy.context.scene.camera = co
    return co


def frame_camera(cam_obj, pts, azim_deg: float, elev_deg: float, margin=1.04):
    scene = bpy.context.scene
    aspect = scene.render.resolution_x / float(scene.render.resolution_y)
    fov_x = cam_obj.data.angle_x
    fov_y = 2.0 * math.atan(math.tan(fov_x * 0.5) / aspect)

    az = math.radians(azim_deg)
    el = math.radians(elev_deg)
    cam_dir = Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el))).normalized()

    world_up = Vector((0, 0, 1))
    right = world_up.cross(cam_dir)
    if right.length < 1e-4:
        right = Vector((1, 0, 0))
    right.normalize()
    up = cam_dir.cross(right).normalized()

    us = [p.dot(right) for p in pts]
    vs = [p.dot(up) for p in pts]
    ds = [p.dot(cam_dir) for p in pts]

    mid_u = (min(us) + max(us)) * 0.5
    mid_v = (min(vs) + max(vs)) * 0.5
    mid_d = (min(ds) + max(ds)) * 0.5
    target = right * mid_u + up * mid_v + cam_dir * mid_d

    tan_x = math.tan(fov_x * 0.5)
    tan_y = math.tan(fov_y * 0.5)
    req_dist = 2.0
    for u, v, d in zip(us, vs, ds):
        du = abs(u - mid_u) * margin
        dv = abs(v - mid_v) * margin
        dd = d - mid_d
        req_dist = max(req_dist, dd + du / tan_x, dd + dv / tan_y)

    cam_pos = target + cam_dir * req_dist
    cam_obj.location = cam_pos
    cam_obj.rotation_euler = (target - cam_pos).normalized().to_track_quat("-Z", "Y").to_euler()


def aim_camera(cam_obj, pos: Vector, target: Vector, lens=55.0):
    cam_obj.data.lens = lens
    cam_obj.location = pos
    cam_obj.rotation_euler = (target - pos).normalized().to_track_quat("-Z", "Y").to_euler()


def check_lit_flank_rgb(png_path: str):
    """Logs upper-quartile red dragon RGB in sRGB hex to verify lit flank reads near #6E2222 (110,34,34)!"""
    im = bpy.data.images.load(png_path)
    px = np.array(im.pixels[:], dtype=np.float32).reshape((-1, 4))
    # Select clearly crimson/oxblood dragon pixels (R significantly higher than G & B, not grey backdrop!)
    red_mask = (px[:, 0] > px[:, 1] * 1.45) & (px[:, 0] > 0.12) & (px[:, 0] < 0.85)
    if np.any(red_mask):
        rp = px[red_mask][:, :3]
        p50 = np.percentile(rp, 50, axis=0)
        p75 = np.percentile(rp, 75, axis=0)
        hx75 = "#{:02X}{:02X}{:02X}".format(int(p75[0] * 255), int(p75[1] * 255), int(p75[2] * 255))
        hx50 = "#{:02X}{:02X}{:02X}".format(int(p50[0] * 255), int(p50[1] * 255), int(p50[2] * 255))
        print(f"[VALUE_CHECK] {os.path.basename(png_path)} | mid_red={hx50} | lit_flank(p75)={hx75} (target near #6E2222!)")
    bpy.data.images.remove(im)


def stitch_side_by_side(ref_path: str, render_path: str, out_path: str):
    img_ref = bpy.data.images.load(ref_path)
    img_ren = bpy.data.images.load(render_path)
    rw, rh = img_ren.size[0], img_ren.size[1]
    img_ref.scale(rw, rh)

    p_ref = np.array(img_ref.pixels[:], dtype=np.float32).reshape((rh, rw, 4))
    p_ren = np.array(img_ren.pixels[:], dtype=np.float32).reshape((rh, rw, 4))
    div = np.full((rh, 8, 4), [0.12, 0.12, 0.14, 1.0], dtype=np.float32)
    comb = np.concatenate([p_ref, div, p_ren], axis=1)

    out_w = comb.shape[1]
    out_img = bpy.data.images.new("CompareSideBySide", width=out_w, height=rh, alpha=True)
    out_img.pixels[:] = comb.flatten().tolist()
    out_img.filepath_raw = out_path
    out_img.file_format = "PNG"
    out_img.save()
    bpy.data.images.remove(img_ref)
    bpy.data.images.remove(img_ren)
    bpy.data.images.remove(out_img)
    print(f"[COMPARE_OK] {out_path} ({out_w}x{rh})")


def toggle_body_normal_map(enabled: bool):
    for mname in ("Mat_DragonV2_Body", "Mat_DragonV2_Red_Body"):
        mat = bpy.data.materials.get(mname)
        if mat and mat.node_tree:
            nmap = mat.node_tree.nodes.get("BodyScaleNormalMap")
            if nmap:
                nmap.inputs["Strength"].default_value = 1.0 if enabled else 0.0


def render_silhouette(cam_obj, meshes, pts, out_png: str):
    scene = bpy.context.scene
    old_x, old_y = scene.render.resolution_x, scene.render.resolution_y
    scene.render.resolution_x = 128
    scene.render.resolution_y = 96

    bmat = bpy.data.materials.new("Studio_SilBlack")
    nt = bmat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    emit = nt.nodes.new("ShaderNodeEmission")
    emit.inputs["Color"].default_value = (0, 0, 0, 1)
    emit.inputs["Strength"].default_value = 1.0
    nt.links.new(emit.outputs["Emission"], out.inputs["Surface"])

    saved = {}
    for m in meshes:
        saved[m] = list(m.data.materials)
        # Swap slots IN PLACE (NEVER call .clear(), which resets every polygon's material_index to 0!)
        for i in range(len(m.data.materials)):
            m.data.materials[i] = bmat

    setup_world("silhouette")
    cam_obj.data.lens = 48.0
    frame_camera(cam_obj, pts, 90.0, 4.0, margin=1.12)
    scene.render.filepath = out_png
    bpy.ops.render.render(write_still=True)

    for m, mats in saved.items():
        for i, mt in enumerate(mats):
            m.data.materials[i] = mt
    scene.render.resolution_x, scene.render.resolution_y = old_x, old_y
    print(f"[SILHOUETTE_OK] {out_png}")


def render_same_scale_silhouette_sheet(blend_paths, out_png: str, panel_w: int = 720, panel_h: int = 620, cols: int = 0):
    """
    Renders multiple dragon .blend files as solid black side silhouettes at the EXACT SAME WORLD SCALE
    (shared orthographic scale + shared z=0 floor baseline), >=700 px wide per dragon so wing outlines
    and bay scallops can be compared clearly side by side! Supports multi-row grid via `cols`.
    """
    # Pass 1: measure max Y-span and max Z-height across all blends (Frame 1 standing pose)
    max_y_span = 1.0
    max_z_hi = 1.0
    bounds_info = []
    for bp in blend_paths:
        bpy.ops.wm.open_mainfile(filepath=bp)
        bpy.context.scene.frame_set(1)
        bpy.context.view_layer.update()
        ms = get_dragon_meshes()
        _, mn, mx, _ = eval_world_pts(ms)
        max_y_span = max(max_y_span, mx.y - mn.y)
        max_z_hi = max(max_z_hi, mx.z - min(0.0, mn.z))
        bounds_info.append((bp, mn.copy(), mx.copy()))

    # Shared ortho_scale (horizontal world span shown in panel_w px) so largest dragon fills ~84% width (~108 px in 128 px)!
    aspect = panel_w / float(panel_h)
    ortho_w = max(max_y_span * 1.18, (max_z_hi * 1.16) * aspect)
    ortho_h = ortho_w / aspect
    z_center = -0.06 * ortho_h + 0.50 * ortho_h   # Shared ground line z=0 sits neatly 6% up from bottom edge!

    panels = []
    tmp_dir = os.path.dirname(out_png)
    os.makedirs(tmp_dir, exist_ok=True)

    for idx, (bp, mn, mx) in enumerate(bounds_info):
        bpy.ops.wm.open_mainfile(filepath=bp)
        setup_eevee(panel_w, panel_h, samples=16)
        bpy.context.scene.frame_set(1)
        bpy.context.view_layer.update()
        ms = get_dragon_meshes()

        bmat = bpy.data.materials.new("Studio_SilBlackSheet")
        nt = bmat.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        emit = nt.nodes.new("ShaderNodeEmission")
        emit.inputs["Color"].default_value = (0, 0, 0, 1)
        emit.inputs["Strength"].default_value = 1.0
        nt.links.new(emit.outputs["Emission"], out.inputs["Surface"])
        for m in ms:
            m.data.materials.clear()
            m.data.materials.append(bmat)

        setup_world("silhouette")
        cam_obj = create_camera()
        cam_obj.data.type = "ORTHO"
        cam_obj.data.ortho_scale = ortho_w
        y_mid = 0.5 * (mn.y + mx.y)
        target = Vector((0.0, y_mid, z_center))
        cam_pos = target + Vector((80.0, 0.0, 0.0))
        cam_obj.location = cam_pos
        cam_obj.rotation_euler = (target - cam_pos).normalized().to_track_quat("-Z", "Y").to_euler()

        tmp_p = os.path.join(tmp_dir, f"_tmp_sil_{idx}.png")
        bpy.context.scene.render.filepath = tmp_p
        bpy.ops.render.render(write_still=True)

        im = bpy.data.images.load(tmp_p)
        arr = np.array(im.pixels[:], dtype=np.float32).reshape((panel_h, panel_w, 4))
        panels.append(arr)
        bpy.data.images.remove(im)
        try:
            os.remove(tmp_p)
        except OSError:
            pass

    div_v = np.full((panel_h, 8, 4), [0.80, 0.82, 0.85, 1.0], dtype=np.float32)
    if cols > 0 and len(panels) > cols:
        n_rows = (len(panels) + cols - 1) // cols
        blank = np.full((panel_h, panel_w, 4), [0.94, 0.95, 0.96, 1.0], dtype=np.float32)
        rows_arr = []
        for r_i in range(n_rows):
            r_chunks = []
            for c_i in range(cols):
                idx_p = r_i * cols + c_i
                if c_i > 0:
                    r_chunks.append(div_v)
                r_chunks.append(panels[idx_p] if idx_p < len(panels) else blank)
            rows_arr.append(np.concatenate(r_chunks, axis=1))
        div_h = np.full((8, rows_arr[0].shape[1], 4), [0.80, 0.82, 0.85, 1.0], dtype=np.float32)
        # Note: Blender image rows are bottom-to-top, so row 0 (Red/Green/Brown) sits on TOP -> reverse list before concat along axis 0!
        grid_chunks = []
        for r_i, ra in enumerate(reversed(rows_arr)):
            if r_i > 0:
                grid_chunks.append(div_h)
            grid_chunks.append(ra)
        comb = np.concatenate(grid_chunks, axis=0)
    else:
        chunks = []
        for i, arr in enumerate(panels):
            if i > 0:
                chunks.append(div_v)
            chunks.append(arr)
        comb = np.concatenate(chunks, axis=1)
    out_h, out_w = comb.shape[0], comb.shape[1]
    out_img = bpy.data.images.new("SilhouetteSheet", width=out_w, height=out_h, alpha=True)
    out_img.pixels[:] = comb.flatten().tolist()
    out_img.filepath_raw = out_png
    out_img.file_format = "PNG"
    out_img.save()
    bpy.data.images.remove(out_img)
    print(f"[SILHOUETTE_SHEET_OK] {out_png} ({out_w}x{out_h}, ortho_w={ortho_w:.2f}, panels={len(panels)})")


def parse_cli():
    argv = sys.argv
    extra = argv[argv.index("--") + 1 :] if "--" in argv else []
    opts = {
        "tag": "t030_r1", "all_views": False, "compare_side_only": False, "t030_views": False,
        "breast_closeup": False, "ref": None, "silhouette_sheet": None, "out": None, "cols": 0,
    }
    i = 0
    while i < len(extra):
        if extra[i] == "--tag" and i + 1 < len(extra):
            opts["tag"] = extra[i + 1]
            i += 2
        elif extra[i] == "--ref" and i + 1 < len(extra):
            opts["ref"] = extra[i + 1]
            i += 2
        elif extra[i] == "--silhouette-sheet" and i + 1 < len(extra):
            opts["silhouette_sheet"] = [p.strip() for p in extra[i + 1].split(",") if p.strip()]
            i += 2
        elif extra[i] == "--out" and i + 1 < len(extra):
            opts["out"] = extra[i + 1]
            i += 2
        elif extra[i] == "--cols" and i + 1 < len(extra):
            opts["cols"] = int(extra[i + 1])
            i += 2
        elif extra[i] == "--all-views":
            opts["all_views"] = True
            i += 1
        elif extra[i] == "--compare-side-only":
            opts["compare_side_only"] = True
            i += 1
        elif extra[i] == "--t030-views":
            opts["t030_views"] = True
            i += 1
        elif extra[i] == "--breast-closeup":
            opts["breast_closeup"] = True
            i += 1
        else:
            i += 1
    return opts


def main():
    opts = parse_cli()
    if opts["silhouette_sheet"]:
        out_p = os.path.abspath(opts["out"])
        render_same_scale_silhouette_sheet([os.path.abspath(p) for p in opts["silhouette_sheet"]], out_p, cols=opts["cols"])
        return

    blend_path = bpy.data.filepath
    dragons_dir = os.path.dirname(blend_path)
    renders_dir = os.path.join(dragons_dir, "renders")
    os.makedirs(renders_dir, exist_ok=True)
    if opts["ref"]:
        ref_path = os.path.abspath(opts["ref"])
    else:
        ref_path = os.path.abspath(os.path.join(dragons_dir, "..", "..", "concepts", "dragon_03_red_epic.png"))
    base_name = os.path.splitext(os.path.basename(blend_path))[0]
    tag = opts["tag"]

    meshes = get_dragon_meshes()
    cam_obj = create_camera()

    # 1. Concept-angle 16:9 Hero render (Standard view transform, 4:1 upper-left Key, seamless cyclorama!)
    setup_eevee(1024, 576, samples=32)
    bpy.context.scene.frame_set(10)
    bpy.context.view_layer.update()
    center, min_v, max_v, pts = eval_world_pts(meshes)
    setup_studio_lights_and_cyc(center, (max_v - min_v).length * 0.5, azim_deg=54.0, show_cyc=True)
    setup_world("concept")
    cam_obj.data.lens = 48.0
    frame_camera(cam_obj, pts, azim_deg=54.0, elev_deg=5.0, margin=1.03)

    toggle_body_normal_map(True)
    hero_png = os.path.join(renders_dir, f"{base_name}_{tag}_hero.png")
    bpy.context.scene.render.filepath = hero_png
    bpy.ops.render.render(write_still=True)
    check_lit_flank_rgb(hero_png)
    print(f"[HERO_OK] {hero_png}")

    cmp_png = os.path.join(renders_dir, f"{base_name}_{tag}_compare.png")
    stitch_side_by_side(ref_path, hero_png, cmp_png)

    if opts["compare_side_only"] or opts["t030_views"]:
        setup_eevee(1024, 768, samples=32)
        cam_obj.data.lens = 48.0
        bpy.context.scene.frame_set(1)
        bpy.context.view_layer.update()
        c, mn, mx, p_list = eval_world_pts(meshes)
        setup_studio_lights_and_cyc(c, (mx - mn).length * 0.5, azim_deg=90.0, show_cyc=True)
        setup_world("concept")
        frame_camera(cam_obj, p_list, 90.0, 5.0, margin=1.10)
        out_p = os.path.join(renders_dir, f"{base_name}_side.png")
        bpy.context.scene.render.filepath = out_p
        bpy.ops.render.render(write_still=True)
        print(f"[VIEW_OK] {out_p}")

        if opts["t030_views"]:
            setup_studio_lights_and_cyc(c, (mx - mn).length * 0.5, azim_deg=90.0, show_cyc=False)
            render_silhouette(cam_obj, meshes, p_list, os.path.join(renders_dir, f"{base_name}_silhouette.png"))

        if opts["breast_closeup"]:
            # Auto-scale close-up target & distance by actual dragon height so ANY dragon size frames breast+shoulder tightly!
            scale_est = (mx.z - mn.z) / 17.6
            setup_eevee(768, 768, samples=32)
            bpy.context.scene.frame_set(10)
            bpy.context.view_layer.update()
            c10, mn10, mx10, _ = eval_world_pts(meshes)
            setup_studio_lights_and_cyc(c10, (mx10 - mn10).length * 0.5, azim_deg=44.0, show_cyc=True)
            setup_world("concept")
            b_tgt = Vector((0.35, -2.75, 4.75)) * scale_est
            aim_camera(cam_obj, b_tgt + Vector((6.2, -7.2, 0.85)) * scale_est, b_tgt, lens=54.0)
            cu_br = os.path.join(renders_dir, f"{base_name}_{tag}_closeup_breast.png")
            bpy.context.scene.render.filepath = cu_br
            bpy.ops.render.render(write_still=True)
            print(f"[BREAST_CLOSEUP_OK] {cu_br}")

            # Also render front view to verify Review 1 Item 2 chest column covers 45-55% of breast width!
            bpy.context.scene.frame_set(1)
            bpy.context.view_layer.update()
            c1, mn1, mx1, p1 = eval_world_pts(meshes)
            setup_studio_lights_and_cyc(c1, (mx1 - mn1).length * 0.5, azim_deg=0.0, show_cyc=True)
            setup_world("concept")
            f_tgt = Vector((0.0, -3.2, 4.9)) * scale_est
            aim_camera(cam_obj, f_tgt + Vector((0.0, -9.8, 0.4)) * scale_est, f_tgt, lens=52.0)
            out_fr = os.path.join(renders_dir, f"{base_name}_{tag}_front_breast.png")
            bpy.context.scene.render.filepath = out_fr
            bpy.ops.render.render(write_still=True)
            print(f"[FRONT_BREAST_OK] {out_fr}")
            # Also render full front view showing BOTH wings + front breast (verifies Review 2 Change 4 wing texture fix!)
            setup_eevee(1024, 768, samples=32)
            frame_camera(cam_obj, p1, 0.0, 5.0, margin=1.08)
            out_fw = os.path.join(renders_dir, f"{base_name}_{tag}_front_wings.png")
            bpy.context.scene.render.filepath = out_fw
            bpy.ops.render.render(write_still=True)
            print(f"[FRONT_WINGS_OK] {out_fw}")
        return

    # 2. REQUIRED Review 2 deliverable: Hero render WITH NORMAL MAP OFF (phone fallback check!)
    toggle_body_normal_map(False)
    no_nrm_png = os.path.join(renders_dir, f"WB_DragonV2_Red_{tag}_no_normal.png")
    bpy.context.scene.render.filepath = no_nrm_png
    bpy.ops.render.render(write_still=True)
    print(f"[NO_NORMAL_OK] {no_nrm_png}")
    toggle_body_normal_map(True)

    # 3. REQUIRED Review 2 Close-ups: Head 3/4, Head Side, plus Chest/Flank scale inspection!
    setup_eevee(768, 768, samples=32)

    # 3a. Head close-up in 3/4 (Frame 10 hero pose, framing FULL skull + FULL 3.6-stud horns & upturned tips!)
    head_tgt = Vector((0.2, -4.4, 11.2))
    aim_camera(cam_obj, head_tgt + Vector((8.6, -6.4, 0.9)), head_tgt, lens=52.0)
    cu_h34 = os.path.join(renders_dir, f"WB_DragonV2_Red_{tag}_closeup_head_34.png")
    bpy.context.scene.render.filepath = cu_h34
    bpy.ops.render.render(write_still=True)
    print(f"[CLOSEUP_OK] {cu_h34}")

    # 3b. Head close-up in TRUE SIDE PROFILE (Frame 1 standing pose, framing FULL blunt muzzle + FULL 3.6-stud horns!)
    bpy.context.scene.frame_set(1)
    bpy.context.view_layer.update()
    c1, mn1, mx1, pts1 = eval_world_pts(meshes)
    setup_studio_lights_and_cyc(c1, (mx1 - mn1).length * 0.5, azim_deg=90.0, show_cyc=True)
    head_side_tgt = Vector((0.0, -4.2, 11.1))
    aim_camera(cam_obj, head_side_tgt + Vector((11.2, 0.0, 0.3)), head_side_tgt, lens=54.0)
    cu_hs = os.path.join(renders_dir, f"WB_DragonV2_Red_{tag}_closeup_head_side.png")
    bpy.context.scene.render.filepath = cu_hs
    bpy.ops.render.render(write_still=True)
    print(f"[CLOSEUP_OK] {cu_hs}")

    # 3c. Chest V-column + whole-body baked shoulder/flank scale close-up (Frame 10)
    bpy.context.scene.frame_set(10)
    bpy.context.view_layer.update()
    setup_studio_lights_and_cyc(center, (max_v - min_v).length * 0.5, azim_deg=54.0, show_cyc=True)
    chest_tgt = Vector((0.4, -2.5, 5.2))
    aim_camera(cam_obj, chest_tgt + Vector((8.6, -8.8, 1.3)), chest_tgt, lens=52.0)
    cu_ch = os.path.join(renders_dir, f"WB_DragonV2_Red_{tag}_closeup_chest.png")
    bpy.context.scene.render.filepath = cu_ch
    bpy.ops.render.render(write_still=True)
    print(f"[CLOSEUP_OK] {cu_ch}")

    # 4. Optional full turnaround suite (front, side, flying, 100px silhouette)
    if opts["all_views"]:
        setup_eevee(1024, 768, samples=32)
        cam_obj.data.lens = 48.0
        for vname, frame, az, el, is_fly in [
            ("front", 1, 0.0, 8.0, False),
            ("side", 1, 90.0, 5.0, False),
            ("flying", 20, 38.0, 14.0, True),
        ]:
            bpy.context.scene.frame_set(frame)
            bpy.context.view_layer.update()
            c, mn, mx, p_list = eval_world_pts(meshes)
            setup_studio_lights_and_cyc(c, (mx - mn).length * 0.5, azim_deg=az, show_cyc=not is_fly)
            setup_world("flying" if is_fly else "concept")
            frame_camera(cam_obj, p_list, az, el, margin=1.10)
            out_p = os.path.join(renders_dir, f"{base_name}_{vname}.png")
            bpy.context.scene.render.filepath = out_p
            bpy.ops.render.render(write_still=True)
            print(f"[VIEW_OK] {out_p}")

        bpy.context.scene.frame_set(1)
        bpy.context.view_layer.update()
        c, mn, mx, p_list = eval_world_pts(meshes)
        setup_studio_lights_and_cyc(c, (mx - mn).length * 0.5, azim_deg=90.0, show_cyc=False)
        render_silhouette(cam_obj, meshes, p_list, os.path.join(renders_dir, f"{base_name}_silhouette.png"))


if __name__ == "__main__":
    main()

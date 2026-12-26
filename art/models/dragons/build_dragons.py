"""
Procedural 3D dragon builder for WingBound (T-012), aligned with docs/style-guide.md & art/concepts/palettes.json.

Builds 3 distinct chunky, kid-friendly dragon body types (<10,000 triangles each, targeting 6k-8k tris)
with swappable horn, crest, and tail-tip meshes for all 6 slice dragon variants:

  Small body:
    - green          (0.85x) : swept ridged horns + diamond spade tail
    - dark_navy_blue (0.90x) : needle horns + cheek fins + dual vertical rudder fins
  Medium body:
    - brown          (1.00x) : ram curl horns + blunt rock club tail
    - red            (1.05x) : flame-curved upward horns + neck crest + barbed arrow tail
  Large body:
    - white_blue_eyes(1.30x) : antler crown horns + crystal fork tail (icy blue membranes/accents for sky contrast)
    - black          (1.35x) : heavy bull horns + brow spikes + blunt twin bone flange tail

Style-guide architecture:
  - One mesh per color slot (Mat_Scales, Mat_Ridge, Mat_Belly, Mat_Membrane, Mat_Horns, Mat_Eyes), flat PBR colors, no textures
  - Separate articulated pieces with sensible joint pivots (Root, Pelvis, Chest, Neck, Head, Jaw,
    Tail1..3, TailTip, Horns, Crest, WingL/R_Shoulder/Outer, LegFL/FR/BL/BR)
  - Clear sculpted saddle spot behind the shoulders (zero dorsal spikes where the rider sits)
  - 5 to 8 chunky overlapping armored belly plates
  - 3 chunky wing spars (>=0.5 stud) + cambered double-sided scalloped membrane
  - Two keyed poses on the joint hierarchy:
      Frame 1  = Standing (proud grounded stance, Z >= 0, wings vaulted cleanly behind shoulders)
      Frame 20 = Flying   (full soaring wingspan, legs tucked back, neck forward, roaring jaw)

Usage:
  "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe" --background \
      --python art/models/dragons/build_dragons.py -- --variants green,red,black
"""

import math
import os
import sys
import bpy
import bmesh
from mathutils import Vector, Euler


def srgb_to_linear(c: float) -> float:
    if c <= 0.04045:
        return c / 12.92
    return ((c + 0.055) / 1.055) ** 2.4


def rgb255(r: int, g: int, b: int):
    return (srgb_to_linear(r / 255.0), srgb_to_linear(g / 255.0), srgb_to_linear(b / 255.0), 1.0)


# ---------------------------------------------------------------------------
# Exact palettes from art/concepts/palettes.json + style-guide sky-contrast overrides
# ---------------------------------------------------------------------------
VARIANTS = {
    "green": {
        "file_base": "WB_Dragon_Small_Green",
        "working_name": "Verdant Glider",
        "body": "small",
        "scale": 0.85,
        "horn_style": "swept_ridged",
        "tail_style": "diamond_spade",
        "crest_style": "sleek",
        "palette": {
            "scales": rgb255(78, 154, 78),       # #4E9A4E
            "ridge": rgb255(45, 102, 54),        # #2D6636
            "belly": rgb255(221, 209, 158),      # #DDD19E
            "membrane": rgb255(140, 196, 130),   # #8CC482
            "horns": rgb255(203, 182, 138),      # #CBB68A
            "eyes": rgb255(245, 183, 49),        # #F5B731
        },
    },
    "dark_navy_blue": {
        "file_base": "WB_Dragon_Small_DarkNavyBlue",
        "working_name": "Stormwing",
        "body": "small",
        "scale": 0.90,
        "horn_style": "needle_cheek",
        "tail_style": "dual_rudder",
        "crest_style": "fin",
        "palette": {
            "scales": rgb255(41, 60, 92),        # #293C5C
            "ridge": rgb255(24, 36, 58),         # #18243A
            "belly": rgb255(200, 214, 229),      # #C8D6E5 (bright belly for Woods readability)
            "membrane": rgb255(85, 111, 148),    # #556F94 (no wing glow)
            "horns": rgb255(174, 184, 196),      # #AEB8C4
            "eyes": rgb255(56, 228, 255),        # #38E4FF (bright cyan eyes)
        },
    },
    "brown": {
        "file_base": "WB_Dragon_Medium_Brown",
        "working_name": "Canyon Ridgeback",
        "body": "medium",
        "scale": 1.00,
        "horn_style": "ram_curl",
        "tail_style": "rock_club",
        "crest_style": "sturdy",
        "palette": {
            "scales": rgb255(154, 96, 59),       # #9A603B
            "ridge": rgb255(99, 60, 36),         # #633C24
            "belly": rgb255(224, 190, 134),      # #E0BE86
            "membrane": rgb255(196, 143, 94),    # #C48F5E
            "horns": rgb255(77, 56, 43),         # #4D382B
            "eyes": rgb255(232, 146, 45),        # #E8922D
        },
    },
    "red": {
        "file_base": "WB_Dragon_Medium_Red",
        "working_name": "Ember Crest",
        "body": "medium",
        "scale": 1.05,
        "horn_style": "flame_curve",
        "tail_style": "arrow_barb",
        "crest_style": "jagged",
        "palette": {
            "scales": rgb255(201, 54, 40),       # #C93628
            "ridge": rgb255(138, 30, 27),        # #8A1E1B
            "belly": rgb255(234, 177, 89),       # #EAB159
            "membrane": rgb255(227, 124, 58),    # #E37C3A
            "horns": rgb255(63, 52, 51),         # #3F3433
            "eyes": rgb255(255, 210, 63),        # #FFD23F
        },
    },
    "white_blue_eyes": {
        "file_base": "WB_Dragon_Large_WhiteBlueEyes",
        "working_name": "Frostspire",
        "body": "large",
        "scale": 1.30,
        "horn_style": "antler_crown",
        "tail_style": "crystal_fork",
        "crest_style": "crystal",
        "palette": {
            # Style guide: avoid pure white vanishing against sky -> cool ice scales + rich blue membranes/ridge/horn accents
            "scales": rgb255(224, 234, 244),     # crisp snow-ice (slightly below pure white)
            "ridge": rgb255(126, 168, 206),      # distinct glacier-blue dorsal ridge
            "belly": rgb255(194, 224, 244),      # pale ice-blue belly plates
            "membrane": rgb255(104, 168, 224),   # bold sky-contrasting blue membranes
            "horns": rgb255(138, 186, 228),      # icy glacier-blue horn & crystal fork accents
            "eyes": rgb255(29, 123, 255),        # #1D7BFF vivid sapphire eyes
        },
    },
    "black": {
        "file_base": "WB_Dragon_Large_Black",
        "working_name": "Nightwarden",
        "body": "large",
        "scale": 1.35,
        "horn_style": "heavy_bull",
        "tail_style": "twin_bone_flange",
        "crest_style": "armor_plate",
        "palette": {
            "scales": rgb255(50, 53, 61),        # #32353D (never pure black)
            "ridge": rgb255(29, 31, 38),         # #1D1F26
            "belly": rgb255(86, 77, 89),         # #564D59
            "membrane": rgb255(107, 74, 65),     # #6B4A41
            "horns": rgb255(114, 118, 128),      # crisp bone-slate horns & twin bone flange tail
            "eyes": rgb255(255, 174, 36),        # #FFAE24
        },
    },
}


# Distinct body proportions so Small / Medium / Large read instantly even without scale cues!
BODY_ARCHETYPES = {
    "small": {
        "torso_len": 1.02,
        "chest_w": 0.86,
        "chest_h": 0.90,
        "neck_len": 1.18,
        "neck_thick": 0.84,
        "head_scale": 1.24,   # chunky friendly proportions: proportionally larger head & eyes
        "snout_len": 1.05,
        "tail_len": 1.16,
        "tail_thick": 0.84,
        "leg_len": 1.06,
        "leg_thick": 0.84,
        "wing_span": 1.12,
        "wing_chord": 0.86,
    },
    "medium": {
        "torso_len": 1.00,
        "chest_w": 1.02,
        "chest_h": 1.04,
        "neck_len": 1.00,
        "neck_thick": 1.02,
        "head_scale": 1.18,
        "snout_len": 1.00,
        "tail_len": 1.02,
        "tail_thick": 1.00,
        "leg_len": 1.00,
        "leg_thick": 1.02,
        "wing_span": 1.02,
        "wing_chord": 1.02,
    },
    "large": {
        "torso_len": 1.08,
        "chest_w": 1.26,
        "chest_h": 1.20,
        "neck_len": 0.88,
        "neck_thick": 1.28,
        "head_scale": 1.14,
        "snout_len": 0.90,
        "tail_len": 0.96,
        "tail_thick": 1.22,
        "leg_len": 0.96,
        "leg_thick": 1.28,
        "wing_span": 1.08,
        "wing_chord": 1.18,
    },
}


# ---------------------------------------------------------------------------
# Flat PBR Materials (no textures, no painted bump/noise per docs/style-guide.md)
# ---------------------------------------------------------------------------
def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def make_materials(palette: dict):
    mats = {}

    def flat_mat(name, color, rough, coat=0.0, emit_str=0.0):
        mat = bpy.data.materials.new(name=name)
        bsdf = mat.node_tree.nodes["Principled BSDF"]
        bsdf.inputs["Base Color"].default_value = color
        bsdf.inputs["Roughness"].default_value = rough
        bsdf.inputs["Metallic"].default_value = 0.0
        if "Specular IOR Level" in bsdf.inputs:
            bsdf.inputs["Specular IOR Level"].default_value = 0.35
        if "Coat Weight" in bsdf.inputs and coat > 0.0:
            bsdf.inputs["Coat Weight"].default_value = coat
            bsdf.inputs["Coat Roughness"].default_value = 0.25
        if emit_str > 0.0:
            bsdf.inputs["Emission Color"].default_value = color
            bsdf.inputs["Emission Strength"].default_value = emit_str
        return mat

    mats["scales"] = flat_mat("Mat_Scales", palette["scales"], rough=0.52, coat=0.08)
    mats["ridge"] = flat_mat("Mat_Ridge", palette["ridge"], rough=0.48, coat=0.06)
    mats["belly"] = flat_mat("Mat_Belly", palette["belly"], rough=0.58)
    mats["membrane"] = flat_mat("Mat_Membrane", palette["membrane"], rough=0.56)
    mats["horns"] = flat_mat("Mat_Horns", palette["horns"], rough=0.38, coat=0.14)
    mats["eyes"] = flat_mat("Mat_Eyes", palette["eyes"], rough=0.10, coat=0.6, emit_str=3.8)
    return mats


# ---------------------------------------------------------------------------
# Hierarchy & BMesh Geometry Primitives (Chunky, Clean, >= 0.5 Stud Thickness)
# ---------------------------------------------------------------------------
def make_pivot(name: str, world_pos: Vector, parent=None):
    emp = bpy.data.objects.new(name, None)
    emp.empty_display_type = "PLAIN_AXES"
    emp.empty_display_size = 0.6
    bpy.context.collection.objects.link(emp)
    if parent is not None:
        emp.parent = parent
        emp.location = world_pos - parent.matrix_world.translation
    else:
        emp.location = world_pos
    bpy.context.view_layer.update()
    return emp


def finish_mesh(bm, name: str, mat, pivot_obj, origin_world: Vector):
    """Translate bmesh from world coords into pivot_obj local space, create single-material Mesh object."""
    bmesh.ops.translate(bm, verts=bm.verts, vec=-origin_world)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mdata = bpy.data.meshes.new(name + "_Mesh")
    bm.to_mesh(mdata)
    bm.free()

    mdata.materials.append(mat)
    mobj = bpy.data.objects.new(name, mdata)
    bpy.context.collection.objects.link(mobj)
    mobj.parent = pivot_obj
    mobj.location = Vector((0, 0, 0))
    return mobj


def catmull_rom(p0: Vector, p1: Vector, p2: Vector, p3: Vector, t: float) -> Vector:
    t2 = t * t
    t3 = t2 * t
    return 0.5 * (
        (2.0 * p1)
        + (-p0 + p2) * t
        + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t2
        + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t3
    )


def sample_chain(points, samples_per_seg):
    pts = [points[0]] + list(points) + [points[-1]]
    out = []
    n_seg = len(points) - 1
    for i in range(n_seg):
        steps = samples_per_seg if i < n_seg - 1 else samples_per_seg + 1
        for s in range(steps):
            t = s / float(samples_per_seg)
            p = catmull_rom(pts[i], pts[i + 1], pts[i + 2], pts[i + 3], t)
            u_global = (i + t) / float(n_seg)
            out.append((u_global, p))
    return out


def ortho_frame(tangent: Vector, up_hint: Vector = Vector((0, 0, 1))):
    t = tangent.normalized()
    right = t.cross(up_hint)
    if right.length < 1e-4:
        right = t.cross(Vector((0, 1, 0)))
    right.normalize()
    up = right.cross(t).normalized()
    return right, up, t


def add_loft(bm, rings, n_sides=10, cap_start=True, cap_end=True, smooth=True):
    vrings = []
    for rd in rings:
        pos = rd["pos"]
        right, up, _ = ortho_frame(rd["tan"], rd.get("up", Vector((0, 0, 1))))
        rx = rd["rx"]
        rz = rd["rz"]
        keel = rd.get("keel", 0.0)
        flat_b = rd.get("flat_b", 0.0)
        ring = []
        for j in range(n_sides):
            ang = 2.0 * math.pi * j / n_sides
            c = math.cos(ang)  # +1 top, -1 bottom
            s = math.sin(ang)  # +1 right, -1 left
            lx = s * rx
            lz = c * rz
            if c > 0.0:
                lz += (c ** 3) * keel * rz
            else:
                lz *= 1.0 - flat_b * (abs(c) ** 1.4)
                lx *= 1.0 - 0.10 * flat_b * (abs(c) ** 1.2)
            ring.append(bm.verts.new(pos + right * lx + up * lz))
        vrings.append(ring)

    for i in range(len(vrings) - 1):
        r0, r1 = vrings[i], vrings[i + 1]
        for j in range(n_sides):
            jn = (j + 1) % n_sides
            f = bm.faces.new((r0[j], r0[jn], r1[jn], r1[j]))
            f.smooth = smooth
    if cap_start:
        f = bm.faces.new(tuple(reversed(vrings[0])))
        f.smooth = smooth
    if cap_end:
        f = bm.faces.new(tuple(vrings[-1]))
        f.smooth = smooth
    return vrings


def add_tube(bm, ctrl_pts, r_start, r_end, n_sides=8, segs=4, smooth=True, flatten_x=1.0, min_r=0.25, sharp_tip=False):
    """Lofted chunky tapered horn/spar/claw keeping >= 0.5 stud body thickness with optional sleek tapered tip."""
    samples = sample_chain(ctrl_pts, segs)
    rings = []
    n = len(samples)
    for i, (u, p) in enumerate(samples):
        tan = samples[min(n - 1, i + 1)][1] - samples[max(0, i - 1)][1]
        rad = r_start * ((1.0 - u) ** 0.78) + r_end * (u ** 0.78)
        if i < n - 1:
            rad = max(min_r, rad)
        elif sharp_tip:
            rad = min(rad, max(0.08, r_end * 0.45))
        rings.append({"pos": p, "tan": tan, "rx": rad * flatten_x, "rz": rad, "keel": 0.06})
    if sharp_tip and len(samples) >= 2:
        p_last = samples[-1][1]
        tan_last = (p_last - samples[-2][1]).normalized()
        tip_ext = max(0.18, r_end * 0.85)
        rings.append({
            "pos": p_last + tan_last * tip_ext,
            "tan": tan_last,
            "rx": 0.05 * flatten_x,
            "rz": 0.05,
            "keel": 0.0,
        })
    add_loft(bm, rings, n_sides=n_sides, cap_start=True, cap_end=True, smooth=smooth)


def add_ellipsoid(bm, center: Vector, radii: Vector, segs=10, rings=6, smooth=True, rot_euler=None):
    rot = rot_euler.to_matrix() if rot_euler is not None else None

    def xf(local_p: Vector):
        p = Vector((local_p.x * radii.x, local_p.y * radii.y, local_p.z * radii.z))
        if rot is not None:
            p = rot @ p
        return center + p

    vt = bm.verts.new(xf(Vector((0, 0, 1))))
    vb = bm.verts.new(xf(Vector((0, 0, -1))))
    grid = []
    for r in range(1, rings):
        phi = math.pi * r / rings
        sp, cp = math.sin(phi), math.cos(phi)
        row = []
        for s in range(segs):
            th = 2.0 * math.pi * s / segs
            row.append(bm.verts.new(xf(Vector((math.cos(th) * sp, math.sin(th) * sp, cp)))))
        grid.append(row)
    for s in range(segs):
        sn = (s + 1) % segs
        f = bm.faces.new((vt, grid[0][s], grid[0][sn]))
        f.smooth = smooth
        f2 = bm.faces.new((vb, grid[-1][sn], grid[-1][s]))
        f2.smooth = smooth
    for r in range(len(grid) - 1):
        for s in range(segs):
            sn = (s + 1) % segs
            f = bm.faces.new((grid[r][s], grid[r + 1][s], grid[r + 1][sn], grid[r][sn]))
            f.smooth = smooth


def add_chunky_crest_plate(bm, base_pos: Vector, fwd: Vector, up_hint: Vector, height: float, length: float, width: float, style: str):
    right, up, tang = ortho_frame(fwd, up_hint)
    w = max(0.50, width)  # enforce style-guide >= 0.5 stud minimum thickness
    if style in ("armor_plate", "sturdy"):
        p_fb = base_pos + tang * (length * 0.52)
        p_bb = base_pos - tang * (length * 0.52)
        p_ft = base_pos + tang * (length * 0.16) + up * height
        p_bt = base_pos - tang * (length * 0.60) + up * (height * 0.82)
        hw = w * 0.5
        htw = max(0.25, w * 0.34)
        pts = [
            p_fb - right * hw, p_fb + right * hw, p_bb + right * hw, p_bb - right * hw,
            p_ft - right * htw, p_ft + right * htw, p_bt + right * htw, p_bt - right * htw,
        ]
        vs = [bm.verts.new(p) for p in pts]
        for fi in [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (4, 5, 6, 7), (3, 2, 1, 0)]:
            f = bm.faces.new(tuple(vs[k] for k in fi))
            f.smooth = False
    else:
        sweep = 0.72 if style in ("sleek", "fin") else 0.52
        hw = w * 0.5
        htw = 0.25  # 0.5 stud thick crest tip so nothing is paper-thin!
        p_fb = base_pos + tang * (length * 0.52)
        p_bb = base_pos - tang * (length * 0.52)
        p_t = base_pos - tang * (length * sweep) + up * height
        p_t2 = base_pos - tang * (length * (sweep * 0.45)) + up * (height * 0.85)
        pts = [
            p_fb - right * hw, p_fb + right * hw, p_bb + right * hw, p_bb - right * hw,
            p_t2 - right * htw, p_t2 + right * htw, p_t + right * htw, p_t - right * htw,
        ]
        vs = [bm.verts.new(p) for p in pts]
        for fi in [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (4, 5, 6, 7), (3, 2, 1, 0)]:
            f = bm.faces.new(tuple(vs[k] for k in fi))
            f.smooth = False


def add_belly_plate(bm, center: Vector, fwd: Vector, width: float, length: float, thick: float):
    """Chunky rounded overlapping ventral armor plate (5 to 8 per dragon per docs/style-guide.md)."""
    right, up, tang = ortho_frame(fwd, Vector((0, 0, 1)))
    hw = width * 0.5
    hl = length * 0.5
    ht = max(0.28, thick * 0.5)
    # Slightly arched belly plate cross-section
    pts = [
        center + tang * hl - right * (hw * 0.82) + up * (ht * 0.4),
        center + tang * hl + right * (hw * 0.82) + up * (ht * 0.4),
        center - tang * hl + right * hw + up * (ht * 0.3),
        center - tang * hl - right * hw + up * (ht * 0.3),
        center + tang * (hl * 0.88) - right * (hw * 0.65) - up * ht,
        center + tang * (hl * 0.88) + right * (hw * 0.65) - up * ht,
        center - tang * (hl * 0.92) + right * (hw * 0.78) - up * (ht * 1.15),
        center - tang * (hl * 0.92) - right * (hw * 0.78) - up * (ht * 1.15),
    ]
    vs = [bm.verts.new(p) for p in pts]
    for fi in [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (4, 5, 6, 7), (3, 2, 1, 0)]:
        f = bm.faces.new(tuple(vs[k] for k in fi))
        f.smooth = True


def add_wing_membrane_panel(bm, curve_a, curve_b, sgn: float, S: float, scallop_depth=0.22, camber=0.35):
    """Double-sided thickened scalloped membrane panel between two wing spars."""
    rows, cols = 5, 4
    thick = max(0.50 * 0.36, 0.14 * S)  # crisp thin-yet-solid visible membrane edge

    def interp(crv, t):
        f = t * (len(crv) - 1)
        i0 = min(len(crv) - 2, int(f))
        return crv[i0].lerp(crv[i0 + 1], f - i0)

    top_g, bot_g = [], []
    for ri in range(rows + 1):
        u = ri / float(rows)
        t_row, b_row = [], []
        for ci in range(cols + 1):
            v = ci / float(cols)
            arch = math.sin(v * math.pi)
            u_eff = u * (1.0 - scallop_depth * arch * (u ** 1.35))
            p = interp(curve_a, u_eff).lerp(interp(curve_b, u_eff), v)
            p.z += camber * S * math.sin(u * math.pi) * arch
            t_row.append(bm.verts.new(p + Vector((0, 0, thick * 0.5))))
            b_row.append(bm.verts.new(p - Vector((0, 0, thick * 0.5))))
        top_g.append(t_row)
        bot_g.append(b_row)

    for ri in range(rows):
        for ci in range(cols):
            qt = (top_g[ri][ci], top_g[ri + 1][ci], top_g[ri + 1][ci + 1], top_g[ri][ci + 1])
            qb = (bot_g[ri][ci + 1], bot_g[ri + 1][ci + 1], bot_g[ri + 1][ci], bot_g[ri][ci])
            if sgn < 0:
                qt = tuple(reversed(qt))
                qb = tuple(reversed(qb))
            ft = bm.faces.new(qt)
            ft.smooth = True
            fb = bm.faces.new(qb)
            fb.smooth = True

    for ci in range(cols):
        qe = (top_g[rows][ci], bot_g[rows][ci], bot_g[rows][ci + 1], top_g[rows][ci + 1])
        if sgn < 0:
            qe = tuple(reversed(qe))
        fe = bm.faces.new(qe)
        fe.smooth = False


# ---------------------------------------------------------------------------
# Build Complete Modular Dragon (Clean Pivots, 6 Color Slots, Standing & Flying)
# ---------------------------------------------------------------------------
def build_dragon_variant(variant_key: str, out_dir: str):
    clear_scene()
    vcfg = VARIANTS[variant_key]
    arch = BODY_ARCHETYPES[vcfg["body"]]
    mats = make_materials(vcfg["palette"])

    S = vcfg["scale"]
    tlen = arch["torso_len"]
    cw = arch["chest_w"]
    ch = arch["chest_h"]
    nl = arch["neck_len"]
    nt = arch["neck_thick"]
    hs = arch["head_scale"]
    snl = arch["snout_len"]
    tl = arch["tail_len"]
    tt = arch["tail_thick"]
    ll = arch["leg_len"]
    lt = arch["leg_thick"]
    ws = arch["wing_span"]
    wc = arch["wing_chord"]

    # World landmarks (Dragon stands at Z=0, facing -Y, +X is Right)
    shoulder_z = 4.95 * ll * S
    pelvis_z = 4.55 * ll * S

    p_pelvis = Vector((0.0, 2.35 * tlen * S, pelvis_z))
    p_saddle = Vector((0.0, 0.10 * tlen * S, (pelvis_z + shoulder_z) * 0.5 - 0.12 * S))
    p_chest = Vector((0.0, -2.15 * tlen * S, shoulder_z))
    p_neck_base = Vector((0.0, -3.05 * tlen * S, shoulder_z + 0.55 * ch * S))
    p_neck_mid = Vector((0.0, (-3.95 - 0.75 * nl) * S, shoulder_z + (2.05 * nl) * S))
    p_head = Vector((0.0, (-4.70 - 1.35 * nl) * S, shoulder_z + (3.45 * nl) * S))
    p_jaw = p_head + Vector((0.0, -0.45 * hs * S, -0.52 * hs * S))

    p_tail1 = Vector((0.0, 3.15 * tlen * S, pelvis_z - 0.15 * S))
    p_tail2 = Vector((0.0, (3.15 * tlen + 3.4 * tl) * S, pelvis_z * 0.76))
    p_tail3 = Vector((0.0, (3.15 * tlen + 6.9 * tl) * S, 2.35 * S))
    p_tail_tip = Vector((0.0, (3.15 * tlen + 10.2 * tl) * S, 1.85 * S))  # safely above Z=0!

    # Wing shoulder & outer wrist pivots (Right +X; Left -X)
    wing_sh_r = Vector((1.35 * cw * S, -1.65 * tlen * S, shoulder_z + 0.90 * ch * S))
    wing_wr_r = Vector((6.25 * ws * S, -2.25 * S, shoulder_z + 2.35 * S))

    # Leg shoulder/hip pivots
    leg_fr_piv = Vector((1.50 * cw * S, -2.05 * tlen * S, shoulder_z - 0.45 * S))
    leg_br_piv = Vector((1.42 * cw * S, 2.20 * tlen * S, pelvis_z - 0.25 * S))

    def mirror_v(v: Vector) -> Vector:
        return Vector((-v.x, v.y, v.z))

    # -----------------------------------------------------------------------
    # 1. Create Clean World-Aligned Joint Pivot Hierarchy
    # -----------------------------------------------------------------------
    piv_root = make_pivot(vcfg["file_base"] + "_Root", Vector((0, 0, 0)))
    piv_body = make_pivot("Body_Pivot", p_pelvis, piv_root)
    piv_neck = make_pivot("Neck_Pivot", p_neck_base, piv_body)
    piv_head = make_pivot("Head_Pivot", p_head, piv_neck)
    piv_jaw = make_pivot("Jaw_Pivot", p_jaw, piv_head)

    piv_tail1 = make_pivot("Tail1_Pivot", p_tail1, piv_body)
    piv_tail2 = make_pivot("Tail2_Pivot", p_tail2, piv_tail1)
    piv_tail3 = make_pivot("Tail3_Pivot", p_tail3, piv_tail2)
    piv_tail_tip = make_pivot("TailTip_Pivot", p_tail_tip, piv_tail3)

    wing_pivs = {}
    leg_pivs = {}
    for side, sgn in (("R", 1.0), ("L", -1.0)):
        fn = (lambda v: v) if sgn > 0 else mirror_v
        sh = make_pivot(f"Wing{side}_Shoulder", fn(wing_sh_r), piv_body)
        wr = make_pivot(f"Wing{side}_Outer", fn(wing_wr_r), sh)
        wing_pivs[side] = (sh, wr)

        leg_pivs[f"F{side}"] = make_pivot(f"LegF{side}_Pivot", fn(leg_fr_piv), piv_body)
        leg_pivs[f"B{side}"] = make_pivot(f"LegB{side}_Pivot", fn(leg_br_piv), piv_body)

    # -----------------------------------------------------------------------
    # 2. TORSO (Body_Scales + 6 Chunky Belly Plates + Clear Saddle Spot!)
    # -----------------------------------------------------------------------
    bm_body = bmesh.new()
    torso_ctrl = [
        p_tail1 + Vector((0, 0.4 * S, 0)),
        p_pelvis,
        p_saddle,
        p_chest,
        p_neck_base + Vector((0, -0.25 * S, 0.1 * S)),
    ]
    t_samples = sample_chain(torso_ctrl, 4)
    t_rings = []
    n_t = len(t_samples)
    for i, (u, p) in enumerate(t_samples):
        tan = t_samples[min(n_t - 1, i + 1)][1] - t_samples[max(0, i - 1)][1]
        # Muscular haunches -> slight sculpted saddle dip -> deep broad chest!
        if u < 0.25:
            t = u / 0.25
            rx = (1.10 + 0.34 * t) * cw * S
            rz = (1.05 + 0.36 * t) * ch * S
            keel = 0.12
        elif u < 0.58:
            # SADDLE ZONE: subtly concave smooth upper back so a rider sits cleanly!
            t = (u - 0.25) / 0.33
            dip = math.sin(t * math.pi)
            rx = (1.44 - 0.16 * dip + 0.26 * t) * cw * S
            rz = (1.41 - 0.22 * dip + 0.32 * t) * ch * S
            keel = -0.10 * dip
        else:
            # Deep powerful vaulted shoulder/chest keel tapering to neck
            t = (u - 0.58) / 0.42
            swell = math.sin(t * math.pi)
            rx = (1.70 * (1.0 - 0.40 * t) + 0.28 * swell) * cw * S
            rz = (1.73 * (1.0 - 0.38 * t) + 0.32 * swell) * ch * S
            keel = 0.14 * (1.0 - 0.5 * t)
        t_rings.append({"pos": p, "tan": tan, "rx": rx, "rz": rz, "keel": keel, "flat_b": 0.28})
    add_loft(bm_body, t_rings, n_sides=14, cap_start=True, cap_end=True, smooth=True)
    finish_mesh(bm_body, "Body_Scales", mats["scales"], piv_body, p_pelvis)

    # 6 Chunky Armored Belly Plates along torso underside (docs/style-guide.md: 5 to 8 large plates)
    bm_belly = bmesh.new()
    for idx_bp in range(6):
        u = 0.14 + 0.72 * (idx_bp / 5.0)
        si = min(n_t - 1, int(u * (n_t - 1)))
        p = t_samples[si][1]
        tan = (t_samples[min(n_t - 1, si + 1)][1] - t_samples[max(0, si - 1)][1]).normalized()
        rx = t_rings[si]["rx"]
        rz = t_rings[si]["rz"]
        plate_pos = p + Vector((0, 0, -rz * 0.68))
        add_belly_plate(bm_belly, plate_pos, tan, width=rx * 1.44, length=1.22 * tlen * S, thick=0.46 * S)
    finish_mesh(bm_belly, "Body_Belly", mats["belly"], piv_body, p_pelvis)

    # Body dorsal ridge: ONLY behind the saddle (pelvis rump) and in front of saddle (withers),
    # leaving the middle back 100% CLEAR as an inviting rider saddle seat!
    bm_body_ridge = bmesh.new()
    for si in (2, 4, n_t - 4):
        u, p = t_samples[si]
        tan = (t_samples[min(n_t - 1, si + 1)][1] - t_samples[max(0, si - 1)][1]).normalized()
        rz = t_rings[si]["rz"]
        add_chunky_crest_plate(
            bm_body_ridge,
            p + Vector((0, 0, rz * 0.88)),
            tan,
            Vector((0, 0, 1)),
            height=0.82 * S,
            length=1.05 * S,
            width=0.54 * S,
            style=vcfg["crest_style"],
        )
    # Large Ironback/Black gets chunky shoulder guard plates flanking the withers (never obstructing saddle!)
    if vcfg["body"] == "large":
        for sgn in (-1.0, 1.0):
            sp0 = p_chest + Vector((sgn * 1.45 * cw * S, -0.35 * S, 0.65 * ch * S))
            sp1 = sp0 + Vector((sgn * 1.15 * S, 0.55 * S, 0.95 * S))
            add_tube(bm_body_ridge, [sp0, sp1], 0.48 * S, 0.25 * S, n_sides=6, segs=3, smooth=False, min_r=0.25, sharp_tip=True)
    finish_mesh(bm_body_ridge, "Body_Ridge", mats["ridge"], piv_body, p_pelvis)

    # -----------------------------------------------------------------------
    # 3. NECK (Neck_Scales + Neck_Belly + Swappable Neck Crest!)
    # -----------------------------------------------------------------------
    neck_ctrl = [
        p_neck_base + Vector((0, 0.45 * S, -0.32 * S)),
        p_neck_mid,
        p_head + Vector((0, 0.40 * S, -0.20 * S)),
    ]
    n_samples = sample_chain(neck_ctrl, 4)
    n_rings = []
    nn = len(n_samples)
    for i, (u, p) in enumerate(n_samples):
        tan = n_samples[min(nn - 1, i + 1)][1] - n_samples[max(0, i - 1)][1]
        rx = (1.18 * (1.0 - u) + 0.88 * hs * u) * nt * S
        rz = (1.24 * (1.0 - u) + 0.92 * hs * u) * nt * S
        n_rings.append({"pos": p, "tan": tan, "rx": rx, "rz": rz, "keel": 0.16, "flat_b": 0.18})

    bm_neck = bmesh.new()
    add_loft(bm_neck, n_rings, n_sides=12, cap_start=True, cap_end=True, smooth=True)
    finish_mesh(bm_neck, "Neck_Scales", mats["scales"], piv_neck, p_neck_base)

    # 2 chunky throat belly plates nestled snugly along neck underside (total 8 plates!)
    bm_nbelly = bmesh.new()
    for si in (2, 5):
        _, p = n_samples[si]
        tan = (n_samples[min(nn - 1, si + 1)][1] - n_samples[max(0, si - 1)][1]).normalized()
        right, up, _ = ortho_frame(tan)
        add_belly_plate(bm_nbelly, p - up * (n_rings[si]["rz"] * 0.58), tan, width=n_rings[si]["rx"] * 1.24, length=1.35 * S, thick=0.38 * S)
    finish_mesh(bm_nbelly, "Neck_Belly", mats["belly"], piv_neck, p_neck_base)

    # Neck Crest (distinct per variant: tall jagged flame crest on Red, armor plates on Black, sleek on Green, etc.)
    bm_ncrest = bmesh.new()
    crest_mult = 1.45 if vcfg["crest_style"] == "jagged" else (1.22 if vcfg["crest_style"] in ("crystal", "armor_plate") else 0.95)
    for si in (2, 4, 6):
        _, p = n_samples[si]
        tan = (n_samples[min(nn - 1, si + 1)][1] - n_samples[max(0, si - 1)][1]).normalized()
        right, up, _ = ortho_frame(tan)
        add_chunky_crest_plate(
            bm_ncrest,
            p + up * (n_rings[si]["rz"] * 0.84),
            tan,
            up,
            height=0.92 * crest_mult * S,
            length=1.08 * S,
            width=0.52 * S,
            style=vcfg["crest_style"],
        )
    finish_mesh(bm_ncrest, "Neck_Crest_Ridge", mats["ridge"], piv_neck, p_neck_base)

    # -----------------------------------------------------------------------
    # 4. CHUNKY HEROIC HEAD + ARTICULATED JAW + LARGE GLOWING EYES + SWAPPABLE HORNS
    # -----------------------------------------------------------------------
    bm_head = bmesh.new()
    # Chunky friendly stylized skull: rounded brow, expressive cheek fullness, tapered bold snout
    head_specs = [
        (0.55, 0.05, 0.98, 0.94, 0.14, 0.16),   # occiput
        (-0.20, 0.18, 1.24, 1.14, 0.22, 0.24),  # wide heroic cheeks & dome
        (-1.05, 0.12, 1.02, 0.92, 0.22, 0.34),  # bold brow bridge
        (-1.95 * snl, -0.02, 0.78, 0.68, 0.20, 0.42),  # chunky snout
        (-2.68 * snl, -0.04, 0.64, 0.56, 0.28, 0.42),  # bold rounded muzzle/nostrils
        (-3.08 * snl, -0.10, 0.34, 0.32, 0.12, 0.35),  # rounded snout tip
    ]
    h_rings = []
    for yo, zo, rx, rz, keel, fb in head_specs:
        h_rings.append({
            "pos": p_head + Vector((0, yo * hs * S, zo * hs * S)),
            "tan": Vector((0, -1, -0.03)),
            "rx": rx * hs * S,
            "rz": rz * hs * S,
            "keel": keel,
            "flat_b": fb,
        })
    add_loft(bm_head, h_rings, n_sides=12, cap_start=True, cap_end=True, smooth=True)

    # Chunky expressive brow arches framing the big glowing eyes
    for sgn in (-1.0, 1.0):
        brow_pts = [
            p_head + Vector((sgn * 0.65 * hs * S, -0.25 * hs * S, 0.78 * hs * S)),
            p_head + Vector((sgn * 0.88 * hs * S, -0.95 * hs * S, 0.72 * hs * S)),
            p_head + Vector((sgn * 0.66 * hs * S, -1.62 * hs * S, 0.44 * hs * S)),
        ]
        add_tube(bm_head, brow_pts, 0.34 * hs * S, 0.25 * hs * S, n_sides=6, segs=3, smooth=True, min_r=0.25)
    finish_mesh(bm_head, "Head_Scales", mats["scales"], piv_head, p_head)

    # Dark sculpted eye-socket rim (Mat_Ridge) + LARGE bright expressive glowing jewel eyes (Mat_Eyes)!
    bm_eye_rim = bmesh.new()
    bm_eyes = bmesh.new()
    for sgn in (-1.0, 1.0):
        eye_c = p_head + Vector((sgn * 0.82 * hs * S, -0.98 * hs * S, 0.26 * hs * S))
        add_ellipsoid(bm_eye_rim, eye_c + Vector((-sgn * 0.08 * hs * S, 0.04 * hs * S, 0)), Vector((0.30, 0.42, 0.34)) * hs * S, segs=8, rings=5, smooth=True)
        add_ellipsoid(bm_eyes, eye_c + Vector((sgn * 0.05 * hs * S, -0.04 * hs * S, 0)), Vector((0.28, 0.36, 0.30)) * hs * S, segs=10, rings=6, smooth=True)
    finish_mesh(bm_eye_rim, "Head_EyeRims_Ridge", mats["ridge"], piv_head, p_head)
    finish_mesh(bm_eyes, "Head_Eyes", mats["eyes"], piv_head, p_head)

    # Articulated Lower Jaw (pivots cleanly at Jaw_Pivot for roar in Flying pose!)
    bm_jaw = bmesh.new()
    jaw_specs = [
        (0.15, 0.02, 0.90, 0.42),
        (-0.75, -0.08, 0.78, 0.42),
        (-1.68 * snl, -0.10, 0.58, 0.34),
        (-2.50 * snl, -0.06, 0.42, 0.26),
        (-2.85 * snl, 0.00, 0.26, 0.20),
    ]
    j_rings = []
    for yo, zo, rx, rz in jaw_specs:
        j_rings.append({
            "pos": p_jaw + Vector((0, yo * hs * S, zo * hs * S)),
            "tan": Vector((0, -1, 0)),
            "rx": rx * hs * S,
            "rz": rz * hs * S,
            "flat_b": 0.20,
        })
    add_loft(bm_jaw, j_rings, n_sides=8, cap_start=True, cap_end=True, smooth=True)
    finish_mesh(bm_jaw, "Jaw_Belly", mats["belly"], piv_jaw, p_jaw)

    # SWAPPABLE HORN MESH (unique silhouette per each of the 6 variants, chunky >= 0.5 stud bodies with sleek tapered tips!)
    bm_horns = bmesh.new()
    hstyle = vcfg["horn_style"]
    for sgn in (-1.0, 1.0):
        if hstyle == "swept_ridged":
            # Green (Small): swept-back ridged horns curving gracefully back
            pts = [
                p_head + Vector((sgn * 0.66 * hs * S, 0.10 * hs * S, 0.76 * hs * S)),
                p_head + Vector((sgn * 1.10 * hs * S, 1.45 * hs * S, 1.55 * hs * S)),
                p_head + Vector((sgn * 1.28 * hs * S, 2.85 * hs * S, 1.80 * hs * S)),
            ]
            add_tube(bm_horns, pts, 0.40 * hs * S, 0.25 * S, n_sides=7, segs=4, smooth=False, min_r=0.25, sharp_tip=True)
            # Chunky side cheek spur
            cp = [
                p_head + Vector((sgn * 0.96 * hs * S, -0.05 * hs * S, -0.06 * hs * S)),
                p_head + Vector((sgn * 1.42 * hs * S, 0.85 * hs * S, 0.02 * hs * S)),
            ]
            add_tube(bm_horns, cp, 0.29 * hs * S, 0.25 * S, n_sides=6, segs=2, smooth=False, min_r=0.25, sharp_tip=True)
        elif hstyle == "needle_cheek":
            # DarkNavyBlue (Small): swept-back sleek twin needle horns + bold swept cheek fins
            pts = [
                p_head + Vector((sgn * 0.60 * hs * S, 0.05 * hs * S, 0.76 * hs * S)),
                p_head + Vector((sgn * 0.96 * hs * S, 1.65 * hs * S, 1.42 * hs * S)),
                p_head + Vector((sgn * 1.12 * hs * S, 3.35 * hs * S, 1.60 * hs * S)),
            ]
            add_tube(bm_horns, pts, 0.36 * hs * S, 0.25 * S, n_sides=7, segs=4, smooth=True, min_r=0.25, sharp_tip=True)
            # Dual prominent aerodynamic cheek fins
            for dz, dy_end in ((0.18, 1.35), (-0.28, 1.15)):
                cp = [
                    p_head + Vector((sgn * 0.96 * hs * S, -0.15 * hs * S, dz * hs * S)),
                    p_head + Vector((sgn * 1.62 * hs * S, dy_end * hs * S, (dz + 0.12) * hs * S)),
                ]
                add_tube(bm_horns, cp, 0.29 * hs * S, 0.25 * S, n_sides=6, segs=2, smooth=False, min_r=0.25, sharp_tip=True)
        elif hstyle == "ram_curl":
            # Brown (Medium): thick heavy backward-and-down curling ram horns!
            pts = [
                p_head + Vector((sgn * 0.72 * hs * S, 0.15 * hs * S, 0.76 * hs * S)),
                p_head + Vector((sgn * 1.55 * hs * S, 1.05 * hs * S, 1.42 * hs * S)),
                p_head + Vector((sgn * 1.92 * hs * S, 1.85 * hs * S, 0.65 * hs * S)),
                p_head + Vector((sgn * 1.65 * hs * S, 0.95 * hs * S, -0.15 * hs * S)),
            ]
            add_tube(bm_horns, pts, 0.50 * hs * S, 0.27 * S, n_sides=8, segs=4, smooth=False, min_r=0.26, sharp_tip=True)
        elif hstyle == "flame_curve":
            # Red (Medium): bold flame-curved upward horns + brow spurs + snout ridge horn
            pts = [
                p_head + Vector((sgn * 0.66 * hs * S, 0.10 * hs * S, 0.82 * hs * S)),
                p_head + Vector((sgn * 1.25 * hs * S, 1.35 * hs * S, 1.92 * hs * S)),
                p_head + Vector((sgn * 1.32 * hs * S, 2.30 * hs * S, 2.95 * hs * S)),
            ]
            add_tube(bm_horns, pts, 0.44 * hs * S, 0.25 * S, n_sides=7, segs=4, smooth=False, min_r=0.25, sharp_tip=True)
            pts2 = [
                p_head + Vector((sgn * 0.94 * hs * S, -0.10 * hs * S, 0.24 * hs * S)),
                p_head + Vector((sgn * 1.52 * hs * S, 0.95 * hs * S, 0.68 * hs * S)),
            ]
            add_tube(bm_horns, pts2, 0.29 * hs * S, 0.25 * S, n_sides=6, segs=2, smooth=False, min_r=0.25, sharp_tip=True)
            if sgn > 0:
                nh = [
                    p_head + Vector((0, -2.35 * snl * hs * S, 0.35 * hs * S)),
                    p_head + Vector((0, -2.15 * snl * hs * S, 0.95 * hs * S)),
                ]
                add_tube(bm_horns, nh, 0.29 * hs * S, 0.25 * S, n_sides=6, segs=2, smooth=False, min_r=0.25, sharp_tip=True)
        elif hstyle == "antler_crown":
            # WhiteBlueEyes (Large): majestic sweeping crystalline antler crown (bold silhouette against sky!)
            main_pts = [
                p_head + Vector((sgn * 0.65 * hs * S, 0.12 * hs * S, 0.85 * hs * S)),
                p_head + Vector((sgn * 1.45 * hs * S, 1.25 * hs * S, 2.05 * hs * S)),
                p_head + Vector((sgn * 1.95 * hs * S, 2.45 * hs * S, 3.05 * hs * S)),
            ]
            add_tube(bm_horns, main_pts, 0.46 * hs * S, 0.26 * S, n_sides=7, segs=4, smooth=False, min_r=0.26, sharp_tip=True)
            tine1 = [
                p_head + Vector((sgn * 1.18 * hs * S, 0.85 * hs * S, 1.60 * hs * S)),
                p_head + Vector((sgn * 1.35 * hs * S, 0.55 * hs * S, 2.70 * hs * S)),
            ]
            tine2 = [
                p_head + Vector((sgn * 1.65 * hs * S, 1.85 * hs * S, 2.45 * hs * S)),
                p_head + Vector((sgn * 2.40 * hs * S, 1.90 * hs * S, 3.30 * hs * S)),
            ]
            add_tube(bm_horns, tine1, 0.32 * hs * S, 0.25 * S, n_sides=6, segs=2, smooth=False, min_r=0.25, sharp_tip=True)
            add_tube(bm_horns, tine2, 0.30 * hs * S, 0.25 * S, n_sides=6, segs=2, smooth=False, min_r=0.25, sharp_tip=True)
        else:
            # Black (Large): massive curved heavy bull horns + brow spikes + bold nasal horn
            pts = [
                p_head + Vector((sgn * 0.72 * hs * S, 0.15 * hs * S, 0.82 * hs * S)),
                p_head + Vector((sgn * 1.95 * hs * S, 1.05 * hs * S, 1.68 * hs * S)),
                p_head + Vector((sgn * 2.50 * hs * S, 0.45 * hs * S, 2.65 * hs * S)),
                p_head + Vector((sgn * 2.15 * hs * S, -0.85 * hs * S, 3.00 * hs * S)),
            ]
            add_tube(bm_horns, pts, 0.58 * hs * S, 0.28 * S, n_sides=8, segs=4, smooth=False, min_r=0.27, sharp_tip=True)
            brow_sp = [
                p_head + Vector((sgn * 0.98 * hs * S, -0.25 * hs * S, 0.45 * hs * S)),
                p_head + Vector((sgn * 1.68 * hs * S, 0.40 * hs * S, 0.72 * hs * S)),
            ]
            add_tube(bm_horns, brow_sp, 0.34 * hs * S, 0.25 * S, n_sides=6, segs=2, smooth=False, min_r=0.25, sharp_tip=True)
            if sgn > 0:
                nh = [
                    p_head + Vector((0, -2.25 * snl * hs * S, 0.42 * hs * S)),
                    p_head + Vector((0, -2.50 * snl * hs * S, 1.15 * hs * S)),
                ]
                add_tube(bm_horns, nh, 0.36 * hs * S, 0.26 * S, n_sides=6, segs=2, smooth=False, min_r=0.26, sharp_tip=True)
    finish_mesh(bm_horns, "Horns_Mesh", mats["horns"], piv_head, p_head)

    # -----------------------------------------------------------------------
    # 5. ARTICULATED 3-SEGMENT TAIL + SWAPPABLE UNIQUE TAIL TIP!
    # -----------------------------------------------------------------------
    tail_segs = [
        ("Tail1", piv_tail1, p_tail1, p_tail2, 1.02 * tt * S, 0.72 * tt * S),
        ("Tail2", piv_tail2, p_tail2, p_tail3, 0.74 * tt * S, 0.48 * tt * S),
        ("Tail3", piv_tail3, p_tail3, p_tail_tip, 0.50 * tt * S, max(0.28, 0.30 * tt * S)),
    ]
    for tname, tpiv, pa, pb, r0, r1 in tail_segs:
        bm_t = bmesh.new()
        t_unit = (pb - pa).normalized()
        pa_ext = pa - t_unit * (0.45 * S)  # smooth ball-socket overlap across tail joints
        mid = pa.lerp(pb, 0.5)
        add_tube(bm_t, [pa_ext, mid, pb], r0 * 1.04, r1, n_sides=10, segs=4, smooth=True, min_r=max(0.25, r1))
        add_ellipsoid(bm_t, pa, Vector((r0 * 1.02, r0 * 1.05, r0 * 1.02)), segs=8, rings=5, smooth=True)
        finish_mesh(bm_t, f"{tname}_Scales", mats["scales"], tpiv, pa)

        bm_tr = bmesh.new()
        tan = (pb - pa).normalized()
        for frac in (0.30, 0.72):
            pos = pa.lerp(pb, frac)
            rad = r0 * (1.0 - frac) + r1 * frac
            add_chunky_crest_plate(bm_tr, pos + Vector((0, 0, rad * 0.82)), -tan, Vector((0, 0, 1)), 0.65 * S, 0.85 * S, 0.50 * S, vcfg["crest_style"])
        finish_mesh(bm_tr, f"{tname}_Ridge", mats["ridge"], tpiv, pa)

    # SWAPPABLE TAIL TIP MESH (unique silhouette for EVERY ONE of the 6 dragons!)
    bm_tip = bmesh.new()
    tdir = (p_tail_tip - p_tail3).normalized()
    tright, tup, _ = ortho_frame(tdir)
    tstyle = vcfg["tail_style"]
    tip_mat = mats["horns"]

    if tstyle == "diamond_spade":
        # Green (Small): chunky diamond spade fin
        p0 = p_tail_tip - tdir * (0.45 * S)
        pl = p_tail_tip + tdir * (0.85 * S) - tright * (1.45 * S)
        pr = p_tail_tip + tdir * (0.85 * S) + tright * (1.45 * S)
        pe = p_tail_tip + tdir * (2.55 * S)
        ht = max(0.28, 0.32 * S)
        vs = [bm_tip.verts.new(p) for p in (p0, pr, pe, pl, p_tail_tip + tdir * (0.85 * S) + tup * ht, p_tail_tip + tdir * (0.85 * S) - tup * ht)]
        for tri in [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4), (1, 0, 5), (2, 1, 5), (3, 2, 5), (0, 3, 5)]:
            f = bm_tip.faces.new(tuple(vs[k] for k in tri))
            f.smooth = False
        tip_mat = mats["membrane"]
    elif tstyle == "dual_rudder":
        # DarkNavyBlue (Small): two bold vertical aerodynamic rudder fins
        for off_y, h_fin, len_fin in ((0.45, 1.35, 1.85), (1.75, 1.05, 1.45)):
            base = p_tail_tip + tdir * (off_y * S)
            add_chunky_crest_plate(bm_tip, base, -tdir, tup, h_fin * S, len_fin * S, 0.50 * S, "fin")
            add_chunky_crest_plate(bm_tip, base, -tdir, -tup, h_fin * 0.72 * S, len_fin * 0.9 * S, 0.50 * S, "fin")
        tip_mat = mats["membrane"]
    elif tstyle == "rock_club":
        # Brown (Medium): chunky rounded faceted rock-club tail tip
        c1 = p_tail_tip + tdir * (0.95 * S)
        add_ellipsoid(bm_tip, c1, Vector((1.28, 1.55, 1.12)) * S, segs=8, rings=5, smooth=False)
        for sgn in (-1.0, 1.0):
            add_ellipsoid(bm_tip, c1 + tright * (sgn * 0.85 * S) + tdir * (0.25 * S), Vector((0.68, 0.78, 0.65)) * S, segs=6, rings=4, smooth=False)
        tip_mat = mats["horns"]
    elif tstyle == "arrow_barb":
        # Red (Medium): sharp barbed arrow-head flame tail tip
        p_neck = p_tail_tip - tdir * (0.3 * S)
        p_bl = p_tail_tip + tdir * (0.15 * S) - tright * (1.75 * S)
        p_br = p_tail_tip + tdir * (0.15 * S) + tright * (1.75 * S)
        p_mid = p_tail_tip + tdir * (0.75 * S)
        p_end = p_tail_tip + tdir * (2.85 * S)
        ht = max(0.28, 0.34 * S)
        p_t = p_mid + tup * ht
        p_b = p_mid - tup * ht
        vs = [bm_tip.verts.new(p) for p in (p_neck, p_br, p_end, p_bl, p_t, p_b)]
        for tri in [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4), (1, 0, 5), (2, 1, 5), (3, 2, 5), (0, 3, 5)]:
            f = bm_tip.faces.new(tuple(vs[k] for k in tri))
            f.smooth = False
        tip_mat = mats["horns"]
    elif tstyle == "crystal_fork":
        # WhiteBlueEyes (Large): icy glacier-blue twin crystal fork tail!
        for sgn in (-1.0, 1.0):
            pr = [
                p_tail_tip - tdir * (0.2 * S),
                p_tail_tip + tdir * (1.15 * S) + tright * (sgn * 1.15 * S) + tup * (0.18 * S),
                p_tail_tip + tdir * (2.65 * S) + tright * (sgn * 1.45 * S) + tup * (0.38 * S),
            ]
            add_tube(bm_tip, pr, 0.44 * S, 0.25 * S, n_sides=6, segs=3, smooth=False, min_r=0.25, sharp_tip=True)
        mid_c = [p_tail_tip, p_tail_tip + tdir * (1.65 * S) + tup * (0.55 * S)]
        add_tube(bm_tip, mid_c, 0.38 * S, 0.25 * S, n_sides=6, segs=2, smooth=False, min_r=0.25, sharp_tip=True)
        tip_mat = mats["horns"]
    else:
        # Black (Large): BLUNT TWIN BONE FLANGE in horn color (explicitly NOT a metal axe blade!)
        hub = p_tail_tip + tdir * (0.85 * S)
        add_ellipsoid(bm_tip, hub, Vector((0.85, 1.35, 0.78)) * S, segs=8, rings=5, smooth=False)
        for sgn in (-1.0, 1.0):
            fl_c = hub + tright * (sgn * 1.15 * S) + tdir * (0.20 * S)
            add_ellipsoid(bm_tip, fl_c, Vector((0.95, 1.25, 0.48)) * S, segs=7, rings=4, smooth=False)
        tip_mat = mats["horns"]

    finish_mesh(bm_tip, "TailTip_Mesh", tip_mat, piv_tail_tip, p_tail_tip)

    # -----------------------------------------------------------------------
    # 6. FOUR CHUNKY MUSCULAR DIGITIGRADE LEGS + TALONS (grounded cleanly at Z=0)
    # -----------------------------------------------------------------------
    def build_leg(side: str, sgn: float, is_fore: bool):
        fn = (lambda v: v) if sgn > 0 else mirror_v
        tag = f"F{side}" if is_fore else f"B{side}"
        piv = leg_pivs[tag]
        piv_w = fn(leg_fr_piv if is_fore else leg_br_piv)

        if is_fore:
            p0 = piv_w + Vector((-sgn * 0.25 * S, 0, 0.35 * S))  # tucked cleanly into chest muscle
            p1 = fn(Vector((1.88 * cw * S, -1.25 * tlen * S, shoulder_z * 0.54)))
            p2 = fn(Vector((1.72 * cw * S, -2.15 * tlen * S, 1.05 * S)))
            p3 = fn(Vector((1.76 * cw * S, -2.65 * tlen * S, 0.44 * S)))
            rads = [1.22 * lt * S, 0.78 * lt * S, 0.56 * lt * S, 0.68 * lt * S]
        else:
            p0 = piv_w + Vector((-sgn * 0.25 * S, 0, 0.35 * S))
            p1 = fn(Vector((1.86 * cw * S, 1.30 * tlen * S, pelvis_z * 0.60)))
            p2 = fn(Vector((1.76 * cw * S, 2.75 * tlen * S, 1.65 * S)))
            p3 = fn(Vector((1.74 * cw * S, 2.05 * tlen * S, 0.44 * S)))
            rads = [1.38 * lt * S, 0.88 * lt * S, 0.56 * lt * S, 0.70 * lt * S]

        bm_l = bmesh.new()
        samples = sample_chain([p0, p1, p2, p3], 4)
        rings = []
        nl_s = len(samples)
        for i, (u, p) in enumerate(samples):
            tan = samples[min(nl_s - 1, i + 1)][1] - samples[max(0, i - 1)][1]
            sf = u * 3.0
            si = min(2, int(sf))
            fr = sf - si
            rad = rads[si] * (1.0 - fr) + rads[si + 1] * fr
            rings.append({"pos": p, "tan": tan, "rx": rad * 0.94, "rz": rad * 1.06, "up": Vector((0, -1, 0))})
        add_loft(bm_l, rings, n_sides=10, cap_start=True, cap_end=True, smooth=True)

        # Rounded muscular shoulder/haunch ball-cap blending seamlessly into the torso at any rotation!
        add_ellipsoid(bm_l, p0 + Vector((-sgn * 0.12 * S, 0, -0.05 * S)), Vector((rads[0] * 0.96, rads[0] * 1.12, rads[0] * 1.06)), segs=10, rings=6, smooth=True)

        # Chunky broad dragon paw pad sitting cleanly at Z=0
        foot_c = Vector((p3.x, p3.y - 0.18 * S, 0.44 * lt * S))
        add_ellipsoid(bm_l, foot_c, Vector((0.84, 1.02, 0.44)) * lt * S, segs=10, rings=6, smooth=True)
        finish_mesh(bm_l, f"Leg{tag}_Scales", mats["scales"], piv, piv_w)

        # 3 chunky claws with sleek stylized points sitting cleanly on Z >= 0.02
        bm_c = bmesh.new()
        for ang_deg in (-28.0, 0.0, 28.0):
            ang = math.radians(ang_deg)
            d = Vector((math.sin(ang), -math.cos(ang), 0.0))
            cb = foot_c + d * (0.66 * lt * S) + Vector((0, 0, -0.04 * S))
            ct = cb + d * (0.58 * lt * S) + Vector((0, 0, -0.18 * S))
            ct.z = max(0.16 * S, ct.z)
            add_tube(bm_c, [cb, ct], max(0.26, 0.25 * lt * S), 0.18 * S, n_sides=6, segs=2, smooth=False, min_r=0.25, sharp_tip=True)
        finish_mesh(bm_c, f"Leg{tag}_Claws_Horns", mats["horns"], piv, piv_w)

    for side, sgn in (("R", 1.0), ("L", -1.0)):
        build_leg(side, sgn, True)
        build_leg(side, sgn, False)

    # -----------------------------------------------------------------------
    # 7. CHUNKY 3-SPAR ARTICULATED BAT-WINGS (docs/style-guide.md: 3 spars, double-sided scalloped membrane)
    # -----------------------------------------------------------------------
    def build_wing(side: str, sgn: float):
        fn = (lambda v: v) if sgn > 0 else mirror_v
        piv_sh, piv_wr = wing_pivs[side]
        w_sh = fn(wing_sh_r)
        w_wr = fn(wing_wr_r)
        w_el = fn(Vector((3.85 * ws * S, -1.15 * S, shoulder_z + 1.55 * S)))

        # Inner wing arm (shoulder -> elbow -> wrist) + inner patagium membrane (parented to Shoulder pivot)
        bm_in_arm = bmesh.new()
        add_tube(bm_in_arm, [w_sh, w_el, w_wr], 0.74 * S, 0.44 * S, n_sides=8, segs=3, smooth=True, min_r=0.35)
        finish_mesh(bm_in_arm, f"Wing{side}_InnerArm_Scales", mats["scales"], piv_sh, w_sh)

        # Inner patagium web connecting inner wing arm smoothly down toward the back flank
        arm_crv = [p for _, p in sample_chain([w_sh, w_el, w_wr], 4)]
        inner_trail = [p for _, p in sample_chain([
            fn(Vector((1.25 * cw * S, 1.35 * tlen * S, pelvis_z + 0.55 * S))),
            fn(Vector((3.55 * ws * S, 2.55 * wc * S, shoulder_z + 0.85 * S))),
            fn(Vector((5.95 * ws * S, 3.10 * wc * S, shoulder_z + 1.25 * S))),
        ], 4)]
        bm_in_mem = bmesh.new()
        add_wing_membrane_panel(bm_in_mem, arm_crv, inner_trail, sgn, S, scallop_depth=0.14, camber=0.28)
        finish_mesh(bm_in_mem, f"Wing{side}_InnerMembrane", mats["membrane"], piv_sh, w_sh)

        # Outer wing (3 CHUNKY SPARS >= 0.5 stud + thumb claw + big scalloped membrane, parented to Outer pivot!)
        s1_ctrl = [w_wr, fn(Vector((10.4 * ws * S, -2.55 * S, shoulder_z + 3.15 * S))), fn(Vector((14.8 * ws * S, -1.55 * S, shoulder_z + 3.45 * S)))]
        s2_ctrl = [w_wr, fn(Vector((9.6 * ws * S, (0.45 * wc) * S, shoulder_z + 2.35 * S))), fn(Vector((12.4 * ws * S, (3.65 * wc) * S, shoulder_z + 1.75 * S)))]
        s3_ctrl = [w_wr, fn(Vector((7.6 * ws * S, (1.65 * wc) * S, shoulder_z + 1.75 * S))), fn(Vector((7.2 * ws * S, (4.85 * wc) * S, shoulder_z + 0.95 * S)))]

        bm_spars = bmesh.new()
        spar_curves = []
        for idx_sp, ctrl in enumerate((s1_ctrl, s2_ctrl, s3_ctrl)):
            r0 = (0.44 if idx_sp == 0 else 0.34) * S
            add_tube(bm_spars, ctrl, r0, 0.25, n_sides=6, segs=4, smooth=True, min_r=0.25)
            spar_curves.append([p for _, p in sample_chain(ctrl, 4)])
        finish_mesh(bm_spars, f"Wing{side}_Spars_Scales", mats["scales"], piv_wr, w_wr)

        # Sleek dragon wrist-thumb spur at leading wing bend
        bm_thumb = bmesh.new()
        th_pts = [
            w_wr,
            w_wr + Vector((sgn * 0.28 * S, -0.62 * S, 0.46 * S)),
            w_wr + Vector((sgn * 0.12 * S, -1.02 * S, 0.36 * S)),
        ]
        add_tube(bm_thumb, th_pts, 0.28 * S, 0.25, n_sides=6, segs=2, smooth=False, min_r=0.25, sharp_tip=True)
        finish_mesh(bm_thumb, f"Wing{side}_Thumb_Horns", mats["horns"], piv_wr, w_wr)

        # Outer membrane spanning Spar1 -> Spar2 -> Spar3 -> Inner trail anchor!
        bm_out_mem = bmesh.new()
        add_wing_membrane_panel(bm_out_mem, spar_curves[0], spar_curves[1], sgn, S, scallop_depth=0.22, camber=0.38)
        add_wing_membrane_panel(bm_out_mem, spar_curves[1], spar_curves[2], sgn, S, scallop_depth=0.24, camber=0.34)
        # Bridge cleanly from Spar3 back to the wrist-trail seam so there's zero gap when flying!
        seam_crv = [p for _, p in sample_chain([
            w_wr,
            fn(Vector((6.10 * ws * S, (0.55 * wc) * S, shoulder_z + 1.80 * S))),
            fn(Vector((5.95 * ws * S, (3.10 * wc) * S, shoulder_z + 1.25 * S))),
        ], 4)]
        add_wing_membrane_panel(bm_out_mem, spar_curves[2], seam_crv, sgn, S, scallop_depth=0.18, camber=0.26)
        finish_mesh(bm_out_mem, f"Wing{side}_OuterMembrane", mats["membrane"], piv_wr, w_wr)

    for side, sgn in (("R", 1.0), ("L", -1.0)):
        build_wing(side, sgn)

    # -----------------------------------------------------------------------
    # 8. KEY WORLD-ALIGNED STANDING (Frame 1) & FLYING (Frame 20) POSES!
    #    Because all pivots are world-aligned (XYZ), rotations are 100% intuitive:
    #      +X = pitch nose UP,  -X = pitch nose DOWN
    #      +Y = roll RIGHT-down (for +X right wing: -Y lifts wing UP!)
    #      +Z = yaw LEFT (for +X right wing: -Z sweeps wing BACK toward +Y!)
    # -----------------------------------------------------------------------
    all_pivots = [
        piv_root, piv_body, piv_neck, piv_head, piv_jaw,
        piv_tail1, piv_tail2, piv_tail3, piv_tail_tip,
        wing_pivs["R"][0], wing_pivs["R"][1], wing_pivs["L"][0], wing_pivs["L"][1],
        leg_pivs["FR"], leg_pivs["FL"], leg_pivs["BR"], leg_pivs["BL"],
    ]

    def set_rot(obj, rx_deg, ry_deg, rz_deg):
        obj.rotation_mode = "XYZ"
        obj.rotation_euler = Euler((math.radians(rx_deg), math.radians(ry_deg), math.radians(rz_deg)), "XYZ")

    def key_pose(frame: int):
        # IMPORTANT: do NOT call frame_set(frame) here, or Blender overwrites our newly posed transforms!
        for obj in all_pivots:
            obj.keyframe_insert(data_path="location", frame=frame)
            obj.keyframe_insert(data_path="rotation_euler", frame=frame)

    # === FRAME 1: STANDING POSE (proud grounded stance, vaulted wings swept cleanly BACK behind shoulders!) ===
    bpy.context.scene.frame_set(1)
    for obj in all_pivots:
        set_rot(obj, 0, 0, 0)
    piv_root.location = Vector((0, 0, 0))

    # Proud arched neck, alert head, gentle grounded S-tail
    set_rot(piv_neck, -6, 0, 0)
    set_rot(piv_head, 10, 0, 0)
    set_rot(piv_jaw, 3, 0, 0)
    set_rot(piv_tail1, -4, 0, 10)
    set_rot(piv_tail2, 4, 0, -16)
    set_rot(piv_tail3, 5, 0, -10)

    # Heraldic vaulted perched wings: lifted UP (-sgn*ry) and swept BACK (+sgn*rz) cleanly behind shoulders!
    for side, sgn in (("R", 1.0), ("L", -1.0)):
        sh, wr = wing_pivs[side]
        set_rot(sh, 10, -sgn * 34, sgn * 48)
        set_rot(wr, -10, sgn * 16, sgn * 22)
    key_pose(1)

    # === FRAME 20: FLYING POSE (full soaring wingspan, legs tucked aerodynamically back, roaring jaw!) ===
    bpy.context.scene.frame_set(20)
    for obj in all_pivots:
        set_rot(obj, 0, 0, 0)

    piv_root.location = Vector((0, 0, 2.4 * S))
    set_rot(piv_body, -6, 0, 0)      # slight heroic nose-up flight climb (-X tilts -Y nose UP)
    set_rot(piv_neck, 18, 0, 0)      # neck stretched eagerly forward (+X pitches neck forward/down)
    set_rot(piv_head, -10, 0, 0)     # head level gazing ahead
    set_rot(piv_jaw, 22, 0, 0)       # mouth roaring open! (+X drops front jaw DOWN)
    set_rot(piv_tail1, -10, 0, 6)    # tail lifted streaming aerodynamically behind
    set_rot(piv_tail2, -4, 0, -10)
    set_rot(piv_tail3, 4, 0, -8)

    # Legs tucked aerodynamically backward (+X rotates downward -Z legs toward +Y rear!)
    for side, sgn in (("R", 1.0), ("L", -1.0)):
        set_rot(leg_pivs[f"F{side}"], 56, -sgn * 8, 0)   # forelegs tucked cleanly under chest!
        set_rot(leg_pivs[f"B{side}"], 66, -sgn * 6, 0)   # hindlegs swept aerodynamically back!

        # Wide soaring open wingspan (slight upward dihedral arch, near-seamless membrane across wrist!)
        sh, wr = wing_pivs[side]
        set_rot(sh, -8, -sgn * 14, -sgn * 4)
        set_rot(wr, 4, sgn * 8, sgn * 4)
    key_pose(20)

    bpy.context.scene.frame_start = 1
    bpy.context.scene.frame_end = 20
    bpy.context.scene.frame_set(1)
    bpy.context.view_layer.update()

    # -----------------------------------------------------------------------
    # 9. Count Triangles, Ground Check, Save .blend, Export .glb
    # -----------------------------------------------------------------------
    total_tris = 0
    all_pts = []
    deps = bpy.context.evaluated_depsgraph_get()
    for obj in bpy.data.objects:
        if obj.type == "MESH":
            obj.data.calc_loop_triangles()
            total_tris += len(obj.data.loop_triangles)
            ev = obj.evaluated_get(deps)
            for c in ev.bound_box:
                all_pts.append(ev.matrix_world @ Vector(c))

    min_z = min(p.z for p in all_pts)
    # Snap root Z slightly on Frame 1 if feet sit a hair above/below Z=0
    if abs(min_z) > 0.01:
        bpy.context.scene.frame_set(1)
        piv_root.location.z -= min_z
        piv_root.keyframe_insert(data_path="location", frame=1)
        bpy.context.view_layer.update()
        all_pts = [p - Vector((0, 0, min_z)) for p in all_pts]
        min_z = min(p.z for p in all_pts)

    xs = [p.x for p in all_pts]
    ys = [p.y for p in all_pts]
    zs = [p.z for p in all_pts]

    os.makedirs(out_dir, exist_ok=True)
    out_base = vcfg["file_base"]
    blend_path = os.path.join(out_dir, f"{out_base}.blend")
    glb_path = os.path.join(out_dir, f"{out_base}.glb")

    bpy.ops.wm.save_as_mainfile(filepath=blend_path)
    bpy.ops.export_scene.gltf(
        filepath=glb_path,
        export_format="GLB",
        export_yup=True,
        export_animations=True,
        export_materials="EXPORT",
    )

    print(
        f"[BUILD_OK] {out_base} ({vcfg['working_name']}, {vcfg['body']} {S:.2f}x) | "
        f"tris={total_tris} (<10000: {total_tris < 10000}) | "
        f"standing=({max(xs)-min(xs):.1f}W x {max(ys)-min(ys):.1f}L x {max(zs)-min(zs):.1f}H) | minZ={min_z:.2f}"
    )
    return blend_path, glb_path, total_tris


def parse_cli():
    argv = sys.argv
    extra = argv[argv.index("--") + 1 :] if "--" in argv else []
    opts = {"variants": ["green", "red", "black"]}
    i = 0
    while i < len(extra):
        if extra[i] == "--variants" and i + 1 < len(extra):
            raw = extra[i + 1].strip().lower()
            if raw == "all":
                opts["variants"] = list(VARIANTS.keys())
            else:
                opts["variants"] = [v.strip() for v in raw.split(",") if v.strip()]
            i += 2
        else:
            i += 1
    return opts


def main():
    script_dir = os.path.dirname(os.path.abspath(__file__))
    opts = parse_cli()
    for vk in opts["variants"]:
        if vk not in VARIANTS:
            raise ValueError(f"Unknown variant '{vk}'. Valid: {list(VARIANTS.keys())}")
        build_dragon_variant(vk, script_dir)


if __name__ == "__main__":
    main()

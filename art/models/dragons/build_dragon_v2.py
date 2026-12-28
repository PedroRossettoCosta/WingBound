"""
WingBound T-030 Shared Realistic Dragon v2 Builder (`build_dragon_v2.py`).
Supports parameterized dragon variants (Red, Green, and future Brown/Navy/White/Black) from one unified
organic pipeline with Review 3 shared-script upgrades (items 3, 4, 5):

  - Item 3 (Head & Neck Scale Maps): dedicated head-local coordinates (v along snout->occiput, u around axis),
    0.45 x 0.60 stud plates on face & upper neck, +/-2% face random value, 0.04 stud face height,
    zero scales within 0.25 studs of eyes, mouth groove, and nostrils.
  - Item 4 (Value & Scale Contrast): deeper oxblood Red palette (#5A1A1A base, #7E2826 lip ~1.4x,
    #260A0C groove ~0.45x, #661F1E chest V-column, #4E1917 membrane) + matched contrast steps per color;
    crisp 0.10-stud groove-colour line directly beneath every chest V-plate lower edge so plates & shoulder
    scales read clearly even at 300 px wide.
  - Item 5 (Hind Thigh Pocket): second upper-hip filler ellipsoid h_hp + (sgn*0.15, 0.45, 0.40),
    radii (1.05, 0.95, 0.95) closing the upper thigh pocket in side view.

Per-variant silhouettes (docs/style-guide.md & art/concepts/INDEX.md):
  - Red   (`WB_DragonV2_Medium_Red`, scale 1.05x -> 1.00 relative): Medium, 3 pairs sharp flame-curved horns, barbed spearhead tail.
  - Green (`WB_DragonV2_Small_Green`, scale 0.85x -> 0.81 relative): Small & agile, swept ridged tan-ivory horns,
          cream-tan chest V-column & tail underside, brown leather saddle, organic diamond-spade fin tail tip.

Budget: <= 20,000 triangles, 17 bones (same contract names), separate 1024x1024 Body & Wings atlases.
"""

import math
import os
import sys
import numpy as np
import bpy
import bmesh
import addon_utils
from mathutils import Vector, Euler, Matrix
from mathutils.bvhtree import BVHTree


# ---------------------------------------------------------------------------
# Color Utilities (Exact sRGB Hex <-> Linear RGB)
# ---------------------------------------------------------------------------
def srgb_to_linear(c: float) -> float:
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def linear_to_srgb_np(arr: np.ndarray) -> np.ndarray:
    a = np.clip(arr, 0.0, 1.0)
    return np.where(a <= 0.0031308, a * 12.92, 1.055 * (a ** (1.0 / 2.4)) - 0.055)


def hex_col(hex_str: str):
    h = hex_str.lstrip("#")
    r = int(h[0:2], 16) / 255.0
    g = int(h[2:4], 16) / 255.0
    b = int(h[4:6], 16) / 255.0
    return (srgb_to_linear(r), srgb_to_linear(g), srgb_to_linear(b), 1.0)


def hex_lin3(hex_str: str):
    c = hex_col(hex_str)
    return np.array([c[0], c[1], c[2]], dtype=np.float32)


def lerp_col(c0, c1, t: float):
    t = max(0.0, min(1.0, t))
    return tuple(c0[k] * (1.0 - t) + c1[k] * t for k in range(4))


def gray_r(val: float):
    return (val, val, val, 1.0)


ROUGH_BODY = gray_r(0.75)
ROUGH_MEMBRANE = gray_r(0.85)
ROUGH_HORN = gray_r(0.78)
ROUGH_CLAW = gray_r(0.40)


def reg_tag(part_id: int, ao_mult: float = 1.0):
    return (part_id / 10.0, ao_mult, 0.0, 1.0)


# ---------------------------------------------------------------------------
# Variant Configurations (Exact Review 3 Item 4 Contrast Steps + T-026 / Style Guide!)
# ---------------------------------------------------------------------------
VARIANTS = {
    "red": {
        "asset_name": "WB_DragonV2_Medium_Red",
        "working_name": "Ember Crest v2",
        "world_scale": 1.00,          # Reference Medium 1.05x
        "slim_body": 1.00,
        "slim_limbs": 1.00,
        "neck_z_offset": 0.0,
        "head_y_offset": 0.0,
        "heavy_head": False,
        "wing": {
            "span": 1.00, "height": 1.00, "chord": 1.00, "sag": 0.18, "f1_extra_x": 0.0,
            "tips_yz": [(1.45, 13.85), (5.20, 10.10), (6.45, 8.20), (6.15, 7.45)],
        },
        "horn_style": "flame_triple",
        "tail_style": "barbed_spear",
        "tail_belly_stripe": False,
        "colors": {
            # EXACT Review 3 Item 4 hexes + Review 1 Item 3 red saddle lip (#7E2826)!
            "base": "#5A1A1A",
            "lip": "#7E2826",
            "groove": "#260A0C",
            "chest": "#661F1E",
            "chest_groove": "#260A0C",
            "membrane": "#4E1917",
            "mem_edge": "#34100E",
            "saddle_seat": "#5A1A1A",
            "saddle_lip": "#7E2826",
            "horn_base": "#3A1A18",
            "horn_ridge": "#4E2420",
            "horn_tip": "#B5502A",
            "horn_tip_start": 0.80,   # Orange ONLY on last 20%!
            "claw": "#2A1413",
            "eye": "#E86A0C",
            "spike": "#7E2826",
        },
    },
    "green": {
        "asset_name": "WB_DragonV2_Small_Green",
        "working_name": "Verdant Glider v2",
        "world_scale": 0.85 / 1.05,   # Small 0.85x vs Red 1.05x (~0.81x exact!)
        "slim_body": 0.92,            # Agile leaner torso & waist
        "slim_limbs": 0.93,           # Lighter swift limbs
        "neck_z_offset": 0.0,
        "head_y_offset": 0.0,
        "heavy_head": False,
        # Review 2 Change 1: swallow point f1=(4.2, 14.6), f2..f4 as built (chord 0.90), sag 0.25!
        "wing": {
            "span": 0.95, "height": 1.00, "chord": 0.90, "sag": 0.25, "f1_extra_x": 1.20,
            "tips_yz": [(4.20, 14.60), (4.665, 10.10), (5.79, 8.20), (5.52, 7.45)],
        },
        "horn_style": "swept_ridged",
        "tail_style": "diamond_spade",
        "tail_belly_stripe": True,    # Cream-tan ventral stripe down curled tail (matches dragon_01_green_epic.png!)
        "colors": {
            # Matched Review 3 Item 4 contrast steps (lip ~1.4x base, groove ~0.45x base) on emerald forest green!
            "base": "#2A592E",        # Deep matte forest emerald (reads rich, never neon!)
            "lip": "#4C874B",         # ~1.42x fresh moss lower scale lip
            "groove": "#112614",      # ~0.43x deep pine under-scale groove
            "chest": "#B3A374",       # Warm parchment cream-tan chest V-column (dragon_01_green_epic.png!)
            "chest_groove": "#3B311D",# Lip crevice shadow on overlapping chest V-plates
            "membrane": "#416838",    # Matte satin jade-olive leather wing membrane
            "mem_edge": "#233C20",    # Darker bone-crease leather edge
            "saddle_seat": "#643E2D", # Warm brown leather sculpted saddle behind neck (>30% contrast vs emerald body!)
            "saddle_lip": "#7B4F3B",
            "horn_base": "#5C4934",   # Weathered umber-tan ridged horn base
            "horn_ridge": "#7A6347",
            "horn_tip": "#CCB78B",    # Pale warm tan-ivory horn upper shaft & sharp tips!
            "horn_tip_start": 0.25,
            "claw": "#24231D",        # Dark horn claws
            "eye": "#EE8A10",         # Molten amber-gold eye
            "spike": "#487E46",
        },
    },
    "brown": {
        "asset_name": "WB_DragonV2_Medium_Brown",
        "working_name": "Canyon Ridgeback v2",
        "world_scale": 1.00 / 1.05,   # Medium 1.00x vs Red 1.05x (~0.952x exact!)
        "slim_body": 1.12,            # Review 1 Item 4 exact: broad heavy earth-tank build!
        "slim_limbs": 1.08,           # Stocky sturdy armored limbs
        "neck_z_offset": -0.90,       # Review 1 Item 4 exact: neck and head 0.9 lower!
        "head_y_offset": -0.35,       # Sturdy forward-thrust charging neck silhouette
        "heavy_head": True,           # Review 2 Change 2: thick boxy muzzle (rx*1.25, rz*1.35), heavy brow (rz*1.3), +0.14 nostrils, jaw+chin spikes!
        # Review 2 Change 1 + Review 3 Fix 2 EXACT broad squared fan tips (f2=(7.0, 13.2) for flat top edge!) + sag 0.22!
        "wing": {
            "span": 0.90, "height": 0.82, "chord": 1.20, "sag": 0.22, "f1_extra_x": 0.0,
            "tips_yz": [(0.50, 13.40), (7.00, 13.20), (7.80, 9.20), (7.20, 7.20)],
        },
        "horn_style": "ram_curl",     # Review 2 Change 2: backward/downward ram curl ending behind jaw hinge, base 1.1!
        "tail_style": "rock_club",    # Faceted armored rock club 1.8 across!
        "tail_belly_stripe": False,
        "colors": {
            # Warm terracotta-umber canyon stone palette (Review 2 Changes 2, 3, 4 exact!)
            "base": "#6E4229",        # Matte terracotta-umber primary armor scales
            "lip": "#9C623E",         # ~1.42x warm clay beveled scale lower lip
            "groove": "#2F190E",      # ~0.43x deep espresso crevice shadow
            "chest": "#9C7650",       # Review 2 Change 3 exact warm earthy ochre chest!
            "chest_groove": "#3D2715",# Lip crevice shadow on overlapping chest V-plates
            "membrane": "#825434",    # Warm matte bronze-tan leather wing membrane
            "mem_edge": "#4D2E1B",    # Deep umber wing-bone crease
            "saddle_seat": "#3A2A24", # Review 2 Change 4 exact: dark leather >=30% darker than brown body!
            "saddle_lip": "#54403A",
            "horn_base": "#3D2C22",   # Charcoal-brown ridged ram horn base
            "horn_ridge": "#543D2F",
            "horn_tip": "#6E5440",    # Review 2 Change 2 exact weathered bronze-brown tip!
            "horn_tip_start": 0.35,
            "claw": "#2A201A",        # Dark basalt horn claws
            "eye": "#E68A24",         # Warm copper-gold eye
            "spike": "#8A5334",       # Earthy armored dorsal ridge plates
        },
    },
    "navy": {
        "asset_name": "WB_DragonV2_Small_DarkNavyBlue",
        "working_name": "Stormwing v2",
        "world_scale": 0.90 / 1.05,   # Small 0.90x vs Red 1.05x (~0.857x exact!)
        "slim_body": 0.85,            # Review 1 table exact: sleekest aerodynamic striker!
        "slim_limbs": 0.88,
        "neck_z_offset": 0.0,
        "head_y_offset": -0.60,       # Review 1 table exact: head 0.6 further forward!
        "heavy_head": False,
        # Review 2 Change 1 exact: long low blade wing (span 1.12, height 0.68, sag 0.25!)
        "wing": {
            "span": 1.12, "height": 0.68, "chord": 0.70, "sag": 0.25, "f1_extra_x": 0.0,
            "tips_yz": [(8.50, 12.00), (9.00, 9.20), (8.00, 7.80), (6.00, 7.00)],
        },
        "horn_style": "needle_cheek_fins",   # 2 straight needles 4.2 long, 5 deg up + cheek fins 1.6 x 0.9!
        "tail_style": "spined_vertical_fin", # Review 2 override: single spined vertical fin 2.0 tall!
        "tail_belly_stripe": True,           # Pale silver-ice tail underside stripe (dragon_04_dark_navy_blue_epic.png)
        "colors": {
            # Deep satin storm-navy with bright silver-ice chest & electric cyan eyes (dragon_04_dark_navy_blue_epic.png!)
            "base": "#273A58",
            "lip": "#4A6998",
            "groove": "#101A2C",
            "chest": "#AEBFD2",
            "chest_groove": "#28374E",
            "membrane": "#364B6B",    # Matte slate-navy leather (NO glowing cracks!)
            "mem_edge": "#1B283D",
            "saddle_seat": "#4A2E22", # Review 4 Fix 2 exact dark brown leather (avoids terracotta orange, stands out from dark navy!)
            "saddle_lip": "#5E3D2D",
            "horn_base": "#202B3D",
            "horn_ridge": "#4D5E78",
            "horn_tip": "#C2D0DE",    # Polished steel-silver tips!
            "horn_tip_start": 0.35,
            "claw": "#1D232E",
            "eye": "#38E4FF",         # Piercing electric cyan!
            "spike": "#4A6998",
        },
    },
    "white": {
        "asset_name": "WB_DragonV2_Large_WhiteBlueEyes",
        "working_name": "Frostspire v2",
        "world_scale": 1.30 / 1.05,   # Large 1.30x vs Red 1.05x (~1.238x exact!)
        "slim_body": 0.98,            # Tall stately regal alpine proportions
        "slim_limbs": 0.98,
        "neck_z_offset": 1.20,        # Review 1 table exact: neck and head 1.2 higher!
        "head_y_offset": 0.0,
        "heavy_head": False,
        "cool_white_ao": True,        # Cool frost-blue shadow lift so white stays luminous against sky (never muddy gray!)
        "dorsal_style": "crystals",   # Review 1 table exact: dorsal crystals 0.9 tall (clear of saddle!)
        # Review 2 Change 1 exact: towering tall sail wing (span 1.05, height 1.20, sag 0.22!)
        "wing": {
            "span": 1.05, "height": 1.20, "chord": 1.00, "sag": 0.22, "f1_extra_x": 0.0,
            "tips_yz": [(-1.00, 19.00), (3.50, 15.50), (5.50, 11.50), (6.00, 8.00)],
        },
        "horn_style": "antler_crown", # Antlers 3.8 up at 60 deg, 2 tines (1.4, 1.0), base 0.8!
        "tail_style": "crystal_fork", # Fork: two 2.2 prongs, 40 deg apart!
        "tail_belly_stripe": False,
        "colors": {
            # Luminous pearl-white + crisp frost sky-blue membranes + sapphire eyes (dragon_05_white_blue_eyes_epic.png!)
            "base": "#D2E0EC",
            "lip": "#EBF3FA",
            "groove": "#7896B5",
            "chest": "#C7DDF0",
            "chest_groove": "#6382A0",
            "membrane": "#8EC0E3",    # Clearly blue-tinted frost leather so White stays readable against bright sky!
            "mem_edge": "#5B8DB5",
            "saddle_seat": "#643E2D", # Warm brown leather (>70% darker than white body, exact Review 1 Item 3 & concept!)
            "saddle_lip": "#7B4F3B",
            "horn_base": "#D6CCBC",   # Pearl-ivory antler base fading to glacier-blue tips (never plain gray!)
            "horn_ridge": "#E6E2D8",
            "horn_tip": "#6FAEE0",
            "horn_tip_start": 0.48,
            "claw": "#6F88A0",
            "eye": "#1274FF",         # Piercing bright sapphire blue!
            "spike": "#B5D4EC",       # Frosted pearl-blue dorsal crystals
        },
    },
    "black": {
        "asset_name": "WB_DragonV2_Large_Black",
        "working_name": "Nightwarden v2",
        "world_scale": 1.35 / 1.05,   # Large 1.35x vs Red 1.05x (~1.286x exact — biggest apex war-dragon!)
        "slim_body": 1.18,            # Review 1 table exact: broadest heaviest muscular frame!
        "slim_limbs": 1.15,           # Review 1 table exact: thick heavy war limbs!
        "neck_z_offset": -1.20,       # Review 1 table exact: head 1.2 lower!
        "head_y_offset": -0.45,       # Heavy forward-thrust predator neck
        "heavy_head": True,           # Heavy armored skull + jaw/chin spikes (dragon_06_black_epic.png!)
        "dorsal_style": "back_spikes",# Review 1 table exact: back spikes 0.7 tall (clear of saddle!)
        "wrist_claw_len": 1.60,       # Review 1 table exact: wrist claws 1.6 long!
        # Review 2 Change 1 exact: ragged, deep bays (span 1.10, height 0.95, chord 1.15, sag 0.30!)
        "wing": {
            "span": 1.10, "height": 0.95, "chord": 1.15, "sag": 0.30, "f1_extra_x": 0.0,
            "tips_yz": [(3.50, 16.00), (7.50, 11.00), (6.00, 8.80), (7.50, 6.20)],
        },
        "horn_style": "bull_brow",    # Bull: 2.2 out sideways, forward & up, base 1.2 + brow spikes 0.8!
        "tail_style": "twin_bone_flange", # Organic blunt twin bone flanges 1.8 x 1.2 x 0.35 (NO metal axe!)
        "tail_belly_stripe": False,
        "colors": {
            # Deep readable obsidian charcoal with gunmetal highlights, slate-plum chest & warm umber-smoke wings (dragon_06_black_epic.png!)
            "base": "#2A2C34",
            "lip": "#505462",
            "groove": "#101217",
            "chest": "#594E5F",
            "chest_groove": "#1E1922",
            "membrane": "#523D37",    # Smoky dark charcoal-umber leather (NO neon glow!)
            "mem_edge": "#261F1F",
            "saddle_seat": "#4A2E22", # Review 4 Fix 2 exact dark brown leather (avoids terracotta orange, stands out from obsidian body!)
            "saddle_lip": "#5E3D2D",
            "horn_base": "#262426",   # Deep basalt base fading to weathered warm horn/bone tips!
            "horn_ridge": "#5E5248",
            "horn_tip": "#9A8570",
            "horn_tip_start": 0.30,
            "claw": "#1D1F25",
            "eye": "#FF9E14",         # Fierce glowing amber-gold!
            "spike": "#4C505D",
            "bone_flange": "#7B695A", # Organic weathered horn/bone tail flanges (not metallic)
        },
    },
}


# ---------------------------------------------------------------------------
# Math & BMesh Helpers
# ---------------------------------------------------------------------------
def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    addon_utils.enable("cycles")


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


def mirror_v(v: Vector) -> Vector:
    return Vector((-v.x, v.y, v.z))


def new_float_layers(bm):
    return (
        bm.loops.layers.float_color.new("ColBase"),
        bm.loops.layers.float_color.new("ColRough"),
        bm.loops.layers.float_color.new("RegTag"),
    )


def paint_faces(faces, col_layer, rough_layer, col_rgba, rough_rgba, tag_layer=None, tag_rgba=None):
    for f in faces:
        for lp in f.loops:
            if col_layer is not None:
                lp[col_layer] = col_rgba
            if rough_layer is not None:
                lp[rough_layer] = rough_rgba
            if tag_layer is not None and tag_rgba is not None:
                lp[tag_layer] = tag_rgba


def add_loft(
    bm, rings, n_sides=14, cap_start=True, cap_end=True, smooth=True, mat_idx=0,
    col_layer=None, rough_layer=None, col=(0.2, 0.2, 0.2, 1.0), rough=ROUGH_BODY, tag_layer=None, tag=None,
    mark_uv_seams=False,
):
    vrings = []
    for rd in rings:
        pos = rd["pos"]
        if "fixed_right" in rd:
            t = rd["tan"].normalized()
            right = rd["fixed_right"].normalized()
            up = right.cross(t).normalized()
        else:
            right, up, _ = ortho_frame(rd["tan"], rd.get("up", Vector((0, 0, 1))))
        rx = rd["rx"]
        rz = rd["rz"]
        keel = rd.get("keel", 0.0)
        flat_b = rd.get("flat_b", 0.0)
        pinch_b = rd.get("pinch_b", 0.0)
        ring = []
        for j in range(n_sides):
            ang = 2.0 * math.pi * j / n_sides
            c = math.cos(ang)
            s = math.sin(ang)
            lx = s * rx
            lz = c * rz
            if c > 0.0:
                lz += (c ** 3) * keel * rz
            else:
                lz *= 1.0 - flat_b * (abs(c) ** 1.4)
                lx *= 1.0 - pinch_b * (abs(c) ** 1.2)
            ring.append(bm.verts.new(pos + right * lx + up * lz))
        vrings.append(ring)

    new_faces = []
    for i in range(len(vrings) - 1):
        r0, r1 = vrings[i], vrings[i + 1]
        for j in range(n_sides):
            jn = (j + 1) % n_sides
            f = bm.faces.new((r0[j], r0[jn], r1[jn], r1[j]))
            f.smooth = smooth
            f.material_index = mat_idx
            new_faces.append(f)
    if cap_start:
        f = bm.faces.new(tuple(reversed(vrings[0])))
        f.smooth = smooth
        f.material_index = mat_idx
        new_faces.append(f)
    if cap_end:
        f = bm.faces.new(tuple(vrings[-1]))
        f.smooth = smooth
        f.material_index = mat_idx
        new_faces.append(f)

    if mark_uv_seams and len(vrings) >= 2:
        # Clean longitudinal seam along j=0 + cap rims -> single zero-distortion cylinder strip per horn!
        for i in range(len(vrings) - 1):
            e = bm.edges.get((vrings[i][0], vrings[i + 1][0]))
            if e is not None:
                e.seam = True
        for r_cap in (vrings[0], vrings[-1]):
            for j in range(n_sides):
                e = bm.edges.get((r_cap[j], r_cap[(j + 1) % n_sides]))
                if e is not None:
                    e.seam = True

    if col_layer is not None or rough_layer is not None or tag_layer is not None:
        paint_faces(new_faces, col_layer, rough_layer, col, rough, tag_layer, tag)
    return vrings, new_faces


def add_tube(
    bm,
    ctrl_pts,
    r_start,
    r_end,
    n_sides=10,
    segs=4,
    smooth=True,
    mat_idx=0,
    flatten_x=1.0,
    ridge_depth=0.0,
    ridge_count=6,
    power=0.80,
    up_hint=Vector((0, 0, 1)),
    col_layer=None,
    rough_layer=None,
    col=(0.2, 0.2, 0.2, 1.0),
    rough=ROUGH_BODY,
    tag_layer=None,
    tag=None,
    horn_cfg=None,
):
    samples = sample_chain(ctrl_pts, segs)
    rings = []
    n = len(samples)
    ring_waves = []
    for i, (u, p) in enumerate(samples):
        tan = samples[min(n - 1, i + 1)][1] - samples[max(0, i - 1)][1]
        rad = r_start * ((1.0 - u) ** power) + r_end * (u ** power)
        rw = 0.0
        if ridge_depth > 0.0 and 0.06 < u < 0.65:
            rw = max(0.0, math.sin(u * math.pi * ridge_count * 2.0)) ** 1.35
            rad += ridge_depth * rw
        ring_waves.append(rw)
        rings.append({"pos": p, "tan": tan, "rx": rad * flatten_x, "rz": rad, "up": up_hint, "keel": 0.03})

    vrings, new_faces = add_loft(
        bm, rings, n_sides=n_sides, cap_start=True, cap_end=True, smooth=smooth, mat_idx=mat_idx,
        col_layer=col_layer, rough_layer=rough_layer, col=col, rough=rough, tag_layer=tag_layer, tag=tag,
        mark_uv_seams=(horn_cfg is not None or mat_idx == 1 or (tag is not None and abs(tag[0] - 0.4) < 0.02)),
    )

    if horn_cfg is not None and col_layer is not None:
        h_base = hex_col(horn_cfg["horn_base"])
        h_ridge = hex_col(horn_cfg["horn_ridge"])
        h_tip = hex_col(horn_cfg["horn_tip"])
        t_start = horn_cfg["horn_tip_start"]
        vert_info = {}
        for i, ring in enumerate(vrings):
            u = i / float(max(1, len(vrings) - 1))
            rw = ring_waves[i]
            for v in ring:
                vert_info[v] = (u, rw)
        for f in new_faces:
            for lp in f.loops:
                u, rw = vert_info.get(lp.vert, (0.0, 0.0))
                t = max(0.0, min(1.0, (u - t_start) / max(0.05, 1.0 - t_start)))
                t = t * t * (3.0 - 2.0 * t)
                base_c = lerp_col(h_base, h_ridge, rw * 0.60)
                lp[col_layer] = lerp_col(base_c, h_tip, t)
                if rough_layer is not None:
                    lp[rough_layer] = ROUGH_HORN
                if tag_layer is not None:
                    lp[tag_layer] = reg_tag(3, 0.55)
    return vrings, new_faces


def add_ellipsoid(
    bm, center: Vector, radii: Vector, segs=12, rings=8, smooth=True, rot_euler=None, mat_idx=0,
    col_layer=None, rough_layer=None, col=(0.2, 0.2, 0.2, 1.0), rough=ROUGH_BODY, tag_layer=None, tag=None,
):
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
    new_faces = []
    for s in range(segs):
        sn = (s + 1) % segs
        f = bm.faces.new((vt, grid[0][s], grid[0][sn]))
        f.smooth = smooth
        f.material_index = mat_idx
        new_faces.append(f)
        f2 = bm.faces.new((vb, grid[-1][sn], grid[-1][s]))
        f2.smooth = smooth
        f2.material_index = mat_idx
        new_faces.append(f2)
    for r in range(len(grid) - 1):
        for s in range(segs):
            sn = (s + 1) % segs
            f = bm.faces.new((grid[r][s], grid[r + 1][s], grid[r + 1][sn], grid[r][sn]))
            f.smooth = smooth
            f.material_index = mat_idx
            new_faces.append(f)
    if col_layer is not None or rough_layer is not None or tag_layer is not None:
        paint_faces(new_faces, col_layer, rough_layer, col, rough, tag_layer, tag)
    return new_faces


def add_dorsal_spike(bm, base_pos: Vector, fwd: Vector, up_hint: Vector, height: float, length: float, width: float, sweep=0.72, col_layer=None, rough_layer=None, col_rgba=None, tag_layer=None):
    right, up, tang = ortho_frame(fwd, up_hint)
    hw = width * 0.5
    p_f = base_pos + tang * (length * 0.56)
    p_b = base_pos - tang * (length * 0.56)
    p_l = base_pos - right * hw
    p_r = base_pos + right * hw
    p_tip = base_pos - tang * (length * (0.48 + sweep)) + up * height

    v0 = [bm.verts.new(p) for p in (p_f, p_r, p_b, p_l)]
    vt = bm.verts.new(p_tip)
    new_faces = []
    for i in range(4):
        inext = (i + 1) % 4
        f = bm.faces.new((v0[i], v0[inext], vt))
        f.smooth = False
        f.material_index = 0
        new_faces.append(f)
    fb = bm.faces.new(tuple(reversed(v0)))
    fb.smooth = False
    fb.material_index = 0
    new_faces.append(fb)
    paint_faces(new_faces, col_layer, rough_layer, col_rgba, ROUGH_BODY, tag_layer, reg_tag(4, 0.75))


# ---------------------------------------------------------------------------
# Canonical Anatomy in Units of H = 6.0 (Scaled cleanly by `world_scale` at end!)
# ---------------------------------------------------------------------------
class DragonAnatomyV2:
    def __init__(self, cfg: dict):
        H = 6.0
        self.H = H
        self.cfg = cfg
        self.slim_b = cfg.get("slim_body", 1.0)
        self.slim_l = cfg.get("slim_limbs", 1.0)

        self.shoulder_z = 5.20
        self.pelvis_z = 5.05

        self.p_pelvis = Vector((0.0, 2.35, self.pelvis_z))
        self.p_waist = Vector((0.0, 0.30, 5.15))
        self.p_chest = Vector((0.0, -2.45, self.shoulder_z))

        nz = cfg.get("neck_z_offset", 0.0)
        hy = cfg.get("head_y_offset", 0.0)
        self.p_neck_base = Vector((0.0, -3.85 + hy * 0.15, 5.95 + nz * 0.20))
        self.p_neck_mid = Vector((0.0, -4.45 + hy * 0.55, 7.95 + nz * 0.60))
        self.p_neck_top = Vector((0.0, -4.15 + hy * 0.85, 9.75 + nz * 0.95))

        self.p_head = Vector((0.0, -4.75 + hy, 10.45 + nz))
        self.p_jaw = self.p_head + Vector((0.0, -0.18, -0.52))

        # Approved 4-segment tail
        self.p_tail_1 = Vector((0.0, 5.25, 4.15))
        self.p_tail_2 = Vector((0.0, 8.65, 3.30))
        self.p_tail_3 = Vector((0.0, 12.05, 3.40))
        self.p_tail_4 = Vector((0.0, 15.05, 4.45))
        self.p_tail_tip = Vector((0.0, 17.45, 5.95))

        # Approved legs (subtle agile slimming for Small, sturdy wider stance for Brown/Black)
        sx = 0.5 + 0.5 * self.slim_b
        self.fore_sh = Vector((1.95 * sx, -2.45, 4.85))
        self.fore_el = Vector((2.10 * sx, -1.85, 3.05))
        self.fore_wr = Vector((1.95 * sx, -2.55, 1.05))
        self.fore_ft = Vector((2.00 * sx, -2.95, 0.38))

        self.hind_hp = Vector((1.75 * sx, 2.30, 4.80))
        self.hind_kn = Vector((1.95 * sx, 1.45, 3.15))
        self.hind_hk = Vector((1.88 * sx, 2.85, 1.65))
        self.hind_ft = Vector((1.92 * sx, 2.20, 0.38))

        # Review 2 Change 1: Explicit final side-view (y, z) finger tip positions (replaces height/chord on tips; mids move by half tip delta!)
        wcfg = cfg.get("wing", {"span": 1.0, "height": 1.0, "chord": 1.0, "sag": 0.18, "f1_extra_x": 0.0})
        w_span = wcfg.get("span", 1.0)
        w_height = wcfg.get("height", 1.0)
        f1_extra_x = wcfg.get("f1_extra_x", 0.0)
        self.w_sag = wcfg.get("sag", 0.18)

        self.w_root = Vector((1.42 * sx, -1.15, 5.65))
        base_root_x = 1.42
        base_root_z = 5.65

        def wp_arm(bx: float, by: float, bz: float) -> Vector:
            x = self.w_root.x + (bx - base_root_x) * w_span
            z = base_root_z + (bz - base_root_z) * w_height
            return Vector((x, by, z))

        # Wrist, elbow, and span stay as they are!
        self.w_elbow = wp_arm(3.45, 0.55, 8.15)
        self.w_wrist = wp_arm(5.85, -0.15, 13.30)

        base_mids = [(12.0, -0.15, 15.55), (11.3, 2.10, 12.95), (9.4, 3.05, 11.10), (7.1, 2.95, 9.60)]
        base_tips = [(18.3, 1.45, 13.85), (15.9, 5.20, 10.10), (12.1, 6.45, 8.20), (8.1, 6.15, 7.45)]
        tips_yz = wcfg.get("tips_yz", [(t[1], t[2]) for t in base_tips])

        def finger_pair(fi: int, extra_x: float = 0.0):
            mx0, my0, mz0 = base_mids[fi]
            tx0, ty0, tz0 = base_tips[fi]
            ty, tz = tips_yz[fi]
            dy, dz = ty - ty0, tz - tz0
            p_mid = Vector((self.w_root.x + (mx0 - base_root_x) * w_span + extra_x * 0.45, my0 + 0.5 * dy, mz0 + 0.5 * dz))
            p_tip = Vector((self.w_root.x + (tx0 - base_root_x) * w_span + extra_x, ty, tz))
            return p_mid, p_tip

        self.f1_mid, self.f1_tip = finger_pair(0, extra_x=f1_extra_x)
        self.f2_mid, self.f2_tip = finger_pair(1)
        self.f3_mid, self.f3_tip = finger_pair(2)
        self.f4_mid, self.f4_tip = finger_pair(3)


# ---------------------------------------------------------------------------
# 1. Continuous Organic Base Body (INCLUDES Review 3 Item 1 + Item 5 Thigh Pocket Filler!)
# ---------------------------------------------------------------------------
def build_continuous_organic_body(A: DragonAnatomyV2):
    H = A.H
    sb = A.slim_b
    sl = A.slim_l
    bm = bmesh.new()

    spine_pts = [
        A.p_tail_tip, A.p_tail_4, A.p_tail_3, A.p_tail_2, A.p_tail_1,
        A.p_pelvis, A.p_waist, A.p_chest,
        A.p_neck_base, A.p_neck_mid, A.p_neck_top, A.p_head + Vector((0, 0.45, -0.20)),
    ]
    samples = sample_chain(spine_pts, 4)
    rings = []
    ns = len(samples)

    for i, (u, p) in enumerate(samples):
        tan = samples[min(ns - 1, i + 1)][1] - samples[max(0, i - 1)][1]
        if u < 0.44:
            t = u / 0.44
            rx = (0.16 + (0.175 * H - 0.16) * (t ** 1.15)) * (0.94 if sb < 1.0 else 1.0)
            rz = (0.17 + (0.185 * H - 0.17) * (t ** 1.12)) * (0.94 if sb < 1.0 else 1.0)
            keel, fb, pb = 0.12, 0.12, 0.06
        elif u < 0.58:
            t = (u - 0.44) / 0.14
            tuck = math.sin(t * math.pi)
            rx = (1.18 + 0.54 * t - 0.48 * tuck) * sb
            rz = (1.24 + 0.56 * t - 0.58 * tuck) * sb
            keel, fb, pb = 0.06, 0.24, 0.10
        elif u < 0.74:
            t = (u - 0.58) / 0.16
            swell = math.sin(t * math.pi)
            rx = (1.72 + 0.76 * swell) * sb
            rz = (1.78 + 0.94 * swell) * (0.5 + 0.5 * sb)
            keel, fb, pb = -0.06 * swell, 0.14, 0.10
        else:
            t = (u - 0.74) / 0.26
            r_base = 0.225 * H * sb
            r_head = 0.130 * H * (0.5 + 0.5 * sb)
            rx = r_base * (1.0 - t) + r_head * t
            rz = (r_base * 1.04) * (1.0 - t) + (r_head * 1.08) * t
            keel, fb, pb = 0.10, 0.10, 0.06
        rings.append({"pos": p, "tan": tan, "fixed_right": Vector((-1, 0, 0)), "rx": rx, "rz": rz, "keel": keel, "flat_b": fb, "pinch_b": pb})
    add_loft(bm, rings, n_sides=16, cap_start=True, cap_end=True, smooth=True)

    # Review 3 Item 1: sleek keel breast & trimmed side pectorals!
    add_ellipsoid(bm, Vector((0.0, -3.35, 4.55)), Vector((1.60 * sb, 1.35 * sb, 2.05)), segs=14, rings=9)
    for sgn in (-1.0, 1.0):
        add_ellipsoid(bm, Vector((sgn * 1.12 * sb, -3.10, 4.75)), Vector((1.28 * sb, 1.20 * sb, 1.42)), segs=12, rings=8)
        add_ellipsoid(bm, Vector((sgn * 1.44 * sb, -1.75, 5.65)), Vector((0.98 * sb, 1.48, 0.90)), segs=10, rings=7)
        add_ellipsoid(bm, Vector((sgn * 1.10 * sb, -0.60, 5.20)), Vector((0.88 * sb, 1.40, 0.92)), segs=10, rings=7)
        add_ellipsoid(bm, Vector((sgn * 1.22 * sb, 2.20, 5.05)), Vector((1.16 * sb, 1.50, 1.16)), segs=10, rings=7)

    for sgn in (-1.0, 1.0):
        fn = (lambda v: v) if sgn > 0 else mirror_v

        f_sh, f_el, f_wr, f_ft = fn(A.fore_sh), fn(A.fore_el), fn(A.fore_wr), fn(A.fore_ft)
        add_ellipsoid(bm, f_sh + Vector((-sgn * 0.22, 0.0, 0.22)), Vector((1.38 * sl, 1.52 * sl, 1.66)), segs=12, rings=8)
        add_ellipsoid(bm, f_el + Vector((0.0, 0.24, 0.22)), Vector((0.92 * sl, 1.04 * sl, 1.14)), segs=10, rings=7)
        f_samp = sample_chain([f_sh + Vector((-sgn * 0.18, 0, 0.22)), f_el, f_wr, f_ft], 4)
        f_rads = [1.40 * sl, 0.94 * sl, 0.66 * sl, 0.76 * sl]
        f_rings = []
        for i, (u, p) in enumerate(f_samp):
            tan = f_samp[min(len(f_samp) - 1, i + 1)][1] - f_samp[max(0, i - 1)][1]
            sf = u * 3.0
            si = min(2, int(sf))
            rad = f_rads[si] * (1.0 - (sf - si)) + f_rads[si + 1] * (sf - si)
            f_rings.append({"pos": p, "tan": tan, "rx": rad * 0.96, "rz": rad * 1.05, "up": Vector((0, -1, 0))})
        add_loft(bm, f_rings, n_sides=10, cap_start=True, cap_end=True, smooth=True)
        f_paw = Vector((f_ft.x, f_ft.y - 0.15, 0.44))
        add_ellipsoid(bm, f_paw, Vector((0.96 * sl, 1.04 * sl, 0.46)), segs=10, rings=6)
        for ang_deg, tlen in ((-36.0, 0.96), (-12.0, 1.14), (14.0, 1.08), (42.0, 0.84)):
            ang = math.radians(ang_deg * sgn)
            d = Vector((math.sin(ang), -math.cos(ang), 0.0))
            tb = f_paw + d * 0.54
            tm = tb + d * tlen + Vector((0, 0, -0.06))
            add_tube(bm, [tb, tm], 0.29 * sl, 0.21 * sl, n_sides=7, segs=2)

        h_hp, h_kn, h_hk, h_ft = fn(A.hind_hp), fn(A.hind_kn), fn(A.hind_hk), fn(A.hind_ft)
        add_ellipsoid(bm, h_hp + Vector((-sgn * 0.20, -0.05, 0.15)), Vector((1.40 * sl, 1.76 * sl, 1.76)), segs=12, rings=8)
        # Keep Review 3 Item 1 thigh filler only (extra filler ellipsoids replaced by Review 1 Item 5 localized post-remesh hip smooth!)
        add_ellipsoid(bm, h_hp + Vector((-sgn * 0.10, 0.25, -0.45)), Vector((1.20 * sl, 1.35 * sl, 1.40)), segs=10, rings=7)
        add_ellipsoid(bm, h_kn + Vector((0, 0.28, -0.16)), Vector((0.96 * sl, 1.12 * sl, 1.10)), segs=10, rings=7)
        h_samp = sample_chain([h_hp + Vector((-sgn * 0.16, 0, 0.15)), h_kn, h_hk, h_ft], 4)
        h_rads = [1.48 * sl, 1.04 * sl, 0.64 * sl, 0.74 * sl]
        h_rings = []
        for i, (u, p) in enumerate(h_samp):
            tan = h_samp[min(len(h_samp) - 1, i + 1)][1] - h_samp[max(0, i - 1)][1]
            sf = u * 3.0
            si = min(2, int(sf))
            rad = h_rads[si] * (1.0 - (sf - si)) + h_rads[si + 1] * (sf - si)
            h_rings.append({"pos": p, "tan": tan, "rx": rad * 0.94, "rz": rad * 1.06, "up": Vector((0, -1, 0))})
        add_loft(bm, h_rings, n_sides=10, cap_start=True, cap_end=True, smooth=True)
        h_paw = Vector((h_ft.x, h_ft.y - 0.15, 0.44))
        add_ellipsoid(bm, h_paw, Vector((0.92 * sl, 1.02 * sl, 0.46)), segs=10, rings=6)
        for ang_deg, tlen in ((-32.0, 0.94), (-6.0, 1.10), (18.0, 1.04), (44.0, 0.78)):
            ang = math.radians(ang_deg * sgn)
            d = Vector((math.sin(ang), -math.cos(ang), 0.0))
            tb = h_paw + d * 0.50
            tm = tb + d * tlen + Vector((0, 0, -0.06))
            add_tube(bm, [tb, tm], 0.28 * sl, 0.20 * sl, n_sides=7, segs=2)

        # Approved wing arms
        wr, we, ww = fn(A.w_root), fn(A.w_elbow), fn(A.w_wrist)
        add_ellipsoid(bm, wr + Vector((-sgn * 0.22, 0.05, -0.08)), Vector((0.88 * sl, 1.12, 0.94)), segs=10, rings=7)
        add_tube(bm, [wr, we], 0.11 * H * sl, 0.06 * H * sl, n_sides=10, segs=3)
        add_ellipsoid(bm, we, Vector((0.46 * sl, 0.48 * sl, 0.48 * sl)), segs=9, rings=6)
        add_tube(bm, [we, ww], 0.062 * H * sl, 0.048 * H * sl, n_sides=10, segs=4)
        add_ellipsoid(bm, ww, Vector((0.52 * sl, 0.56 * sl, 0.62 * sl)), segs=10, rings=6)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mdata = bpy.data.meshes.new("DragonBody_Raw_Mesh")
    bm.to_mesh(mdata)
    bm.free()
    obj = bpy.data.objects.new("DragonBody_Raw", mdata)
    bpy.context.collection.objects.link(obj)

    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

    rem = obj.modifiers.new("VoxelFuse", type="REMESH")
    rem.mode = "VOXEL"
    rem.voxel_size = 0.105
    rem.use_smooth_shade = True
    bpy.ops.object.modifier_apply(modifier=rem.name)

    sm = obj.modifiers.new("OrganicSmooth", type="SMOOTH")
    sm.factor = 0.55
    sm.iterations = 6
    bpy.ops.object.modifier_apply(modifier=sm.name)

    # T-030 Review 1 Item 5: localized hip crease smooth ONLY on verts within 1.0 stud of h_hp + (sgn*0.15, 0.45, 0.40) (factor 0.8, 20 passes!)
    vg_hip = obj.vertex_groups.new(name="HipCreaseSmooth")
    hip_centers = [
        A.hind_hp + Vector((0.15, 0.45, 0.40)),
        mirror_v(A.hind_hp) + Vector((-0.15, 0.45, 0.40)),
    ]
    hip_indices = [
        v.index for v in obj.data.vertices
        if (v.co - hip_centers[0]).length <= 1.0 or (v.co - hip_centers[1]).length <= 1.0
    ]
    if hip_indices:
        vg_hip.add(hip_indices, 1.0, "REPLACE")
        sm_hip = obj.modifiers.new("HipCreaseSmoothMod", type="SMOOTH")
        sm_hip.factor = 0.8
        sm_hip.iterations = 20
        sm_hip.vertex_group = vg_hip.name
        bpy.ops.object.modifier_apply(modifier=sm_hip.name)
    vg_rem = obj.vertex_groups.get("HipCreaseSmooth")
    if vg_rem is not None:
        obj.vertex_groups.remove(vg_rem)

    obj.select_set(False)
    return obj


# ---------------------------------------------------------------------------
# 2. Heavy Continuous Sculpted Skull + Variant-Distinct Sharp Horns!
# ---------------------------------------------------------------------------
def build_heavy_sculpted_head_and_horns(A: DragonAnatomyV2):
    cfg = A.cfg
    cols = cfg["colors"]
    col_body = hex_col(cols["base"])
    col_crevice = hex_col(cols["groove"])
    col_eye = hex_col(cols["eye"])
    horn_style = cfg["horn_style"]
    heavy_head = cfg.get("heavy_head", False)
    hs_x = 0.94 if cfg["slim_body"] < 1.0 else 1.0

    bm_sk = bmesh.new()

    upper_specs = [
        (0.50, 0.24, 0.80 * hs_x, 0.72, 0.08, 0.20),
        (0.02, 0.44, 0.90 * hs_x, 0.66, 0.12, 0.45),
        (-0.58, 0.36, 0.78 * hs_x, 0.58, 0.14, 0.55),
        (-1.18, 0.22, 0.64 * hs_x, 0.48, 0.16, 0.62),
        (-1.76, 0.12, 0.52 * hs_x, 0.40, 0.16, 0.65),
        (-2.18, 0.06, 0.44 * hs_x, 0.34, 0.10, 0.65),
        (-2.32, 0.03, 0.32 * hs_x, 0.25, 0.05, 0.50),
    ]
    if heavy_head:
        # Review 2 Change 2 EXACT: on every upper ring with y <= -1.18, rx * 1.25 and rz * 1.35!
        upper_specs = [
            (yo, zo, rx * (1.25 if yo <= -1.18 else 1.0), rz * (1.35 if yo <= -1.18 else 1.0), keel, fb)
            for yo, zo, rx, rz, keel, fb in upper_specs
        ]
    u_rings = [{"pos": A.p_head + Vector((0, yo, zo)), "tan": Vector((0, -1, -0.04)), "rx": rx, "rz": rz, "keel": keel, "flat_b": fb}
               for yo, zo, rx, rz, keel, fb in upper_specs]
    add_loft(bm_sk, u_rings, n_sides=14, cap_start=True, cap_end=True, smooth=True)

    nostril_z = 0.26 + (0.14 if heavy_head else 0.0)
    for sgn in (-1.0, 1.0):
        add_ellipsoid(bm_sk, A.p_head + Vector((sgn * 0.28 * hs_x, -1.96, nostril_z)), Vector((0.19, 0.26, 0.16)), segs=10, rings=6)

    jaw_specs = [
        (0.42, -0.44, 0.80 * hs_x, 0.68, 0.18),
        (-0.12, -0.48, 0.84 * hs_x, 0.64, 0.22),
        (-0.70, -0.44, 0.70 * hs_x, 0.52, 0.26),
        (-1.26, -0.38, 0.54 * hs_x, 0.42, 0.28),
        (-1.78, -0.32, 0.44 * hs_x, 0.33, 0.28),
        (-2.14, -0.25, 0.35 * hs_x, 0.25, 0.30),
        (-2.24, -0.22, 0.22 * hs_x, 0.17, 0.30),
    ]
    if heavy_head:
        # Review 2 Change 2 EXACT: on every jaw ring with y <= -1.18, rx * 1.25 and rz * 1.35!
        jaw_specs = [
            (yo, zo, rx * (1.25 if yo <= -1.18 else 1.0), rz * (1.35 if yo <= -1.18 else 1.0), fb)
            for yo, zo, rx, rz, fb in jaw_specs
        ]
    j_rings = [{"pos": A.p_head + Vector((0, yo, zo)), "tan": Vector((0, -1, 0.02)), "rx": rx, "rz": rz, "flat_b": fb}
               for yo, zo, rx, rz, fb in jaw_specs]
    add_loft(bm_sk, j_rings, n_sides=12, cap_start=True, cap_end=True, smooth=True)

    core_rings = [
        {"pos": A.p_head + Vector((0, 0.16, -0.10)), "tan": Vector((0, -1, 0)), "rx": 0.60 * hs_x, "rz": 0.32},
        {"pos": A.p_head + Vector((0, -1.02, -0.14)), "tan": Vector((0, -1, 0)), "rx": 0.45 * hs_x * (1.15 if heavy_head else 1.0), "rz": 0.24 * (1.25 if heavy_head else 1.0)},
        {"pos": A.p_head + Vector((0, -2.02, -0.10)), "tan": Vector((0, -1, 0)), "rx": 0.28 * hs_x * (1.25 if heavy_head else 1.0), "rz": 0.15 * (1.35 if heavy_head else 1.0)},
    ]
    add_loft(bm_sk, core_rings, n_sides=10, cap_start=True, cap_end=True, smooth=True)

    brow_rz_m = 1.30 if heavy_head else 1.0
    for sgn in (-1.0, 1.0):
        brow_rings = [
            {"pos": A.p_head + Vector((sgn * 0.44 * hs_x, -1.40, 0.34)), "tan": Vector((sgn * 0.42, 0.88, 0.34)), "rx": 0.17, "rz": 0.14 * brow_rz_m, "flat_b": 0.65},
            {"pos": A.p_head + Vector((sgn * 0.82 * hs_x, -0.96, 0.52)), "tan": Vector((sgn * 0.28, 0.90, 0.33)), "rx": 0.30, "rz": 0.25 * brow_rz_m, "flat_b": 0.70},
            {"pos": A.p_head + Vector((sgn * 0.94 * hs_x, -0.50, 0.70)), "tan": Vector((-sgn * 0.12, 0.92, 0.32)), "rx": 0.34, "rz": 0.28 * brow_rz_m, "flat_b": 0.70},
            {"pos": A.p_head + Vector((sgn * 0.70 * hs_x, 0.08, 0.86)), "tan": Vector((-sgn * 0.32, 0.90, 0.16)), "rx": 0.30, "rz": 0.26 * brow_rz_m, "flat_b": 0.55},
        ]
        add_loft(bm_sk, brow_rings, n_sides=10, cap_start=True, cap_end=True, smooth=True)

        cheek_rings = [
            {"pos": A.p_head + Vector((sgn * 0.52 * hs_x, -1.16, 0.04)), "tan": Vector((sgn * 0.25, 0.95, 0.05)), "rx": 0.14, "rz": 0.11},
            {"pos": A.p_head + Vector((sgn * 0.74 * hs_x, -0.64, 0.02)), "tan": Vector((sgn * 0.15, 0.98, -0.05)), "rx": 0.19, "rz": 0.16},
            {"pos": A.p_head + Vector((sgn * 0.80 * hs_x, 0.04, -0.08)), "tan": Vector((-sgn * 0.08, 0.98, -0.10)), "rx": 0.22, "rz": 0.22},
        ]
        add_loft(bm_sk, cheek_rings, n_sides=8, cap_start=True, cap_end=True, smooth=True)

        add_ellipsoid(bm_sk, A.p_head + Vector((sgn * 0.58 * hs_x, 0.18, -0.36)), Vector((0.34, 0.52, 0.64)), segs=10, rings=7)

        cheek_spikes = [
            (0.16, 0.12, 1.08, 0.17),
            (-0.18, 0.08, 0.94, 0.16),
            (-0.54, 0.04, 0.78, 0.155),
        ]
        for z_o, y_o, sp_len, r0 in cheek_spikes:
            p0 = A.p_head + Vector((sgn * 0.62 * hs_x, y_o, z_o))
            p1 = p0 + Vector((sgn * (0.24 + sp_len * 0.32), sp_len * 0.94, -sp_len * 0.08))
            add_tube(bm_sk, [p0, p1], r0, 0.036, n_sides=8, segs=3, smooth=True)

    bmesh.ops.recalc_face_normals(bm_sk, faces=bm_sk.faces)
    sk_mesh = bpy.data.meshes.new("DragonSkull_Raw_Mesh")
    bm_sk.to_mesh(sk_mesh)
    bm_sk.free()
    skull_obj = bpy.data.objects.new("DragonSkull", sk_mesh)
    bpy.context.collection.objects.link(skull_obj)

    bpy.ops.object.select_all(action="DESELECT")
    skull_obj.select_set(True)
    bpy.context.view_layer.objects.active = skull_obj

    rem_s = skull_obj.modifiers.new("SkullVoxelFuse", type="REMESH")
    rem_s.mode = "VOXEL"
    rem_s.voxel_size = 0.044
    rem_s.use_smooth_shade = True
    bpy.ops.object.modifier_apply(modifier=rem_s.name)

    sm_s = skull_obj.modifiers.new("SkullSmooth", type="SMOOTH")
    sm_s.factor = 0.50
    sm_s.iterations = 4
    bpy.ops.object.modifier_apply(modifier=sm_s.name)

    bm_c = bmesh.new()
    bm_c.from_mesh(skull_obj.data)
    for v in bm_c.verts:
        p = v.co - A.p_head
        if -2.30 < p.y < 0.05:
            t_m = (p.y + 2.30) / 2.35
            z_bite = -0.09 - 0.14 * t_m + 0.04 * math.sin(t_m * math.pi)
            dz = abs(p.z - z_bite)
            if dz < 0.10:
                g = (1.0 - dz / 0.10) ** 1.6
                v.co.x *= (1.0 - 0.16 * g)
                if p.y < -1.98:
                    v.co.y += 0.07 * g
        for sgn in (-1.0, 1.0):
            dx = (p.x - sgn * 0.74 * hs_x) / 0.26
            dy = (p.y + 0.72) / 0.32
            dz = (p.z - 0.24) / 0.20
            r2 = dx * dx + dy * dy + dz * dz
            if r2 < 1.0 and p.z < 0.42:
                d_eye = (1.0 - r2) ** 1.4
                v.co.x -= sgn * 0.18 * d_eye
    bm_c.to_mesh(skull_obj.data)
    bm_c.free()

    skull_obj.data.calc_loop_triangles()
    sk_hi_tris = len(skull_obj.data.loop_triangles)
    dec_s = skull_obj.modifiers.new("SkullDecimate", type="DECIMATE")
    dec_s.decimate_type = "COLLAPSE"
    dec_s.ratio = min(1.0, 2150.0 / float(max(1, sk_hi_tris)))
    bpy.ops.object.modifier_apply(modifier=dec_s.name)

    bm_st = bmesh.new()
    bm_st.from_mesh(skull_obj.data)
    for v in bm_st.verts:
        rel = v.co - A.p_head
        v.co = A.p_head + Vector((rel.x, rel.y * 1.05, rel.z * 1.05))
    col_s, rgh_s, tag_s = new_float_layers(bm_st)
    for f in bm_st.faces:
        f.smooth = True
        f.material_index = 0
        fc = f.calc_center_median() - A.p_head
        is_groove = False
        if -2.42 < fc.y < 0.05:
            t_m = (fc.y + 2.42) / 2.47
            z_bite = -0.095 - 0.145 * t_m + 0.04 * math.sin(t_m * math.pi)
            if abs(fc.z - z_bite) < 0.055:
                is_groove = True
        is_socket = (abs(abs(fc.x) - 0.65 * hs_x) < 0.24 and abs(fc.y + 0.76) < 0.26 and abs(fc.z - 0.25) < 0.15)
        if is_groove or is_socket:
            paint_faces([f], col_s, rgh_s, col_crevice, ROUGH_BODY, tag_s, reg_tag(5, 1.0))
        else:
            paint_faces([f], col_s, rgh_s, col_body, ROUGH_BODY, tag_s, reg_tag(0, 1.0))
    bm_st.to_mesh(skull_obj.data)
    bm_st.free()

    # --- PART B: EYES (0.35 x 0.18) + VARIANT-DISTINCT HORNS! ---
    bm_he = bmesh.new()
    col_l, rgh_l, tag_l = new_float_layers(bm_he)

    for sgn in (-1.0, 1.0):
        eye_c = A.p_head + Vector((sgn * 0.60 * hs_x, -0.75, 0.26))
        eye_rot = Euler((math.radians(-6.0), math.radians(sgn * 8.0), math.radians(-sgn * 14.0)), "XYZ")
        add_ellipsoid(
            bm_he, eye_c, Vector((0.11, 0.175, 0.090)),
            segs=10, rings=6, smooth=True, rot_euler=eye_rot, mat_idx=2,
            col_layer=col_l, rough_layer=rgh_l, col=col_eye, rough=ROUGH_CLAW, tag_layer=tag_l, tag=reg_tag(4, 0.0),
        )

    horn_up = Vector((0, 1, 0))
    for sgn in (-1.0, 1.0):
        if horn_style == "flame_triple":
            # RED: 3 pairs sharp flame-curved dark->orange horns (Review 3 Item 2 exact!)
            h1_p0 = A.p_head + Vector((sgn * 0.44, 0.20, 0.66))
            h1 = [
                h1_p0,
                h1_p0 + Vector((sgn * 0.48, 1.02, 0.39)),
                h1_p0 + Vector((sgn * 0.90, 1.88, 0.98)),
                h1_p0 + Vector((sgn * 1.12, 2.28, 1.62)),
                h1_p0 + Vector((sgn * 1.24, 2.48, 2.16)),
                h1_p0 + Vector((sgn * 1.24, 2.48, 2.16)) + Vector((sgn * 0.05, 0.10, 0.45)),
            ]
            add_tube(bm_he, h1, 0.475, 0.012, n_sides=10, segs=5, smooth=False, ridge_depth=0.065, ridge_count=6, power=1.15, up_hint=horn_up, col_layer=col_l, rough_layer=rgh_l, tag_layer=tag_l, horn_cfg=cols)

            h2_p0 = A.p_head + Vector((sgn * 0.64, 0.14, 0.32))
            h2 = [
                h2_p0,
                h2_p0 + Vector((sgn * 0.44, 0.66, 0.18)),
                h2_p0 + Vector((sgn * 0.86, 1.26, 0.56)),
                h2_p0 + Vector((sgn * 1.02, 1.48, 1.08)),
                h2_p0 + Vector((sgn * 1.02, 1.48, 1.08)) + Vector((sgn * 0.03, 0.06, 0.27)),
            ]
            add_tube(bm_he, h2, 0.285, 0.012, n_sides=8, segs=4, smooth=False, ridge_depth=0.042, ridge_count=5, power=1.15, up_hint=horn_up, col_layer=col_l, rough_layer=rgh_l, tag_layer=tag_l, horn_cfg=cols)

            h3_p0 = A.p_head + Vector((sgn * 0.70, 0.12, -0.02))
            h3 = [
                h3_p0,
                h3_p0 + Vector((sgn * 0.36, 0.54, 0.05)),
                h3_p0 + Vector((sgn * 0.64, 1.02, 0.30)),
                h3_p0 + Vector((sgn * 0.64, 1.02, 0.30)) + Vector((sgn * 0.0175, 0.035, 0.1575)),
            ]
            add_tube(bm_he, h3, 0.165, 0.012, n_sides=8, segs=4, smooth=False, ridge_depth=0.026, ridge_count=4, power=1.15, up_hint=horn_up, col_layer=col_l, rough_layer=rgh_l, tag_layer=tag_l, horn_cfg=cols)

        elif horn_style == "swept_ridged":
            # GREEN (`dragon_01_green_epic.png`): distinct swept ridged tan-ivory crescent horns!
            # Clean sweeping arc curving boldly BACK & smoothly UP (2 pairs: grand ridged crescent + sleek swept cheek pair!)
            h1_p0 = A.p_head + Vector((sgn * 0.42 * hs_x, 0.18, 0.68))
            h1 = [
                h1_p0,
                h1_p0 + Vector((sgn * 0.42, 0.86, 0.44)),
                h1_p0 + Vector((sgn * 0.80, 1.66, 1.02)),
                h1_p0 + Vector((sgn * 0.94, 2.02, 1.72)),
                h1_p0 + Vector((sgn * 0.96, 2.08, 2.38)),
                h1_p0 + Vector((sgn * 0.92, 1.98, 2.86)),   # sharp graceful crescent point!
            ]
            add_tube(bm_he, h1, 0.44, 0.012, n_sides=10, segs=5, smooth=False, ridge_depth=0.072, ridge_count=7, power=1.15, up_hint=horn_up, col_layer=col_l, rough_layer=rgh_l, tag_layer=tag_l, horn_cfg=cols)

            # Secondary swept temple horn (60% scale, curving cleanly back-out parallel below main horn)
            h2_p0 = A.p_head + Vector((sgn * 0.62 * hs_x, 0.14, 0.28))
            h2 = [
                h2_p0,
                h2_p0 + Vector((sgn * 0.46, 0.72, 0.16)),
                h2_p0 + Vector((sgn * 0.88, 1.38, 0.56)),
                h2_p0 + Vector((sgn * 1.04, 1.66, 1.06)),
            ]
            add_tube(bm_he, h2, 0.26, 0.012, n_sides=8, segs=4, smooth=False, ridge_depth=0.044, ridge_count=5, power=1.15, up_hint=horn_up, col_layer=col_l, rough_layer=rgh_l, tag_layer=tag_l, horn_cfg=cols)

        elif horn_style == "ram_curl":
            # BROWN (Review 2 Change 2 + Review 3 Fix 1 EXACT!): thick ram curl ending BEHIND jaw hinge, arched >=0.4 above skull, base 1.1!
            h1_p0 = A.p_head + Vector((sgn * 0.42, 0.14, 0.60))
            h1 = [
                h1_p0,
                h1_p0 + Vector((sgn * 0.56, 0.82, 0.70)),
                h1_p0 + Vector((sgn * 1.04, 1.48, 0.20)),
                h1_p0 + Vector((sgn * 1.14, 1.25, -0.95)),
                h1_p0 + Vector((sgn * 1.20, 0.70, -1.15)),
            ]
            add_tube(bm_he, h1, 0.55, 0.045, n_sides=10, segs=5, smooth=False, ridge_depth=0.075, ridge_count=7, power=1.05, up_hint=Vector((0, 0, 1)), col_layer=col_l, rough_layer=rgh_l, tag_layer=tag_l, horn_cfg=cols)

            # Sturdy short armored brow-back crest spur
            h2_p0 = A.p_head + Vector((sgn * 0.58, 0.16, 0.18))
            h2 = [
                h2_p0,
                h2_p0 + Vector((sgn * 0.36, 0.56, -0.02)),
                h2_p0 + Vector((sgn * 0.60, 0.96, -0.18)),
            ]
            add_tube(bm_he, h2, 0.24, 0.025, n_sides=8, segs=3, smooth=False, ridge_depth=0.030, ridge_count=3, power=1.10, up_hint=horn_up, col_layer=col_l, rough_layer=rgh_l, tag_layer=tag_l, horn_cfg=cols)

        elif horn_style == "needle_cheek_fins":
            # NAVY (Review 4 Fix 1 EXACT!): 2 solid horns 4.2 long, 20 deg up, base diameter 0.6 (r=0.30) tapering evenly to 0.08 (r=0.04) + cheek fins 1.6 x 0.9!
            h1_p0 = A.p_head + Vector((sgn * 0.36 * hs_x, 0.16, 0.66))
            nd_z = math.sin(math.radians(20.0))
            nd_h = math.cos(math.radians(20.0))
            nd_x = 0.24
            nd_y = math.sqrt(max(1e-6, nd_h * nd_h - nd_x * nd_x))
            nd_dir = Vector((sgn * nd_x, nd_y, nd_z)).normalized()
            h1 = [
                h1_p0,
                h1_p0 + nd_dir * 1.40,
                h1_p0 + nd_dir * 2.80,
                h1_p0 + nd_dir * 4.20,
            ]
            add_tube(bm_he, h1, 0.30, 0.04, n_sides=10, segs=4, smooth=False, ridge_depth=0.036, ridge_count=6, power=1.0, up_hint=horn_up, col_layer=col_l, rough_layer=rgh_l, tag_layer=tag_l, horn_cfg=cols)

            # Swept aerodynamic cheek fins (1.6 long x 0.9 tall) flaring clearly behind jaw in 3/4 & side!
            cf_base = A.p_head + Vector((sgn * 0.64 * hs_x, 0.04, -0.04))
            cf_dir = Vector((sgn * 0.52, 0.84, 0.16)).normalized()
            cf_up = Vector((sgn * 0.15, -0.10, 0.98)).normalized()
            cf_rings = [
                {"pos": cf_base, "tan": cf_dir, "rx": 0.12, "rz": 0.36, "up": cf_up, "keel": 0.12},
                {"pos": cf_base + cf_dir * 0.55, "tan": cf_dir, "rx": 0.09, "rz": 0.48, "up": cf_up, "keel": 0.18},
                {"pos": cf_base + cf_dir * 1.15, "tan": cf_dir, "rx": 0.055, "rz": 0.32, "up": cf_up, "keel": 0.16},
                {"pos": cf_base + cf_dir * 1.65, "tan": cf_dir, "rx": 0.015, "rz": 0.03, "up": cf_up},
            ]
            add_loft(bm_he, cf_rings, n_sides=6, cap_start=True, cap_end=True, smooth=False,
                     col_layer=col_l, rough_layer=rgh_l, col=hex_col(cols["lip"]), rough=ROUGH_BODY,
                     tag_layer=tag_l, tag=reg_tag(4, 0.65), mark_uv_seams=True)

            # Secondary sleek lower cheek finlet matching dragon_04_dark_navy_blue_epic.png
            cf2_p0 = A.p_head + Vector((sgn * 0.62 * hs_x, 0.06, -0.44))
            cf2_dir = Vector((sgn * 0.46, 0.88, -0.12)).normalized()
            add_tube(bm_he, [cf2_p0, cf2_p0 + cf2_dir * 1.15], 0.16, 0.016, n_sides=6, segs=2, smooth=False,
                     col_layer=col_l, rough_layer=rgh_l, col=hex_col(cols["lip"]), rough=ROUGH_BODY, tag_layer=tag_l, tag=reg_tag(4, 0.65))

        elif horn_style == "antler_crown":
            # WHITE (Review 1 table exact + dragon_05_white_blue_eyes_epic.png): regal wide-splayed antlers 3.8 up at ~60 deg, 2 bold curved tines (1.4, 1.0), base 0.8!
            h1_p0 = A.p_head + Vector((sgn * 0.38, 0.16, 0.66))
            # Wide regal lyre sweep outward & upward (~3.8 studs along curve, ~60 deg elevation in side view!)
            p_m1 = h1_p0 + Vector((sgn * 0.48, 0.52, 0.62))
            p_m2 = h1_p0 + Vector((sgn * 1.08, 1.04, 1.48))
            p_m3 = h1_p0 + Vector((sgn * 1.54, 1.44, 2.38))
            p_tip = h1_p0 + Vector((sgn * 1.66, 1.48, 3.30))
            add_tube(bm_he, [h1_p0, p_m1, p_m2, p_m3, p_tip], 0.40, 0.018, n_sides=10, segs=4, smooth=False,
                     ridge_depth=0.032, ridge_count=5, power=1.08, up_hint=horn_up, col_layer=col_l, rough_layer=rgh_l, tag_layer=tag_l, horn_cfg=cols)

            # Tine 1 (1.4 long): bold forward-sweeping curved brow tine clearly separated in side, 3/4, and front!
            t1_p1 = p_m1 + Vector((sgn * 0.16, -0.56, 0.52))
            t1_p2 = t1_p1 + Vector((sgn * 0.04, -0.22, 0.72))
            add_tube(bm_he, [p_m1, t1_p1, t1_p2], 0.23, 0.016, n_sides=8, segs=3, smooth=False, power=1.08,
                     up_hint=horn_up, col_layer=col_l, rough_layer=rgh_l, tag_layer=tag_l, horn_cfg=cols)

            # Tine 2 (1.0 long): bold outer-back crown fork clearly separating from main beam in 3/4 & silhouette!
            t2_p1 = p_m2 + Vector((sgn * 0.42, 0.36, 0.30))
            t2_p2 = t2_p1 + Vector((sgn * 0.28, 0.26, 0.48))
            add_tube(bm_he, [p_m2, t2_p1, t2_p2], 0.19, 0.015, n_sides=8, segs=3, smooth=False, power=1.08,
                     up_hint=horn_up, col_layer=col_l, rough_layer=rgh_l, tag_layer=tag_l, horn_cfg=cols)

            # Small frost crown cheek/brow finlets matching dragon_05_white_blue_eyes_epic.png
            fr_p0 = A.p_head + Vector((sgn * 0.64, 0.14, 0.22))
            add_tube(bm_he, [fr_p0, fr_p0 + Vector((sgn * 0.52, 0.86, 0.38))], 0.19, 0.016, n_sides=6, segs=2, smooth=False,
                     col_layer=col_l, rough_layer=rgh_l, col=hex_col(cols["spike"]), rough=ROUGH_BODY, tag_layer=tag_l, tag=reg_tag(4, 0.55))

        elif horn_style == "bull_brow":
            # BLACK (Review 1 table exact + dragon_06_black_epic.png): heavy bull horns 2.2 out sideways, forward & up, base 1.2 + brow spikes 0.8!
            h1_p0 = A.p_head + Vector((sgn * 0.42, 0.14, 0.62))
            h1 = [
                h1_p0,
                h1_p0 + Vector((sgn * 1.12, 0.42, 0.24)),   # Heavy thick sweep OUT sideways & slightly back
                h1_p0 + Vector((sgn * 2.08, 0.28, 0.16)),   # Full 2.2-out bull arch!
                h1_p0 + Vector((sgn * 2.26, -0.36, 0.80)),  # Turns fiercely FORWARD and UP
                h1_p0 + Vector((sgn * 2.02, -0.82, 1.78)),  # Massive forward-upward apex bull horn curve
                h1_p0 + Vector((sgn * 1.72, -0.96, 2.55)),  # Sweeping inward-forward bull point!
            ]
            add_tube(bm_he, h1, 0.60, 0.025, n_sides=10, segs=5, smooth=False, ridge_depth=0.075, ridge_count=7, power=0.92,
                     up_hint=Vector((0, 0, 1)), col_layer=col_l, rough_layer=rgh_l, tag_layer=tag_l, horn_cfg=cols)

            # Brow & temple spikes (0.8 long, clearly visible in side, 3/4, and silhouette!)
            bs1_p0 = A.p_head + Vector((sgn * 0.78, -0.56, 0.56))
            bs1_dir = Vector((sgn * 0.48, 0.60, 0.64)).normalized()
            add_tube(bm_he, [bs1_p0, bs1_p0 + bs1_dir * 0.84], 0.21, 0.022, n_sides=6, segs=2, smooth=False,
                     col_layer=col_l, rough_layer=rgh_l, col=hex_col(cols["horn_base"]), rough=ROUGH_HORN, tag_layer=tag_l, tag=reg_tag(4, 0.65))

            bs2_p0 = A.p_head + Vector((sgn * 0.74, 0.20, 0.14))
            bs2_dir = Vector((sgn * 0.45, 0.85, 0.26)).normalized()
            add_tube(bm_he, [bs2_p0, bs2_p0 + bs2_dir * 0.82], 0.20, 0.020, n_sides=6, segs=2, smooth=False,
                     col_layer=col_l, rough_layer=rgh_l, col=hex_col(cols["horn_base"]), rough=ROUGH_HORN, tag_layer=tag_l, tag=reg_tag(4, 0.65))

    # Review 2 Change 2: Brown jaw spikes + chin spike!
    if heavy_head:
        col_spk = hex_col(cols["spike"])
        for sgn in (-1.0, 1.0):
            j_dir = Vector((sgn * 0.30, 0.70, -0.65)).normalized()
            for (ox, oy, oz), slen in (
                ((sgn * 0.55, 0.20, -0.85), 0.85),
                ((sgn * 0.52, -0.35, -0.90), 0.65),
                ((sgn * 0.42, -0.95, -0.70), 0.45),
            ):
                p0 = A.p_head + Vector((ox, oy, oz))
                add_tube(bm_he, [p0, p0 + j_dir * slen], 0.16, 0.022, n_sides=6, segs=2, smooth=False,
                         col_layer=col_l, rough_layer=rgh_l, col=col_spk, rough=ROUGH_BODY, tag_layer=tag_l, tag=reg_tag(4, 0.75))
        chin_p0 = A.p_head + Vector((0.0, -1.90, -0.50))
        chin_dir = Vector((0.0, 0.35, -0.94)).normalized()
        add_tube(bm_he, [chin_p0, chin_p0 + chin_dir * 0.45], 0.16, 0.024, n_sides=6, segs=2, smooth=False,
                 col_layer=col_l, rough_layer=rgh_l, col=col_spk, rough=ROUGH_BODY, tag_layer=tag_l, tag=reg_tag(4, 0.75))

        # Automated muzzle depth check (Review 2 Change 2 accept: muzzle depth at y=-1.76 >= 72% of depth at eyes!)
        eye_zs = [v.co.z for v in skull_obj.data.vertices if abs((v.co.y - A.p_head.y) + 0.75) < 0.22]
        muz_zs = [v.co.z for v in skull_obj.data.vertices if abs((v.co.y - A.p_head.y) + 1.76) < 0.22]
        if eye_zs and muz_zs:
            d_eye = max(eye_zs) - min(eye_zs)
            d_muz = max(muz_zs) - min(muz_zs)
            print(f"      [HEAD_CHECK] {cfg['asset_name']} | eye_depth={d_eye:.2f} | muzzle_depth(-1.76)={d_muz:.2f} | ratio={100.0*d_muz/max(1e-4,d_eye):.1f}% (>=72%)")

    bmesh.ops.recalc_face_normals(bm_he, faces=bm_he.faces)
    he_mesh = bpy.data.meshes.new("DragonHornsEyes_Mesh")
    bm_he.to_mesh(he_mesh)
    bm_he.free()
    he_obj = bpy.data.objects.new("DragonHornsEyes", he_mesh)
    bpy.context.collection.objects.link(he_obj)
    return skull_obj, he_obj


# ---------------------------------------------------------------------------
# 3. Review 1 Item 2: Broad Sunk Chest V-Column (1.0 jaw -> 2.9 breast -> 1.6 between forelegs, 0.06 groove on middle 80%!)
# ---------------------------------------------------------------------------
def build_sunk_chest_v_column(A: DragonAnatomyV2, body_ref):
    H = A.H
    cols = A.cfg["colors"]
    col_chest = hex_col(cols["chest"])
    col_ch_groove = hex_col(cols["chest_groove"])

    deps = bpy.context.evaluated_depsgraph_get()
    bvh = BVHTree.FromObject(body_ref, deps)

    bm = bmesh.new()
    col_l, rgh_l, tag_l = new_float_layers(bm)

    sb_w = 0.5 + 0.5 * A.slim_b
    throat_chest_ctrl = [
        A.p_jaw + Vector((0, -0.58, -0.56)),
        A.p_neck_top + Vector((0, -0.82, -0.15)),
        A.p_neck_mid + Vector((0, -1.16, -0.05)),
        A.p_neck_base + Vector((0, -1.30, -0.25)),
        Vector((0.0, -4.70 - 0.18 * (A.slim_b - 1.0), 4.55)),
        Vector((0.0, -4.05 - 0.12 * (A.slim_b - 1.0), 3.05)),
        Vector((0.0, -2.50, 2.75)),
    ]
    raw_chain = sample_chain(throat_chest_ctrl, 8)
    cum = [0.0]
    for i in range(1, len(raw_chain)):
        cum.append(cum[-1] + (raw_chain[i][1] - raw_chain[i - 1][1]).length)
    total_arc = cum[-1]

    def sample_by_arc(s_dist: float):
        for i in range(len(cum) - 1):
            if cum[i] <= s_dist <= cum[i + 1]:
                f = (s_dist - cum[i]) / max(1e-5, cum[i + 1] - cum[i])
                return raw_chain[i][1].lerp(raw_chain[i + 1][1], f)
        return raw_chain[-1][1]

    n_chest = 11
    spacing = total_arc / float(n_chest)
    plate_h_base = spacing * 1.25
    n_cols = 10   # 10 cols -> ci=1..9 is EXACT middle 80% of each plate (u in [-0.80, +0.80])!
    lower_edge_lines = []   # Stores exact middle-80% 3D (pts, down_dir) of every V-plate's lower lip for 0.06-stud grooves!

    for idx in range(n_chest):
        u_ch = idx / float(n_chest - 1)
        s0 = (idx + 0.42) * spacing
        p_approx = sample_by_arc(min(total_arc, s0))
        p_prev = sample_by_arc(max(0.0, s0 - 0.35))
        p_next = sample_by_arc(min(total_arc, s0 + 0.35))
        down_d = (p_next - p_prev).normalized()
        n_hint = Vector((0.0, -0.88 * (1.0 - u_ch) - 0.14 * u_ch, -0.20 * (1.0 - u_ch) - 0.94 * u_ch)).normalized()

        # Review 1 Item 2 EXACT wrapped width: 1.0 at jaw -> 2.9 at breast (u~0.68) -> 1.6 between forelegs (45-55% front breast width!)
        if u_ch <= 0.68:
            t_w = u_ch / 0.68
            t_s = t_w * t_w * (3.0 - 2.0 * t_w)
            w_base = 1.00 + 1.90 * t_s
            r_wrap_base = 0.88 + 1.08 * t_s
        else:
            t_w = (u_ch - 0.68) / 0.32
            t_s = t_w * t_w * (3.0 - 2.0 * t_w)
            w_base = 2.90 - 1.30 * t_s
            r_wrap_base = 1.96 - 0.60 * t_s
        width = w_base * sb_w
        wrap_r = r_wrap_base * sb_w
        height = plate_h_base * (0.92 + 0.18 * math.sin(u_ch * math.pi * 0.85))

        loc0, nrm0, _, _ = bvh.find_nearest(p_approx)
        c_pos = loc0 if loc0 is not None else p_approx
        n = (nrm0.normalized() * 0.65 + n_hint * 0.35).normalized() if loc0 is not None else n_hint
        d = down_d - n * down_d.dot(n)
        d = d.normalized() if d.length > 1e-4 else Vector((0, 0, -1))
        r = d.cross(n).normalized()

        hw, hh = width * 0.5, height * 0.5
        top_f, mid_f, bot_f, top_b, bot_b = [], [], [], [], []
        bot_pts_mid80 = []

        for ci in range(n_cols + 1):
            u = -1.0 + 2.0 * (ci / float(n_cols))
            au = abs(u)
            ang = (u * hw) / max(0.45, wrap_r)
            sx = wrap_r * math.sin(ang)
            sn = -wrap_r * (1.0 - math.cos(ang))

            y_top = -hh * (0.95 - 0.28 * (1.0 - au))
            y_bot = hh * (0.26 + 0.78 * (1.0 - au))
            y_mid = 0.5 * (y_top + y_bot)

            p_top_nom = c_pos + r * sx + n * sn + d * y_top
            p_mid_nom = c_pos + r * sx + n * sn + d * y_mid
            p_bot_nom = c_pos + r * sx + n * sn + d * y_bot
            lt, nt, _, _ = bvh.find_nearest(p_top_nom)
            lm, nm, _, _ = bvh.find_nearest(p_mid_nom)
            lb, nb, _, _ = bvh.find_nearest(p_bot_nom)
            if lt is None:
                lt, nt = p_top_nom, n
            if lm is None:
                lm, nm = p_mid_nom, n
            if lb is None:
                lb, nb = p_bot_nom, n
            nt = (nt.normalized() * 0.75 + n * 0.25).normalized()
            nm = (nm.normalized() * 0.75 + n * 0.25).normalized()
            nb = (nb.normalized() * 0.75 + n * 0.25).normalized()

            side_taper = max(0.0, 1.0 - (au ** 2.6))
            # Tuck outer 10% bevel cleanly -0.045 inside the body mesh so ZERO grazing coplanar sawtooth edges appear!
            tuck_edge = -0.045 * max(0.0, (au - 0.82) / 0.18) ** 1.4
            # Review 2 Change 3 EXACT across breast (0.22 bot, 0.11 mid, 0.01 top + 0.08 centre keel),
            # gently tapered on narrow upper throat (u_ch < 0.40) so side throat profile stays sleek instead of shark-toothed!
            thr_scale = 0.58 + 0.42 * min(1.0, u_ch / 0.40)
            keel_add = (0.08 * thr_scale) * (max(0.0, 1.0 - au / 0.30) ** 1.4)
            proud_bot = (0.22 * thr_scale + keel_add) * side_taper + tuck_edge
            proud_mid = (0.11 * thr_scale + keel_add * 0.60) * side_taper + tuck_edge
            proud_top = (0.01 + keel_add * 0.20) * side_taper + tuck_edge

            pb_front = lb + nb * proud_bot
            if au <= 0.801:
                bot_pts_mid80.append(pb_front.copy())

            top_f.append(bm.verts.new(lt + nt * proud_top))
            mid_f.append(bm.verts.new(lm + nm * proud_mid))
            top_b.append(bm.verts.new(lt - nt * 0.06))
            bot_f.append(bm.verts.new(pb_front))
            bot_b.append(bm.verts.new(lb - nb * 0.05))

        lower_edge_lines.append((bot_pts_mid80, d.copy()))

        # Review 2 Change 3: shade each plate top row 72% brightness -> mid 88% -> bottom row 100% (groove colour on lip faces only!)
        col_top = (col_chest[0] * 0.72, col_chest[1] * 0.72, col_chest[2] * 0.72, 1.0)
        col_mid = (col_chest[0] * 0.88, col_chest[1] * 0.88, col_chest[2] * 0.88, 1.0)
        col_bot = col_chest

        for ci in range(n_cols):
            f_up = bm.faces.new((top_f[ci], mid_f[ci], mid_f[ci + 1], top_f[ci + 1]))
            f_dn = bm.faces.new((mid_f[ci], bot_f[ci], bot_f[ci + 1], mid_f[ci + 1]))
            f_up.smooth = True
            f_dn.smooth = True
            f_up.material_index = 0
            f_dn.material_index = 0
            for lp, cv in zip(f_up.loops, (col_top, col_mid, col_mid, col_top)):
                lp[col_l] = cv
                lp[rgh_l] = ROUGH_BODY
                lp[tag_l] = reg_tag(1, 1.0)
            for lp, cv in zip(f_dn.loops, (col_mid, col_bot, col_bot, col_mid)):
                lp[col_l] = cv
                lp[rgh_l] = ROUGH_BODY
                lp[tag_l] = reg_tag(1, 1.0)

            # Groove colour strictly on real 3D recessed lip/underside faces ONLY (zero painted teeth!)
            f_lip = bm.faces.new((bot_f[ci], bot_b[ci], bot_b[ci + 1], bot_f[ci + 1]))
            f_lip.smooth = False
            f_lip.material_index = 0
            paint_faces([f_lip], col_l, rgh_l, col_ch_groove, ROUGH_BODY, tag_l, reg_tag(1, 1.0))

            f_und = bm.faces.new((bot_b[ci], top_b[ci], top_b[ci + 1], bot_b[ci + 1]))
            f_und.smooth = False
            f_und.material_index = 0
            paint_faces([f_und], col_l, rgh_l, col_ch_groove, ROUGH_BODY, tag_l, reg_tag(1, 1.0))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mdata = bpy.data.meshes.new("DragonChestVPlates_Mesh")
    bm.to_mesh(mdata)
    bm.free()
    obj = bpy.data.objects.new("DragonChestVPlates", mdata)
    bpy.context.collection.objects.link(obj)
    return obj, lower_edge_lines


# ---------------------------------------------------------------------------
# 4. Review 1 Item 3: Raycast-Seated Sculpted Saddle (seat=hit+0.30, lips=hit+0.90, skirt 0.08 proud of flank!)
# ---------------------------------------------------------------------------
def build_sculpted_smooth_saddle(A: DragonAnatomyV2, body_ref):
    cols = A.cfg["colors"]
    col_seat = hex_col(cols["saddle_seat"])
    col_lip = hex_col(cols["saddle_lip"])
    col_crevice = hex_col(cols["groove"])

    deps = bpy.context.evaluated_depsgraph_get()
    bvh = BVHTree.FromObject(body_ref, deps)

    bm = bmesh.new()
    col_l, rgh_l, tag_l = new_float_layers(bm)

    n_len = 14
    n_arc = 10
    y_start = -2.60
    y_end = 0.25
    sb_w = 0.5 + 0.5 * A.slim_b

    # Raycast straight down onto final decimated body centerline at each station!
    ys = [y_start + (y_end - y_start) * (i / float(n_len)) for i in range(n_len + 1)]
    z_hits = []
    for y in ys:
        hit_loc, _, _, _ = bvh.ray_cast(Vector((0.0, y, 12.0)), Vector((0.0, 0.0, -1.0)), 12.0)
        z_hits.append(hit_loc.z if hit_loc is not None else 6.45)
    # Gentle 1-pass filter on dorsal hit height so decimated facets stay silky smooth
    z_smooth = [z_hits[0]] + [0.25 * z_hits[k - 1] + 0.50 * z_hits[k] + 0.25 * z_hits[k + 1] for k in range(1, len(z_hits) - 1)] + [z_hits[-1]]

    grid_top, grid_bot = [], []
    for i in range(n_len + 1):
        u = i / float(n_len)
        y = ys[i]
        zh = z_smooth[i]
        # Exact Review 1 Item 3 heights: seat = hit + 0.30, smooth rolled front & rear lips = hit + 0.90!
        lip_f = math.exp(-((u - 0.16) / 0.21) ** 2)
        lip_r = math.exp(-((u - 0.84) / 0.21) ** 2)
        lip_fac = max(lip_f, lip_r) * (math.sin(u * math.pi) ** 0.35)
        z_spine_top = zh + 0.30 + 0.60 * lip_fac

        end_taper = math.sin(u * math.pi) ** 0.36
        half_w = (1.12 + 0.58 * math.sin(u * math.pi)) * (0.62 + 0.38 * end_taper) * sb_w

        row_t, row_b = [], []
        for j in range(n_arc + 1):
            v = -1.0 + 2.0 * (j / float(n_arc))
            av = abs(v)
            x = v * half_w

            # Query actual flank surface underneath skirt via BVH so skirt edges hug cleanly 0.08 proud of the flank!
            p_probe = Vector((x, y, zh - 0.90 * (av ** 1.65)))
            loc_s, nrm_s, _, _ = bvh.find_nearest(p_probe)
            if loc_s is None:
                loc_s = p_probe
                nrm_s = Vector((0.65 * v, 0.0, 0.75)).normalized()
            else:
                nrm_s = nrm_s.normalized()

            # Spine center sits at z_spine_top (hit+0.30 seat / hit+0.90 lips), smoothly blending out to loc_s + nrm_s*0.08 at skirt edge!
            p_raised = Vector((x, y, z_spine_top - 0.85 * (av ** 2.0) + 0.08 * math.sin(av * math.pi)))
            p_skirt = loc_s + nrm_s * 0.08
            blend_sk = av ** 1.55
            pt = p_raised.lerp(p_skirt, blend_sk)
            # Keep seat & raised front/rear lips standing clearly above body in both side and hero views!
            pt.z = max(pt.z, loc_s.z + 0.08 + (1.0 - blend_sk) * (0.22 + 0.60 * lip_fac))

            pb = loc_s - nrm_s * 0.14
            row_t.append(bm.verts.new(pt))
            row_b.append(bm.verts.new(pb))
        grid_top.append(row_t)
        grid_bot.append(row_b)

    for i in range(n_len):
        u_m = (i + 0.5) / float(n_len)
        is_lip = (u_m < 0.22 or u_m > 0.78)
        for j in range(n_arc):
            v_m = abs(-1.0 + 2.0 * ((j + 0.5) / float(n_arc)))
            c_top = col_lip if is_lip else lerp_col(col_seat, col_crevice, v_m * 0.18)
            ft = bm.faces.new((grid_top[i][j], grid_top[i][j + 1], grid_top[i + 1][j + 1], grid_top[i + 1][j]))
            ft.smooth = True
            ft.material_index = 0
            paint_faces([ft], col_l, rgh_l, c_top, ROUGH_BODY, tag_l, reg_tag(2, 0.80))

            fb = bm.faces.new((grid_bot[i][j + 1], grid_bot[i][j], grid_bot[i + 1][j], grid_bot[i + 1][j + 1]))
            fb.smooth = True
            fb.material_index = 0
            paint_faces([fb], col_l, rgh_l, col_crevice, ROUGH_BODY, tag_l, reg_tag(2, 1.0))

    for j in range(n_arc):
        ff = bm.faces.new((grid_top[0][j + 1], grid_top[0][j], grid_bot[0][j], grid_bot[0][j + 1]))
        fr = bm.faces.new((grid_top[-1][j], grid_top[-1][j + 1], grid_bot[-1][j + 1], grid_bot[-1][j]))
        for f in (ff, fr):
            f.smooth = True
            f.material_index = 0
            paint_faces([f], col_l, rgh_l, col_lip, ROUGH_BODY, tag_l, reg_tag(2, 0.85))
    for i in range(n_len):
        fl = bm.faces.new((grid_top[i][0], grid_top[i + 1][0], grid_bot[i + 1][0], grid_bot[i][0]))
        fr = bm.faces.new((grid_top[i + 1][-1], grid_top[i][-1], grid_bot[i][-1], grid_bot[i + 1][-1]))
        for f in (fl, fr):
            f.smooth = True
            f.material_index = 0
            paint_faces([f], col_l, rgh_l, col_seat, ROUGH_BODY, tag_l, reg_tag(2, 0.90))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mdata = bpy.data.meshes.new("DragonSaddle_Mesh")
    bm.to_mesh(mdata)
    bm.free()
    obj = bpy.data.objects.new("DragonSaddle", mdata)
    bpy.context.collection.objects.link(obj)
    return obj


# ---------------------------------------------------------------------------
# 5. Approved Smooth Wings (Dedicated 1024px Atlas!) & Variant-Distinct Tail Tips / Claws!
# ---------------------------------------------------------------------------
def add_smooth_concave_wing_sheet(bm, curves, sgn: float, col_layer, rough_layer, col_mem, col_edge, sag_ratio=0.18, arc_segs=12, radial_rows=8, camber=0.38):
    def interp(crv, t):
        f = t * (len(crv) - 1)
        i0 = min(len(crv) - 2, int(f))
        return crv[i0].lerp(crv[i0 + 1], f - i0)

    n_spans = len(curves) - 1
    total_cols = n_spans * arc_segs
    thick_root = 0.068
    thick_edge = 0.036

    p_a0, p_a1, p_b1 = curves[0][0], curves[0][-1], curves[-1][-1]
    sheet_n = (p_a1 - p_a0).cross(p_b1 - p_a0)
    if sheet_n.length < 1e-4:
        sheet_n = Vector((0, -1, 0.5))
    sheet_n.normalize()
    if sheet_n.z < 0:
        sheet_n = -sheet_n

    top_grid, bot_grid, sh_grid = [], [], []
    for ri in range(radial_rows + 1):
        u = ri / float(radial_rows)
        t_row, b_row, s_row = [], [], []
        th = thick_root * (1.0 - u) + thick_edge * u
        for si in range(n_spans):
            crv_a = curves[si]
            crv_b = curves[si + 1]
            c_start = 0 if si == 0 else 1
            for ci in range(c_start, arc_segs + 1):
                v = ci / float(arc_segs)
                arc_curve = math.sin(v * math.pi)
                chord_len = (crv_b[-1] - crv_a[-1]).length
                avg_span_len = 0.5 * ((crv_a[-1] - crv_a[0]).length + (crv_b[-1] - crv_b[0]).length)
                # Ensure every scalloped bay (>=0.20 sag) dips >=15% of claw-to-claw distance even in side-view projection (keep Red 0.18 identical!)
                base_pull = (sag_ratio * chord_len) / max(1.0, avg_span_len)
                if sag_ratio >= 0.20 and si < n_spans - 1:
                    base_pull = max(base_pull, sag_ratio * 1.32)
                pull_frac = min(0.46, base_pull)
                u_eff = u * (1.0 - pull_frac * (arc_curve ** 0.90) * (u ** 1.35))

                p = interp(crv_a, u_eff).lerp(interp(crv_b, u_eff), v)
                p = p + sheet_n * (camber * math.sin(u * math.pi) * arc_curve)

                bone_prox = arc_curve ** 0.35
                sh = 0.25 + 0.75 * bone_prox * (1.0 - 0.16 * (u ** 2.0))
                s_row.append(sh)

                t_row.append(bm.verts.new(p + sheet_n * (th * 0.5)))
                b_row.append(bm.verts.new(p - sheet_n * (th * 0.5)))
        top_grid.append(t_row)
        bot_grid.append(b_row)
        sh_grid.append(s_row)

    for ri in range(radial_rows):
        for ci in range(total_cols):
            qt = (top_grid[ri][ci], top_grid[ri + 1][ci], top_grid[ri + 1][ci + 1], top_grid[ri][ci + 1])
            qb = (bot_grid[ri][ci + 1], bot_grid[ri + 1][ci + 1], bot_grid[ri + 1][ci], bot_grid[ri][ci])
            st = (sh_grid[ri][ci], sh_grid[ri + 1][ci], sh_grid[ri + 1][ci + 1], sh_grid[ri][ci + 1])
            sb = (sh_grid[ri][ci + 1], sh_grid[ri + 1][ci + 1], sh_grid[ri + 1][ci], sh_grid[ri][ci])
            if sgn < 0:
                qt, st = tuple(reversed(qt)), tuple(reversed(st))
                qb, sb = tuple(reversed(qb)), tuple(reversed(sb))
            for q, svals in ((qt, st), (qb, sb)):
                f = bm.faces.new(q)
                f.smooth = True
                f.material_index = 1
                for lp, sv in zip(f.loops, svals):
                    lp[col_layer] = lerp_col(col_edge, col_mem, sv)
                    lp[rough_layer] = ROUGH_MEMBRANE

    for ci in range(total_cols):
        qr = (top_grid[-1][ci], bot_grid[-1][ci], bot_grid[-1][ci + 1], top_grid[-1][ci + 1])
        if sgn < 0:
            qr = tuple(reversed(qr))
        fr = bm.faces.new(qr)
        fr.smooth = True
        fr.material_index = 1
        paint_faces([fr], col_layer, rough_layer, col_edge, ROUGH_MEMBRANE)

    # Review 2 Change 4: mark clean perimeter seams separating top sheet, bottom sheet, and trailing rim
    # so ANGLE_BASED unwrap produces flat fan islands with ZERO edge-on 3px ribbons or black UV gaps!
    for ci in range(total_cols):
        for g_row in (top_grid[-1], bot_grid[-1], top_grid[0], bot_grid[0]):
            e = bm.edges.get((g_row[ci], g_row[ci + 1]))
            if e is not None:
                e.seam = True
    for ri in range(radial_rows):
        for g_col in (0, total_cols):
            for grd in (top_grid, bot_grid):
                e = bm.edges.get((grd[ri][g_col], grd[ri + 1][g_col]))
                if e is not None:
                    e.seam = True


def build_approved_wings_only(A: DragonAnatomyV2):
    H = A.H
    cols = A.cfg["colors"]
    col_body = hex_col(cols["base"])
    col_mem = hex_col(cols["membrane"])
    col_edge = hex_col(cols["mem_edge"])
    col_claw = hex_col(cols["claw"])

    bm = bmesh.new()
    col_l = bm.loops.layers.float_color.new("ColBase")
    rgh_l = bm.loops.layers.float_color.new("ColRough")

    for sgn in (-1.0, 1.0):
        fn = (lambda v: v) if sgn > 0 else mirror_v
        w_wr = fn(A.w_wrist)

        # Wrist thumb claw (default ~1.56 tall; Black uses dramatic curved 1.6-long heavy war claw + secondary spur!)
        w_cl = A.cfg.get("wrist_claw_len", 1.0)
        if w_cl > 1.2:
            th_pts = [
                w_wr + Vector((0, 0, 0.20)),
                w_wr + Vector((sgn * 0.16, -0.34, 1.15)),
                w_wr + Vector((sgn * 0.52, -0.58, 2.08)),
            ]
            add_tube(bm, th_pts, 0.27, 0.026, n_sides=7, segs=3, smooth=True, mat_idx=1, col_layer=col_l, rough_layer=rgh_l, col=col_claw, rough=ROUGH_CLAW)
            # Secondary smaller wrist spur matching dragon_06_black_epic.png!
            th2_pts = [
                w_wr + Vector((sgn * 0.35, -0.05, 0.32)),
                w_wr + Vector((sgn * 0.65, -0.22, 1.12)),
            ]
            add_tube(bm, th2_pts, 0.17, 0.020, n_sides=6, segs=2, smooth=True, mat_idx=1, col_layer=col_l, rough_layer=rgh_l, col=col_claw, rough=ROUGH_CLAW)
        else:
            th_pts = [
                w_wr + Vector((0, 0, 0.22)),
                w_wr + Vector((sgn * 0.14, -0.26, 0.98)),
                w_wr + Vector((sgn * 0.48, -0.38, 1.56)),
            ]
            add_tube(bm, th_pts, 0.21, 0.024, n_sides=7, segs=3, smooth=True, mat_idx=1, col_layer=col_l, rough_layer=rgh_l, col=col_claw, rough=ROUGH_CLAW)

        fingers = [
            ([w_wr, fn(A.f1_mid), fn(A.f1_tip)], 0.044 * H, 0.012 * H, 0.98),
            ([w_wr, fn(A.f2_mid), fn(A.f2_tip)], 0.030 * H, 0.008 * H, 0.80),
            ([w_wr, fn(A.f3_mid), fn(A.f3_tip)], 0.028 * H, 0.008 * H, 0.68),
            ([w_wr, fn(A.f4_mid), fn(A.f4_tip)], 0.026 * H, 0.0075 * H, 0.56),
        ]
        f_curves = []
        for f_ctrl, r0, r1, claw_len in fingers:
            add_tube(bm, f_ctrl, r0, r1, n_sides=6, segs=6, smooth=True, mat_idx=1, col_layer=col_l, rough_layer=rgh_l, col=col_body, rough=ROUGH_BODY)
            crv = [p for _, p in sample_chain(f_ctrl, 6)]
            f_curves.append(crv)
            tip_dir = (crv[-1] - crv[-2]).normalized()
            c_mid = crv[-1] + tip_dir * (claw_len * 0.50) + Vector((0, 0, -0.14))
            c_end = c_mid + (tip_dir + Vector((0, 0, -0.58))).normalized() * (claw_len * 0.56)
            add_tube(bm, [crv[-1] - tip_dir * 0.14, c_mid, c_end], max(0.08, r1 * 1.45), 0.02, n_sides=6, segs=2, smooth=True, mat_idx=1,
                     col_layer=col_l, rough_layer=rgh_l, col=col_claw, rough=ROUGH_CLAW)

        sx = 0.5 + 0.5 * A.slim_b
        flank_crv = [p for _, p in sample_chain([
            fn(A.w_root + Vector((-sgn * 0.10, 0.15, -0.20))),
            fn(Vector((1.22 * sx, 0.55, 5.20))),
            fn(Vector((1.20 * sx, 2.50, 4.95))),
        ], 6)]

        add_smooth_concave_wing_sheet(
            bm, [f_curves[0], f_curves[1], f_curves[2], f_curves[3], flank_crv],
            sgn=sgn, col_layer=col_l, rough_layer=rgh_l, col_mem=col_mem, col_edge=col_edge,
            sag_ratio=A.w_sag, arc_segs=12, radial_rows=8, camber=0.38,
        )

    mdata = bpy.data.meshes.new("DragonWingsOnly_Mesh")
    bm.to_mesh(mdata)
    bm.free()
    obj = bpy.data.objects.new("DragonWingsOnly", mdata)
    bpy.context.collection.objects.link(obj)
    return obj


def build_claws_and_variant_tail_details(A: DragonAnatomyV2):
    H = A.H
    cols = A.cfg["colors"]
    col_body = hex_col(cols["base"])
    col_lip = hex_col(cols["lip"])
    col_spike = hex_col(cols["spike"])
    col_claw = hex_col(cols["claw"])
    tail_style = A.cfg["tail_style"]

    bm = bmesh.new()
    col_l, rgh_l, tag_l = new_float_layers(bm)

    for sgn in (-1.0, 1.0):
        fn = (lambda v: v) if sgn > 0 else mirror_v

        el_b = fn(A.fore_el + Vector((0.14, 0.50, -0.04)))
        el_t = el_b + Vector((sgn * 0.16, 0.88, 0.20))
        add_tube(bm, [el_b, el_t], 0.20, 0.022, n_sides=6, segs=2, smooth=True, col_layer=col_l, rough_layer=rgh_l, col=col_spike, rough=ROUGH_BODY, tag_layer=tag_l, tag=reg_tag(4, 0.7))

        f_paw = fn(Vector((A.fore_ft.x, A.fore_ft.y - 0.15, 0.44)))
        for ang_deg, tlen in ((-36.0, 0.96), (-12.0, 1.14), (14.0, 1.08), (42.0, 0.84)):
            ang = math.radians(ang_deg * sgn)
            d = Vector((math.sin(ang), -math.cos(ang), 0.0))
            cb = f_paw + d * (0.54 + tlen * 0.86) + Vector((0, 0, -0.04))
            cm = cb + d * 0.45 + Vector((0, 0, -0.06))
            ct = cm + d * 0.40 + Vector((0, 0, -0.28))
            ct.z = max(0.03, ct.z)
            add_tube(bm, [cb, cm, ct], 0.20, 0.022, n_sides=6, segs=2, smooth=True, col_layer=col_l, rough_layer=rgh_l, col=col_claw, rough=ROUGH_CLAW, tag_layer=tag_l, tag=reg_tag(4, 0.35))

        hk_b = fn(A.hind_hk + Vector((0.12, 0.44, -0.05)))
        hk_t = hk_b + Vector((sgn * 0.12, 0.82, 0.18))
        add_tube(bm, [hk_b, hk_t], 0.19, 0.022, n_sides=6, segs=2, smooth=True, col_layer=col_l, rough_layer=rgh_l, col=col_spike, rough=ROUGH_BODY, tag_layer=tag_l, tag=reg_tag(4, 0.7))

        h_paw = fn(Vector((A.hind_ft.x, A.hind_ft.y - 0.15, 0.44)))
        for ang_deg, tlen in ((-32.0, 0.94), (-6.0, 1.10), (18.0, 1.04), (44.0, 0.78)):
            ang = math.radians(ang_deg * sgn)
            d = Vector((math.sin(ang), -math.cos(ang), 0.0))
            cb = h_paw + d * (0.50 + tlen * 0.86) + Vector((0, 0, -0.04))
            cm = cb + d * 0.43 + Vector((0, 0, -0.06))
            ct = cm + d * 0.38 + Vector((0, 0, -0.26))
            ct.z = max(0.03, ct.z)
            add_tube(bm, [cb, cm, ct], 0.19, 0.022, n_sides=6, segs=2, smooth=True, col_layer=col_l, rough_layer=rgh_l, col=col_claw, rough=ROUGH_CLAW, tag_layer=tag_l, tag=reg_tag(4, 0.35))

    # Dorsal neck/back crystals (White, 0.9 tall) or back spikes (Black, 0.7 tall) — strictly clear of the rider saddle seat!
    dorsal_style = A.cfg.get("dorsal_style", None)
    if dorsal_style in ("crystals", "back_spikes"):
        d_h_base = 0.90 if dorsal_style == "crystals" else 0.72
        d_w_base = 0.26 if dorsal_style == "crystals" else 0.24
        d_sweep = 0.42 if dorsal_style == "crystals" else 0.78
        neck_sp_pts = [A.p_head + Vector((0, 0.42, 0.15)), A.p_neck_top, A.p_neck_mid, A.p_neck_base]
        ns_samps = sample_chain(neck_sp_pts, 3)
        for i in range(1, len(ns_samps) - 1):
            u, p = ns_samps[i]
            tan = (ns_samps[min(len(ns_samps) - 1, i + 1)][1] - ns_samps[max(0, i - 1)][1]).normalized()
            # Back/dorsal normal of neck points (+Y, +Z) perpendicular to downward neck tangent!
            right_n = Vector((-1, 0, 0))
            dors_n = tan.cross(right_n).normalized()
            if dors_n.y < 0:
                dors_n = -dors_n
            r_n = (0.78 + 0.55 * u) * (0.5 + 0.5 * A.slim_b)
            h_sp = d_h_base * (0.68 + 0.36 * math.sin(u * math.pi))
            add_dorsal_spike(bm, p + dors_n * (r_n * 0.88), -tan, dors_n, height=h_sp, length=0.68, width=d_w_base, sweep=d_sweep,
                             col_layer=col_l, rough_layer=rgh_l, col_rgba=col_spike, tag_layer=tag_l)
        # Rear back spikes/crystals behind saddle (y > 0.45 -> pelvis)
        back_sp_pts = [Vector((0.0, 0.55, 5.15)), Vector((0.0, 1.45, 5.10)), A.p_pelvis]
        bs_samps = sample_chain(back_sp_pts, 2)
        for i in range(len(bs_samps) - 1):
            u, p = bs_samps[i]
            r_b = (1.35 * A.slim_b)
            add_dorsal_spike(bm, p + Vector((0, 0, r_b * 0.88)), Vector((0, -1, 0)), Vector((0, 0, 1)),
                             height=d_h_base * 0.92, length=0.76, width=d_w_base * 1.05, sweep=d_sweep,
                             col_layer=col_l, rough_layer=rgh_l, col_rgba=col_spike, tag_layer=tag_l)

    # Dorsal tail ridge spines (sleeker on Green, tall crystal/back ridges on White & Black!)
    spike_pts = [A.p_pelvis, A.p_tail_1, A.p_tail_2, A.p_tail_3, A.p_tail_4, A.p_tail_tip]
    sp_samples = sample_chain(spike_pts, 3)
    nsp = len(sp_samples)
    h_mult = 0.78 if tail_style == "diamond_spade" else (1.28 if dorsal_style == "crystals" else (1.12 if dorsal_style == "back_spikes" else 1.0))
    for i in range(0, nsp - 1):
        u, p = sp_samples[i]
        tan = (sp_samples[min(nsp - 1, i + 1)][1] - sp_samples[max(0, i - 1)][1]).normalized()
        right, up, _ = ortho_frame(-tan)
        rad = 1.05 * ((1.0 - u) ** 1.05) + 0.16 * (u ** 1.05)
        h_sp = (0.66 * (1.0 - 0.48 * u) + 0.16) * h_mult
        l_sp = 0.76 * (1.0 - 0.40 * u)
        w_sp = 0.24 * (1.0 - 0.40 * u)
        add_dorsal_spike(bm, p + up * (rad * 0.84), -tan, up, height=h_sp, length=l_sp, width=w_sp, sweep=0.72, col_layer=col_l, rough_layer=rgh_l, col_rgba=col_spike, tag_layer=tag_l)

    t_dir = (A.p_tail_tip - A.p_tail_4).normalized()
    t_right = Vector((-1, 0, 0))
    t_up = t_right.cross(t_dir).normalized()

    if tail_style == "barbed_spear":
        # RED: Barbed spearhead (~0.32 H) with 2 pairs of swept hooks
        spear_len = 0.32 * H
        sp_ctrl = [
            A.p_tail_tip - t_dir * 0.22,
            A.p_tail_tip + t_dir * (spear_len * 0.52) + t_up * 0.16,
            A.p_tail_tip + t_dir * (spear_len * 1.05) + t_up * 0.38,
        ]
        add_tube(bm, sp_ctrl, 0.28, 0.03, n_sides=6, segs=3, smooth=False, col_layer=col_l, rough_layer=rgh_l, col=col_body, rough=ROUGH_BODY, tag_layer=tag_l, tag=reg_tag(4, 0.75))

        hook_pairs = [
            (0.16 * spear_len, 0.56 * spear_len, 0.56, 0.62),
            (0.54 * spear_len, 0.42 * spear_len, 0.50, 0.54),
        ]
        for off_l, h_len, side_sp, up_sp in hook_pairs:
            for sgn_h in (-1.0, 1.0):
                hb = A.p_tail_tip + t_dir * off_l
                hdir = (t_right * (sgn_h * side_sp) + t_up * up_sp - t_dir * 0.56).normalized()
                hm = hb + hdir * (h_len * 0.54)
                he = hm + (hdir - t_dir * 0.38).normalized() * (h_len * 0.54)
                add_tube(bm, [hb, hm, he], 0.18, 0.022, n_sides=5, segs=2, smooth=False, col_layer=col_l, rough_layer=rgh_l, col=col_lip, rough=ROUGH_BODY, tag_layer=tag_l, tag=reg_tag(4, 0.75))

    elif tail_style == "diamond_spade":
        # GREEN (`dragon_01_green_epic.png` + style-guide): Broad organic DIAMOND SPADE / LEAF FIN!
        # Crisp flat-faceted diamond leaf blade cleanly clear of wingtip in compare, side & 100px silhouette!
        spade_len = 0.42 * H
        n_sp = 10
        sp_rings = []
        for i in range(n_sp + 1):
            u = i / float(n_sp)
            if u < 0.32:
                w_prof = 0.20 + 0.80 * math.sin((u / 0.32) * math.pi * 0.5)
            else:
                w_prof = ((1.0 - (u - 0.32) / 0.68) ** 1.15)
            pos = A.p_tail_tip - t_dir * 0.25 + t_dir * (u * spade_len) + t_up * (0.26 * (u ** 1.6))
            rz = max(0.02, 0.76 * w_prof)
            rx = max(0.02, 0.44 * w_prof)
            sp_rings.append({"pos": pos, "tan": t_dir + t_up * (0.32 * u), "rx": rx, "rz": rz, "up": t_up, "keel": 0.16})
        add_loft(bm, sp_rings, n_sides=8, cap_start=True, cap_end=True, smooth=False,
                 col_layer=col_l, rough_layer=rgh_l, col=col_lip, rough=ROUGH_BODY, tag_layer=tag_l, tag=reg_tag(4, 0.75))

        rib_pts = [
            A.p_tail_tip - t_dir * 0.20,
            A.p_tail_tip + t_dir * (spade_len * 0.45) + t_up * 0.08,
            A.p_tail_tip + t_dir * (spade_len * 0.94) + t_up * 0.24,
        ]
        add_tube(bm, rib_pts, 0.22, 0.025, n_sides=6, segs=3, smooth=True, col_layer=col_l, rough_layer=rgh_l, col=col_body, rough=ROUGH_BODY, tag_layer=tag_l, tag=reg_tag(4, 0.70))

    elif tail_style == "rock_club":
        # BROWN (Review 1 Item 4 exact + dragon_02_brown_epic.png): Faceted organic ROCK CLUB ~1.8 studs across!
        club_len = 2.55
        n_cl = 9
        cl_rings = []
        for i in range(n_cl + 1):
            u = i / float(n_cl)
            # Bulbous armored rock mace: flares out to radius 0.90 (= 1.80 across!) around u=0.52..0.68 then tapers to blunt faceted tip!
            if u < 0.56:
                prof = 0.28 + 0.72 * (math.sin((u / 0.56) * math.pi * 0.5) ** 0.85)
            else:
                prof = max(0.14, ((1.0 - (u - 0.56) / 0.44) ** 0.72))
            step_bump = 1.0 + 0.10 * math.sin(u * math.pi * 6.0)
            pos = A.p_tail_tip - t_dir * 0.30 + t_dir * (u * club_len) + t_up * (0.22 * (u ** 1.4))
            rx = max(0.10, 0.90 * prof * step_bump)
            rz = max(0.10, 0.88 * prof * step_bump)
            cl_rings.append({"pos": pos, "tan": t_dir + t_up * (0.20 * u), "rx": rx, "rz": rz, "up": t_up, "keel": 0.14})
        add_loft(bm, cl_rings, n_sides=7, cap_start=True, cap_end=True, smooth=False,
                 col_layer=col_l, rough_layer=rgh_l, col=col_body, rough=ROUGH_BODY, tag_layer=tag_l, tag=reg_tag(4, 0.80))

        # 3 rings of bold chunky angular rock-armor osteoderms jutting off the club (matches dragon_02_brown_epic.png & 100px silhouette!)
        for u_ring, rad_off, l_rock, w_rock in ((0.28, 0.52, 0.68, 0.36), (0.52, 0.72, 0.82, 0.42), (0.74, 0.56, 0.74, 0.36)):
            c_pos = A.p_tail_tip - t_dir * 0.30 + t_dir * (u_ring * club_len) + t_up * (0.22 * (u_ring ** 1.4))
            for k_ang in range(5):
                ang = (2.0 * math.pi * k_ang / 5.0) + u_ring * 2.1
                r_dir = (t_right * math.cos(ang) + t_up * math.sin(ang)).normalized()
                p_b = c_pos + r_dir * (rad_off * 0.72)
                p_t = p_b + (r_dir * 0.65 + t_dir * 0.76).normalized() * l_rock
                add_tube(bm, [p_b, p_t], w_rock, w_rock * 0.32, n_sides=5, segs=1, smooth=False,
                         col_layer=col_l, rough_layer=rgh_l, col=col_lip, rough=ROUGH_BODY, tag_layer=tag_l, tag=reg_tag(4, 0.75))

    elif tail_style == "spined_vertical_fin":
        # NAVY (Review 2 override + dragon_04_dark_navy_blue_epic.png): ONE sleek swept spined vertical rudder fin, 2.0 tall!
        fin_len = 2.95
        col_mem = hex_col(cols["membrane"])
        # Sleek tapering tail tip spine curving gracefully forward-up along the C-curl
        sp_main = [
            A.p_tail_tip - t_dir * 0.45,
            A.p_tail_tip + t_dir * (fin_len * 0.48) + t_up * 0.20,
            A.p_tail_tip + t_dir * (fin_len * 1.02) + t_up * 0.48,
        ]
        add_tube(bm, sp_main, 0.22, 0.020, n_sides=6, segs=4, smooth=True,
                 col_layer=col_l, rough_layer=rgh_l, col=col_body, rough=ROUGH_BODY, tag_layer=tag_l, tag=reg_tag(4, 0.70))

        # Swept dorsal+ventral fin web built as a true curved shark-fin blade (tallest ~1.95 near u=0.35, sweeping into a long sharp point!)
        n_fn = 10
        f_rings = []
        for i in range(n_fn + 1):
            u = i / float(n_fn)
            # Asymmetric sleek fin profile: quick rise to tall crest at u=0.30, long tapered razor tail sweep to u=1.0!
            if u < 0.32:
                h_prof = math.sin((u / 0.32) * math.pi * 0.5)
            else:
                h_prof = ((1.0 - (u - 0.32) / 0.68) ** 1.15)
            # Center shifted upward along t_up so the taller fin sail rises ~1.5 above + ~0.5 below (=2.0 tall sleek sail!)
            pos = A.p_tail_tip - t_dir * 0.40 + t_dir * (u * fin_len) + t_up * (0.48 * h_prof + 0.32 * (u ** 1.3))
            rz = max(0.025, 0.98 * h_prof + 0.04)
            rx = max(0.020, 0.11 * (0.30 + 0.70 * h_prof))
            f_rings.append({"pos": pos, "tan": (t_dir + t_up * (0.28 * (0.5 - u))).normalized(), "rx": rx, "rz": rz, "up": t_up, "keel": 0.18})
        add_loft(bm, f_rings, n_sides=6, cap_start=True, cap_end=True, smooth=False,
                 col_layer=col_l, rough_layer=rgh_l, col=col_mem, rough=ROUGH_BODY, tag_layer=tag_l, tag=reg_tag(4, 0.68), mark_uv_seams=True)

        # 4 graceful curved fin-ray spines sweeping back along the dorsal sail & ventral edge (matching dragon_04_dark_navy_blue_epic.png!)
        for u_sp, up_sgn, sp_len, r0, ang_up in (
            (0.08, 1.0, 2.05, 0.13, 0.68),
            (0.28, 1.0, 2.25, 0.13, 0.52),
            (0.52, 1.0, 1.85, 0.11, 0.36),
            (0.22, -1.0, 1.55, 0.11, 0.48),
        ):
            sb = A.p_tail_tip - t_dir * 0.30 + t_dir * (u_sp * fin_len)
            d1 = (t_dir * 0.72 + t_up * (up_sgn * ang_up)).normalized()
            d2 = (t_dir * 0.90 + t_up * (up_sgn * ang_up * 0.45)).normalized()
            sm = sb + d1 * (sp_len * 0.52)
            se = sm + d2 * (sp_len * 0.50)
            add_tube(bm, [sb, sm, se], r0, 0.016, n_sides=6, segs=3, smooth=False,
                     col_layer=col_l, rough_layer=rgh_l, col=col_lip, rough=ROUGH_BODY, tag_layer=tag_l, tag=reg_tag(4, 0.65))

    elif tail_style == "crystal_fork":
        # WHITE (Review 1 table exact + dragon_05_white_blue_eyes_epic.png): two 2.2-stud faceted crescent crystal prongs, 40 deg apart!
        col_tip = hex_col(cols["horn_tip"])
        # Central faceted crystal collar at tail fork base
        base_c = A.p_tail_tip - t_dir * 0.25
        add_tube(bm, [base_c, base_c + t_dir * 0.60], 0.32, 0.22, n_sides=6, segs=2, smooth=False,
                 col_layer=col_l, rough_layer=rgh_l, col=col_body, rough=ROUGH_BODY, tag_layer=tag_l, tag=reg_tag(4, 0.55))

        # Two dramatic 2.2-stud faceted crystal prongs split ~40 deg apart in side silhouette, arcing gently like frost crescent blades!
        for sgn_f in (-1.0, 1.0):
            ang = math.radians(26.0 * sgn_f)
            d0 = (t_dir * math.cos(ang) + t_up * math.sin(ang) + t_right * (sgn_f * 0.12)).normalized()
            d1 = (t_dir * math.cos(ang * 0.68) + t_up * math.sin(ang * 0.68) + t_right * (sgn_f * 0.08)).normalized()
            p0 = A.p_tail_tip + t_dir * 0.15
            p1 = p0 + d0 * 1.12
            p2 = p1 + d1 * 1.15
            add_tube(bm, [p0, p1, p2], 0.29, 0.022, n_sides=6, segs=3, smooth=False, power=1.06,
                     col_layer=col_l, rough_layer=rgh_l, col=col_tip, rough=ROUGH_CLAW, tag_layer=tag_l, tag=reg_tag(4, 0.48))

        # Small central frost crystal barb nestled at the crotch of the fork
        add_tube(bm, [A.p_tail_tip + t_dir * 0.25, A.p_tail_tip + t_dir * 1.02], 0.17, 0.020, n_sides=5, segs=2, smooth=False,
                 col_layer=col_l, rough_layer=rgh_l, col=col_spike, rough=ROUGH_CLAW, tag_layer=tag_l, tag=reg_tag(4, 0.52))

    elif tail_style == "twin_bone_flange":
        # BLACK (Review 1 table exact + dragon_06_black_epic.png): SOLID fused organic blunt TWIN BONE FLANGES 1.8 x 1.2 x 0.35 (ZERO gap, NO metal axe!)
        col_flange = hex_col(cols.get("bone_flange", cols["horn_tip"]))
        # Heavy armored tail tip core spine
        add_tube(bm, [A.p_tail_tip - t_dir * 0.35, A.p_tail_tip + t_dir * 1.92 + t_up * 0.12], 0.32, 0.055, n_sides=6, segs=3, smooth=False,
                 col_layer=col_l, rough_layer=rgh_l, col=col_body, rough=ROUGH_BODY, tag_layer=tag_l, tag=reg_tag(4, 0.75))

        # Upper & lower SOLID fused organic bone flanges (embedded directly into core spine with ZERO gap; 1.85 long, ~1.35 across, 0.35 thick!)
        for up_sgn in (-1.0, 1.0):
            fl_rings = []
            n_fl = 8
            for i in range(n_fl + 1):
                u = i / float(n_fl)
                arch = math.sin((u ** 0.82) * math.pi)
                # Center shifted only +0.34*arch while rz=0.40 -> inner face embeds -0.06 INSIDE the core spine (100% solid, zero hole!)
                pos = A.p_tail_tip - t_dir * 0.12 + t_dir * (u * 1.88) + t_up * (up_sgn * (0.04 + 0.34 * arch))
                lobe = 1.0 - 0.16 * math.exp(-((u - 0.56) / 0.15) ** 2)
                rx = max(0.035, 0.175 * (0.40 + 0.60 * arch))       # ~0.35 total thickness!
                rz = max(0.05, 0.40 * (0.28 + 0.72 * arch) * lobe)
                fl_rings.append({"pos": pos, "tan": (t_dir + t_up * (up_sgn * 0.24 * (0.5 - u))).normalized(), "rx": rx, "rz": rz, "up": t_up, "keel": 0.10})
            add_loft(bm, fl_rings, n_sides=6, cap_start=True, cap_end=True, smooth=False,
                     col_layer=col_l, rough_layer=rgh_l, col=col_flange, rough=ROUGH_HORN, tag_layer=tag_l, tag=reg_tag(4, 0.70), mark_uv_seams=True)

            # Blunt organic bone spur crest growing directly off the outer margin of each flange (matching dragon_06_black_epic.png!)
            sp_b = A.p_tail_tip + t_dir * 0.55 + t_up * (up_sgn * 0.38)
            sp_m = A.p_tail_tip + t_dir * 1.05 + t_up * (up_sgn * 0.78)
            sp_e = A.p_tail_tip + t_dir * 1.52 + t_up * (up_sgn * 0.68)
            add_tube(bm, [sp_b, sp_m, sp_e], 0.22, 0.055, n_sides=6, segs=3, smooth=False,
                     col_layer=col_l, rough_layer=rgh_l, col=col_flange, rough=ROUGH_HORN, tag_layer=tag_l, tag=reg_tag(4, 0.68))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mdata = bpy.data.meshes.new("DragonBodyDetails_Mesh")
    bm.to_mesh(mdata)
    bm.free()
    obj = bpy.data.objects.new("DragonBodyDetails", mdata)
    bpy.context.collection.objects.link(obj)
    return obj


# ---------------------------------------------------------------------------
# 6. T-030 REVIEW 1 ITEM 1 & ITEM 2: WHOLE-BODY ROUNDED-V SCALES WITH NOMINAL RADII
#    (ZERO melted/dripping scales on breast/shoulder, WHOLE-SCALE GROOVE SWITCHES,
#     0.06-stud middle-80% chest-plate groove lines, head-relative Z for all heights!)
# ---------------------------------------------------------------------------
def eval_rounded_v_scales_np(u_in: np.ndarray, v_in: np.ndarray, rand_amp: float = 0.05, cell_mask_fn=None):
    n = u_in.shape[0]
    row_base = np.floor(v_in).astype(np.int32)

    height = np.zeros(n, dtype=np.float32)
    lip_mask = np.zeros(n, dtype=np.float32)
    groove_mask = np.zeros(n, dtype=np.float32)
    rand_val = np.ones(n, dtype=np.float32)
    covered = np.zeros(n, dtype=bool)
    active_any = np.zeros(n, dtype=bool)

    for dr in (-1, 0, 1):
        r_id = row_base + dr
        shift = (r_id & 1).astype(np.float32) * 0.5   # 50% row offset
        u_sh = u_in + shift
        c_id = np.floor(u_sh).astype(np.int32)
        du = (u_sh - c_id.astype(np.float32)) - 0.5
        dv = (v_in - r_id.astype(np.float32)) * 0.65  # 35% overlap

        if cell_mask_fn is not None:
            u_ctr = (c_id.astype(np.float32) + 0.5) - shift
            v_ctr = r_id.astype(np.float32) + 0.5
            keep_cell = cell_mask_fn(u_ctr, v_ctr)
        else:
            keep_cell = None

        tip_lim = 1.0 - 0.58 * (np.abs(2.0 * du) ** 1.65)
        edge_d = tip_lim - dv

        # Bold crisp 12% dark groove under each overlapping lower lip so shoulder scales read at 300 px wide!
        in_groove = (edge_d <= 0.0) & (edge_d > -0.125) & (dv > 0.12)
        if keep_cell is not None:
            in_groove = in_groove & keep_cell
        groove_str = np.where(in_groove, np.clip(1.0 + edge_d / 0.125, 0.0, 1.0) ** 0.68, 0.0)
        groove_mask = np.where(~covered, np.maximum(groove_mask, groove_str), groove_mask)
        active_any = active_any | in_groove

        inside = (edge_d > 0.0) & (dv >= -0.02) & (~covered)
        if keep_cell is not None:
            inside = inside & keep_cell
        if np.any(inside):
            slope_h = np.clip(dv / np.maximum(0.20, tip_lim), 0.0, 1.0)
            bevel = np.clip(edge_d / 0.12, 0.0, 1.0) ** 0.65
            keel = 0.14 * (1.0 - np.abs(2.0 * du)) * slope_h
            h_cur = np.clip((0.18 + 0.76 * (slope_h ** 0.85) + keel) * bevel, 0.0, 1.0)

            # Crisp 16% lower lip highlight (#7E2826 on Red / ~1.4x base on all colors)
            lip_cur = np.where((edge_d > 0.01) & (edge_d < 0.175), np.sin(np.clip((edge_d - 0.01) / 0.165, 0.0, 1.0) * math.pi), 0.0)

            h_hash = ((r_id.astype(np.int64) * 73856093) ^ (c_id.astype(np.int64) * 19349663)) & 0xFFFF
            rv_cur = (1.0 - rand_amp) + (2.0 * rand_amp) * (h_hash.astype(np.float32) / 65535.0)

            height = np.where(inside, h_cur, height)
            lip_mask = np.where(inside, lip_cur, lip_mask)
            rand_val = np.where(inside, rv_cur, rand_val)
            covered = covered | inside
            active_any = active_any | inside

    height = np.clip(height - 0.25 * groove_mask, 0.0, 1.0)
    return height, lip_mask, groove_mask, rand_val, active_any


def project_polyline_np(pts: np.ndarray, poly: np.ndarray, poly_v: np.ndarray, poly_w: np.ndarray, poly_r: np.ndarray):
    n = pts.shape[0]
    m = poly.shape[0] - 1
    best_d2 = np.full(n, 1e9, dtype=np.float32)
    best_v = np.zeros(n, dtype=np.float32)
    best_w = np.full(n, 0.5, dtype=np.float32)
    best_r = np.full(n, 1.0, dtype=np.float32)
    best_p = np.zeros((n, 3), dtype=np.float32)
    best_tan = np.zeros((n, 3), dtype=np.float32)

    for i in range(m):
        a = poly[i]
        b = poly[i + 1]
        ab = b - a
        l2 = float(np.dot(ab, ab))
        if l2 < 1e-8:
            continue
        t = np.clip(np.sum((pts - a) * ab, axis=1) / l2, 0.0, 1.0)
        proj = a + t[:, None] * ab[None, :]
        diff = pts - proj
        d2 = np.sum(diff * diff, axis=1)
        better = d2 < best_d2
        if np.any(better):
            best_d2 = np.where(better, d2, best_d2)
            best_v = np.where(better, poly_v[i] * (1.0 - t) + poly_v[i + 1] * t, best_v)
            best_w = np.where(better, poly_w[i] * (1.0 - t) + poly_w[i + 1] * t, best_w)
            best_r = np.where(better, poly_r[i] * (1.0 - t) + poly_r[i + 1] * t, best_r)
            best_p = np.where(better[:, None], proj, best_p)
            tn = ab / math.sqrt(l2)
            best_tan = np.where(better[:, None], tn[None, :], best_tan)

    return np.sqrt(best_d2), best_v, best_w, best_r, best_p, best_tan


def build_integrated_polyline(ctrl_pts, size_rad_fn, segs=5):
    samps = sample_chain(ctrl_pts, segs)
    poly = np.array([[p.x, p.y, p.z] for _, p in samps], dtype=np.float32)
    ws = np.zeros(len(samps), dtype=np.float32)
    ls = np.zeros(len(samps), dtype=np.float32)
    rs = np.zeros(len(samps), dtype=np.float32)
    for i, (u, p) in enumerate(samps):
        w_s, l_s, r_s = size_rad_fn(u, p)
        ws[i] = w_s
        ls[i] = l_s
        rs[i] = r_s
    vs = np.zeros(len(samps), dtype=np.float32)
    for i in range(1, len(samps)):
        ds = float(np.linalg.norm(poly[i] - poly[i - 1]))
        l_mid = 0.5 * (ls[i - 1] + ls[i])
        vs[i] = vs[i - 1] + ds / max(0.08, 0.65 * l_mid)
    return poly, vs, ws, rs


def compute_whole_body_scale_maps(A: DragonAnatomyV2, chest_lower_edges, pos_img, nrm_img, base_img, tag_img, ao_img, tex_size=1024):
    cols = A.cfg["colors"]
    hs_x = 0.94 if A.slim_b < 1.0 else 1.0
    sx = 0.5 + 0.5 * A.slim_b

    pos_raw = np.array(pos_img.pixels[:], dtype=np.float32).reshape((-1, 4))
    nrm_raw = np.array(nrm_img.pixels[:], dtype=np.float32).reshape((-1, 4))
    base_raw = np.array(base_img.pixels[:], dtype=np.float32).reshape((-1, 4))
    tag_raw = np.array(tag_img.pixels[:], dtype=np.float32).reshape((-1, 4))
    ao_raw = np.array(ao_img.pixels[:], dtype=np.float32).reshape((-1, 4))

    pts = pos_raw[:, :3] * 50.0 - 25.0
    nrms = nrm_raw[:, :3] * 2.0 - 1.0
    nrms = nrms / np.maximum(1e-5, np.linalg.norm(nrms, axis=1, keepdims=True))

    valid = (pos_raw[:, 0] > 0.001) | (pos_raw[:, 1] > 0.001) | (pos_raw[:, 2] > 0.001)
    part_id = np.round(tag_raw[:, 0] * 10.0).astype(np.int32)
    ao_mult_tag = np.clip(tag_raw[:, 1], 0.0, 1.0)

    # --- 1. REVIEW 1 ITEM 1: INDEPENDENT NON-AVERAGED POLYLINES WITH NOMINAL RADII INTERPOLATED ALONG v! ---
    # 1a. TORSO + TAIL polyline: extends straight forward through breast so front breast NEVER clamps or shears!
    #     Nominal radius: breast 2.20 plateau -> gentle taper through waist/pelvis (1.70) -> tail (1.10 -> 0.30).
    torso_ctrl = [
        Vector((0.0, -5.40, 5.20)),
        Vector((0.0, -3.60, 5.10)),
        A.p_chest,
        A.p_waist,
        A.p_pelvis,
        A.p_tail_1,
        A.p_tail_2,
        A.p_tail_3,
        A.p_tail_4,
        A.p_tail_tip,
    ]
    def torso_size_rad(u, p: Vector):
        if p.y < 0.0:
            return 0.54, 0.70, 2.20 * sx   # Breast / front chest: CONSTANT nominal radius 2.2 -> ZERO shear/drips!
        elif p.y < 4.5:
            t = p.y / 4.5
            r_nom = (2.20 * (1.0 - t) + 1.55 * t) * sx
            return 0.54 - 0.04 * t, 0.70 - 0.05 * t, r_nom
        elif p.y < 11.0:
            t = (p.y - 4.5) / 6.5
            r_nom = (1.55 * (1.0 - t) + 0.72 * t) * sx
            return 0.50 - 0.04 * t, 0.65 - 0.05 * t, r_nom
        else:
            t = max(0.0, min(1.0, (p.y - 11.0) / 7.0))
            r_nom = (0.72 * (1.0 - t) + 0.28 * t) * sx
            return 0.46 - 0.14 * t, 0.60 - 0.18 * t, r_nom

    tr_poly, tr_v, tr_w, tr_r = build_integrated_polyline(torso_ctrl, torso_size_rad, segs=4)

    # 1b. NECK polyline: nominal radius 0.70 (upper neck) -> 0.90 (lower neck), exact Review 1 Item 1!
    neck_ctrl = [
        A.p_head + Vector((0.0, 0.25, 0.40)),
        A.p_neck_top,
        A.p_neck_mid,
        A.p_neck_base,
        A.p_neck_base + Vector((0.0, 0.60, -1.25)),
    ]
    def neck_size_rad(u, p: Vector):
        t = max(0.0, min(1.0, (u - 0.15) / 0.65))
        r_nom = (0.70 + 0.20 * t) * sx    # Exact 0.70 upper neck -> 0.90 lower neck!
        return 0.45 - 0.03 * t, 0.60 - 0.06 * t, r_nom

    nk_poly, nk_v, nk_w, nk_r = build_integrated_polyline(neck_ctrl, neck_size_rad, segs=4)
    # Find v coordinate at neck base for exact whole-scale groove cut between Neck and Breast!
    _, v_nk_base_arr, _, _, _, _ = project_polyline_np(
        np.array([[A.p_neck_base.x, A.p_neck_base.y, A.p_neck_base.z]], dtype=np.float32),
        nk_poly, nk_v, nk_w, nk_r,
    )
    v_nk_cut = float(v_nk_base_arr[0]) + 0.85

    # 1c. LEG polylines: exact Review 1 Item 1 nominal radius 1.30 (shoulder/thigh) -> 0.65 (lower leg)!
    def limb_size_rad(u, p: Vector):
        t = max(0.0, min(1.0, (u - 0.32) / 0.36))
        t = t * t * (3.0 - 2.0 * t)
        w_l = 0.80 * (1.0 - t) + 0.35 * t
        l_l = 1.00 * (1.0 - t) + 0.45 * t
        r_nom = (1.30 * (1.0 - t) + 0.65 * t) * (0.5 + 0.5 * A.slim_l)
        return w_l, l_l, r_nom

    leg_polylines = []
    for sgn in (1.0, -1.0):
        fn = (lambda v: v) if sgn > 0 else mirror_v
        # Gentle smooth curve through outer shoulder/hip dome so front deltoid NEVER sits outside a sharp bend!
        f_ctrl = [fn(A.fore_sh + Vector((-0.15, -0.25, 1.45))), fn(A.fore_sh + Vector((0.05, -0.05, 0.15))), fn(A.fore_el), fn(A.fore_wr), fn(A.fore_ft)]
        h_ctrl = [fn(A.hind_hp + Vector((-0.15, 0.15, 1.45))), fn(A.hind_hp + Vector((0.05, 0.0, 0.15))), fn(A.hind_kn), fn(A.hind_hk), fn(A.hind_ft)]
        leg_polylines.append(("F", sgn, *build_integrated_polyline(f_ctrl, limb_size_rad, segs=3)))
        leg_polylines.append(("H", sgn, *build_integrated_polyline(h_ctrl, limb_size_rad, segs=3)))

    # 1d. WING ARM polylines: exact Review 1 Item 1 nominal radius 0.50!
    arm_polylines = []
    for sgn in (1.0, -1.0):
        fn = (lambda v: v) if sgn > 0 else mirror_v
        a_ctrl = [fn(A.w_root - Vector((0.35, 0.0, 0.15))), fn(A.w_root), fn(A.w_elbow), fn(A.w_wrist)]
        arm_polylines.append((sgn, *build_integrated_polyline(a_ctrl, lambda u, p: (0.45, 0.58, 0.50), segs=3)))

    join_pts_list = []
    for sgn in (1.0, -1.0):
        fn = (lambda v: v) if sgn > 0 else mirror_v
        flank_join = [p for _, p in sample_chain([
            fn(A.w_root + Vector((-sgn * 0.10, 0.15, -0.20))),
            fn(Vector((1.22 * sx, 0.55, 5.20))),
            fn(Vector((1.20 * sx, 2.50, 4.95))),
        ], 6)]
        arm_join = [p for _, p in sample_chain([fn(A.w_root), fn(A.w_elbow), fn(A.w_wrist)], 5)]
        join_pts_list.extend(flank_join)
        join_pts_list.extend(arm_join)
    join_arr = np.array([[p.x, p.y, p.z] for p in join_pts_list], dtype=np.float32)

    scaly_mask = valid & (part_id == 0)
    idx = np.where(scaly_mask)[0]
    p_sc = pts[idx]
    n_sc = nrms[idx]

    # --- 1a. SEPARATE HEAD PIXELS vs BODY PIXELS (Head-relative Z so lowered/raised necks work identically!) ---
    is_head_sc = (p_sc[:, 2] > A.p_head.z - 1.27) & (p_sc[:, 1] < A.p_head.y + 0.90)
    body_sub = np.where(~is_head_sc)[0]
    head_sub = np.where(is_head_sc)[0]

    h_sc = np.zeros(p_sc.shape[0], dtype=np.float32)
    lip_sc = np.zeros(p_sc.shape[0], dtype=np.float32)
    grv_sc = np.zeros(p_sc.shape[0], dtype=np.float32)
    rval_sc = np.ones(p_sc.shape[0], dtype=np.float32)

    # --- 1b. EVALUATE BODY / NECK / LEGS / TAIL WITH STRICT NON-AVERAGED WHOLE-SCALE GROOVE SWITCHES! ---
    if len(body_sub) > 0:
        pb = p_sc[body_sub]

        # Layer 0 (Base): TORSO / BREAST / FLANK / TAIL (constant nominal radius 2.2 on breast -> zero shear!)
        _, v_tr, w_tr, r_tr, proj_tr, tan_tr = project_polyline_np(pb, tr_poly, tr_v, tr_w, tr_r)
        rel_tr = pb - proj_tr
        lx_tr = rel_tr[:, 0]
        up_tr = np.stack([np.zeros_like(tan_tr[:, 0]), -tan_tr[:, 2], tan_tr[:, 1]], axis=1)
        up_tr = up_tr / np.maximum(1e-5, np.linalg.norm(up_tr, axis=1, keepdims=True))
        lz_tr = np.sum(rel_tr * up_tr, axis=1)
        theta_tr = np.arctan2(lx_tr, lz_tr)
        u_tr = (theta_tr * r_tr) / np.maximum(0.15, w_tr)
        hb, lb, gb, rvb, _ = eval_rounded_v_scales_np(u_tr, v_tr, rand_amp=0.05)

        # Layer 1: NECK (nominal radius 0.70 -> 0.90; switches to breast cleanly on a complete rounded-V groove line!)
        cand_nk = (pb[:, 1] < -2.15 + A.cfg.get("head_y_offset", 0.0) * 0.35) & (pb[:, 2] > A.p_neck_base.z - 0.85)
        if np.any(cand_nk):
            p_nk = pb[cand_nk]
            d_nk, v_nk, w_nk, r_nk, proj_nk, tan_nk = project_polyline_np(p_nk, nk_poly, nk_v, nk_w, nk_r)
            rel_nk = p_nk - proj_nk
            lx_nk = rel_nk[:, 0]
            up_nk = np.stack([np.zeros_like(tan_nk[:, 0]), -tan_nk[:, 2], tan_nk[:, 1]], axis=1)
            up_nk = up_nk / np.maximum(1e-5, np.linalg.norm(up_nk, axis=1, keepdims=True))
            lz_nk = np.sum(rel_nk * up_nk, axis=1)
            theta_nk = np.arctan2(lx_nk, lz_nk)
            u_nk = (theta_nk * r_nk) / np.maximum(0.15, w_nk)
            hn, ln_, gn, rvn, act_nk = eval_rounded_v_scales_np(
                u_nk, v_nk, rand_amp=0.05,
                cell_mask_fn=lambda uc, vc: vc <= v_nk_cut,
            )
            use_nk = act_nk & (d_nk < 2.25 * sx)
            if np.any(use_nk):
                nk_idx = np.where(cand_nk)[0][use_nk]
                hb[nk_idx] = hn[use_nk]
                lb[nk_idx] = ln_[use_nk]
                gb[nk_idx] = gn[use_nk]
                rvb[nk_idx] = rvn[use_nk]

        # Layer 2: LEGS & SHOULDERS / THIGHS (nominal radius 1.30 -> 0.65; NO top-edge row cutoff so EVERY scale is overlapped from above!)
        for ltype, sgn, l_poly, l_v, l_w, l_r in leg_polylines:
            y_ok = ((pb[:, 1] < -0.35) & (pb[:, 1] > -4.55)) if ltype == "F" else ((pb[:, 1] > 0.35) & (pb[:, 1] < 4.35))
            cand_l = (pb[:, 0] * sgn > 0.45 * sx) & (pb[:, 2] < 6.05) & y_ok
            if not np.any(cand_l):
                continue
            p_l = pb[cand_l]
            d_l, v_l, w_l, r_l, proj_l, tan_l = project_polyline_np(p_l, l_poly, l_v, l_w, l_r)
            in_rad = d_l < np.where(p_l[:, 2] > 3.0, 2.25 * (0.5 + 0.5 * A.slim_l), 1.45 * (0.5 + 0.5 * A.slim_l))
            if not np.any(in_rad):
                continue
            rel_l = p_l - proj_l
            out_dir = np.array([sgn, 0.0, 0.0], dtype=np.float32)
            dot_ot = np.sum(tan_l * out_dir[None, :], axis=1, keepdims=True)
            e1 = out_dir[None, :] - dot_ot * tan_l
            e1 = e1 / np.maximum(1e-5, np.linalg.norm(e1, axis=1, keepdims=True))
            e2 = np.cross(tan_l, e1)
            c1 = np.sum(rel_l * e1, axis=1)
            c2 = np.sum(rel_l * e2, axis=1)
            th_l = np.arctan2(c2, c1)
            u_l = (th_l * r_l) / np.maximum(0.20, w_l)

            # Continuous lateral column mask (NO horizontal vc step!) -> ZERO horizontal line/triangles across front forelegs!
            def leg_cell_mask(uc, vc):
                return np.abs(uc) <= 2.85

            hl, ll, gl, rvl, act_l = eval_rounded_v_scales_np(u_l, v_l, rand_amp=0.05, cell_mask_fn=leg_cell_mask)
            # Smooth continuous leg mask: side of shoulder/thigh down to free leg, ZERO z=3.45 step!
            use_l = act_l & in_rad & (p_l[:, 0] * sgn > 0.72 * sx) & (p_l[:, 2] < 6.05)
            if np.any(use_l):
                lg_idx = np.where(cand_l)[0][use_l]
                hb[lg_idx] = hl[use_l]
                lb[lg_idx] = ll[use_l]
                gb[lg_idx] = gl[use_l]
                rvb[lg_idx] = rvl[use_l]

        # Layer 2b: Upper dorsal TORSO scales overlap cleanly DOWN over shoulder/hip top on complete rounded-V grooves (|theta_cell| <= 1.15 rad)!
        cand_dors = (pb[:, 2] > 4.95) & (pb[:, 1] > -4.35) & (pb[:, 1] < 4.35) & (np.abs(pb[:, 0]) > 0.45 * sx)
        if np.any(cand_dors):
            p_d = pb[cand_dors]
            _, v_d, w_d, r_d, proj_d, tan_d = project_polyline_np(p_d, tr_poly, tr_v, tr_w, tr_r)
            rel_d = p_d - proj_d
            lx_d = rel_d[:, 0]
            up_d = np.stack([np.zeros_like(tan_d[:, 0]), -tan_d[:, 2], tan_d[:, 1]], axis=1)
            up_d = up_d / np.maximum(1e-5, np.linalg.norm(up_d, axis=1, keepdims=True))
            lz_d = np.sum(rel_d * up_d, axis=1)
            th_d = np.arctan2(lx_d, lz_d)
            u_d = (th_d * r_d) / np.maximum(0.15, w_d)
            # Complete dorsal torso scales rolling down to 66 deg (1.15 rad) -> sits cleanly at shoulder/hip ridge, leaving full deltoid plates intact!
            w_over_r = w_d / np.maximum(0.20, r_d)
            hd, ld, gd, rvd, act_d = eval_rounded_v_scales_np(
                u_d, v_d, rand_amp=0.05,
                cell_mask_fn=lambda uc, vc: np.abs(uc * w_over_r) <= 1.15,
            )
            use_d = act_d & (p_d[:, 2] > 5.05)
            if np.any(use_d):
                dr_idx = np.where(cand_dors)[0][use_d]
                hb[dr_idx] = hd[use_d]
                lb[dr_idx] = ld[use_d]
                gb[dr_idx] = gd[use_d]
                rvb[dr_idx] = rvd[use_d]

        # Layer 3: WING ARMS (nominal radius 0.50; uninterrupted rows -> ZERO un-overlapped top roots!)
        for sgn, a_poly, a_v, a_w, a_r in arm_polylines:
            cand_a = (pb[:, 0] * sgn > 1.55 * sx) & (pb[:, 2] > 5.25)
            if not np.any(cand_a):
                continue
            p_a = pb[cand_a]
            d_a, v_a, w_a, r_a, proj_a, tan_a = project_polyline_np(p_a, a_poly, a_v, a_w, a_r)
            in_rad = d_a < 1.25
            if not np.any(in_rad):
                continue
            rel_a = p_a - proj_a
            fwd_ref = np.array([0.0, -1.0, 0.0], dtype=np.float32)
            dot_fa = np.sum(tan_a * fwd_ref[None, :], axis=1, keepdims=True)
            e1 = fwd_ref[None, :] - dot_fa * tan_a
            e1 = e1 / np.maximum(1e-5, np.linalg.norm(e1, axis=1, keepdims=True))
            e2 = np.cross(tan_a, e1)
            c1 = np.sum(rel_a * e1, axis=1)
            c2 = np.sum(rel_a * e2, axis=1)
            th_a = np.arctan2(c2, c1)
            u_a = (th_a * r_a) / np.maximum(0.25, w_a)
            ha, la, ga, rva, act_a = eval_rounded_v_scales_np(u_a, v_a, rand_amp=0.05)
            use_a = act_a & in_rad & (p_a[:, 0] * sgn > 1.75 * sx)
            if np.any(use_a):
                am_idx = np.where(cand_a)[0][use_a]
                hb[am_idx] = ha[use_a]
                lb[am_idx] = la[use_a]
                gb[am_idx] = ga[use_a]
                rvb[am_idx] = rva[use_a]

        # Fade smoothly over 0.50 studs next to wing membrane joins
        min_jd2 = np.full(pb.shape[0], 1e9, dtype=np.float32)
        for jp in join_arr:
            df = pb - jp[None, :]
            d2 = df[:, 0] * df[:, 0] + df[:, 1] * df[:, 1] + df[:, 2] * df[:, 2]
            min_jd2 = np.minimum(min_jd2, d2)
        dist_join = np.sqrt(min_jd2)
        near_join_zone = (pb[:, 1] > -1.75) & (pb[:, 1] < 3.10) & (pb[:, 2] > 4.20)
        jt = np.clip(dist_join / 0.50, 0.0, 1.0)
        fade_join = np.where(near_join_zone, jt * jt * (3.0 - 2.0 * jt), 1.0)

        h_sc[body_sub] = hb * fade_join
        lip_sc[body_sub] = lb * fade_join
        grv_sc[body_sub] = gb * fade_join
        rval_sc[body_sub] = rvb

    # --- 1c. REVIEW 3 ITEM 3: DEDICATED HEAD SCALE COORDINATES (0.45 x 0.60, +/-2% rand, 0.04 height, 0.25 clear zones!) ---
    if len(head_sub) > 0:
        ph = p_sc[head_sub]
        hx = ph[:, 0]
        hy = ph[:, 1] - A.p_head.y
        hz = ph[:, 2] - A.p_head.z

        # Dedicated head-local axis: v runs along head-local axis (nose -> occiput tailward!), nominal r_h along snout!
        w_face, l_face = 0.45, 0.60
        s_h = hy + 2.55
        v_h = s_h / (0.65 * l_face)
        th_h = np.arctan2(hx, hz)
        t_sn = np.clip((hy + 2.40) / 2.90, 0.0, 1.0)
        r_h_nom = 0.48 + 0.36 * t_sn
        u_h = (th_h * r_h_nom) / w_face

        # Exact +/-2% per-scale random value!
        hh, lh, gh, rvh, _ = eval_rounded_v_scales_np(u_h, v_h, rand_amp=0.02)

        # Exact 0.25-stud NO-SCALE clear zones around eyes, mouth groove, and nostrils!
        clear_fade = np.ones(ph.shape[0], dtype=np.float32)

        for sgn_e in (-1.0, 1.0):
            ec = np.array([sgn_e * 0.60 * hs_x, -0.75, 0.26], dtype=np.float32)
            de = np.linalg.norm(np.stack([hx - ec[0], hy - ec[1], hz - ec[2]], axis=1), axis=1)
            fe = np.clip((de - 0.36) / 0.16, 0.0, 1.0)
            clear_fade = np.minimum(clear_fade, fe * fe * (3.0 - 2.0 * fe))

        nostril_z_cl = 0.27 + (0.14 if A.cfg.get("heavy_head", False) else 0.0)
        for sgn_n in (-1.0, 1.0):
            nc = np.array([sgn_n * 0.28 * hs_x, -2.06, nostril_z_cl], dtype=np.float32)
            dn = np.linalg.norm(np.stack([hx - nc[0], hy - nc[1], hz - nc[2]], axis=1), axis=1)
            fn_ = np.clip((dn - 0.25) / 0.14, 0.0, 1.0)
            clear_fade = np.minimum(clear_fade, fn_ * fn_ * (3.0 - 2.0 * fn_))

        t_m = np.clip((hy + 2.42) / 2.47, 0.0, 1.0)
        z_bite = -0.095 - 0.145 * t_m + 0.04 * np.sin(t_m * math.pi)
        dz_m = np.abs(hz - z_bite)
        in_mouth_y = (hy < 0.10) & (hy > -2.50)
        fm = np.where(in_mouth_y, np.clip((dz_m - 0.25) / 0.14, 0.0, 1.0), 1.0)
        clear_fade = np.minimum(clear_fade, fm * fm * (3.0 - 2.0 * fm))

        # Exact 0.04-stud face scale height (0.04 / 0.07 = 0.5714 of body Bump distance 0.07!)
        h_sc[head_sub] = hh * (0.04 / 0.07) * clear_fade
        lip_sc[head_sub] = lh * clear_fade
        grv_sc[head_sub] = gh * clear_fade
        rval_sc[head_sub] = 1.0 + (rvh - 1.0) * clear_fade

    # --- 2. COMPOSE COLOR MAP + HEIGHT MAP ---
    c_body = hex_lin3(cols["base"])
    c_lip = hex_lin3(cols["lip"])
    c_groove = hex_lin3(cols["groove"])
    c_chest = hex_lin3(cols["chest"])
    c_ch_groove = hex_lin3(cols["chest_groove"])

    out_col = base_raw[:, :3].copy()
    out_h = np.full(pos_raw.shape[0], 0.5, dtype=np.float32)

    sc_col = c_body[None, :] * (1.0 - lip_sc[:, None]) + c_lip[None, :] * lip_sc[:, None]
    sc_col = sc_col * rval_sc[:, None]
    sc_col = sc_col * (1.0 - grv_sc[:, None]) + c_groove[None, :] * grv_sc[:, None]

    # Green variant: warm cream-tan underside stripe down the curled tail (matching dragon_01_green_epic.png!)
    if A.cfg.get("tail_belly_stripe", False):
        tail_under = (p_sc[:, 1] > 3.5) & (np.abs(p_sc[:, 0]) < 1.2) & (n_sc[:, 2] < -0.25)
        tu_fac = np.where(tail_under, np.clip((-n_sc[:, 2] - 0.25) / 0.45, 0.0, 1.0), 0.0)
        sc_col = sc_col * (1.0 - tu_fac[:, None]) + (c_chest[None, :] * (1.0 - 0.55 * grv_sc[:, None])) * tu_fac[:, None]

    out_col[idx] = sc_col
    out_h[idx] = h_sc

    # --- 3. REVIEW 2 CHANGE 3: Painted chest groove line REMOVED (real 0.22 overlap + 72%->100% shading + lip faces only!) ---

    # --- 4. CYCLES AO MULTIPLY (0.55 STRENGTH, DISTANCE 1.5 STUDS) + UNDERSIDE DEPTH ---
    ao_val = np.clip(ao_raw[:, 0], 0.0, 1.0)
    under_fac = np.clip((-nrms[:, 2] - 0.15) / 0.85, 0.0, 1.0)
    under_jaw = (pts[:, 2] > A.p_head.z - 1.85) & (pts[:, 2] < A.p_head.z - 0.25) & (pts[:, 1] < A.p_head.y + 0.55) & (nrms[:, 2] < -0.20)
    inner_leg = (pts[:, 2] < 4.5) & (np.abs(pts[:, 0]) < 1.95 * sx) & (pts[:, 0] * nrms[:, 0] < -0.25)
    under_boost = np.clip(0.30 * under_fac + np.where(under_jaw, 0.25, 0.0) + np.where(inner_leg, 0.22, 0.0), 0.0, 0.46)

    ao_factor = (1.0 - 0.55 * ao_mult_tag * (1.0 - ao_val)) * (1.0 - under_boost * ao_mult_tag)
    if A.cfg.get("cool_white_ao", False):
        # White Frostspire: keep shadows crisp cool frost-blue rather than muddy grey so white stays luminous & sculpted against sky!
        ao_factor = np.clip(ao_factor, 0.48, 1.0)
        shad = np.clip(1.0 - ao_factor, 0.0, 0.55)[:, None]
        cool_tint = np.array([0.80, 0.90, 1.06], dtype=np.float32)[None, :]
        out_col = np.where(valid[:, None], out_col * (ao_factor[:, None] * (1.0 - 0.62 * shad) + (ao_factor[:, None] * cool_tint) * (0.62 * shad)), 0.0)
    else:
        ao_factor = np.clip(ao_factor, 0.26, 1.0)
        out_col = np.where(valid[:, None], out_col * ao_factor[:, None], 0.0)

    col_rgba = np.ones((pos_raw.shape[0], 4), dtype=np.float32)
    col_rgba[:, :3] = np.clip(out_col, 0.0, 1.0)

    h_rgba = np.ones((pos_raw.shape[0], 4), dtype=np.float32)
    h_rgba[:, 0] = out_h
    h_rgba[:, 1] = out_h
    h_rgba[:, 2] = out_h

    return col_rgba, h_rgba


def bake_body_and_wings_atlases(A: DragonAnatomyV2, chest_lower_edges, body_obj, wings_obj, tex_dir: str, base_name: str, tex_size=1024):
    os.makedirs(tex_dir, exist_ok=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.use_denoising = False

    def bake_emit_to_img(obj, img_name: str, colorspace: str, build_nodes_fn, float_buf=True, samples=1, margin=8, hide_others=True):
        scene.cycles.samples = samples
        img = bpy.data.images.new(img_name, width=tex_size, height=tex_size, alpha=False, float_buffer=float_buf)
        img.colorspace_settings.name = colorspace

        mat = bpy.data.materials.new(f"TmpBake_{img_name}")
        nt = mat.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        emit = nt.nodes.new("ShaderNodeEmission")
        nt.links.new(emit.outputs["Emission"], out.inputs["Surface"])

        timg = nt.nodes.new("ShaderNodeTexImage")
        timg.image = img
        nt.nodes.active = timg

        build_nodes_fn(nt, emit)

        saved_mats = list(obj.data.materials)
        for i in range(len(obj.data.materials)):
            obj.data.materials[i] = mat

        other_hidden = []
        if hide_others:
            for o in bpy.data.objects:
                if o != obj and o.type == "MESH" and not o.hide_render:
                    o.hide_render = True
                    other_hidden.append(o)

        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj

        scene.render.bake.use_selected_to_active = False
        scene.render.bake.margin = margin
        scene.render.bake.use_clear = True
        bpy.ops.object.bake(type="EMIT")

        for o in other_hidden:
            o.hide_render = False
        for i, m in enumerate(saved_mats):
            obj.data.materials[i] = m
        bpy.data.materials.remove(mat)
        return img

    def pos_nodes(nt, emit):
        geo = nt.nodes.new("ShaderNodeNewGeometry")
        add = nt.nodes.new("ShaderNodeVectorMath")
        add.operation = "ADD"
        add.inputs[1].default_value = (25.0, 25.0, 25.0)
        scl = nt.nodes.new("ShaderNodeVectorMath")
        scl.operation = "SCALE"
        scl.inputs["Scale"].default_value = 0.02
        nt.links.new(geo.outputs["Position"], add.inputs[0])
        nt.links.new(add.outputs["Vector"], scl.inputs[0])
        nt.links.new(scl.outputs["Vector"], emit.inputs["Color"])

    def nrm_nodes(nt, emit):
        geo = nt.nodes.new("ShaderNodeNewGeometry")
        add = nt.nodes.new("ShaderNodeVectorMath")
        add.operation = "ADD"
        add.inputs[1].default_value = (1.0, 1.0, 1.0)
        scl = nt.nodes.new("ShaderNodeVectorMath")
        scl.operation = "SCALE"
        scl.inputs["Scale"].default_value = 0.5
        nt.links.new(geo.outputs["Normal"], add.inputs[0])
        nt.links.new(add.outputs["Vector"], scl.inputs[0])
        nt.links.new(scl.outputs["Vector"], emit.inputs["Color"])

    def attr_nodes(aname):
        def _fn(nt, emit):
            a = nt.nodes.new("ShaderNodeAttribute")
            a.attribute_name = aname
            nt.links.new(a.outputs["Color"], emit.inputs["Color"])
        return _fn

    def ao_nodes(nt, emit):
        ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
        ao.samples = 24
        ao.inputs["Distance"].default_value = 1.5
        nt.links.new(ao.outputs["AO"], emit.inputs["Color"])

    # Bake helper passes with margin=2 (< pack margin 3.6px -> ZERO cross-island bleed/blotches + >=32 px/stud Body density!)
    img_pos = bake_emit_to_img(body_obj, "TmpBodyPos", "Non-Color", pos_nodes, float_buf=True, samples=1, margin=2, hide_others=True)
    img_nrm_w = bake_emit_to_img(body_obj, "TmpBodyNrmW", "Non-Color", nrm_nodes, float_buf=True, samples=1, margin=2, hide_others=True)
    img_base_raw = bake_emit_to_img(body_obj, "TmpBodyBase", "Non-Color", attr_nodes("ColBase"), float_buf=True, samples=1, margin=2, hide_others=True)
    img_tag = bake_emit_to_img(body_obj, "TmpBodyTag", "Non-Color", attr_nodes("RegTag"), float_buf=True, samples=1, margin=2, hide_others=True)
    img_ao = bake_emit_to_img(body_obj, "TmpBodyAO", "Non-Color", ao_nodes, float_buf=True, samples=24, margin=2, hide_others=False)

    col_rgba, h_rgba = compute_whole_body_scale_maps(A, chest_lower_edges, img_pos, img_nrm_w, img_base_raw, img_tag, img_ao, tex_size=tex_size)

    body_albedo_path = os.path.join(tex_dir, f"{base_name}_body_albedo.png")
    col_srgb_rgba = np.ones_like(col_rgba)
    col_srgb_rgba[:, :3] = linear_to_srgb_np(col_rgba[:, :3])
    img_body_alb = bpy.data.images.new(os.path.basename(body_albedo_path), width=tex_size, height=tex_size, alpha=False, float_buffer=False)
    img_body_alb.colorspace_settings.name = "sRGB"
    img_body_alb.pixels[:] = col_srgb_rgba.flatten().tolist()
    img_body_alb.filepath_raw = body_albedo_path
    img_body_alb.file_format = "PNG"
    img_body_alb.save()
    bpy.data.images.remove(img_body_alb)
    img_body_alb = bpy.data.images.load(body_albedo_path)
    img_body_alb.colorspace_settings.name = "sRGB"

    img_height = bpy.data.images.new("TmpScaleHeight", width=tex_size, height=tex_size, alpha=False, float_buffer=True)
    img_height.colorspace_settings.name = "Non-Color"
    img_height.pixels[:] = h_rgba.flatten().tolist()
    img_height.pack()

    body_normal_path = os.path.join(tex_dir, f"{base_name}_body_normal.png")
    img_body_nrm = bpy.data.images.new(os.path.basename(body_normal_path), width=tex_size, height=tex_size, alpha=False)
    img_body_nrm.colorspace_settings.name = "Non-Color"

    mat_nb = bpy.data.materials.new("TmpNormalBumpBake")
    nt = mat_nb.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    th = nt.nodes.new("ShaderNodeTexImage")
    th.image = img_height
    th.interpolation = "Cubic"
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 1.0
    bump.inputs["Distance"].default_value = 0.07
    nt.links.new(th.outputs["Color"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    tn_tgt = nt.nodes.new("ShaderNodeTexImage")
    tn_tgt.image = img_body_nrm
    nt.nodes.active = tn_tgt

    saved_bm = list(body_obj.data.materials)
    for i in range(len(body_obj.data.materials)):
        body_obj.data.materials[i] = mat_nb

    wings_obj.hide_render = True
    bpy.ops.object.select_all(action="DESELECT")
    body_obj.select_set(True)
    bpy.context.view_layer.objects.active = body_obj
    scene.cycles.samples = 4
    scene.render.bake.use_selected_to_active = False
    scene.render.bake.margin = 2
    scene.render.bake.use_clear = True
    scene.render.bake.normal_space = "TANGENT"
    bpy.ops.object.bake(type="NORMAL")
    wings_obj.hide_render = False

    img_body_nrm.filepath_raw = body_normal_path
    img_body_nrm.file_format = "PNG"
    img_body_nrm.save()

    for i, m in enumerate(saved_bm):
        body_obj.data.materials[i] = m
    bpy.data.materials.remove(mat_nb)

    body_rough_path = os.path.join(tex_dir, f"{base_name}_body_roughness.png")
    img_body_rgh = bake_emit_to_img(body_obj, os.path.basename(body_rough_path), "Non-Color", attr_nodes("ColRough"), float_buf=False, samples=1, margin=2, hide_others=True)
    img_body_rgh.filepath_raw = body_rough_path
    img_body_rgh.file_format = "PNG"
    img_body_rgh.save()

    for ti in (img_pos, img_nrm_w, img_base_raw, img_tag, img_ao, img_height):
        bpy.data.images.remove(ti)

    wings_albedo_path = os.path.join(tex_dir, f"{base_name}_wings_albedo.png")
    img_wings_alb = bake_emit_to_img(wings_obj, os.path.basename(wings_albedo_path), "sRGB", attr_nodes("ColBase"), float_buf=False, samples=1, margin=5, hide_others=True)
    img_wings_alb.filepath_raw = wings_albedo_path
    img_wings_alb.file_format = "PNG"
    img_wings_alb.save()

    wings_rough_path = os.path.join(tex_dir, f"{base_name}_wings_roughness.png")
    img_wings_rgh = bake_emit_to_img(wings_obj, os.path.basename(wings_rough_path), "Non-Color", attr_nodes("ColRough"), float_buf=False, samples=1, margin=5, hide_others=True)
    img_wings_rgh.filepath_raw = wings_rough_path
    img_wings_rgh.file_format = "PNG"
    img_wings_rgh.save()

    # Final 3 clean PBR materials (consistent names so render_v2_compare normal toggle always works!)
    mat_body = bpy.data.materials.new("Mat_DragonV2_Body")
    nt = mat_body.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    n_alb = nt.nodes.new("ShaderNodeTexImage")
    n_alb.image = img_body_alb
    nt.links.new(n_alb.outputs["Color"], bsdf.inputs["Base Color"])

    n_rgh = nt.nodes.new("ShaderNodeTexImage")
    n_rgh.image = img_body_rgh
    nt.links.new(n_rgh.outputs["Color"], bsdf.inputs["Roughness"])

    n_nrm = nt.nodes.new("ShaderNodeTexImage")
    n_nrm.image = img_body_nrm
    n_nmap = nt.nodes.new("ShaderNodeNormalMap")
    n_nmap.name = "BodyScaleNormalMap"
    n_nmap.inputs["Strength"].default_value = 1.0
    nt.links.new(n_nrm.outputs["Color"], n_nmap.inputs["Color"])
    nt.links.new(n_nmap.outputs["Normal"], bsdf.inputs["Normal"])

    bsdf.inputs["Metallic"].default_value = 0.0
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.18
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.0

    mat_wings = bpy.data.materials.new("Mat_DragonV2_Wings")
    wnt = mat_wings.node_tree
    wnt.nodes.clear()
    wout = wnt.nodes.new("ShaderNodeOutputMaterial")
    wbsdf = wnt.nodes.new("ShaderNodeBsdfPrincipled")
    wnt.links.new(wbsdf.outputs["BSDF"], wout.inputs["Surface"])

    wn_alb = wnt.nodes.new("ShaderNodeTexImage")
    wn_alb.image = img_wings_alb
    wnt.links.new(wn_alb.outputs["Color"], wbsdf.inputs["Base Color"])

    wn_rgh = wnt.nodes.new("ShaderNodeTexImage")
    wn_rgh.image = img_wings_rgh
    wnt.links.new(wn_rgh.outputs["Color"], wbsdf.inputs["Roughness"])

    wbsdf.inputs["Metallic"].default_value = 0.0
    if "Specular IOR Level" in wbsdf.inputs:
        wbsdf.inputs["Specular IOR Level"].default_value = 0.16
    if "Coat Weight" in wbsdf.inputs:
        wbsdf.inputs["Coat Weight"].default_value = 0.0

    col_eye = hex_col(A.cfg["colors"]["eye"])
    mat_eyes = bpy.data.materials.new("Mat_DragonV2_Eyes")
    ebsdf = mat_eyes.node_tree.nodes["Principled BSDF"]
    ebsdf.inputs["Base Color"].default_value = col_eye
    ebsdf.inputs["Roughness"].default_value = 0.14
    ebsdf.inputs["Emission Color"].default_value = col_eye
    ebsdf.inputs["Emission Strength"].default_value = 1.35

    return mat_body, mat_wings, mat_eyes


# ---------------------------------------------------------------------------
# 7. Approved 17-Bone Armature + World Scale Application (Exact 0.85x / 1.05x Sizes!)
# ---------------------------------------------------------------------------
def dist_point_to_segment(p: Vector, a: Vector, b: Vector):
    ab = b - a
    l2 = ab.length_squared
    if l2 < 1e-6:
        return (p - a).length, 0.0
    t = max(0.0, min(1.0, (p - a).dot(ab) / l2))
    proj = a + ab * t
    return (p - proj).length, t


def rig_and_pose_dragon(A: DragonAnatomyV2, mesh_obj, world_scale: float = 1.0):
    # Scale geometry cleanly BEFORE rigging so exported mesh & armature both have exact unit transform (1,1,1) at target world size!
    if abs(world_scale - 1.0) > 1e-4:
        for v in mesh_obj.data.vertices:
            v.co *= world_scale
        mesh_obj.data.update()

    def sv(v: Vector) -> Vector:
        return v * world_scale

    arm_data = bpy.data.armatures.new("WB_DragonV2_RigData")
    arm_obj = bpy.data.objects.new("WB_DragonV2_Rig", arm_data)
    bpy.context.collection.objects.link(arm_obj)
    bpy.context.view_layer.objects.active = arm_obj
    arm_obj.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm_data.edit_bones

    bone_segs = {}

    def add_bone(name, head: Vector, tail: Vector, parent=None):
        h_s, t_s = sv(head), sv(tail)
        b = eb.new(name)
        b.head = h_s
        b.tail = t_s if (t_s - h_s).length > 0.05 else h_s + Vector((0, -0.5 * world_scale, 0))
        if parent:
            b.parent = eb[parent]
        bone_segs[name] = (h_s.copy(), t_s.copy())
        return b

    add_bone("Root", Vector((0, 0, 0)), Vector((0, 0, 2.5)))
    add_bone("Body", A.p_pelvis, A.p_chest, "Root")
    add_bone("Neck", A.p_neck_base, A.p_head, "Body")
    add_bone("Head", A.p_head, A.p_head + Vector((0, -2.5, -0.08)), "Neck")
    add_bone("Jaw", A.p_jaw, A.p_jaw + Vector((0, -2.1, -0.06)), "Head")

    add_bone("Tail1", A.p_pelvis, A.p_tail_2, "Body")
    add_bone("Tail2", A.p_tail_2, A.p_tail_3, "Tail1")
    add_bone("Tail3", A.p_tail_3, A.p_tail_4, "Tail2")
    add_bone("Tail4", A.p_tail_4, A.p_tail_tip + Vector((0, 1.9, 0.5)), "Tail3")

    for side, sgn in (("R", 1.0), ("L", -1.0)):
        fn = (lambda v: v) if sgn > 0 else mirror_v
        add_bone(f"Wing{side}_Shoulder", fn(A.w_root), fn(A.w_wrist), "Body")
        add_bone(f"Wing{side}_Outer", fn(A.w_wrist), fn(A.f1_tip), f"Wing{side}_Shoulder")
        add_bone(f"LegF{side}", fn(A.fore_sh), fn(A.fore_ft), "Body")
        add_bone(f"LegB{side}", fn(A.hind_hp), fn(A.hind_ft), "Body")

    bone_names = [b.name for b in eb]
    bpy.ops.object.mode_set(mode="OBJECT")

    vgroups = {bn: mesh_obj.vertex_groups.new(name=bn) for bn in bone_names}
    verts = mesh_obj.data.vertices
    vert_weights = []
    inv_s = 1.0 / world_scale

    sx_sk = 0.5 + 0.5 * A.slim_b
    for v in verts:
        p = v.co * inv_s   # Evaluate skinning envelopes in canonical H=6.0 coordinates!
        w = {}

        is_wing_r = (p.x > 3.25 * sx_sk and p.z > 3.6) or (p.x > 2.20 * sx_sk and p.y > -1.65 and p.z > 5.35) or (p.x > 1.65 * sx_sk and p.y > -2.35 and p.z > 6.40)
        is_wing_l = (p.x < -3.25 * sx_sk and p.z > 3.6) or (p.x < -2.20 * sx_sk and p.y > -1.65 and p.z > 5.35) or (p.x < -1.65 * sx_sk and p.y > -2.35 and p.z > 6.40)
        # Head envelope covers wide Black bull horns (|x|<3.40), tall White antlers (+4.2 Z), and long 4.2 Navy needle horns (+4.6 Y)!
        is_head_main = (p.z > A.p_head.z - 1.65 and p.y < A.p_head.y + 3.40 and abs(p.x) < 3.40)
        is_head_horn_back = (p.z > A.p_head.z - 0.25 and p.y < A.p_head.y + 4.85 and abs(p.x) < 2.60)
        is_head = is_head_main or is_head_horn_back
        is_tail = (p.y > 3.55 and abs(p.x) < 2.65 * sx_sk)

        if is_head:
            t_m = max(0.0, min(1.0, (p.y - (A.p_head.y - 2.48)) / 2.56))
            z_bite = A.p_head.z - 0.14 - 0.14 * t_m
            if p.z < z_bite and p.y < A.p_head.y + 0.15 and abs(p.x) < 0.85:
                w["Jaw"] = 0.85
                w["Head"] = 0.15
            elif p.z < A.p_head.z - 0.70 and p.y > A.p_head.y + 0.25 and abs(p.x) < 0.85:
                t_hn = max(0.0, min(1.0, (p.z - (A.p_head.z - 1.35)) / 0.65))
                w["Head"] = t_hn
                w["Neck"] = 1.0 - t_hn
            else:
                w["Head"] = 1.0
        elif is_wing_r or is_wing_l:
            side = "R" if is_wing_r else "L"
            ax = abs(p.x)
            if ax < 2.35:
                t = max(0.0, min(1.0, (ax - 1.30) / 1.05))
                w["Body"] = 1.0 - t
                w[f"Wing{side}_Shoulder"] = t
            elif ax < 6.4:
                t = max(0.0, min(1.0, (ax - 4.7) / 1.7))
                w[f"Wing{side}_Shoulder"] = 1.0 - t
                w[f"Wing{side}_Outer"] = t
            else:
                w[f"Wing{side}_Outer"] = 1.0
        elif is_tail:
            y = p.y
            if y < 8.55:
                t = max(0.0, min(1.0, (y - 3.55) / 5.00))
                w["Body"] = (1.0 - t) * 0.42
                w["Tail1"] = 1.0 - (1.0 - t) * 0.42
            elif y < 11.95:
                t = max(0.0, min(1.0, (y - 8.55) / 3.40))
                w["Tail1"] = 1.0 - t
                w["Tail2"] = t
            elif y < 14.95:
                t = max(0.0, min(1.0, (y - 11.95) / 3.00))
                w["Tail2"] = 1.0 - t
                w["Tail3"] = t
            else:
                t = max(0.0, min(1.0, (y - 14.95) / 2.60))
                w["Tail3"] = 1.0 - t
                w["Tail4"] = t
        else:
            cand = ["Body", "Neck", "Head", "Tail1", "LegFR", "LegFL", "LegBR", "LegBL"]
            raw = {}
            for bn in cand:
                a_s, b_s = bone_segs[bn]
                d, _ = dist_point_to_segment(v.co, a_s, b_s)
                d *= inv_s
                if bn.endswith("R") and p.x < -0.15:
                    d += 6.0
                if bn.endswith("L") and p.x > 0.15:
                    d += 6.0
                if bn.startswith("Leg") and p.z < 3.4:
                    d *= 0.48
                if bn == "Body" and -2.7 < p.y < 0.6 and p.z > 5.8 and abs(p.x) < 1.55:
                    d *= 0.20
                raw[bn] = math.exp(-(d * d) / 1.40)
            top3 = sorted(raw.items(), key=lambda kv: kv[1], reverse=True)[:3]
            s_w = sum(val for _, val in top3)
            if s_w > 1e-6:
                for bn, val in top3:
                    w[bn] = val / s_w
            else:
                w["Body"] = 1.0

        vert_weights.append(w)

    adj = [[] for _ in range(len(verts))]
    for e in mesh_obj.data.edges:
        adj[e.vertices[0]].append(e.vertices[1])
        adj[e.vertices[1]].append(e.vertices[0])

    for _ in range(2):
        new_vw = []
        for idx, wmap in enumerate(vert_weights):
            nbrs = adj[idx]
            if not nbrs:
                new_vw.append(wmap)
                continue
            acc = {k: v * 0.62 for k, v in wmap.items()}
            inv_n = 0.38 / float(len(nbrs))
            for nb in nbrs:
                for k, v in vert_weights[nb].items():
                    acc[k] = acc.get(k, 0.0) + v * inv_n
            top = sorted(acc.items(), key=lambda kv: kv[1], reverse=True)[:4]
            s_w = sum(val for _, val in top)
            new_vw.append({k: val / s_w for k, val in top} if s_w > 1e-6 else wmap)
        vert_weights = new_vw

    for vi, wmap in enumerate(vert_weights):
        for bn, val in wmap.items():
            if val > 0.005:
                vgroups[bn].add([vi], val, "REPLACE")

    mesh_obj.parent = arm_obj
    mod = mesh_obj.modifiers.new("Armature", type="ARMATURE")
    mod.object = arm_obj

    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="POSE")
    pb = arm_obj.pose.bones
    for b in pb:
        b.rotation_mode = "QUATERNION"

    def set_world_rot(bname: str, rx_deg: float, ry_deg: float, rz_deg: float):
        b = pb[bname]
        rest_mat = b.bone.matrix_local.to_3x3()
        world_delta = Euler((math.radians(rx_deg), math.radians(ry_deg), math.radians(rz_deg)), "XYZ").to_matrix()
        local_delta = rest_mat.inverted() @ world_delta @ rest_mat
        b.rotation_quaternion = local_delta.to_quaternion()

    def clear_pose():
        for b in pb:
            b.location = Vector((0, 0, 0))
            b.scale = Vector((1, 1, 1))
            b.rotation_quaternion = Matrix.Identity(3).to_quaternion()

    def key_all(frame: int):
        for b in pb:
            b.keyframe_insert(data_path="location", frame=frame)
            b.keyframe_insert(data_path="rotation_quaternion", frame=frame)
            b.keyframe_insert(data_path="scale", frame=frame)

    # Frame 1: Approved Standing Pose (drop rock_club tail slightly more so full 1.8 club sits cleanly below Brown's deeper chord=1.20 wing!)
    bpy.context.scene.frame_set(1)
    clear_pose()
    set_world_rot("WingR_Shoulder", 4, -8, 16)
    set_world_rot("WingR_Outer", -2, -2, 8)
    set_world_rot("WingL_Shoulder", 4, 8, -16)
    set_world_rot("WingL_Outer", -2, 2, -8)
    t1_stand = -22 if A.cfg["tail_style"] == "twin_bone_flange" else (-16 if A.cfg["tail_style"] in ("rock_club", "spined_vertical_fin", "crystal_fork") else -10)
    set_world_rot("Tail1", t1_stand, 0, 0)
    set_world_rot("Tail2", 44, 0, 0)
    set_world_rot("Tail3", 58, 0, 0)
    set_world_rot("Tail4", 58, 0, 0)
    key_all(1)

    # Frame 10: Approved Hero Pose (proud 3/4 head pointing image-left!)
    bpy.context.scene.frame_set(10)
    clear_pose()
    set_world_rot("Neck", -2, 0, 5)
    set_world_rot("Head", 10, -2, -3)
    set_world_rot("WingR_Shoulder", 2, -13, 16)
    set_world_rot("WingR_Outer", -2, -4, 4)
    pb["WingL_Outer"].scale = Vector((0.76, 0.76, 0.76))
    set_world_rot("WingL_Shoulder", -4, -10, 28)
    set_world_rot("WingL_Outer", -8, -8, 12)
    # Frame distinct tail tips cleanly inside open tail curl below trailing wingtip in Hero!
    t1_hero = -20 if A.cfg["tail_style"] in ("rock_club", "spined_vertical_fin", "twin_bone_flange") else (-14 if A.cfg["tail_style"] in ("diamond_spade", "crystal_fork") else -10)
    set_world_rot("Tail1", t1_hero, 0, -6)
    set_world_rot("Tail2", 44, 0, -6)
    set_world_rot("Tail3", 58, 0, -4)
    set_world_rot("Tail4", 58, 0, 4)
    key_all(10)

    # Frame 20: Approved Flying Pose
    bpy.context.scene.frame_set(20)
    clear_pose()
    pb["Root"].location = Vector((0, 0, 3.0 * world_scale))
    set_world_rot("Body", -8, 0, 0)
    set_world_rot("Neck", 22, 0, 0)
    set_world_rot("Head", -14, 0, 0)
    set_world_rot("Jaw", 12, 0, 0)
    set_world_rot("Tail1", -6, 0, 4)
    set_world_rot("Tail2", 6, 0, -6)
    set_world_rot("Tail3", 8, 0, -6)
    set_world_rot("Tail4", 6, 0, -4)
    set_world_rot("LegFR", 54, -8, 0)
    set_world_rot("LegFL", 54, 8, 0)
    set_world_rot("LegBR", 66, -6, 0)
    set_world_rot("LegBL", 66, 6, 0)
    set_world_rot("WingR_Shoulder", -10, -6, -4)
    set_world_rot("WingR_Outer", 6, 6, 4)
    set_world_rot("WingL_Shoulder", -10, 6, 4)
    set_world_rot("WingL_Outer", 6, -6, -4)
    key_all(20)

    bpy.context.scene.frame_start = 1
    bpy.context.scene.frame_end = 20
    bpy.context.scene.frame_set(1)
    bpy.ops.object.mode_set(mode="OBJECT")
    if arm_obj.animation_data and arm_obj.animation_data.action:
        arm_obj.animation_data.action.name = "WB_DragonV2_Poses"
    return arm_obj


def eval_min_z_and_bounds(obj):
    deps = bpy.context.evaluated_depsgraph_get()
    ev = obj.evaluated_get(deps)
    m = ev.to_mesh()
    mat = ev.matrix_world
    xs, ys, zs = [], [], []
    for v in m.vertices:
        p = mat @ v.co
        xs.append(p.x)
        ys.append(p.y)
        zs.append(p.z)
    ev.to_mesh_clear()
    return min(zs), (min(xs), max(xs)), (min(ys), max(ys)), (min(zs), max(zs))


# ---------------------------------------------------------------------------
# Main Shared Variant Pipeline
# ---------------------------------------------------------------------------
def build_variant(variant_key: str):
    cfg = VARIANTS[variant_key]
    script_dir = os.path.dirname(os.path.abspath(__file__))
    tex_dir = os.path.join(script_dir, "textures")
    base_name = cfg["asset_name"]
    col_body = hex_col(cfg["colors"]["base"])

    print(f"=== Building {base_name} ({variant_key}) | scale={cfg['world_scale']:.3f} ===")
    clear_scene()
    A = DragonAnatomyV2(cfg)

    body_ref = build_continuous_organic_body(A)
    body_ref.data.calc_loop_triangles()
    cur_body_tris = len(body_ref.data.loop_triangles)

    skull_obj, horns_eyes_obj = build_heavy_sculpted_head_and_horns(A)
    wings_only_obj = build_approved_wings_only(A)
    body_details_obj = build_claws_and_variant_tail_details(A)

    for o in (skull_obj, horns_eyes_obj, wings_only_obj, body_details_obj):
        o.data.calc_loop_triangles()
    est_chest_tris = 880
    est_saddle_tris = 660
    fixed_tris = sum(len(o.data.loop_triangles) for o in (skull_obj, horns_eyes_obj, wings_only_obj, body_details_obj))
    # Review 2 triangle headroom: lowered body target by 200 (19450 -> 19250) to pay cleanly for jaw/chin spikes (all <= 20,000!)
    target_body_tris = max(5000, 19250 - fixed_tris - est_chest_tris - est_saddle_tris)
    ratio = min(1.0, target_body_tris / float(max(1, cur_body_tris)))

    bpy.ops.object.select_all(action="DESELECT")
    body_ref.select_set(True)
    bpy.context.view_layer.objects.active = body_ref
    dec = body_ref.modifiers.new("DecimateBody", type="DECIMATE")
    dec.decimate_type = "COLLAPSE"
    dec.ratio = ratio
    bpy.ops.object.modifier_apply(modifier=dec.name)
    body_ref.data.calc_loop_triangles()

    chest_v_obj, chest_lower_edges = build_sunk_chest_v_column(A, body_ref)
    chest_v_obj.data.calc_loop_triangles()
    saddle_obj = build_sculpted_smooth_saddle(A, body_ref)
    saddle_obj.data.calc_loop_triangles()

    bm_b = bmesh.new()
    bm_b.from_mesh(body_ref.data)
    col_l, rgh_l, tag_l = new_float_layers(bm_b)
    for f in bm_b.faces:
        f.smooth = True
        f.material_index = 0
        paint_faces([f], col_l, rgh_l, col_body, ROUGH_BODY, tag_l, reg_tag(0, 1.0))
    bm_b.to_mesh(body_ref.data)
    bm_b.free()

    m_t0 = bpy.data.materials.new("TmpS0")
    m_t1 = bpy.data.materials.new("TmpS1")
    m_t2 = bpy.data.materials.new("TmpS2")
    body_parts = (body_ref, skull_obj, horns_eyes_obj, chest_v_obj, saddle_obj, body_details_obj)
    for o in (*body_parts, wings_only_obj):
        o.data.materials.append(m_t0)
        o.data.materials.append(m_t1)
        o.data.materials.append(m_t2)
        o.data.validate(verbose=False)

    # --- PER-OBJECT TOPOLOGICAL REGION-BOUNDARY SEAMS (ZERO pinched islands, ZERO 82-deg confetti, >=35 px/stud everywhere!) ---
    sx_uv = 0.5 + 0.5 * A.slim_b

    # 1. Organic body (`body_ref`): closed-loop anatomical region partitions -> simple open shells (0 holes, 0 conformal pinch!)
    bm_s = bmesh.new()
    bm_s.from_mesh(body_ref.data)
    f_reg = {}
    for f in bm_s.faces:
        c = f.calc_center_median()
        side = 0 if c.x < 0.0 else 1
        ax = abs(c.x)
        if c.y < -2.30 and c.z > A.p_neck_base.z + 0.15:
            rid = 1  # Neck L/R half-cylinder
        elif c.y >= 10.50:
            rid = 2  # Tail rear half-cone
        elif c.y >= 3.75:
            rid = 3  # Tail front half-cylinder
        elif ax > 1.85 * sx_uv and c.z > 5.35:
            rid = 4 if c.y < 0.15 else 5  # Wing arm front/back half-tube
        elif c.z < 0.38:
            rid = 6 if c.y < 0.0 else 7   # Paw soles
        elif c.z < 1.20:
            rid = 8 if c.y < 0.0 else 9   # Paw tops
        elif ax > 1.22 * sx_uv and c.y < -0.50 and c.z < 4.80:
            rid = 10 if ax >= 1.92 * sx_uv else 11  # Foreleg outer (seamless!) vs inner
        elif ax > 1.15 * sx_uv and 0.45 <= c.y < 4.15 and c.z < 4.95:
            rid = 12 if ax >= 1.85 * sx_uv else 13  # Hindleg/thigh outer (seamless!) vs inner
        elif c.y < -1.15:
            rid = 14 if c.z >= 3.60 else 15  # Front torso/shoulder (cut passes right through w_root.y=-1.15 -> 0 holes!)
        elif c.y < 1.30:
            rid = 16 if c.z >= 3.60 else 17  # Mid flank & belly
        else:
            rid = 18 if c.z >= 3.60 else 19  # Pelvis & upper hip
        f_reg[f] = side * 32 + rid
    for e in bm_s.edges:
        if len(e.link_faces) == 2 and f_reg[e.link_faces[0]] != f_reg[e.link_faces[1]]:
            e.seam = True
    bm_s.to_mesh(body_ref.data)
    bm_s.free()

    # 2. Continuous skull (`skull_obj`): clean midline (x=0) + invisible mouth-groove split -> 4 seamless face/jaw sheets!
    bm_s = bmesh.new()
    bm_s.from_mesh(skull_obj.data)
    f_reg = {}
    for f in bm_s.faces:
        c = f.calc_center_median()
        side = 0 if c.x < 0.0 else 1
        lower = 1 if (c.z < A.p_head.z - 0.18 and c.y < A.p_head.y + 0.15) else 0
        back = 2 if (c.y >= A.p_head.y + 0.15) else 0
        f_reg[f] = side * 8 + lower + back
    for e in bm_s.edges:
        if len(e.link_faces) == 2 and f_reg[e.link_faces[0]] != f_reg[e.link_faces[1]]:
            e.seam = True
    bm_s.to_mesh(skull_obj.data)
    bm_s.free()

    # 3. Horns & eyes (`horns_eyes_obj`): horns already carry longitudinal+cap seams from add_loft(mark_uv_seams=True); split eyes at equator!
    bm_s = bmesh.new()
    bm_s.from_mesh(horns_eyes_obj.data)
    for e in bm_s.edges:
        if len(e.link_faces) == 2:
            f0, f1 = e.link_faces[0], e.link_faces[1]
            if f0.material_index == 2 and f1.material_index == 2:
                c0, c1 = f0.calc_center_median(), f1.calc_center_median()
                if (c0.y < A.p_head.y - 0.75) != (c1.y < A.p_head.y - 0.75):
                    e.seam = True
    bm_s.to_mesh(horns_eyes_obj.data)
    bm_s.free()

    # 4. Crisp faceted parts (`chest_v_obj`, `saddle_obj`, `body_details_obj`): rim angle > 65 deg + midline x=0!
    for det_obj in (chest_v_obj, saddle_obj, body_details_obj):
        bm_s = bmesh.new()
        bm_s.from_mesh(det_obj.data)
        for e in bm_s.edges:
            if len(e.link_faces) == 2:
                c0, c1 = e.link_faces[0].calc_center_median(), e.link_faces[1].calc_center_median()
                if (c0.x < 0.0) != (c1.x < 0.0) or e.calc_face_angle(0.0) > math.radians(65.0):
                    e.seam = True
        bm_s.to_mesh(det_obj.data)
        bm_s.free()

    bpy.ops.object.select_all(action="DESELECT")
    for o in body_parts:
        o.select_set(True)
    bpy.context.view_layer.objects.active = body_ref
    bpy.ops.object.join()
    body_full = body_ref
    body_full.name = "DragonBodyFull"
    body_full.data.validate(verbose=False)

    # ABF++ (`ANGLE_BASED`) unwrap on clean open shells + distortion rescue guard (bake.margin=2 < pack margin=0.0028 -> >=32 px/stud & 0 bleed!)
    bpy.ops.object.select_all(action="DESELECT")
    body_full.select_set(True)
    bpy.context.view_layer.objects.active = body_full
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.unwrap(method="ANGLE_BASED", fill_holes=True, correct_aspect=True, margin=0.0028)
    bpy.ops.uv.average_islands_scale()
    bpy.ops.uv.pack_islands(margin=0.0028, rotate=True, scale=True)
    bpy.ops.object.mode_set(mode="OBJECT")

    # Rescue ANY severely squashed/failed faces (< 14 px/stud) so shoulders & hips are NEVER blurry!
    bm_fix = bmesh.new()
    bm_fix.from_mesh(body_full.data)
    uv_fl = bm_fix.loops.layers.uv.active
    bad_count = 0
    for f in bm_fix.faces:
        ua = 0.0
        if len(f.loops) >= 3:
            u0 = f.loops[0][uv_fl].uv
            for k in range(1, len(f.loops) - 1):
                u1 = f.loops[k][uv_fl].uv
                u2 = f.loops[k + 1][uv_fl].uv
                ua += 0.5 * abs((u1.x - u0.x) * (u2.y - u0.y) - (u2.x - u0.x) * (u1.y - u0.y))
        f_px = math.sqrt(max(0.0, ua) * 1024.0 * 1024.0 / max(1e-6, f.calc_area()))
        is_bad = (f.material_index == 0 and f_px < 14.0) or (ua < 1e-8)
        f.select = is_bad
        if is_bad:
            bad_count += 1
    bm_fix.to_mesh(body_full.data)
    bm_fix.free()

    if bad_count > 0:
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.uv.smart_project(angle_limit=math.radians(66.0), island_margin=0.0028, area_weight=0.5, scale_to_bounds=False)
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.average_islands_scale()
        bpy.ops.uv.pack_islands(margin=0.0028, rotate=True, scale=True)
        bpy.ops.object.mode_set(mode="OBJECT")

    # Review 2 Change 4: Seam-based ANGLE_BASED unwrap on wings (flat fan sheets + clean finger strips, ZERO smart_project edge-on ribbons!)
    bpy.ops.object.select_all(action="DESELECT")
    wings_only_obj.select_set(True)
    bpy.context.view_layer.objects.active = wings_only_obj
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.unwrap(method="ANGLE_BASED", fill_holes=True, correct_aspect=True, margin=0.008)
    bpy.ops.uv.average_islands_scale()
    bpy.ops.uv.pack_islands(margin=0.008, rotate=True, scale=True)
    bpy.ops.object.mode_set(mode="OBJECT")

    bm_chk = bmesh.new()
    bm_chk.from_mesh(body_full.data)
    body_area = sum(f.calc_area() for f in bm_chk.faces if f.material_index == 0)
    uv_l = bm_chk.loops.layers.uv.active
    uv_area = 0.0
    low_px_cnt = 0
    for f in bm_chk.faces:
        if f.material_index == 0 and len(f.loops) >= 3:
            ua = 0.0
            u0 = f.loops[0][uv_l].uv
            for k in range(1, len(f.loops) - 1):
                u1 = f.loops[k][uv_l].uv
                u2 = f.loops[k + 1][uv_l].uv
                ua += 0.5 * abs((u1.x - u0.x) * (u2.y - u0.y) - (u2.x - u0.x) * (u1.y - u0.y))
            uv_area += ua
            if math.sqrt(max(0.0, ua) * 1024.0 * 1024.0 / max(1e-6, f.calc_area())) < 15.0:
                low_px_cnt += 1
    bm_chk.free()
    px_per_stud = math.sqrt(max(1.0, uv_area * 1024.0 * 1024.0) / max(1.0, body_area))
    print(f"      [UV_CHECK] {base_name} | Body area={body_area:.1f} | UV fill={100*uv_area:.1f}% | density={px_per_stud:.1f} px/stud | rescued={bad_count} | low_px_faces={low_px_cnt}")

    mat_body, mat_wings, mat_eyes = bake_body_and_wings_atlases(A, chest_lower_edges, body_full, wings_only_obj, tex_dir, base_name, tex_size=1024)

    bpy.ops.object.select_all(action="DESELECT")
    body_full.select_set(True)
    wings_only_obj.select_set(True)
    bpy.context.view_layer.objects.active = body_full
    bpy.ops.object.join()
    low_obj = body_full
    low_obj.name = base_name
    low_obj.data.name = base_name + "_Mesh"
    low_obj.data.materials[0] = mat_body
    low_obj.data.materials[1] = mat_wings
    low_obj.data.materials[2] = mat_eyes
    low_obj.data.validate(verbose=False)
    low_obj.data.calc_loop_triangles()
    total_tris = len(low_obj.data.loop_triangles)

    for m in list(bpy.data.meshes):
        if m.users == 0:
            bpy.data.meshes.remove(m)
    for mt in list(bpy.data.materials):
        if mt.users == 0:
            bpy.data.materials.remove(mt)

    arm_obj = rig_and_pose_dragon(A, low_obj, world_scale=cfg["world_scale"])

    for fr in (1, 10):
        bpy.context.scene.frame_set(fr)
        bpy.context.view_layer.update()
        min_z, _, _, _ = eval_min_z_and_bounds(low_obj)
        if abs(min_z) > 0.002:
            bpy.context.view_layer.objects.active = arm_obj
            bpy.ops.object.mode_set(mode="POSE")
            # Root bone points straight along world +Z, so bone-local Y translates along world +Z!
            arm_obj.pose.bones["Root"].location.y -= min_z
            arm_obj.pose.bones["Root"].keyframe_insert(data_path="location", frame=fr)
            bpy.ops.object.mode_set(mode="OBJECT")
    bpy.context.scene.frame_set(1)
    bpy.context.view_layer.update()

    bpy.ops.file.pack_all()
    blend_path = os.path.join(script_dir, f"{base_name}.blend")
    glb_path = os.path.join(script_dir, f"{base_name}.glb")
    bpy.ops.wm.save_as_mainfile(filepath=blend_path)
    bpy.ops.export_scene.gltf(
        filepath=glb_path,
        export_format="GLB",
        export_yup=True,
        export_animations=True,
        export_skins=True,
        export_materials="EXPORT",
        export_image_format="AUTO",
    )

    min_z, xb, yb, zb = eval_min_z_and_bounds(low_obj)
    print(
        f"[DRAGON_V2_OK] {base_name} | tris={total_tris} (<=20000: {total_tris <= 20000}) | "
        f"bones={len(arm_obj.data.bones)} | standing=({xb[1]-xb[0]:.1f}W x {yb[1]-yb[0]:.1f}L x {zb[1]-zb[0]:.1f}H) | minZ={min_z:.2f}"
    )


def main():
    argv = sys.argv
    extra = argv[argv.index("--") + 1 :] if "--" in argv else []
    targets = []
    i = 0
    while i < len(extra):
        if extra[i] == "--variant" and i + 1 < len(extra):
            targets.append(extra[i + 1].lower())
            i += 2
        else:
            i += 1
    if not targets:
        targets = ["red"]
    for t in targets:
        build_variant(t)


if __name__ == "__main__":
    main()

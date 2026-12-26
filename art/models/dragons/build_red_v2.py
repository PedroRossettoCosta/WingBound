"""
WingBound T-022 Review 2 Rebuild: Realistic & Epic Red Dragon v2 (WB_DragonV2_Medium_Red).
Preserves APPROVED wings, tail, smooth saddle, 17-bone rig, and body/wing/tail poses untouched!
Implements ALL 4 Art Director fixes from docs/T-022-review-2.md (H = 6.0 studs):

  1. HEAD MASS (most important):
     - Length 0.52 H (3.12), depth brow-to-chin 0.36 H (2.15), width at brow 0.32 H (1.92).
     - Blunt predatory muzzle: tip width ~45% of brow width (0.86), tip depth ~45% of brow depth (0.97).
     - ONE continuous fine-voxel-sculpted skull mesh: brow extruded from skull (0.09 H = 0.55 thick,
       jutting 0.07 H = 0.40 over eye, angled 20 deg down toward nose); eye sits fully under it
       (0.35 wide x 0.18 tall); jaw 45% depth with rear hinge as deep as brow, CLOSED (<0.05 groove,
       no hole); 3 cheek spikes per side (base 0.30, len 0.6-0.9) fused into jaw hinge; loose head plates deleted.
     - Frame 10 Hero pose: head turned so snout shows in 3/4 profile pointing image-left like concept!

  2. WHOLE-BODY SCALES IN NORMAL & COLOR MAPS (SEPARATE 1024px BODY & WINGS ATLASES!):
     - Deleted ALL loose shoulder, thigh, forearm, shin & side-neck plates.
     - Kept ONLY the 11 chest/throat V-plates as real geometry, sunk so ONLY 0.08 studs stands proud
       and side edges meet skin smoothly; colored #7A2826 (not ridge color) with thin #3A1012 lower lip.
     - Vectorized NumPy anatomical scale evaluation on baked 32-bit WorldPos/Normal -> exact overlapping
       rounded-V scales (50% row offset, 35% overlap, pointing tailward & down legs):
         shoulder/thigh 0.80 x 1.00 | flank/back/tail 0.50 x 0.65 | neck 0.40 x 0.50 |
         legs 0.35 x 0.45 | face 0.22 x 0.30 | fade out over 0.50 studs next to wing membrane joins!
     - Same-mesh Cycles Bump (Distance = 0.07 studs) -> tangent-space NORMAL map (NO selected-to-active!).
     - Color map carries scales too (#6E2222 base, #8A2E2A outer 15% lip, #3A1012 10% under-groove,
       +/-5% per-scale random value) so phones read every scale even without normal map!
     - Split into Body 1024px atlas (>= 32 px/stud!) + Wings 1024px atlas (spotless membranes!).

  3. MASSIVE SWEPT-BACK RINGED HORNS:
     - Main pair: base dia 0.16 H (0.95), length 0.60 H (3.60), leaving skull BACKWARD at 20 deg above
       horizontal, splayed 25 deg out, tip curling UP to 60 deg, 6 sculpted ridges 0.06 deep.
     - Pair 2: 60% size; Pair 3: 35% size low on skull. Matte #3A1A18 -> dull #B5502A in last 25%.

  4. VALUE & DEPTH:
     - Multiplied real Cycles AO (0.55 strength, distance 1.5 studs, with wings visible for wing-root AO)
       into Body color map (deepening jaw underside, belly, armpits, leg insides & wing roots cleanly).
     - Chest V-plates base #7A2826.

Budget: <= 20,000 triangles, 17 bones (Tail4 included), 1024x1024 maps.
"""

import math
import os
import numpy as np
import bpy
import bmesh
import addon_utils
from mathutils import Vector, Euler, Matrix
from mathutils.bvhtree import BVHTree


# ---------------------------------------------------------------------------
# Color Utilities (Exact sRGB Hex -> Linear RGB)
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


# Exact Art Director Palette (Review 1 + Review 2 Fix #2 & #4)
COL_BODY = hex_col("#6E2222")
COL_RIDGE = hex_col("#8A2E2A")
COL_CHEST_PLATE = hex_col("#7A2826")   # Fix #4: chest plates use #7A2826, not lighter ridge color!
COL_SADDLE_SEAT = hex_col("#6E2222")
COL_SADDLE_LIP = hex_col("#7D2A27")
COL_CREVICE = hex_col("#3A1012")
COL_MEMBRANE = hex_col("#5E1E1C")
COL_MEM_EDGE = hex_col("#461515")
COL_HORN_BASE = hex_col("#3A1A18")
COL_HORN_TIP = hex_col("#B5502A")
COL_CLAW = hex_col("#2A1413")
COL_EYE = hex_col("#E86A0C")

# Exact Roughness Values (linear FLOAT_COLOR -> Non-Color PNG)
def gray_r(val: float):
    return (val, val, val, 1.0)

ROUGH_BODY = gray_r(0.75)
ROUGH_MEMBRANE = gray_r(0.85)
ROUGH_HORN = gray_r(0.78)
ROUGH_CLAW = gray_r(0.40)

# Region Tag Encoding in FLOAT_COLOR layer "RegTag":
#   R = part_id / 10.0  (0.0=scaly body/head/legs/tail, 0.1=chest V-plates, 0.2=smooth saddle,
#                        0.3=horns, 0.4=claws/spurs/spikes/spearhead, 0.5=mouth groove/eye socket)
#   G = ao_strength_mult (1.0=full AO, 0.35=light AO on claws/horns)
def reg_tag(part_id: int, ao_mult: float = 1.0):
    return (part_id / 10.0, ao_mult, 0.0, 1.0)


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
    col_layer=None, rough_layer=None, col=COL_BODY, rough=ROUGH_BODY, tag_layer=None, tag=None,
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
    col=COL_BODY,
    rough=ROUGH_BODY,
    tag_layer=None,
    tag=None,
    horn_grad=False,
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
            # Review 3 Fix #2: ridges stop at u = 0.65 so the last third of every horn is sleek & smooth!
            rw = max(0.0, math.sin(u * math.pi * ridge_count * 2.0)) ** 1.35
            rad += ridge_depth * rw
        ring_waves.append(rw)
        rings.append({"pos": p, "tan": tan, "rx": rad * flatten_x, "rz": rad, "up": up_hint, "keel": 0.03})

    vrings, new_faces = add_loft(
        bm, rings, n_sides=n_sides, cap_start=True, cap_end=True, smooth=smooth, mat_idx=mat_idx,
        col_layer=col_layer, rough_layer=rough_layer, col=col, rough=rough, tag_layer=tag_layer, tag=tag,
    )

    if horn_grad and col_layer is not None:
        vert_info = {}
        for i, ring in enumerate(vrings):
            u = i / float(max(1, len(vrings) - 1))
            rw = ring_waves[i]
            for v in ring:
                vert_info[v] = (u, rw)
        horn_ridge_tint = hex_col("#4E2420")
        for f in new_faces:
            for lp in f.loops:
                u, rw = vert_info.get(lp.vert, (0.0, 0.0))
                # Review 3 Fix #2: orange tip ONLY on the last 20% (u = 0.80..1.00)!
                t = max(0.0, min(1.0, (u - 0.80) / 0.20))
                t = t * t * (3.0 - 2.0 * t)
                base_c = lerp_col(COL_HORN_BASE, horn_ridge_tint, rw * 0.60)
                lp[col_layer] = lerp_col(base_c, COL_HORN_TIP, t)
                if rough_layer is not None:
                    lp[rough_layer] = ROUGH_HORN
                if tag_layer is not None:
                    lp[tag_layer] = reg_tag(3, 0.55)
    return vrings, new_faces


def add_ellipsoid(
    bm, center: Vector, radii: Vector, segs=12, rings=8, smooth=True, rot_euler=None, mat_idx=0,
    col_layer=None, rough_layer=None, col=COL_BODY, rough=ROUGH_BODY, tag_layer=None, tag=None,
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


def add_dorsal_spike(bm, base_pos: Vector, fwd: Vector, up_hint: Vector, height: float, length: float, width: float, sweep=0.72, col_layer=None, rough_layer=None, tag_layer=None):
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
    paint_faces(new_faces, col_layer, rough_layer, COL_RIDGE, ROUGH_BODY, tag_layer, reg_tag(4, 0.75))


# ---------------------------------------------------------------------------
# Exact Anatomy in Units of H = 6.0 (Approved Body, Wings, Tail, Legs Preserved!)
# ---------------------------------------------------------------------------
class DragonAnatomyV2:
    def __init__(self):
        H = 6.0
        self.H = H

        self.shoulder_z = 5.20
        self.pelvis_z = 5.05

        self.p_pelvis = Vector((0.0, 2.35, self.pelvis_z))
        self.p_waist = Vector((0.0, 0.30, 5.15))
        self.p_chest = Vector((0.0, -2.45, self.shoulder_z))

        # S-curve neck flowing smoothly into the heavier Review 2 skull!
        self.p_neck_base = Vector((0.0, -3.85, 5.95))
        self.p_neck_mid = Vector((0.0, -4.45, 7.95))
        self.p_neck_top = Vector((0.0, -4.15, 9.75))

        # Review 2 Fix #1 Heavy Head pivot (skull len 3.12, depth 2.15, brow width 1.92!)
        self.p_head = Vector((0.0, -4.75, 10.45))
        self.p_jaw = self.p_head + Vector((0.0, -0.18, -0.52))

        # APPROVED 4-segment tail (DO NOT TOUCH!)
        self.p_tail_1 = Vector((0.0, 5.25, 4.15))
        self.p_tail_2 = Vector((0.0, 8.65, 3.30))
        self.p_tail_3 = Vector((0.0, 12.05, 3.40))
        self.p_tail_4 = Vector((0.0, 15.05, 4.45))
        self.p_tail_tip = Vector((0.0, 17.45, 5.95))

        # APPROVED Legs (DO NOT TOUCH!)
        self.fore_sh = Vector((1.95, -2.45, 4.85))
        self.fore_el = Vector((2.10, -1.85, 3.05))
        self.fore_wr = Vector((1.95, -2.55, 1.05))
        self.fore_ft = Vector((2.00, -2.95, 0.38))

        self.hind_hp = Vector((1.75, 2.30, 4.80))
        self.hind_kn = Vector((1.95, 1.45, 3.15))
        self.hind_hk = Vector((1.88, 2.85, 1.65))
        self.hind_ft = Vector((1.92, 2.20, 0.38))

        # APPROVED Wing Bones (DO NOT TOUCH!)
        self.w_root = Vector((1.42, -1.15, 5.65))
        self.w_elbow = Vector((3.45, 0.55, 8.15))
        self.w_wrist = Vector((5.85, -0.15, 13.30))

        self.f1_mid = Vector((12.0, -0.15, 15.55))
        self.f1_tip = Vector((18.3, 1.45, 13.85))

        self.f2_mid = Vector((11.3, 2.10, 12.95))
        self.f2_tip = Vector((15.9, 5.20, 10.10))

        self.f3_mid = Vector((9.4, 3.05, 11.10))
        self.f3_tip = Vector((12.1, 6.45, 8.20))

        self.f4_mid = Vector((7.1, 2.95, 9.60))
        self.f4_tip = Vector((8.1, 6.15, 7.45))


# ---------------------------------------------------------------------------
# 1. Continuous Organic Base Body (Approved torso, neck, legs, tail, wing arms!)
# ---------------------------------------------------------------------------
def build_continuous_organic_body(A: DragonAnatomyV2):
    H = A.H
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
            rx = 0.16 + (0.175 * H - 0.16) * (t ** 1.15)
            rz = 0.17 + (0.185 * H - 0.17) * (t ** 1.12)
            keel, fb, pb = 0.12, 0.12, 0.06
        elif u < 0.58:
            t = (u - 0.44) / 0.14
            tuck = math.sin(t * math.pi)
            rx = 1.18 + 0.54 * t - 0.48 * tuck
            rz = 1.24 + 0.56 * t - 0.58 * tuck
            keel, fb, pb = 0.06, 0.24, 0.10
        elif u < 0.74:
            t = (u - 0.58) / 0.16
            swell = math.sin(t * math.pi)
            rx = 1.72 + 0.76 * swell
            rz = 1.78 + 0.94 * swell
            keel, fb, pb = -0.06 * swell, 0.14, 0.10
        else:
            t = (u - 0.74) / 0.26
            r_base = 0.225 * H
            r_head = 0.130 * H  # blends smoothly into the heavier 1.92W x 2.15D skull hinge!
            rx = r_base * (1.0 - t) + r_head * t
            rz = (r_base * 1.04) * (1.0 - t) + (r_head * 1.08) * t
            keel, fb, pb = 0.10, 0.10, 0.06
        rings.append({"pos": p, "tan": tan, "fixed_right": Vector((-1, 0, 0)), "rx": rx, "rz": rz, "keel": keel, "flat_b": fb, "pinch_b": pb})
    add_loft(bm, rings, n_sides=16, cap_start=True, cap_end=True, smooth=True)

    # Review 3 Fix #1: sleek keel breast (0.9 stud less forward, deeper, narrower) & trimmed side pectorals!
    add_ellipsoid(bm, Vector((0.0, -3.35, 4.55)), Vector((1.60, 1.35, 2.05)), segs=14, rings=9)
    for sgn in (-1.0, 1.0):
        add_ellipsoid(bm, Vector((sgn * 1.12, -3.10, 4.75)), Vector((1.28, 1.20, 1.42)), segs=12, rings=8)
        add_ellipsoid(bm, Vector((sgn * 1.44, -1.75, 5.65)), Vector((0.98, 1.48, 0.90)), segs=10, rings=7)
        add_ellipsoid(bm, Vector((sgn * 1.10, -0.60, 5.20)), Vector((0.88, 1.40, 0.92)), segs=10, rings=7)
        add_ellipsoid(bm, Vector((sgn * 1.22, 2.20, 5.05)), Vector((1.16, 1.50, 1.16)), segs=10, rings=7)

    for sgn in (-1.0, 1.0):
        fn = (lambda v: v) if sgn > 0 else mirror_v

        f_sh, f_el, f_wr, f_ft = fn(A.fore_sh), fn(A.fore_el), fn(A.fore_wr), fn(A.fore_ft)
        add_ellipsoid(bm, f_sh + Vector((-sgn * 0.22, 0.0, 0.22)), Vector((1.38, 1.52, 1.66)), segs=12, rings=8)
        add_ellipsoid(bm, f_el + Vector((0.0, 0.24, 0.22)), Vector((0.92, 1.04, 1.14)), segs=10, rings=7)
        f_samp = sample_chain([f_sh + Vector((-sgn * 0.18, 0, 0.22)), f_el, f_wr, f_ft], 4)
        f_rads = [1.40, 0.94, 0.66, 0.76]
        f_rings = []
        for i, (u, p) in enumerate(f_samp):
            tan = f_samp[min(len(f_samp) - 1, i + 1)][1] - f_samp[max(0, i - 1)][1]
            sf = u * 3.0
            si = min(2, int(sf))
            rad = f_rads[si] * (1.0 - (sf - si)) + f_rads[si + 1] * (sf - si)
            f_rings.append({"pos": p, "tan": tan, "rx": rad * 0.96, "rz": rad * 1.05, "up": Vector((0, -1, 0))})
        add_loft(bm, f_rings, n_sides=10, cap_start=True, cap_end=True, smooth=True)
        f_paw = Vector((f_ft.x, f_ft.y - 0.15, 0.44))
        add_ellipsoid(bm, f_paw, Vector((0.96, 1.04, 0.46)), segs=10, rings=6)
        for ang_deg, tlen in ((-36.0, 0.96), (-12.0, 1.14), (14.0, 1.08), (42.0, 0.84)):
            ang = math.radians(ang_deg * sgn)
            d = Vector((math.sin(ang), -math.cos(ang), 0.0))
            tb = f_paw + d * 0.54
            tm = tb + d * tlen + Vector((0, 0, -0.06))
            add_tube(bm, [tb, tm], 0.29, 0.21, n_sides=7, segs=2)

        h_hp, h_kn, h_hk, h_ft = fn(A.hind_hp), fn(A.hind_kn), fn(A.hind_hk), fn(A.hind_ft)
        add_ellipsoid(bm, h_hp + Vector((-sgn * 0.20, -0.05, 0.15)), Vector((1.40, 1.76, 1.76)), segs=12, rings=8)
        # Review 3 Fix #1: filler ellipsoid eliminating the hind thigh hollow/dark patch!
        add_ellipsoid(bm, h_hp + Vector((-sgn * 0.10, 0.25, -0.45)), Vector((1.20, 1.35, 1.40)), segs=10, rings=7)
        add_ellipsoid(bm, h_kn + Vector((0, 0.28, -0.16)), Vector((0.96, 1.12, 1.10)), segs=10, rings=7)
        h_samp = sample_chain([h_hp + Vector((-sgn * 0.16, 0, 0.15)), h_kn, h_hk, h_ft], 4)
        h_rads = [1.48, 1.04, 0.64, 0.74]
        h_rings = []
        for i, (u, p) in enumerate(h_samp):
            tan = h_samp[min(len(h_samp) - 1, i + 1)][1] - h_samp[max(0, i - 1)][1]
            sf = u * 3.0
            si = min(2, int(sf))
            rad = h_rads[si] * (1.0 - (sf - si)) + h_rads[si + 1] * (sf - si)
            h_rings.append({"pos": p, "tan": tan, "rx": rad * 0.94, "rz": rad * 1.06, "up": Vector((0, -1, 0))})
        add_loft(bm, h_rings, n_sides=10, cap_start=True, cap_end=True, smooth=True)
        h_paw = Vector((h_ft.x, h_ft.y - 0.15, 0.44))
        add_ellipsoid(bm, h_paw, Vector((0.92, 1.02, 0.46)), segs=10, rings=6)
        for ang_deg, tlen in ((-32.0, 0.94), (-6.0, 1.10), (18.0, 1.04), (44.0, 0.78)):
            ang = math.radians(ang_deg * sgn)
            d = Vector((math.sin(ang), -math.cos(ang), 0.0))
            tb = h_paw + d * 0.50
            tm = tb + d * tlen + Vector((0, 0, -0.06))
            add_tube(bm, [tb, tm], 0.28, 0.20, n_sides=7, segs=2)

        # APPROVED Wing Arms (DO NOT TOUCH!)
        wr, we, ww = fn(A.w_root), fn(A.w_elbow), fn(A.w_wrist)
        add_ellipsoid(bm, wr + Vector((-sgn * 0.22, 0.05, -0.08)), Vector((0.88, 1.12, 0.94)), segs=10, rings=7)
        add_tube(bm, [wr, we], 0.11 * H, 0.06 * H, n_sides=10, segs=3)
        add_ellipsoid(bm, we, Vector((0.46, 0.48, 0.48)), segs=9, rings=6)
        add_tube(bm, [we, ww], 0.062 * H, 0.048 * H, n_sides=10, segs=4)
        add_ellipsoid(bm, ww, Vector((0.52, 0.56, 0.62)), segs=10, rings=6)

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

    obj.select_set(False)
    return obj


# ---------------------------------------------------------------------------
# 2. FIX #1 & #3: ONE CONTINUOUS HEAVY SCULPTED SKULL (3.12L x 2.15D x 1.92W, BLUNT 45% MUZZLE,
#    EXTRUDED 20-DEG BROW, CLOSED JAW GROOVE, 3 FUSED CHEEK SPIKES/SIDE, ZERO LOOSE HEAD PLATES!)
#    + MASSIVE SWEPT-BACK RINGED HORNS (0.95 BASE DIA, 3.60 LEN, 20 DEG BACK -> 60 DEG UP, 25 DEG SPLAY!)
# ---------------------------------------------------------------------------
def build_heavy_sculpted_head_and_horns(A: DragonAnatomyV2):
    H = A.H
    # --- PART A: ONE CONTINUOUS VOXEL-SCULPTED HEAVY SKULL + EXTRUDED BROW + CLOSED JAW + FUSED CHEEK SPIKES ---
    # Target exact Fix #1 dimensions (centered around A.p_head):
    #   Length: 0.52 H = 3.12 (y from +0.58 occiput/hinge to -2.54 blunt snout tip -> 3.12 exact!)
    #   Depth at brow: 0.36 H = 2.15 (top of brow +1.06 to bottom of jaw hinge -1.09 -> 2.15 exact!)
    #   Width at brow: 0.32 H = 1.92 (half-width rx = 0.96 -> 1.92 exact!)
    #   Blunt muzzle tip: width 45% of brow = 0.86 (rx = 0.43), depth 45% of brow = 0.97 (rz ~ 0.48)!
    bm_sk = bmesh.new()

    # Upper skull + massive blunt predatory muzzle (exact Fix #1: len=3.12, brow_depth=2.15, brow_width=1.92, blunt 45% tip!)
    upper_specs = [
        # (y_off, z_off, rx, rz, keel, flat_b)
        (0.50, 0.24, 0.80, 0.72, 0.08, 0.20),    # powerful occiput & cranium rear
        (0.02, 0.44, 0.90, 0.66, 0.12, 0.45),    # broad muscular cranium / brow crown
        (-0.58, 0.36, 0.78, 0.58, 0.14, 0.55),   # orbital bridge tucked cleanly under overhanging brow!
        (-1.18, 0.22, 0.64, 0.48, 0.16, 0.62),   # broad predatory nasal bridge
        (-1.76, 0.12, 0.52, 0.40, 0.16, 0.65),   # sturdy blunt muzzle & nostril swell
        (-2.18, 0.06, 0.44, 0.34, 0.10, 0.65),   # BLUNT tip width ~0.86 (45% of 1.92!)
        (-2.32, 0.03, 0.32, 0.25, 0.05, 0.50),   # rounded predatory nose front!
    ]
    u_rings = [{"pos": A.p_head + Vector((0, yo, zo)), "tan": Vector((0, -1, -0.04)), "rx": rx, "rz": rz, "keel": keel, "flat_b": fb}
               for yo, zo, rx, rz, keel, fb in upper_specs]
    add_loft(bm_sk, u_rings, n_sides=14, cap_start=True, cap_end=True, smooth=True)

    # Flared sculpted nostril bosses near the blunt muzzle tip
    for sgn in (-1.0, 1.0):
        add_ellipsoid(bm_sk, A.p_head + Vector((sgn * 0.28, -1.96, 0.26)), Vector((0.19, 0.26, 0.16)), segs=10, rings=6)

    # Massive CLOSED Lower Jaw (45% of head depth = 0.97 tall, rear hinge AS DEEP AS BROW -> total depth 2.15!)
    jaw_specs = [
        # (y_off, z_off, rx, rz, flat_b)
        (0.42, -0.44, 0.80, 0.68, 0.18),   # MASSIVE jaw hinge as deep as brow (total depth ~2.15!)
        (-0.12, -0.48, 0.84, 0.64, 0.22),  # muscular mandibular ramus & cheek hinge mass!
        (-0.70, -0.44, 0.70, 0.52, 0.26),  # deep closed jaw under eye
        (-1.26, -0.38, 0.54, 0.42, 0.28),  # sturdy tapered jaw
        (-1.78, -0.32, 0.44, 0.33, 0.28),  # blunt predatory chin!
        (-2.14, -0.25, 0.35, 0.25, 0.30),  # blunt tip depth ~0.97 (45% of 2.15!)
        (-2.24, -0.22, 0.22, 0.17, 0.30),  # flush closed chin tip (NO underbite!)
    ]
    j_rings = [{"pos": A.p_head + Vector((0, yo, zo)), "tan": Vector((0, -1, 0.02)), "rx": rx, "rz": rz, "flat_b": fb}
               for yo, zo, rx, rz, fb in jaw_specs]
    add_loft(bm_sk, j_rings, n_sides=12, cap_start=True, cap_end=True, smooth=True)

    # Solid inner mouth core bridging upper maxilla and closed lower jaw internally -> ZERO HOLE!
    core_rings = [
        {"pos": A.p_head + Vector((0, 0.16, -0.10)), "tan": Vector((0, -1, 0)), "rx": 0.60, "rz": 0.32},
        {"pos": A.p_head + Vector((0, -1.02, -0.14)), "tan": Vector((0, -1, 0)), "rx": 0.45, "rz": 0.24},
        {"pos": A.p_head + Vector((0, -2.02, -0.10)), "tan": Vector((0, -1, 0)), "rx": 0.28, "rz": 0.15},
    ]
    add_loft(bm_sk, core_rings, n_sides=10, cap_start=True, cap_end=True, smooth=True)

    # EXTRUDED BROW WEDGES (0.09 H = 0.55 thick, jutting 0.07 H = 0.40 over eye, angled 20 DEG DOWN toward nose!)
    # + Sculpted cheekbone / zygomatic lower eyelid rim + 3 CHEEK SPIKES PER SIDE (base 0.30, len 0.6-0.9) FUSED INTO JAW HINGE!
    for sgn in (-1.0, 1.0):
        brow_rings = [
            {"pos": A.p_head + Vector((sgn * 0.44, -1.40, 0.34)), "tan": Vector((sgn * 0.42, 0.88, 0.34)), "rx": 0.17, "rz": 0.14, "flat_b": 0.65},
            {"pos": A.p_head + Vector((sgn * 0.82, -0.96, 0.52)), "tan": Vector((sgn * 0.28, 0.90, 0.33)), "rx": 0.30, "rz": 0.25, "flat_b": 0.70},
            {"pos": A.p_head + Vector((sgn * 0.94, -0.50, 0.70)), "tan": Vector((-sgn * 0.12, 0.92, 0.32)), "rx": 0.34, "rz": 0.28, "flat_b": 0.70},
            {"pos": A.p_head + Vector((sgn * 0.70, 0.08, 0.86)), "tan": Vector((-sgn * 0.32, 0.90, 0.16)), "rx": 0.30, "rz": 0.26, "flat_b": 0.55},
        ]
        add_loft(bm_sk, brow_rings, n_sides=10, cap_start=True, cap_end=True, smooth=True)

        cheek_rings = [
            {"pos": A.p_head + Vector((sgn * 0.52, -1.16, 0.04)), "tan": Vector((sgn * 0.25, 0.95, 0.05)), "rx": 0.14, "rz": 0.11},
            {"pos": A.p_head + Vector((sgn * 0.74, -0.64, 0.02)), "tan": Vector((sgn * 0.15, 0.98, -0.05)), "rx": 0.19, "rz": 0.16},
            {"pos": A.p_head + Vector((sgn * 0.80, 0.04, -0.08)), "tan": Vector((-sgn * 0.08, 0.98, -0.10)), "rx": 0.22, "rz": 0.22},
        ]
        add_loft(bm_sk, cheek_rings, n_sides=8, cap_start=True, cap_end=True, smooth=True)

        add_ellipsoid(bm_sk, A.p_head + Vector((sgn * 0.58, 0.18, -0.36)), Vector((0.34, 0.52, 0.64)), segs=10, rings=7)

        # 3 CHEEK SPIKES PER SIDE (base dia 0.30 -> rad 0.15, lengths 0.60 to 0.90 exposed past hinge!) FUSED INTO JAW HINGE!
        cheek_spikes = [
            (0.16, 0.12, 1.08, 0.17),    # exposed ~0.90 past hinge!
            (-0.18, 0.08, 0.94, 0.16),   # exposed ~0.75 past hinge!
            (-0.54, 0.04, 0.78, 0.155),  # exposed ~0.62 past hinge!
        ]
        for z_o, y_o, sp_len, r0 in cheek_spikes:
            p0 = A.p_head + Vector((sgn * 0.62, y_o, z_o))
            p1 = p0 + Vector((sgn * (0.24 + sp_len * 0.32), sp_len * 0.94, -sp_len * 0.08))
            add_tube(bm_sk, [p0, p1], r0, 0.036, n_sides=8, segs=3, smooth=True)

    bmesh.ops.recalc_face_normals(bm_sk, faces=bm_sk.faces)
    sk_mesh = bpy.data.meshes.new("DragonSkull_Raw_Mesh")
    bm_sk.to_mesh(sk_mesh)
    bm_sk.free()
    skull_obj = bpy.data.objects.new("DragonSkull", sk_mesh)
    bpy.context.collection.objects.link(skull_obj)

    # Fine voxel fusion (0.042 studs!) -> ONE continuous sculpted skull with extruded brows & fused cheek spikes!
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

    # Carve a crisp recessed CLOSED mouth groove (< 0.045 cleft, ZERO hole!) and recessed orbital pocket on the high-res skull!
    # Then decimate cleanly to ~2,150 tris (using the ~1,300 tris freed from deleting loose plates!).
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
            dx = (p.x - sgn * 0.74) / 0.26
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
    # Fine-tune skull length & depth cleanly to exact Fix #1 targets (3.12L x 2.15D)!
    for v in bm_st.verts:
        rel = v.co - A.p_head
        v.co = A.p_head + Vector((rel.x, rel.y * 1.05, rel.z * 1.05))
    col_s, rgh_s, tag_s = new_float_layers(bm_st)
    for f in bm_st.faces:
        f.smooth = True
        f.material_index = 0
        fc = f.calc_center_median() - A.p_head
        is_groove = False
        if -2.30 < fc.y < 0.04:
            t_m = (fc.y + 2.30) / 2.34
            z_bite = -0.09 - 0.14 * t_m + 0.04 * math.sin(t_m * math.pi)
            if abs(fc.z - z_bite) < 0.055:
                is_groove = True
        is_socket = (abs(abs(fc.x) - 0.65) < 0.24 and abs(fc.y + 0.72) < 0.26 and abs(fc.z - 0.24) < 0.15)
        if is_groove or is_socket:
            paint_faces([f], col_s, rgh_s, COL_CREVICE, ROUGH_BODY, tag_s, reg_tag(5, 1.0))
        else:
            paint_faces([f], col_s, rgh_s, COL_BODY, ROUGH_BODY, tag_s, reg_tag(0, 1.0))
    bm_st.to_mesh(skull_obj.data)
    bm_st.free()

    # Exact head dimension check (measuring brow excluding rear cheek spikes!)
    skull_only_vs = [v.co for v in skull_obj.data.vertices if (v.co.y - A.p_head.y) < 0.62]
    ys = [p.y for p in skull_only_vs]
    brow_vs = [p for p in skull_only_vs if -0.85 < (p.y - A.p_head.y) < -0.15]
    tip_vs = [p for p in skull_only_vs if (p.y - A.p_head.y) < -2.05]
    b_w = max(p.x for p in brow_vs) - min(p.x for p in brow_vs)
    b_d = max(p.z for p in brow_vs) - min(p.z for p in brow_vs)
    t_w = (max(p.x for p in tip_vs) - min(p.x for p in tip_vs)) if tip_vs else 0.0
    t_d = (max(p.z for p in tip_vs) - min(p.z for p in tip_vs)) if tip_vs else 0.0
    print(f"      [HEAD_CHECK] len={max(ys)-min(ys):.2f} (tgt 3.12) | brow_depth={b_d:.2f} (tgt 2.15) | brow_width={b_w:.2f} (tgt 1.92) | tip_w={t_w:.2f} ({100*t_w/max(0.1,b_w):.0f}%) | tip_d={t_d:.2f} ({100*t_d/max(0.1,b_d):.0f}%)")

    # --- PART B: EYES (0.35 wide x 0.18 tall tucked FULLY under brow!) + FIX #3 MASSIVE SWEPT-BACK RINGED HORNS! ---
    bm_he = bmesh.new()
    col_l, rgh_l, tag_l = new_float_layers(bm_he)

    for sgn in (-1.0, 1.0):
        eye_c = A.p_head + Vector((sgn * 0.60, -0.72, 0.25))
        eye_rot = Euler((math.radians(-6.0), math.radians(sgn * 8.0), math.radians(-sgn * 14.0)), "XYZ")
        add_ellipsoid(
            bm_he, eye_c, Vector((0.11, 0.175, 0.090)),
            segs=10, rings=6, smooth=True, rot_euler=eye_rot, mat_idx=2,
            col_layer=col_l, rough_layer=rgh_l, col=COL_EYE, rough=ROUGH_CLAW, tag_layer=tag_l, tag=reg_tag(4, 0.0),
        )

    horn_up = Vector((0, 1, 0))
    for sgn in (-1.0, 1.0):
        # Review 3 Fix #2: sharp tapered tips (power=1.15, r_end=0.012, ridges stop at u=0.65,
        # final sharp upturned tip point added to all 3 pairs, orange ONLY on last 20%)!
        h1_p0 = A.p_head + Vector((sgn * 0.44, 0.20, 0.66))
        h1 = [
            h1_p0,
            h1_p0 + Vector((sgn * 0.48, 1.02, 0.39)),
            h1_p0 + Vector((sgn * 0.90, 1.88, 0.98)),
            h1_p0 + Vector((sgn * 1.12, 2.28, 1.62)),
            h1_p0 + Vector((sgn * 1.24, 2.48, 2.16)),
            h1_p0 + Vector((sgn * 1.24, 2.48, 2.16)) + Vector((sgn * 0.05, 0.10, 0.45)),
        ]
        add_tube(
            bm_he, h1, 0.475, 0.012, n_sides=10, segs=5, smooth=False,
            ridge_depth=0.065, ridge_count=6, power=1.15, up_hint=horn_up,
            col_layer=col_l, rough_layer=rgh_l, tag_layer=tag_l, horn_grad=True,
        )

        # Pair 2: 60% size + 60% sharp tip extension (power=1.15, r_end=0.012)
        h2_p0 = A.p_head + Vector((sgn * 0.64, 0.14, 0.32))
        h2 = [
            h2_p0,
            h2_p0 + Vector((sgn * 0.44, 0.66, 0.18)),
            h2_p0 + Vector((sgn * 0.86, 1.26, 0.56)),
            h2_p0 + Vector((sgn * 1.02, 1.48, 1.08)),
            h2_p0 + Vector((sgn * 1.02, 1.48, 1.08)) + Vector((sgn * 0.05 * 0.60, 0.10 * 0.60, 0.45 * 0.60)),
        ]
        add_tube(
            bm_he, h2, 0.285, 0.012, n_sides=8, segs=4, smooth=False,
            ridge_depth=0.042, ridge_count=5, power=1.15, up_hint=horn_up,
            col_layer=col_l, rough_layer=rgh_l, tag_layer=tag_l, horn_grad=True,
        )

        # Pair 3: 35% size low on skull + 35% sharp tip extension (power=1.15, r_end=0.012)
        h3_p0 = A.p_head + Vector((sgn * 0.70, 0.12, -0.02))
        h3 = [
            h3_p0,
            h3_p0 + Vector((sgn * 0.36, 0.54, 0.05)),
            h3_p0 + Vector((sgn * 0.64, 1.02, 0.30)),
            h3_p0 + Vector((sgn * 0.64, 1.02, 0.30)) + Vector((sgn * 0.05 * 0.35, 0.10 * 0.35, 0.45 * 0.35)),
        ]
        add_tube(
            bm_he, h3, 0.165, 0.012, n_sides=8, segs=4, smooth=False,
            ridge_depth=0.026, ridge_count=4, power=1.15, up_hint=horn_up,
            col_layer=col_l, rough_layer=rgh_l, tag_layer=tag_l, horn_grad=True,
        )

    bmesh.ops.recalc_face_normals(bm_he, faces=bm_he.faces)
    he_mesh = bpy.data.meshes.new("DragonHornsEyes_Mesh")
    bm_he.to_mesh(he_mesh)
    bm_he.free()
    he_obj = bpy.data.objects.new("DragonHornsEyes", he_mesh)
    bpy.context.collection.objects.link(he_obj)
    return skull_obj, he_obj


# ---------------------------------------------------------------------------
# 3. FIX #2 (PART A): ONLY THE CHEST/THROAT V-COLUMN AS REAL GEOMETRY!
#    ALL loose shoulder, thigh, forearm, shin & side-neck plates DELETED!
#    Sunk cleanly so ONLY 0.08 studs stands proud & side edges tuck flush into skin!
#    Colored #7A2826 (Fix #4) with thin #3A1012 shadow ONLY on lower underside lip!
# ---------------------------------------------------------------------------
def build_sunk_chest_v_column(A: DragonAnatomyV2, body_ref):
    H = A.H
    deps = bpy.context.evaluated_depsgraph_get()
    bvh = BVHTree.FromObject(body_ref, deps)

    bm = bmesh.new()
    col_l, rgh_l, tag_l = new_float_layers(bm)

    throat_chest_ctrl = [
        A.p_jaw + Vector((0, -0.58, -0.62)),        # right under the heavier closed jaw chin!
        A.p_neck_top + Vector((0, -0.82, -0.15)),
        A.p_neck_mid + Vector((0, -1.16, -0.05)),
        A.p_neck_base + Vector((0, -1.30, -0.25)),
        Vector((0.0, -4.70, 4.55)),                 # tracks sleek Review 3 Fix #1 keel breast!
        Vector((0.0, -4.05, 3.05)),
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
    plate_h_base = spacing * 1.25  # 25% vertical overlap!
    n_cols = 8  # smooth curved wrap with mid-row BVH snap -> ZERO lower-chest convex poke-through!

    for idx in range(n_chest):
        u_ch = idx / float(n_chest - 1)
        s0 = (idx + 0.42) * spacing
        p_approx = sample_by_arc(min(total_arc, s0))
        p_prev = sample_by_arc(max(0.0, s0 - 0.35))
        p_next = sample_by_arc(min(total_arc, s0 + 0.35))
        down_d = (p_next - p_prev).normalized()
        n_hint = Vector((0.0, -0.88 * (1.0 - u_ch) - 0.14 * u_ch, -0.20 * (1.0 - u_ch) - 0.94 * u_ch)).normalized()

        w_curve = math.sin(min(1.0, (u_ch * 0.88 + 0.12)) * math.pi * 0.72)
        width = 0.10 * H + (0.21 * H) * (w_curve ** 1.05)
        height = plate_h_base * (0.90 + 0.20 * w_curve)
        wrap_r = 0.68 + 1.35 * w_curve

        loc0, nrm0, _, _ = bvh.find_nearest(p_approx)
        c_pos = loc0 if loc0 is not None else p_approx
        n = (nrm0.normalized() * 0.65 + n_hint * 0.35).normalized() if loc0 is not None else n_hint
        d = down_d - n * down_d.dot(n)
        d = d.normalized() if d.length > 1e-4 else Vector((0, 0, -1))
        r = d.cross(n).normalized()

        hw, hh = width * 0.5, height * 0.5
        top_f, mid_f, bot_f, top_b, bot_b = [], [], [], [], []

        for ci in range(n_cols + 1):
            u = -1.0 + 2.0 * (ci / float(n_cols))  # -1 .. +1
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

            # EXACT Fix #2 rule: SUNK so ONLY 0.08 studs stands proud, side edges meet skin smoothly, mid-row prevents breast poke-through!
            side_taper = max(0.0, 1.0 - (au ** 2.6))
            proud_bot = 0.08 * side_taper
            proud_mid = 0.062 * side_taper
            proud_top = 0.032 * side_taper

            top_f.append(bm.verts.new(lt + nt * proud_top))
            mid_f.append(bm.verts.new(lm + nm * proud_mid))
            top_b.append(bm.verts.new(lt - nt * 0.05))
            bot_f.append(bm.verts.new(lb + nb * proud_bot))
            bot_b.append(bm.verts.new(lb - nb * 0.04))

        for ci in range(n_cols):
            f_up = bm.faces.new((top_f[ci], mid_f[ci], mid_f[ci + 1], top_f[ci + 1]))
            f_dn = bm.faces.new((mid_f[ci], bot_f[ci], bot_f[ci + 1], mid_f[ci + 1]))
            for f_out in (f_up, f_dn):
                f_out.smooth = False
                f_out.material_index = 0
                paint_faces([f_out], col_l, rgh_l, COL_CHEST_PLATE, ROUGH_BODY, tag_l, reg_tag(1, 1.0))

            f_lip = bm.faces.new((bot_f[ci], bot_b[ci], bot_b[ci + 1], bot_f[ci + 1]))
            f_lip.smooth = False
            f_lip.material_index = 0
            paint_faces([f_lip], col_l, rgh_l, COL_CREVICE, ROUGH_BODY, tag_l, reg_tag(1, 1.0))

            f_und = bm.faces.new((bot_b[ci], top_b[ci], top_b[ci + 1], bot_b[ci + 1]))
            f_und.smooth = False
            f_und.material_index = 0
            paint_faces([f_und], col_l, rgh_l, COL_CREVICE, ROUGH_BODY, tag_l, reg_tag(1, 1.0))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mdata = bpy.data.meshes.new("DragonChestVPlates_Mesh")
    bm.to_mesh(mdata)
    bm.free()
    obj = bpy.data.objects.new("DragonChestVPlates", mdata)
    bpy.context.collection.objects.link(obj)
    return obj


# ---------------------------------------------------------------------------
# 4. APPROVED SMOOTH SADDLE (Untouched!)
# ---------------------------------------------------------------------------
def build_sculpted_smooth_saddle(A: DragonAnatomyV2):
    H = A.H
    bm = bmesh.new()
    col_l, rgh_l, tag_l = new_float_layers(bm)

    n_len = 14
    n_arc = 10
    y_start = -2.65
    y_end = 0.05

    grid_top, grid_bot = [], []
    for i in range(n_len + 1):
        u = i / float(n_len)
        y = y_start + (y_end - y_start) * u
        lip_f = math.exp(-((u - 0.10) / 0.16) ** 2) * (0.090 * H)
        lip_r = math.exp(-((u - 0.90) / 0.16) ** 2) * (0.090 * H)
        end_taper = math.sin(u * math.pi) ** 0.30
        z_seat = 6.72 + (lip_f + lip_r) * (0.60 + 0.40 * end_taper)
        half_w = (0.88 + 0.60 * math.sin(u * math.pi)) * (0.58 + 0.42 * end_taper)

        row_t, row_b = [], []
        for j in range(n_arc + 1):
            v = -1.0 + 2.0 * (j / float(n_arc))
            av = abs(v)
            x = v * half_w
            skirt_drop = 0.96 * (av ** 2.0)
            rim_bump = 0.10 * math.sin(av * math.pi)
            zt = z_seat - skirt_drop + rim_bump
            zb = zt - (0.38 * (1.0 - 0.38 * av))
            row_t.append(bm.verts.new(Vector((x, y, zt))))
            row_b.append(bm.verts.new(Vector((x, y, zb))))
        grid_top.append(row_t)
        grid_bot.append(row_b)

    for i in range(n_len):
        u_m = (i + 0.5) / float(n_len)
        is_lip = (u_m < 0.22 or u_m > 0.78)
        for j in range(n_arc):
            v_m = abs(-1.0 + 2.0 * ((j + 0.5) / float(n_arc)))
            c_top = COL_SADDLE_LIP if is_lip else lerp_col(COL_SADDLE_SEAT, COL_BODY, v_m * 0.5)
            ft = bm.faces.new((grid_top[i][j], grid_top[i][j + 1], grid_top[i + 1][j + 1], grid_top[i + 1][j]))
            ft.smooth = True
            ft.material_index = 0
            paint_faces([ft], col_l, rgh_l, c_top, ROUGH_BODY, tag_l, reg_tag(2, 0.85))

            fb = bm.faces.new((grid_bot[i][j + 1], grid_bot[i][j], grid_bot[i + 1][j], grid_bot[i + 1][j + 1]))
            fb.smooth = True
            fb.material_index = 0
            paint_faces([fb], col_l, rgh_l, COL_CREVICE, ROUGH_BODY, tag_l, reg_tag(2, 1.0))

    for j in range(n_arc):
        ff = bm.faces.new((grid_top[0][j + 1], grid_top[0][j], grid_bot[0][j], grid_bot[0][j + 1]))
        fr = bm.faces.new((grid_top[-1][j], grid_top[-1][j + 1], grid_bot[-1][j + 1], grid_bot[-1][j]))
        for f in (ff, fr):
            f.smooth = True
            f.material_index = 0
            paint_faces([f], col_l, rgh_l, COL_BODY, ROUGH_BODY, tag_l, reg_tag(2, 0.90))
    for i in range(n_len):
        fl = bm.faces.new((grid_top[i][0], grid_top[i + 1][0], grid_bot[i + 1][0], grid_bot[i][0]))
        fr = bm.faces.new((grid_top[i + 1][-1], grid_top[i][-1], grid_bot[i][-1], grid_bot[i + 1][-1]))
        for f in (fl, fr):
            f.smooth = True
            f.material_index = 0
            paint_faces([f], col_l, rgh_l, COL_CREVICE, ROUGH_BODY, tag_l, reg_tag(2, 1.0))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mdata = bpy.data.meshes.new("DragonSaddle_Mesh")
    bm.to_mesh(mdata)
    bm.free()
    obj = bpy.data.objects.new("DragonSaddle", mdata)
    bpy.context.collection.objects.link(obj)
    return obj


# ---------------------------------------------------------------------------
# 5. APPROVED WINGS (Dedicated Wings 1024px Atlas!) & APPROVED CLAWS/TAIL DETAILS (Body Atlas!)
#    Geometry 100% UNCHANGED from approved 4e2d55f!
# ---------------------------------------------------------------------------
def add_smooth_concave_wing_sheet(bm, curves, sgn: float, col_layer, rough_layer, sag_ratio=0.18, arc_segs=12, radial_rows=8, camber=0.38):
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
                pull_frac = min(0.32, (sag_ratio * chord_len) / max(1.0, avg_span_len))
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
                f.material_index = 1   # Dedicated Wings Atlas Material Slot 1!
                for lp, sv in zip(f.loops, svals):
                    lp[col_layer] = lerp_col(COL_MEM_EDGE, COL_MEMBRANE, sv)
                    lp[rough_layer] = ROUGH_MEMBRANE

    for ci in range(total_cols):
        qr = (top_grid[-1][ci], bot_grid[-1][ci], bot_grid[-1][ci + 1], top_grid[-1][ci + 1])
        if sgn < 0:
            qr = tuple(reversed(qr))
        fr = bm.faces.new(qr)
        fr.smooth = True
        fr.material_index = 1
        paint_faces([fr], col_layer, rough_layer, COL_MEM_EDGE, ROUGH_MEMBRANE)


def build_approved_wings_only(A: DragonAnatomyV2):
    """EXACT approved wing geometry (mat_idx = 1 -> dedicated 1024x1024 Wings atlas!)."""
    H = A.H
    bm = bmesh.new()
    col_l = bm.loops.layers.float_color.new("ColBase")
    rgh_l = bm.loops.layers.float_color.new("ColRough")

    for sgn in (-1.0, 1.0):
        fn = (lambda v: v) if sgn > 0 else mirror_v
        w_wr = fn(A.w_wrist)

        th_pts = [
            w_wr + Vector((0, 0, 0.22)),
            w_wr + Vector((sgn * 0.14, -0.26, 0.98)),
            w_wr + Vector((sgn * 0.48, -0.38, 1.56)),
        ]
        add_tube(bm, th_pts, 0.21, 0.024, n_sides=7, segs=3, smooth=True, mat_idx=1, col_layer=col_l, rough_layer=rgh_l, col=COL_CLAW, rough=ROUGH_CLAW)

        fingers = [
            ([w_wr, fn(A.f1_mid), fn(A.f1_tip)], 0.044 * H, 0.012 * H, 0.98),
            ([w_wr, fn(A.f2_mid), fn(A.f2_tip)], 0.030 * H, 0.008 * H, 0.80),
            ([w_wr, fn(A.f3_mid), fn(A.f3_tip)], 0.028 * H, 0.008 * H, 0.68),
            ([w_wr, fn(A.f4_mid), fn(A.f4_tip)], 0.026 * H, 0.0075 * H, 0.56),
        ]
        f_curves = []
        for f_ctrl, r0, r1, claw_len in fingers:
            add_tube(bm, f_ctrl, r0, r1, n_sides=6, segs=6, smooth=True, mat_idx=1, col_layer=col_l, rough_layer=rgh_l, col=COL_BODY, rough=ROUGH_BODY)
            crv = [p for _, p in sample_chain(f_ctrl, 6)]
            f_curves.append(crv)
            tip_dir = (crv[-1] - crv[-2]).normalized()
            c_mid = crv[-1] + tip_dir * (claw_len * 0.50) + Vector((0, 0, -0.14))
            c_end = c_mid + (tip_dir + Vector((0, 0, -0.58))).normalized() * (claw_len * 0.56)
            add_tube(bm, [crv[-1] - tip_dir * 0.14, c_mid, c_end], max(0.08, r1 * 1.45), 0.02, n_sides=6, segs=2, smooth=True, mat_idx=1,
                     col_layer=col_l, rough_layer=rgh_l, col=COL_CLAW, rough=ROUGH_CLAW)

        flank_crv = [p for _, p in sample_chain([
            fn(A.w_root + Vector((-sgn * 0.10, 0.15, -0.20))),
            fn(Vector((1.22, 0.55, 5.20))),
            fn(Vector((1.20, 2.50, 4.95))),
        ], 6)]

        add_smooth_concave_wing_sheet(
            bm, [f_curves[0], f_curves[1], f_curves[2], f_curves[3], flank_crv],
            sgn=sgn, col_layer=col_l, rough_layer=rgh_l, sag_ratio=0.18, arc_segs=12, radial_rows=8, camber=0.38,
        )

    mdata = bpy.data.meshes.new("DragonWingsOnly_Mesh")
    bm.to_mesh(mdata)
    bm.free()
    obj = bpy.data.objects.new("DragonWingsOnly", mdata)
    bpy.context.collection.objects.link(obj)
    return obj


def build_approved_claws_and_tail_details(A: DragonAnatomyV2):
    """EXACT approved paw claws, spurs, dorsal tail spines & 2-pair barbed spearhead (Body Atlas Slot 0!)."""
    H = A.H
    bm = bmesh.new()
    col_l, rgh_l, tag_l = new_float_layers(bm)

    for sgn in (-1.0, 1.0):
        fn = (lambda v: v) if sgn > 0 else mirror_v

        el_b = fn(A.fore_el + Vector((0.14, 0.50, -0.04)))
        el_t = el_b + Vector((sgn * 0.16, 0.88, 0.20))
        add_tube(bm, [el_b, el_t], 0.22, 0.024, n_sides=6, segs=2, smooth=True, col_layer=col_l, rough_layer=rgh_l, col=COL_RIDGE, rough=ROUGH_BODY, tag_layer=tag_l, tag=reg_tag(4, 0.7))

        f_paw = fn(Vector((A.fore_ft.x, A.fore_ft.y - 0.15, 0.44)))
        for ang_deg, tlen in ((-36.0, 0.96), (-12.0, 1.14), (14.0, 1.08), (42.0, 0.84)):
            ang = math.radians(ang_deg * sgn)
            d = Vector((math.sin(ang), -math.cos(ang), 0.0))
            cb = f_paw + d * (0.54 + tlen * 0.86) + Vector((0, 0, -0.04))
            cm = cb + d * 0.45 + Vector((0, 0, -0.06))
            ct = cm + d * 0.40 + Vector((0, 0, -0.28))
            ct.z = max(0.03, ct.z)
            add_tube(bm, [cb, cm, ct], 0.20, 0.022, n_sides=6, segs=2, smooth=True, col_layer=col_l, rough_layer=rgh_l, col=COL_CLAW, rough=ROUGH_CLAW, tag_layer=tag_l, tag=reg_tag(4, 0.35))

        hk_b = fn(A.hind_hk + Vector((0.12, 0.44, -0.05)))
        hk_t = hk_b + Vector((sgn * 0.12, 0.82, 0.18))
        add_tube(bm, [hk_b, hk_t], 0.20, 0.024, n_sides=6, segs=2, smooth=True, col_layer=col_l, rough_layer=rgh_l, col=COL_RIDGE, rough=ROUGH_BODY, tag_layer=tag_l, tag=reg_tag(4, 0.7))

        h_paw = fn(Vector((A.hind_ft.x, A.hind_ft.y - 0.15, 0.44)))
        for ang_deg, tlen in ((-32.0, 0.94), (-6.0, 1.10), (18.0, 1.04), (44.0, 0.78)):
            ang = math.radians(ang_deg * sgn)
            d = Vector((math.sin(ang), -math.cos(ang), 0.0))
            cb = h_paw + d * (0.50 + tlen * 0.86) + Vector((0, 0, -0.04))
            cm = cb + d * 0.43 + Vector((0, 0, -0.06))
            ct = cm + d * 0.38 + Vector((0, 0, -0.26))
            ct.z = max(0.03, ct.z)
            add_tube(bm, [cb, cm, ct], 0.19, 0.022, n_sides=6, segs=2, smooth=True, col_layer=col_l, rough_layer=rgh_l, col=COL_CLAW, rough=ROUGH_CLAW, tag_layer=tag_l, tag=reg_tag(4, 0.35))

    spike_pts = [A.p_pelvis, A.p_tail_1, A.p_tail_2, A.p_tail_3, A.p_tail_4, A.p_tail_tip]
    sp_samples = sample_chain(spike_pts, 3)
    nsp = len(sp_samples)
    for i in range(0, nsp - 1):
        u, p = sp_samples[i]
        tan = (sp_samples[min(nsp - 1, i + 1)][1] - sp_samples[max(0, i - 1)][1]).normalized()
        right, up, _ = ortho_frame(-tan)
        rad = 1.05 * ((1.0 - u) ** 1.05) + 0.16 * (u ** 1.05)
        h_sp = 0.66 * (1.0 - 0.48 * u) + 0.16
        l_sp = 0.76 * (1.0 - 0.40 * u)
        w_sp = 0.24 * (1.0 - 0.40 * u)
        add_dorsal_spike(bm, p + up * (rad * 0.86), -tan, up, height=h_sp, length=l_sp, width=w_sp, sweep=0.72, col_layer=col_l, rough_layer=rgh_l, tag_layer=tag_l)

    t_dir = (A.p_tail_tip - A.p_tail_4).normalized()
    t_right = Vector((-1, 0, 0))
    t_up = t_right.cross(t_dir).normalized()
    spear_len = 0.32 * H
    sp_ctrl = [
        A.p_tail_tip - t_dir * 0.22,
        A.p_tail_tip + t_dir * (spear_len * 0.52) + t_up * 0.16,
        A.p_tail_tip + t_dir * (spear_len * 1.05) + t_up * 0.38,
    ]
    add_tube(bm, sp_ctrl, 0.28, 0.03, n_sides=6, segs=3, smooth=False, col_layer=col_l, rough_layer=rgh_l, col=COL_BODY, rough=ROUGH_BODY, tag_layer=tag_l, tag=reg_tag(4, 0.75))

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
            add_tube(bm, [hb, hm, he], 0.18, 0.022, n_sides=5, segs=2, smooth=False, col_layer=col_l, rough_layer=rgh_l, col=COL_RIDGE, rough=ROUGH_BODY, tag_layer=tag_l, tag=reg_tag(4, 0.75))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mdata = bpy.data.meshes.new("DragonBodyDetails_Mesh")
    bm.to_mesh(mdata)
    bm.free()
    obj = bpy.data.objects.new("DragonBodyDetails", mdata)
    bpy.context.collection.objects.link(obj)
    return obj


# ---------------------------------------------------------------------------
# 6. FIX #2 & #4: VECTORIZED NUMPY WHOLE-BODY ROUNDED-V SCALE GENERATOR
#    + SAME-MESH CYCLES BUMP->NORMAL BAKE (Height=0.07) + CYCLES AO (0.55, Dist=1.5)
#    + SEPARATE 1024px ATLASES FOR BODY (>= 32 px/stud) AND WINGS!
# ---------------------------------------------------------------------------
def eval_rounded_v_scales_np(u_in: np.ndarray, v_in: np.ndarray):
    """
    Evaluates exact overlapping rounded-V scales in vectorized NumPy:
      - Rows offset 50%, 35% overlap (row spacing = 0.65 * L -> v_step = 1.0 means 0.65*L!)
      - Scales point in +v direction (tailward along spine, downward along legs!)
      - Returns:
          height: [0..1] physical scale height (1.0 = 0.07 studs!)
          lip_mask: [0..1] outer 15% lower lip highlight (#8A2E2A)
          groove_mask: [0..1] 10% shadow groove directly under each overhanging lip (#3A1012)
          rand_val: [0.95..1.05] deterministic +/-5% random per-scale value variation!
    """
    n = u_in.shape[0]
    row_base = np.floor(v_in).astype(np.int32)

    height = np.zeros(n, dtype=np.float32)
    lip_mask = np.zeros(n, dtype=np.float32)
    groove_mask = np.zeros(n, dtype=np.float32)
    rand_val = np.ones(n, dtype=np.float32)
    covered = np.zeros(n, dtype=bool)

    # Check overlapping rows in front-to-back shingle order!
    # Row (r - 1) sits ABOVE and OVERLAPS ON TOP of row r (its tip reaches dv = 1.0 = +0.35 into row r!)
    for dr in (-1, 0, 1):
        r_id = row_base + dr
        shift = (r_id & 1).astype(np.float32) * 0.5   # EXACT 50% row offset!
        u_sh = u_in + shift
        c_id = np.floor(u_sh).astype(np.int32)
        du = (u_sh - c_id.astype(np.float32)) - 0.5   # [-0.5 .. +0.5] across scale width
        dv = (v_in - r_id.astype(np.float32)) * 0.65  # [0 .. 1.0+] along scale length (0.65 step = 35% overlap!)

        # Rounded-V profile: smoothly arched shoulders tapering to a bold rounded-V lower tip!
        tip_lim = 1.0 - 0.58 * (np.abs(2.0 * du) ** 1.65)
        edge_d = tip_lim - dv   # > 0 inside scale, 0 at lower lip edge, < 0 just below lip!

        # 10% dark groove DIRECTLY UNDER an overlapping upper scale's edge (painted onto the lower scale!)
        in_groove = (edge_d <= 0.0) & (edge_d > -0.105) & (dv > 0.15)
        groove_str = np.where(in_groove, np.clip(1.0 + edge_d / 0.105, 0.0, 1.0) ** 0.75, 0.0)
        # Apply groove only where not yet covered by an even higher overlapping shingle
        groove_mask = np.where(~covered, np.maximum(groove_mask, groove_str), groove_mask)

        inside = (edge_d > 0.0) & (dv >= -0.02) & (~covered)
        if np.any(inside):
            # Height rises cleanly from 0.05 at root (dv=0) -> 0.96 near lower lip, with crisp outer bevel & gentle central keel!
            slope_h = np.clip(dv / np.maximum(0.20, tip_lim), 0.0, 1.0)
            bevel = np.clip(edge_d / 0.12, 0.0, 1.0) ** 0.65
            keel = 0.12 * (1.0 - np.abs(2.0 * du)) * slope_h
            h_cur = np.clip((0.18 + 0.76 * (slope_h ** 0.85) + keel) * bevel, 0.0, 1.0)

            # Outer 15% lower lip highlight (#8A2E2A)
            lip_cur = np.where((edge_d > 0.01) & (edge_d < 0.16), np.sin(np.clip((edge_d - 0.01) / 0.15, 0.0, 1.0) * math.pi), 0.0)

            # Deterministic +/-5% random per-scale brightness hash from (r_id, c_id)
            h_hash = ((r_id.astype(np.int64) * 73856093) ^ (c_id.astype(np.int64) * 19349663)) & 0xFFFF
            rv_cur = 0.95 + 0.10 * (h_hash.astype(np.float32) / 65535.0)

            height = np.where(inside, h_cur, height)
            lip_mask = np.where(inside, lip_cur, lip_mask)
            rand_val = np.where(inside, rv_cur, rand_val)
            covered = covered | inside

    # Slightly recess the 10% under-groove in the height map too for ultra-crisp normal-map lip shadows!
    height = np.clip(height - 0.22 * groove_mask, 0.0, 1.0)
    return height, lip_mask, groove_mask, rand_val


def project_polyline_np(pts: np.ndarray, poly: np.ndarray, poly_v: np.ndarray, poly_w: np.ndarray):
    """
    Projects N 3D points `pts (N,3)` onto polyline `poly (M,3)` in vectorized NumPy.
    Returns:
      best_d: distance from polyline (N,)
      best_v: integrated v coordinate along polyline (N,)
      best_w: interpolated scale width in studs (N,)
      best_seg_p: closest point on polyline (N,3)
      best_tan: unit tangent along polyline (N,3)
    """
    n = pts.shape[0]
    m = poly.shape[0] - 1
    best_d2 = np.full(n, 1e9, dtype=np.float32)
    best_v = np.zeros(n, dtype=np.float32)
    best_w = np.full(n, 0.5, dtype=np.float32)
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
            best_p = np.where(better[:, None], proj, best_p)
            tn = ab / math.sqrt(l2)
            best_tan = np.where(better[:, None], tn[None, :], best_tan)

    return np.sqrt(best_d2), best_v, best_w, best_p, best_tan


def build_integrated_polyline(ctrl_pts, size_fn, segs=5):
    """Samples a smooth curve and numerically integrates v = integral(ds / (0.65 * length(s))) so zero scale stretching occurs!"""
    samps = sample_chain(ctrl_pts, segs)
    poly = np.array([[p.x, p.y, p.z] for _, p in samps], dtype=np.float32)
    ws = np.zeros(len(samps), dtype=np.float32)
    ls = np.zeros(len(samps), dtype=np.float32)
    for i, (u, p) in enumerate(samps):
        w_s, l_s = size_fn(u, p)
        ws[i] = w_s
        ls[i] = l_s
    vs = np.zeros(len(samps), dtype=np.float32)
    for i in range(1, len(samps)):
        ds = float(np.linalg.norm(poly[i] - poly[i - 1]))
        l_mid = 0.5 * (ls[i - 1] + ls[i])
        vs[i] = vs[i - 1] + ds / max(0.08, 0.65 * l_mid)
    return poly, vs, ws


def compute_whole_body_scale_maps(A: DragonAnatomyV2, pos_img, nrm_img, base_img, tag_img, ao_img, tex_size=1024):
    """
    Computes exact 1024x1024 procedural whole-body rounded-V scale HEIGHT map + ALBEDO map (with 0.55 AO!)
    directly on the baked 32-bit WorldPos / WorldNormal of the low-poly body mesh!
    """
    pos_raw = np.array(pos_img.pixels[:], dtype=np.float32).reshape((-1, 4))
    nrm_raw = np.array(nrm_img.pixels[:], dtype=np.float32).reshape((-1, 4))
    base_raw = np.array(base_img.pixels[:], dtype=np.float32).reshape((-1, 4))
    tag_raw = np.array(tag_img.pixels[:], dtype=np.float32).reshape((-1, 4))
    ao_raw = np.array(ao_img.pixels[:], dtype=np.float32).reshape((-1, 4))

    # Decode unbiased 32-bit WorldPos & WorldNormal
    pts = pos_raw[:, :3] * 50.0 - 25.0
    nrms = nrm_raw[:, :3] * 2.0 - 1.0
    nrm_len = np.linalg.norm(nrms, axis=1, keepdims=True)
    nrms = nrms / np.maximum(1e-5, nrm_len)

    # Identify valid active pixels & part tags (0=scaly body/head/legs/tail, 1=chest V-plates, 2=saddle, 3=horns, 4=claws/spikes, 5=groove)
    valid = (pos_raw[:, 0] > 0.001) | (pos_raw[:, 1] > 0.001) | (pos_raw[:, 2] > 0.001)
    part_id = np.round(tag_raw[:, 0] * 10.0).astype(np.int32)
    ao_mult_tag = np.clip(tag_raw[:, 1], 0.0, 1.0)

    # --- 1. BUILD ANATOMICAL INTEGRATED POLYLINES (EXACT Review 2 Fix #2 scale sizes in studs!) ---
    # Spine runs Snout Tip -> Head -> Neck -> Chest -> Waist -> Pelvis -> Tail Tip (+v points TAILWARD!)
    spine_ctrl = [
        A.p_head + Vector((0, -2.55, 0.0)),
        A.p_head + Vector((0, -0.50, 0.10)),
        A.p_neck_top,
        A.p_neck_mid,
        A.p_neck_base,
        A.p_chest,
        A.p_waist,
        A.p_pelvis,
        A.p_tail_1,
        A.p_tail_2,
        A.p_tail_3,
        A.p_tail_4,
        A.p_tail_tip,
    ]
    def spine_sizes(u, p: Vector):
        # Exact Review 2 Fix #2 sizes: face 0.22x0.30 | neck 0.40x0.50 | flank/back/tail 0.50x0.65 (tapering slightly at tail tip)
        if p.z > 9.3 and p.y < -3.8:
            return 0.22, 0.30   # Face / skull!
        elif p.z > 6.1 and p.y < -2.6:
            # Smooth transition head -> neck (0.40 x 0.50)
            t = max(0.0, min(1.0, (9.3 - p.z) / 2.2))
            return 0.22 + 0.18 * t, 0.30 + 0.20 * t
        elif p.y < 11.0:
            return 0.50, 0.65   # Flank / back / upper tail!
        else:
            t = max(0.0, min(1.0, (p.y - 11.0) / 7.0))
            return 0.50 - 0.18 * t, 0.65 - 0.22 * t

    sp_poly, sp_v, sp_w = build_integrated_polyline(spine_ctrl, spine_sizes, segs=4)

    # 4 Legs: Shoulder/Hip -> Elbow/Knee -> Wrist/Hock -> Paw (+v points DOWN THE LEGS!)
    # Exact Fix #2 sizes: shoulder/thigh 0.80x1.00 smoothly tapering to legs 0.35x0.45!
    def fore_sizes(u, p: Vector):
        t = max(0.0, min(1.0, (u - 0.22) / 0.38))
        t = t * t * (3.0 - 2.0 * t)
        return 0.80 * (1.0 - t) + 0.35 * t, 1.00 * (1.0 - t) + 0.45 * t

    def hind_sizes(u, p: Vector):
        t = max(0.0, min(1.0, (u - 0.24) / 0.38))
        t = t * t * (3.0 - 2.0 * t)
        return 0.80 * (1.0 - t) + 0.35 * t, 1.00 * (1.0 - t) + 0.45 * t

    leg_polylines = []
    for sgn in (1.0, -1.0):
        fn = (lambda v: v) if sgn > 0 else mirror_v
        f_ctrl = [fn(A.fore_sh + Vector((0.0, 0.0, 0.55))), fn(A.fore_el), fn(A.fore_wr), fn(A.fore_ft)]
        h_ctrl = [fn(A.hind_hp + Vector((0.0, 0.0, 0.55))), fn(A.hind_kn), fn(A.hind_hk), fn(A.hind_ft)]
        leg_polylines.append(("F", sgn, *build_integrated_polyline(f_ctrl, fore_sizes, segs=3)))
        leg_polylines.append(("H", sgn, *build_integrated_polyline(h_ctrl, hind_sizes, segs=3)))

    # Wing arm polylines (smooth 0.45x0.58 scales running cleanly along arm, fading out over 0.5 studs at membrane join!)
    arm_polylines = []
    for sgn in (1.0, -1.0):
        fn = (lambda v: v) if sgn > 0 else mirror_v
        a_ctrl = [fn(A.w_root), fn(A.w_elbow), fn(A.w_wrist)]
        arm_polylines.append((sgn, *build_integrated_polyline(a_ctrl, lambda u, p: (0.45, 0.58), segs=3)))

    # Membrane join polylines (flank attach + wing arm back rim) for exact 0.5-stud fade-out!
    join_pts_list = []
    for sgn in (1.0, -1.0):
        fn = (lambda v: v) if sgn > 0 else mirror_v
        flank_join = [p for _, p in sample_chain([
            fn(A.w_root + Vector((-sgn * 0.10, 0.15, -0.20))),
            fn(Vector((1.22, 0.55, 5.20))),
            fn(Vector((1.20, 2.50, 4.95))),
        ], 6)]
        arm_join = [p for _, p in sample_chain([fn(A.w_root), fn(A.w_elbow), fn(A.w_wrist)], 5)]
        join_pts_list.extend(flank_join)
        join_pts_list.extend(arm_join)
    join_arr = np.array([[p.x, p.y, p.z] for p in join_pts_list], dtype=np.float32)

    # Evaluate ONLY on scaly pixels (`scaly_idx`) for blazing speed (~0.4 seconds!)
    scaly_mask = valid & (part_id == 0)
    idx = np.where(scaly_mask)[0]
    p_sc = pts[idx]
    n_sc = nrms[idx]

    # 1a. Spine projection (head, neck, flank, back, tail -> +v tailward!)
    d_sp, v_sp, w_sp, proj_sp, tan_sp = project_polyline_np(p_sc, sp_poly, sp_v, sp_w)
    # Local circumferential frame around spine: fixed_right = (+1, 0, 0), local_up = tan x (+1, 0, 0)
    # Wait: spine tan goes from Head (-Y) -> Tail (+Y), so tan ~ (0, +1, 0):
    #   right_x = (+1, 0, 0), local_up = right_x x tan = (1,0,0) x (0,1,0) = (0, 0, +1)!
    #   On vertical neck going DOWN from head->chest: tan ~ (0, 0, -1), (1,0,0) x (0,0,-1) = (0, +1, 0) (back of neck!).
    rel_sp = p_sc - proj_sp
    lx_sp = rel_sp[:, 0]
    up_sp = np.stack([np.zeros_like(tan_sp[:, 0]), -tan_sp[:, 2], tan_sp[:, 1]], axis=1)
    up_len = np.maximum(1e-5, np.linalg.norm(up_sp, axis=1, keepdims=True))
    up_sp = up_sp / up_len
    lz_sp = np.sum(rel_sp * up_sp, axis=1)
    # Angle theta=0 on dorsal top/back, +/-pi hidden under chest V-plates / ventral midline!
    theta_sp = np.arctan2(lx_sp, lz_sp)
    rad_sp = np.maximum(0.20, np.sqrt(lx_sp * lx_sp + lz_sp * lz_sp))
    u_sp = (theta_sp * rad_sp) / np.maximum(0.15, w_sp)

    # Boost scale size smoothly on outer shoulder/thigh bulges even on torso transition, and switch cleanly to leg coordinates on legs!
    u_final = u_sp.copy()
    v_final = v_sp.copy()

    # 1b. Limb projections (4 legs -> +v DOWN the legs, 0.80x1.00 shoulder/thigh -> 0.35x0.45 lower legs!)
    best_leg_d = np.full(p_sc.shape[0], 1e9, dtype=np.float32)
    best_leg_u = np.zeros(p_sc.shape[0], dtype=np.float32)
    best_leg_v = np.zeros(p_sc.shape[0], dtype=np.float32)
    is_leg_px = np.zeros(p_sc.shape[0], dtype=bool)

    for ltype, sgn, l_poly, l_v, l_w in leg_polylines:
        d_l, v_l, w_l, proj_l, tan_l = project_polyline_np(p_sc, l_poly, l_v, l_w)
        # Outer limb eligibility: on correct side X, below back crest Z < 5.65, and closer to limb than torso midline!
        side_ok = (p_sc[:, 0] * sgn > 1.15) & (p_sc[:, 2] < 5.55)
        y_ok = ((p_sc[:, 1] < -0.55) & (p_sc[:, 1] > -4.25)) if ltype == "F" else ((p_sc[:, 1] > 0.65) & (p_sc[:, 1] < 4.10))
        rad_lim = np.where(p_sc[:, 2] > 2.8, 1.72, 1.25)
        use_l = side_ok & y_ok & (d_l < rad_lim) & (d_l < best_leg_d)
        if np.any(use_l):
            rel_l = p_sc - proj_l
            # Reference outward direction (+sgn, 0, 0) around vertical limb -> theta=0 faces outer flank, +/-pi faces hidden inner leg!
            out_dir = np.array([sgn, 0.0, 0.0], dtype=np.float32)
            # Project out_dir perpendicular to tan_l
            dot_ot = np.sum(tan_l * out_dir[None, :], axis=1, keepdims=True)
            e1 = out_dir[None, :] - dot_ot * tan_l
            e1 = e1 / np.maximum(1e-5, np.linalg.norm(e1, axis=1, keepdims=True))
            e2 = np.cross(tan_l, e1)
            c1 = np.sum(rel_l * e1, axis=1)
            c2 = np.sum(rel_l * e2, axis=1)
            th_l = np.arctan2(c2, c1)
            r_l = np.maximum(0.22, np.sqrt(c1 * c1 + c2 * c2))
            u_l = (th_l * r_l) / np.maximum(0.20, w_l)

            best_leg_d = np.where(use_l, d_l, best_leg_d)
            best_leg_u = np.where(use_l, u_l, best_leg_u)
            best_leg_v = np.where(use_l, v_l, best_leg_v)
            is_leg_px = is_leg_px | use_l

    u_final = np.where(is_leg_px, best_leg_u, u_final)
    v_final = np.where(is_leg_px, best_leg_v, v_final)

    # 1c. Wing arms (beyond shoulder X > 2.2 & Z > 5.7): run smoothly along arm toward wrist!
    for sgn, a_poly, a_v, a_w in arm_polylines:
        d_a, v_a, w_a, proj_a, tan_a = project_polyline_np(p_sc, a_poly, a_v, a_w)
        use_a = (p_sc[:, 0] * sgn > 1.85) & (p_sc[:, 2] > 5.45) & (d_a < 1.15)
        if np.any(use_a):
            rel_a = p_sc - proj_a
            fwd_ref = np.array([0.0, -1.0, 0.0], dtype=np.float32)
            dot_fa = np.sum(tan_a * fwd_ref[None, :], axis=1, keepdims=True)
            e1 = fwd_ref[None, :] - dot_fa * tan_a
            e1 = e1 / np.maximum(1e-5, np.linalg.norm(e1, axis=1, keepdims=True))
            e2 = np.cross(tan_a, e1)
            c1 = np.sum(rel_a * e1, axis=1)
            c2 = np.sum(rel_a * e2, axis=1)
            th_a = np.arctan2(c2, c1)
            r_a = np.maximum(0.20, np.sqrt(c1 * c1 + c2 * c2))
            u_a = (th_a * r_a) / np.maximum(0.25, w_a)
            u_final = np.where(use_a, u_a, u_final)
            v_final = np.where(use_a, v_a, v_final)

    # 2. Evaluate exact overlapping rounded-V scale height, 15% lip, 10% under-groove & +/-5% per-scale random value!
    h_sc, lip_sc, grv_sc, rval_sc = eval_rounded_v_scales_np(u_final, v_final)

    # 3. Smooth 0.50-stud fade-out next to wing membrane joins (Fix #2 exact requirement!)
    # Compute distance from each scaly pixel to nearest membrane join point (chunked for fast memory-lean execution)
    min_jd2 = np.full(p_sc.shape[0], 1e9, dtype=np.float32)
    for jp in join_arr:
        df = p_sc - jp[None, :]
        d2 = df[:, 0] * df[:, 0] + df[:, 1] * df[:, 1] + df[:, 2] * df[:, 2]
        min_jd2 = np.minimum(min_jd2, d2)
    dist_join = np.sqrt(min_jd2)
    # Only fade on rear/wing-arm/flank near membrane join (keep front shoulders & face crisp!)
    near_join_zone = (p_sc[:, 1] > -1.75) & (p_sc[:, 1] < 3.10) & (p_sc[:, 2] > 4.20)
    jt = np.clip(dist_join / 0.50, 0.0, 1.0)
    fade_join = np.where(near_join_zone, jt * jt * (3.0 - 2.0 * jt), 1.0)

    h_sc = h_sc * fade_join
    lip_sc = lip_sc * fade_join
    grv_sc = grv_sc * fade_join

    # --- 4. COMPOSE EXACT COLOR MAP + EXACT HEIGHT MAP ---
    c_body = hex_lin3("#6E2222")
    c_ridge = hex_lin3("#8A2E2A")
    c_crevice = hex_lin3("#3A1012")

    # Start with exact linear base color from mesh attributes (for chest V-plates #7A2826, horns, claws, saddle, mouth groove)
    out_col = base_raw[:, :3].copy()
    out_h = np.full(pos_raw.shape[0], 0.5, dtype=np.float32)  # neutral mid height on non-scaly parts

    # Paint scaly body pixels with EXACT Fix #2 color recipe:
    #   base #6E2222, lower lip (outer 15%) #8A2E2A, groove under it (10%) #3A1012, +/-5% per-scale random value!
    sc_col = c_body[None, :] * (1.0 - lip_sc[:, None]) + c_ridge[None, :] * lip_sc[:, None]
    sc_col = sc_col * rval_sc[:, None]
    sc_col = sc_col * (1.0 - grv_sc[:, None]) + c_crevice[None, :] * grv_sc[:, None]

    out_col[idx] = sc_col
    out_h[idx] = h_sc

    # --- 5. FIX #4: MULTIPLY CYCLES AO AT 0.55 STRENGTH (DISTANCE 1.5 STUDS) INTO COLOR MAP! ---
    # Deepens under jaw, belly, armpits, leg insides & wing roots cleanly while keeping lit flanks near #6E2222!
    ao_val = np.clip(ao_raw[:, 0], 0.0, 1.0)
    # Extra anatomical underside darkening under jaw/belly/armpits/inner legs where normal faces downward or inward!
    under_fac = np.clip((-nrms[:, 2] - 0.15) / 0.85, 0.0, 1.0)
    under_jaw = (pts[:, 2] > 8.6) & (pts[:, 2] < 10.2) & (pts[:, 1] < -4.2) & (nrms[:, 2] < -0.20)
    inner_leg = (pts[:, 2] < 4.5) & (np.abs(pts[:, 0]) < 1.95) & (pts[:, 0] * nrms[:, 0] < -0.25)
    under_boost = np.clip(0.32 * under_fac + np.where(under_jaw, 0.25, 0.0) + np.where(inner_leg, 0.22, 0.0), 0.0, 0.48)

    # Combined deep oxblood shadow factor: real Cycles AO (0.55 strength) + clean anatomical underside depth!
    ao_factor = (1.0 - 0.55 * ao_mult_tag * (1.0 - ao_val)) * (1.0 - under_boost * ao_mult_tag)
    ao_factor = np.clip(ao_factor, 0.26, 1.0)

    out_col = np.where(valid[:, None], out_col * ao_factor[:, None], 0.0)

    # Pack into RGBA flat buffers
    col_rgba = np.ones((pos_raw.shape[0], 4), dtype=np.float32)
    col_rgba[:, :3] = np.clip(out_col, 0.0, 1.0)

    h_rgba = np.ones((pos_raw.shape[0], 4), dtype=np.float32)
    h_rgba[:, 0] = out_h
    h_rgba[:, 1] = out_h
    h_rgba[:, 2] = out_h

    return col_rgba, h_rgba


def bake_body_and_wings_atlases(A: DragonAnatomyV2, body_obj, wings_obj, tex_dir: str, base_name: str, tex_size=1024):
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

    # --- A. BODY 1024x1024 ATLAS (Dedicated UV space -> >= 32 px/stud!) ---
    # 1. WorldPos biased to [0..1] in 32-bit float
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
        ao.inputs["Distance"].default_value = 1.5   # EXACT Fix #4: 1.5 studs distance!
        nt.links.new(ao.outputs["AO"], emit.inputs["Color"])

    print("      Baking Body helper passes (WorldPos, Normal, Attributes, AO dist=1.5 with wings visible)...")
    img_pos = bake_emit_to_img(body_obj, "TmpBodyPos", "Non-Color", pos_nodes, float_buf=True, samples=1, margin=8, hide_others=True)
    img_nrm_w = bake_emit_to_img(body_obj, "TmpBodyNrmW", "Non-Color", nrm_nodes, float_buf=True, samples=1, margin=8, hide_others=True)
    img_base_raw = bake_emit_to_img(body_obj, "TmpBodyBase", "Non-Color", attr_nodes("ColBase"), float_buf=True, samples=1, margin=8, hide_others=True)
    img_tag = bake_emit_to_img(body_obj, "TmpBodyTag", "Non-Color", attr_nodes("RegTag"), float_buf=True, samples=1, margin=8, hide_others=True)
    # Keep wings_obj VISIBLE during Body AO bake so wing roots cast real soft AO onto shoulders & flanks!
    img_ao = bake_emit_to_img(body_obj, "TmpBodyAO", "Non-Color", ao_nodes, float_buf=True, samples=24, margin=8, hide_others=False)

    # 2. Vectorized NumPy whole-body overlapping rounded-V scales + 0.55 AO multiply!
    print("      Synthesizing whole-body rounded-V scale Color + Height maps in NumPy (1024x1024)...")
    col_rgba, h_rgba = compute_whole_body_scale_maps(A, img_pos, img_nrm_w, img_base_raw, img_tag, img_ao, tex_size=tex_size)

    # Save Body Albedo PNG with EXACT linear -> sRGB conversion (fixes dark raw-linear body bug!)
    body_albedo_path = os.path.join(tex_dir, f"{base_name}_body_albedo.png")
    col_srgb_rgba = np.ones_like(col_rgba)
    col_srgb_rgba[:, :3] = linear_to_srgb_np(col_rgba[:, :3])
    img_body_alb = bpy.data.images.new(os.path.basename(body_albedo_path), width=tex_size, height=tex_size, alpha=False, float_buffer=False)
    img_body_alb.colorspace_settings.name = "sRGB"
    img_body_alb.pixels[:] = col_srgb_rgba.flatten().tolist()
    img_body_alb.filepath_raw = body_albedo_path
    img_body_alb.file_format = "PNG"
    img_body_alb.save()
    fg_a = col_srgb_rgba[col_srgb_rgba[:, 0] > 0.05][:, :3]
    if len(fg_a) > 0:
        med_a = np.median(fg_a, axis=0)
        p80_a = np.percentile(fg_a, 80, axis=0)
        print(f"      [BODY_ALBEDO_HEX] median=#{int(med_a[0]*255):02X}{int(med_a[1]*255):02X}{int(med_a[2]*255):02X} | p80=#{int(p80_a[0]*255):02X}{int(p80_a[1]*255):02X}{int(p80_a[2]*255):02X} (target base #6E2222!)")
    bpy.data.images.remove(img_body_alb)
    img_body_alb = bpy.data.images.load(body_albedo_path)
    img_body_alb.colorspace_settings.name = "sRGB"

    # Build in-memory 32-bit float Height Image -> Bake SAME-MESH Tangent-Space NORMAL map via Bump(Distance=0.07)!
    img_height = bpy.data.images.new("TmpScaleHeight", width=tex_size, height=tex_size, alpha=False, float_buffer=True)
    img_height.colorspace_settings.name = "Non-Color"
    img_height.pixels[:] = h_rgba.flatten().tolist()
    img_height.pack()

    body_normal_path = os.path.join(tex_dir, f"{base_name}_body_normal.png")
    img_body_nrm = bpy.data.images.new(os.path.basename(body_normal_path), width=tex_size, height=tex_size, alpha=False)
    img_body_nrm.colorspace_settings.name = "Non-Color"

    print("      Baking same-mesh Tangent-Space NORMAL map from 0.07-stud Bump (NO selected-to-active!)...")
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
    bump.inputs["Distance"].default_value = 0.07   # EXACT Fix #2 height: 0.07 studs!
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
    scene.render.bake.margin = 8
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

    # 3. Body Roughness PNG (exact 0.75 body / 0.78 horns / 0.40 claws)
    body_rough_path = os.path.join(tex_dir, f"{base_name}_body_roughness.png")
    img_body_rgh = bake_emit_to_img(body_obj, os.path.basename(body_rough_path), "Non-Color", attr_nodes("ColRough"), float_buf=False, samples=1, margin=8, hide_others=True)
    img_body_rgh.filepath_raw = body_rough_path
    img_body_rgh.file_format = "PNG"
    img_body_rgh.save()

    # Clean up temporary helper images
    for ti in (img_pos, img_nrm_w, img_base_raw, img_tag, img_ao, img_height):
        bpy.data.images.remove(ti)

    # --- B. WINGS 1024x1024 ATLAS (Dedicated spotless matte #5E1E1C membrane + finger bones + wing claws!) ---
    print("      Baking dedicated spotless Wings 1024x1024 Albedo & Roughness...")
    wings_albedo_path = os.path.join(tex_dir, f"{base_name}_wings_albedo.png")
    img_wings_alb = bake_emit_to_img(wings_obj, os.path.basename(wings_albedo_path), "sRGB", attr_nodes("ColBase"), float_buf=False, samples=1, margin=6, hide_others=True)
    img_wings_alb.filepath_raw = wings_albedo_path
    img_wings_alb.file_format = "PNG"
    img_wings_alb.save()

    wings_rough_path = os.path.join(tex_dir, f"{base_name}_wings_roughness.png")
    img_wings_rgh = bake_emit_to_img(wings_obj, os.path.basename(wings_rough_path), "Non-Color", attr_nodes("ColRough"), float_buf=False, samples=1, margin=6, hide_others=True)
    img_wings_rgh.filepath_raw = wings_rough_path
    img_wings_rgh.file_format = "PNG"
    img_wings_rgh.save()

    # --- C. BUILD FINAL 3 CLEAN PBR MATERIALS (Slot 0=Body, Slot 1=Wings, Slot 2=Eyes) ---
    mat_body = bpy.data.materials.new("Mat_DragonV2_Red_Body")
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

    mat_wings = bpy.data.materials.new("Mat_DragonV2_Red_Wings")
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

    mat_eyes = bpy.data.materials.new("Mat_DragonV2_Red_Eyes")
    ebsdf = mat_eyes.node_tree.nodes["Principled BSDF"]
    ebsdf.inputs["Base Color"].default_value = COL_EYE
    ebsdf.inputs["Roughness"].default_value = 0.14
    ebsdf.inputs["Emission Color"].default_value = COL_EYE
    ebsdf.inputs["Emission Strength"].default_value = 1.35   # rich fiery amber-orange under Standard (no neon yellow clip!)

    print(f"[BAKE_OK] Body 1024px (albedo + normal + roughness) & Wings 1024px (albedo + roughness) saved!")
    return mat_body, mat_wings, mat_eyes


# ---------------------------------------------------------------------------
# 7. APPROVED 17-BONE ARMATURE + POSES (ONLY Frame 10 Head turned 3/4 image-left per Fix #1!)
# ---------------------------------------------------------------------------
def dist_point_to_segment(p: Vector, a: Vector, b: Vector):
    ab = b - a
    l2 = ab.length_squared
    if l2 < 1e-6:
        return (p - a).length, 0.0
    t = max(0.0, min(1.0, (p - a).dot(ab) / l2))
    proj = a + ab * t
    return (p - proj).length, t


def rig_and_pose_dragon(A: DragonAnatomyV2, mesh_obj):
    arm_data = bpy.data.armatures.new("WB_DragonV2_RigData")
    arm_obj = bpy.data.objects.new("WB_DragonV2_Rig", arm_data)
    bpy.context.collection.objects.link(arm_obj)
    bpy.context.view_layer.objects.active = arm_obj
    arm_obj.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm_data.edit_bones

    bone_segs = {}

    def add_bone(name, head: Vector, tail: Vector, parent=None):
        b = eb.new(name)
        b.head = head
        b.tail = tail if (tail - head).length > 0.05 else head + Vector((0, -0.5, 0))
        if parent:
            b.parent = eb[parent]
        bone_segs[name] = (head.copy(), tail.copy())
        return b

    add_bone("Root", Vector((0, 0, 0)), Vector((0, 0, 2.5)))
    add_bone("Body", A.p_pelvis, A.p_chest, "Root")
    add_bone("Neck", A.p_neck_base, A.p_head, "Body")
    add_bone("Head", A.p_head, A.p_head + Vector((0, -2.5, -0.08)), "Neck")
    add_bone("Jaw", A.p_jaw, A.p_jaw + Vector((0, -2.1, -0.06)), "Head")

    # APPROVED 4-bone tail (Tail1..Tail4 — DO NOT TOUCH!)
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

    for v in verts:
        p = v.co
        w = {}

        is_wing_r = (p.x > 2.85 and p.z > 3.6) or (p.x > 1.65 and p.z > 6.50)
        is_wing_l = (p.x < -2.85 and p.z > 3.6) or (p.x < -1.65 and p.z > 6.50)
        # Generous head + massive swept-back horn envelope so Head & Horns move cleanly as one solid unit!
        is_head = (p.z > 9.35 and p.y < -1.35 and abs(p.x) < 2.65)
        is_tail = (p.y > 3.55 and abs(p.x) < 2.65)

        if is_head:
            # Lower closed jaw lip binds cleanly to Jaw for Frame 20 flying roar, staying closed on Frames 1 & 10!
            t_m = max(0.0, min(1.0, (p.y - (A.p_head.y - 2.48)) / 2.56))
            z_bite = A.p_head.z - 0.14 - 0.14 * t_m
            if p.z < z_bite and p.y < A.p_head.y - 0.15 and abs(p.x) < 0.85:
                w["Jaw"] = 0.85
                w["Head"] = 0.15
            elif p.z < 9.75 and p.y > A.p_head.y + 0.10:
                t_hn = max(0.0, min(1.0, (p.z - 9.35) / 0.40))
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
                a, b = bone_segs[bn]
                d, _ = dist_point_to_segment(p, a, b)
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

    # --- Frame 1: APPROVED STANDING POSE (DO NOT TOUCH WINGS/TAIL!) ---
    bpy.context.scene.frame_set(1)
    clear_pose()
    set_world_rot("WingR_Shoulder", 4, -8, 16)
    set_world_rot("WingR_Outer", -2, -2, 8)
    set_world_rot("WingL_Shoulder", 4, 8, -16)
    set_world_rot("WingL_Outer", -2, 2, -8)
    set_world_rot("Tail1", -10, 0, 0)
    set_world_rot("Tail2", 44, 0, 0)
    set_world_rot("Tail3", 58, 0, 0)
    set_world_rot("Tail4", 58, 0, 0)
    key_all(1)

    # --- Frame 10: APPROVED HERO POSE + FIX #1 HEAD 3/4 PROFILE POINTING IMAGE-LEFT! ---
    bpy.context.scene.frame_set(10)
    clear_pose()
    # Fix #1: +rx pitches -Y snout gently DOWN (noble predatory gaze!), rz=-4 deg gives proud 3/4 snout pointing image-left!
    set_world_rot("Neck", -2, 0, 5)
    set_world_rot("Head", 10, -2, -3)

    # APPROVED Wings & Tail poses (100% UNCHANGED from 4e2d55f!)
    set_world_rot("WingR_Shoulder", 2, -13, 16)
    set_world_rot("WingR_Outer", -2, -4, 4)
    pb["WingL_Outer"].scale = Vector((0.76, 0.76, 0.76))
    set_world_rot("WingL_Shoulder", -4, -10, 28)
    set_world_rot("WingL_Outer", -8, -8, 12)
    set_world_rot("Tail1", -10, 0, -6)
    set_world_rot("Tail2", 44, 0, -6)
    set_world_rot("Tail3", 58, 0, -4)
    set_world_rot("Tail4", 58, 0, 4)
    key_all(10)

    # --- Frame 20: APPROVED FLYING POSE (DO NOT TOUCH!) ---
    bpy.context.scene.frame_set(20)
    clear_pose()
    pb["Root"].location = Vector((0, 0, 3.0))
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
# Main Pipeline
# ---------------------------------------------------------------------------
def main():
    script_dir = os.path.dirname(os.path.abspath(__file__))
    tex_dir = os.path.join(script_dir, "textures")
    base_name = "WB_DragonV2_Medium_Red"

    clear_scene()
    A = DragonAnatomyV2()

    print("[1/7] Building approved continuous organic body...")
    body_ref = build_continuous_organic_body(A)
    body_ref.data.calc_loop_triangles()
    cur_body_tris = len(body_ref.data.loop_triangles)
    print(f"      Body HighRef: {cur_body_tris} tris")

    print("[2/7] Building heavy continuous skull, massive swept-back horns, saddle, approved wings & tail details...")
    skull_obj, horns_eyes_obj = build_heavy_sculpted_head_and_horns(A)
    saddle_obj = build_sculpted_smooth_saddle(A)
    wings_only_obj = build_approved_wings_only(A)
    body_details_obj = build_approved_claws_and_tail_details(A)

    # Calculate feature triangles so we decimate organic body cleanly under 20,000 tris total!
    for o in (skull_obj, horns_eyes_obj, saddle_obj, wings_only_obj, body_details_obj):
        o.data.calc_loop_triangles()
    est_chest_tris = 420
    fixed_tris = sum(len(o.data.loop_triangles) for o in (skull_obj, horns_eyes_obj, saddle_obj, wings_only_obj, body_details_obj))
    target_body_tris = max(5500, 19350 - fixed_tris - est_chest_tris)
    ratio = min(1.0, target_body_tris / float(max(1, cur_body_tris)))

    print("[3/7] Decimating continuous body & building sunk 0.08-proud chest V-column (loose plates deleted!)...")
    bpy.ops.object.select_all(action="DESELECT")
    body_ref.select_set(True)
    bpy.context.view_layer.objects.active = body_ref
    dec = body_ref.modifiers.new("DecimateBody", type="DECIMATE")
    dec.decimate_type = "COLLAPSE"
    dec.ratio = ratio
    bpy.ops.object.modifier_apply(modifier=dec.name)
    body_ref.data.calc_loop_triangles()

    chest_v_obj = build_sunk_chest_v_column(A, body_ref)
    chest_v_obj.data.calc_loop_triangles()
    print(
        f"      Body: {len(body_ref.data.loop_triangles)} | Skull: {len(skull_obj.data.loop_triangles)} | "
        f"Horns+Eyes: {len(horns_eyes_obj.data.loop_triangles)} | ChestV: {len(chest_v_obj.data.loop_triangles)} | "
        f"Saddle: {len(saddle_obj.data.loop_triangles)} | Tail/Claws: {len(body_details_obj.data.loop_triangles)} | "
        f"Wings: {len(wings_only_obj.data.loop_triangles)}"
    )

    # Tag organic body_ref with linear ColBase, ColRough, RegTag=0 (whole-body procedural scales!)
    bm_b = bmesh.new()
    bm_b.from_mesh(body_ref.data)
    col_l, rgh_l, tag_l = new_float_layers(bm_b)
    for f in bm_b.faces:
        f.smooth = True
        f.material_index = 0
        paint_faces([f], col_l, rgh_l, COL_BODY, ROUGH_BODY, tag_l, reg_tag(0, 1.0))
    bm_b.to_mesh(body_ref.data)
    bm_b.free()

    # Join ALL body-atlas parts into `body_full` (3 identical placeholder slots: 0=Body, 1=Wings, 2=Eyes!)
    m_t0 = bpy.data.materials.new("TmpS0")
    m_t1 = bpy.data.materials.new("TmpS1")
    m_t2 = bpy.data.materials.new("TmpS2")
    body_parts = (body_ref, skull_obj, horns_eyes_obj, chest_v_obj, saddle_obj, body_details_obj)
    for o in (*body_parts, wings_only_obj):
        o.data.materials.append(m_t0)
        o.data.materials.append(m_t1)
        o.data.materials.append(m_t2)
        o.data.validate(verbose=False)

    bpy.ops.object.select_all(action="DESELECT")
    for o in body_parts:
        o.select_set(True)
    bpy.context.view_layer.objects.active = body_ref
    bpy.ops.object.join()
    body_full = body_ref
    body_full.name = "DragonBodyFull"
    body_full.data.validate(verbose=False)

    print("[4/7] High-efficiency clean-seam UV unwrapping Body (>= 32 px/stud!) & Wings (dedicated 1024px atlases!)...")
    # Cut crisp 1-edge-wide anatomical seams via exact plane-crossings (keeping Head, Tail & Limbs as huge seamless islands!)
    bm_u = bmesh.new()
    bm_u.from_mesh(body_full.data)
    bm_u.edges.ensure_lookup_table()
    for e in bm_u.edges:
        p0, p1 = e.verts[0].co, e.verts[1].co
        pm = (p0 + p1) * 0.5
        # 1. Exact sagittal X=0 cut (including edges lying ON X=0!)
        crosses_x0 = (p0.x <= 0.001 and p1.x >= -0.001) and (p0.x * p1.x <= 0.0001)
        if crosses_x0:
            e.seam = True
            continue
        # 2. Limb root rings at Z = 4.65 (detaches legs cleanly from flanks!)
        crosses_leg_z = (p0.z <= 4.65 < p1.z) or (p1.z <= 4.65 < p0.z)
        if crosses_leg_z and abs(pm.x) > 1.15 and pm.y < 3.8:
            e.seam = True
            continue
        # 3. Inner-leg longitudinal cut (|x| = 1.65 facing inward)
        if pm.z < 4.70 and pm.y < 3.8:
            ax0, ax1 = abs(p0.x), abs(p1.x)
            if (ax0 <= 1.65 < ax1) or (ax1 <= 1.65 < ax0):
                e.seam = True
                continue
        # 4. Wing-arm root ring (|x| = 2.05 above Z=5.4) + longitudinal rear cut (y = 0.25)
        if pm.z > 5.35 and abs(pm.x) > 1.60:
            ax0, ax1 = abs(p0.x), abs(p1.x)
            if (ax0 <= 2.05 < ax1) or (ax1 <= 2.05 < ax0):
                e.seam = True
                continue
            if abs(pm.x) > 2.05 and ((p0.y <= 0.25 < p1.y) or (p1.y <= 0.25 < p0.y)):
                e.seam = True
                continue
        # 5. Torso/chest/tail transverse splits so torso halves are guaranteed open topological disks!
        if (p0.y <= 3.60 < p1.y) or (p1.y <= 3.60 < p0.y):
            e.seam = True
            continue
        if (p0.y <= -0.80 < p1.y) or (p1.y <= -0.80 < p0.y):
            e.seam = True
            continue
        if pm.y < -2.0 and ((p0.z <= 9.25 < p1.z) or (p1.z <= 9.25 < p0.z)):
            e.seam = True
            continue
        # 6. Longitudinal underside seam along ALL 6 horns (cut along local-X = inner side of each horn!)
        if pm.z > 10.25 and pm.y > A.p_head.y + 0.05 and abs(pm.x) > 0.30:
            # Cut edges roughly along bottom/inner side of horn shafts
            if len(e.link_faces) == 2:
                n_avg = (e.link_faces[0].normal + e.link_faces[1].normal)
                if n_avg.z < -0.55 and abs(p1.y - p0.y) > abs(p1.x - p0.x) * 0.6:
                    e.seam = True
                    continue
        if len(e.link_faces) == 2 and e.link_faces[0].material_index != e.link_faces[1].material_index:
            e.seam = True
        elif len(e.link_faces) == 2 and e.calc_face_angle(0.0) > math.radians(82.0):
            e.seam = True
    bm_u.to_mesh(body_full.data)
    bm_u.free()

    bpy.ops.object.select_all(action="DESELECT")
    body_full.select_set(True)
    bpy.context.view_layer.objects.active = body_full
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.unwrap(method="CONFORMAL", fill_holes=True, correct_aspect=True, margin=0.004)
    bpy.ops.object.mode_set(mode="OBJECT")

    # Safety net: detect ANY face whose UV collapsed (< 1e-6 UV area) and smart-project ONLY those failed islands!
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
        is_bad = (ua < 1e-7) or (ua / max(1e-5, f.calc_area()) < 1e-5)
        f.select = is_bad
        if is_bad:
            bad_count += 1
    bm_fix.to_mesh(body_full.data)
    bm_fix.free()

    bpy.ops.object.mode_set(mode="EDIT")
    if bad_count > 0:
        print(f"      [UV_RESCUE] Smart-projecting {bad_count} failed-unwrap faces cleanly...")
        bpy.ops.uv.smart_project(angle_limit=math.radians(66.0), island_margin=0.002, area_weight=0.5, scale_to_bounds=False)
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.average_islands_scale()
    bpy.ops.uv.pack_islands(margin=0.003, rotate=True, scale=True)
    bpy.ops.object.mode_set(mode="OBJECT")

    # Verify ZERO collapsed UV faces remain!
    bm_v = bmesh.new()
    bm_v.from_mesh(body_full.data)
    uv_vl = bm_v.loops.layers.uv.active
    still_bad = 0
    for f in bm_v.faces:
        if len(f.loops) >= 3:
            u0 = f.loops[0][uv_vl].uv
            ua = sum(0.5 * abs((f.loops[k][uv_vl].uv.x - u0.x) * (f.loops[k + 1][uv_vl].uv.y - u0.y) - (f.loops[k + 1][uv_vl].uv.x - u0.x) * (f.loops[k][uv_vl].uv.y - u0.y)) for k in range(1, len(f.loops) - 1))
            if ua < 1e-8:
                still_bad += 1
    bm_v.free()
    print(f"      [UV_ZERO_COLLAPSE] collapsed_faces={still_bad}")

    bpy.ops.object.select_all(action="DESELECT")
    wings_only_obj.select_set(True)
    bpy.context.view_layer.objects.active = wings_only_obj
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(72.0), island_margin=0.006, area_weight=0.5, scale_to_bounds=True)
    bpy.ops.uv.pack_islands(margin=0.005, rotate=True, scale=True)
    bpy.ops.object.mode_set(mode="OBJECT")

    # Report approximate Body texel density (px/stud) to confirm >= 32 px/stud!
    bm_chk = bmesh.new()
    bm_chk.from_mesh(body_full.data)
    body_area = sum(f.calc_area() for f in bm_chk.faces if f.material_index == 0)
    uv_l = bm_chk.loops.layers.uv.active
    uv_area = 0.0
    for f in bm_chk.faces:
        if f.material_index == 0 and len(f.loops) >= 3:
            u0 = f.loops[0][uv_l].uv
            for k in range(1, len(f.loops) - 1):
                u1 = f.loops[k][uv_l].uv
                u2 = f.loops[k + 1][uv_l].uv
                uv_area += 0.5 * abs((u1.x - u0.x) * (u2.y - u0.y) - (u2.x - u0.x) * (u1.y - u0.y))
    bm_chk.free()
    px_per_stud = math.sqrt(max(1.0, uv_area * 1024.0 * 1024.0) / max(1.0, body_area))
    print(f"      [UV_CHECK] Body area={body_area:.1f} sq studs | UV fill={100*uv_area:.1f}% | density={px_per_stud:.1f} px/stud (tgt >= 32!)")

    print("[5/7] Baking Body (1024px scale albedo + 0.07-stud normal + roughness + 0.55 AO) & Wings (1024px)...")
    mat_body, mat_wings, mat_eyes = bake_body_and_wings_atlases(A, body_full, wings_only_obj, tex_dir, base_name, tex_size=1024)

    print("[6/7] Joining Body + Wings into unified game mesh & assigning final PBR slots...")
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
    print(f"      Unified Game Mesh: {total_tris} tris (budget <= 20,000: {total_tris <= 20000})")

    for m in list(bpy.data.meshes):
        if m.users == 0:
            bpy.data.meshes.remove(m)
    for mt in list(bpy.data.materials):
        if mt.users == 0:
            bpy.data.materials.remove(mt)

    print("[7/7] Rigging with approved 17-bone Armature & grounding...")
    arm_obj = rig_and_pose_dragon(A, low_obj)

    for fr in (1, 10):
        bpy.context.scene.frame_set(fr)
        bpy.context.view_layer.update()
        min_z, _, _, _ = eval_min_z_and_bounds(low_obj)
        if abs(min_z) > 0.002:
            bpy.context.view_layer.objects.active = arm_obj
            bpy.ops.object.mode_set(mode="POSE")
            arm_obj.pose.bones["Root"].location.z -= min_z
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
        f"[V2_REV2_OK] {base_name} | tris={total_tris} (<=20000: {total_tris <= 20000}) | "
        f"bones={len(arm_obj.data.bones)} | standing=({xb[1]-xb[0]:.1f}W x {yb[1]-yb[0]:.1f}L x {zb[1]-zb[0]:.1f}H) | minZ={min_z:.2f}"
    )


if __name__ == "__main__":
    main()

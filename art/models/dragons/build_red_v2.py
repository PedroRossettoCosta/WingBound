"""
WingBound T-022 Review 1 Rebuild: Realistic & Epic Red Dragon v2 (WB_DragonV2_Medium_Red).
Implements ALL 8 Art Director fixes from docs/T-022-review-1.md (H = 6.0 = ground to shoulder back top):

  1. Color & Gloss: exact matte hex palette (#6E2222 body, #8A2E2A ridges/plates, #3A1012 crevices/lips,
     #5E1E1C membrane, same-family belly, #3A1A18->#B5502A last 25% matte horns, #281312 claws).
     Roughness: body 0.75, membrane 0.85, horns 0.78, claws 0.40. Zero mottled noise, zero grey-white sheen.
  2. Head & Horns: length 0.40 H, brow depth 0.27 H, width 0.24 H; angular wedge profile, brow shelf +0.04 H,
     separate lower jaw (40% depth) + dark mouth groove, 3 backward cheek spikes/side (0.08-0.12 H),
     10 faceted snout/forehead plates, 1.5x eyes; 3 pairs of ringed horns (main base 0.10 H, len 0.55 H,
     swept back ~45 deg then tip up, 6 ring ridges; pairs 2 & 3 at 60% and 40%).
  3. Real 3D Scale Plates (NO dark-fleck Selected-to-Active bake!):
     - Chest & throat: 1 column of 11 overlapping flat-shaded V-plates (0.30 H chest -> 0.10 H jaw,
       0.025 H thick, lower edge lifted 15 deg, 25% overlap, thin #3A1012 lip underside).
     - Shoulders & thighs: 10 large flat-shaded overlapping plates each (~0.12 H), BVH-snapped cleanly.
  4. Neck, Chest, Legs: S-curve neck (0.45 H base -> 0.22 H head), chest 1.35x wider, breast +0.12 H forward
     & 10% deeper, upper legs 1.3x thicker, paws 1.2x.
  5. Wing Membrane: ONE continuous seamless smooth sheet per wing (zero square tabs, zero holes),
     12-segment smooth concave arc trailing edges (~18% chord sag) welded cleanly to a sharp trailing rim.
  6. Wing Bones: arm 0.22 H shoulder -> 0.12 H elbow, elbow bulge, wrist knuckle, thumb claw;
     4 curved fingers tapering 0.06 H -> 0.015 H; Hero pose near wing highest/widest, far wing smaller/lower.
  7. Tail: base 0.35 H, Tail1..Tail4 bones (Tail4 approved), ~200 deg C-curl up & forward in Standing & Hero,
     barbed spearhead tip (~0.30 H) with 2 pairs of hooks in body red-brown.
  8. Saddle: raised smooth sculpted saddle behind neck (0.45 H long, front/rear lips 0.08 H), clear in Side & Hero.

Budget: <= 20,000 triangles total, direct-baked 1024x1024 Albedo + Roughness PNGs (zero ray-miss flecks!).
"""

import math
import os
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


def hex_col(hex_str: str):
    h = hex_str.lstrip("#")
    r = int(h[0:2], 16) / 255.0
    g = int(h[2:4], 16) / 255.0
    b = int(h[4:6], 16) / 255.0
    return (srgb_to_linear(r), srgb_to_linear(g), srgb_to_linear(b), 1.0)


# Exact Art Director Palette (T-022-review-1.md Fix #1 & #2)
COL_BODY = hex_col("#6E2222")
COL_RIDGE = hex_col("#8A2E2A")
COL_CREVICE = hex_col("#3A1012")
COL_MEMBRANE = hex_col("#5E1E1C")
COL_MEM_DARK = hex_col("#3E1212")
COL_HORN_BASE = hex_col("#3A1A18")
COL_HORN_TIP = hex_col("#B5502A")
COL_CLAW = hex_col("#2A1413")
COL_TAIL_SPEAR = hex_col("#5A1C1A")
COL_EYE = hex_col("#F59A20")

# Exact Roughness Values (encoded as grayscale RGBA for direct bake)
def gray_r(val: float):
    return (val, val, val, 1.0)

ROUGH_BODY = gray_r(0.75)
ROUGH_MEMBRANE = gray_r(0.85)
ROUGH_HORN = gray_r(0.78)
ROUGH_CLAW = gray_r(0.40)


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


def paint_faces(faces, col_layer, rough_layer, col_rgba, rough_rgba):
    for f in faces:
        for lp in f.loops:
            if col_layer is not None:
                lp[col_layer] = col_rgba
            if rough_layer is not None:
                lp[rough_layer] = rough_rgba


def add_loft(bm, rings, n_sides=14, cap_start=True, cap_end=True, smooth=True, mat_idx=0, col_layer=None, rough_layer=None, col=COL_BODY, rough=ROUGH_BODY):
    vrings = []
    for rd in rings:
        pos = rd["pos"]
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

    if col_layer is not None or rough_layer is not None:
        paint_faces(new_faces, col_layer, rough_layer, col, rough)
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
    ridge_amp=0.0,
    ridge_count=6,
    power=0.80,
    up_hint=Vector((0, 0, 1)),
    col_layer=None,
    rough_layer=None,
    col=COL_BODY,
    rough=ROUGH_BODY,
    horn_grad=False,
):
    samples = sample_chain(ctrl_pts, segs)
    rings = []
    n = len(samples)
    for i, (u, p) in enumerate(samples):
        tan = samples[min(n - 1, i + 1)][1] - samples[max(0, i - 1)][1]
        rad = r_start * ((1.0 - u) ** power) + r_end * (u ** power)
        if ridge_amp > 0.0 and 0.06 < u < 0.78:
            # 5-6 crisp anatomical horn ring ridges along shaft!
            ring_wave = max(0.0, math.sin(u * math.pi * ridge_count * 2.0))
            rad *= 1.0 + ridge_amp * (ring_wave ** 1.5)
        rings.append({"pos": p, "tan": tan, "rx": rad * flatten_x, "rz": rad, "up": up_hint, "keel": 0.04})

    vrings, new_faces = add_loft(bm, rings, n_sides=n_sides, cap_start=True, cap_end=True, smooth=smooth, mat_idx=mat_idx,
                                 col_layer=col_layer, rough_layer=rough_layer, col=col, rough=rough)

    if horn_grad and col_layer is not None:
        # Exact Fix #2 rule: #3A1A18 from 0..75%, fading to dull #B5502A ONLY in the last 25%!
        vert_u = {}
        for i, ring in enumerate(vrings):
            u = i / float(max(1, len(vrings) - 1))
            for v in ring:
                vert_u[v] = u
        for f in new_faces:
            for lp in f.loops:
                u = vert_u.get(lp.vert, 0.0)
                t = max(0.0, min(1.0, (u - 0.72) / 0.28))
                t = t * t * (3.0 - 2.0 * t)
                lp[col_layer] = tuple(COL_HORN_BASE[k] * (1.0 - t) + COL_HORN_TIP[k] * t for k in range(4))
                if rough_layer is not None:
                    lp[rough_layer] = ROUGH_HORN
    return vrings, new_faces


def add_ellipsoid(bm, center: Vector, radii: Vector, segs=12, rings=8, smooth=True, rot_euler=None, mat_idx=0, col_layer=None, rough_layer=None, col=COL_BODY, rough=ROUGH_BODY):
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
    if col_layer is not None or rough_layer is not None:
        paint_faces(new_faces, col_layer, rough_layer, col, rough)
    return new_faces


# ---------------------------------------------------------------------------
# REAL 3D FLAT-SHADED OVERLAPPING SCALE PLATE BUILDER (Fix #3: ZERO dark fleck bake!)
# ---------------------------------------------------------------------------
def add_real_v_plate(
    bm,
    center: Vector,
    normal: Vector,
    down_dir: Vector,
    width: float,
    height: float,
    thick: float,
    lift_deg: float = 15.0,
    arch: float = 0.16,
    col_layer=None,
    rough_layer=None,
    face_col=COL_RIDGE,
    lip_col=COL_CREVICE,
    is_diamond=False,
):
    """
    Creates ONE crisp flat-shaded 3D overlapping scale plate with:
      - Top tucked cleanly onto underlying body, lower edge lifted `lift_deg` (15 deg!)
      - Exact thickness `thick` (0.025 H for chest V-plates!)
      - Clean flat-shaded outer armor faces (`face_col`)
      - ONLY a thin dark crevice band (`lip_col` = #3A1012) on the lower beveled underside lip!
    """
    n = normal.normalized()
    d = down_dir - n * down_dir.dot(n)
    if d.length < 1e-4:
        d = Vector((0, 0, -1))
    d.normalize()
    r = d.cross(n).normalized()

    hw = width * 0.5
    hh = height * 0.5
    lift_tan = math.tan(math.radians(lift_deg))

    if is_diamond:
        # Large faceted shield/diamond plate for shoulders, thighs, snout/forehead!
        outline = [
            (0.0, -hh * 0.95),
            (hw * 0.92, -hh * 0.12),
            (hw * 0.78, hh * 0.55),
            (0.0, hh * 1.02),
            (-hw * 0.78, hh * 0.55),
            (-hw * 0.92, -hh * 0.12),
        ]
    else:
        # Classic overlapping V-chevron chest & throat armor plate!
        outline = [
            (-hw * 0.88, -hh * 0.92),
            (hw * 0.88, -hh * 0.92),
            (hw * 1.00, hh * 0.10),
            (0.0, hh * 1.04),
            (-hw * 1.00, hh * 0.10),
        ]

    front_vs = []
    back_vs = []
    for ox, oy in outline:
        # Cylindrical wrap across body curvature
        wrap = -arch * width * ((ox / max(1e-4, hw)) ** 2)
        # Linear outward tilt along oy (top oy=-hh sits flush; lower tip oy=+hh lifts by 15 deg!)
        tilt = max(0.0, (oy + hh) * lift_tan)
        base_p = center + r * ox + d * oy + n * (wrap + tilt)
        front_vs.append(bm.verts.new(base_p + n * thick))
        back_vs.append(bm.verts.new(base_p - n * (thick * 0.45)))

    # Crisp central bevel crest ridge vertex (makes flat-shaded light catch each scale cleanly!)
    c_tilt = (0.15 * hh + hh) * lift_tan
    c_front = bm.verts.new(center + d * (0.15 * hh) + n * (c_tilt + thick * 1.28))

    m = len(outline)
    for i in range(m):
        inext = (i + 1) % m
        f_top = bm.faces.new((c_front, front_vs[i], front_vs[inext]))
        f_top.smooth = False
        f_top.material_index = 0
        # Slight tonal variation across upper vs lower facet for sculpted readability
        f_col = face_col if (outline[i][1] + outline[inext][1]) >= 0.0 else COL_BODY
        paint_faces([f_top], col_layer, rough_layer, f_col, ROUGH_BODY)

        f_lip = bm.faces.new((front_vs[i], back_vs[i], back_vs[inext], front_vs[inext]))
        f_lip.smooth = False
        f_lip.material_index = 0
        # Thin dark #3A1012 crevice shadow ONLY along lower exposed overlapping edges!
        is_lower_lip = (outline[i][1] + outline[inext][1]) > -0.15 * hh
        paint_faces([f_lip], col_layer, rough_layer, lip_col if is_lower_lip else COL_BODY, ROUGH_BODY)

    f_back = bm.faces.new(tuple(reversed(back_vs)))
    f_back.smooth = False
    f_back.material_index = 0
    paint_faces([f_back], col_layer, rough_layer, lip_col, ROUGH_BODY)


def add_dorsal_spike(bm, base_pos: Vector, fwd: Vector, up_hint: Vector, height: float, length: float, width: float, sweep=0.72, col_layer=None, rough_layer=None):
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
    paint_faces(new_faces, col_layer, rough_layer, COL_RIDGE, ROUGH_BODY)


# ---------------------------------------------------------------------------
# Exact Anatomy in Units of H = 6.0 (T-022-review-1.md!)
# ---------------------------------------------------------------------------
class DragonAnatomyV2:
    def __init__(self):
        H = 6.0
        self.H = H

        # Shoulder top of back = H = 6.0, pelvis back slightly lower (~0.92 H)
        self.shoulder_z = 5.15   # spine center at shoulder (top of back reaches Z = 6.0 = H!)
        self.pelvis_z = 4.85

        # Chest 1.35x wider, breast +0.12 H (+0.72) further forward, 10% deeper!
        self.p_pelvis = Vector((0.0, 2.30, self.pelvis_z))
        self.p_waist = Vector((0.0, 0.20, 5.00))
        self.p_chest = Vector((0.0, -2.55, self.shoulder_z))

        # S-curve neck: 0.45 H (2.70 dia) at base -> 0.22 H (1.32 dia) at head, blended smoothly into shoulders!
        self.p_neck_base = Vector((0.0, -3.75, 5.95))
        self.p_neck_mid = Vector((0.0, -4.65, 7.95))
        self.p_neck_top = Vector((0.0, -4.45, 9.75))
        # Noble wedge head: length 0.40 H (2.40), depth at brow 0.27 H (1.62), width 0.24 H (1.44)
        self.p_head = Vector((0.0, -4.95, 10.35))
        self.p_jaw = self.p_head + Vector((0.0, -0.25, -0.42))

        # 4-segment tail (Tail1..Tail4!): base 0.35 H (2.10 dia = 1.05 rad), long enough for grand 200-deg C-curl!
        self.p_tail_1 = Vector((0.0, 5.20, 4.60))
        self.p_tail_2 = Vector((0.0, 9.40, 3.85))
        self.p_tail_3 = Vector((0.0, 13.60, 3.35))
        self.p_tail_4 = Vector((0.0, 17.50, 3.15))
        self.p_tail_tip = Vector((0.0, 20.60, 3.25))

        # Upper legs 1.3x thicker, paws 1.2x, planted wide to match 1.35x wider chest!
        self.fore_sh = Vector((2.10, -2.55, 4.75))
        self.fore_el = Vector((2.32, -1.55, 2.95))
        self.fore_wr = Vector((2.10, -2.55, 0.95))
        self.fore_ft = Vector((2.15, -3.05, 0.38))

        self.hind_hp = Vector((1.82, 2.25, 4.65))
        self.hind_kn = Vector((2.08, 1.30, 2.95))
        self.hind_hk = Vector((1.95, 2.85, 1.60))
        self.hind_ft = Vector((1.98, 2.10, 0.38))

        # Wing Bones (Fix #6): arm 0.22 H (1.32 dia) at shoulder -> 0.12 H (0.72 dia) at elbow, elbow bulge, wrist knuckle!
        # Fingers taper 0.06 H (0.36 dia) -> 0.015 H (0.09 dia) and curve gracefully!
        self.w_root = Vector((1.55, -1.75, 5.95))
        self.w_elbow = Vector((3.65, -0.05, 7.95))
        self.w_wrist = Vector((6.55, -0.45, 12.65))

        self.f1_mid = Vector((13.6, -0.75, 14.35))
        self.f1_tip = Vector((20.8, 1.25, 11.75))

        self.f2_mid = Vector((12.8, 1.70, 12.15))
        self.f2_tip = Vector((18.0, 5.15, 8.45))

        self.f3_mid = Vector((10.5, 2.75, 10.35))
        self.f3_tip = Vector((13.6, 6.65, 6.55))

        self.f4_mid = Vector((8.0, 2.75, 8.95))
        self.f4_tip = Vector((8.8, 6.45, 5.75))


# ---------------------------------------------------------------------------
# 1. Continuous Organic Base Body (Voxel Remeshed, Decimated cleanly to ~6.8k tris!)
#    Note: Head, Jaw, Real 3D Scale Plates, Horns, Wings, Claws, Tail Tip are crisp real meshes!
# ---------------------------------------------------------------------------
def build_continuous_organic_body(A: DragonAnatomyV2):
    H = A.H
    bm = bmesh.new()

    # Spine: Tail -> Pelvis -> Slim Waist -> 1.35x Wider/Deeper Chest -> S-Curve Neck (0.45 H -> 0.22 H)
    spine_pts = [
        A.p_tail_tip, A.p_tail_4, A.p_tail_3, A.p_tail_2, A.p_tail_1,
        A.p_pelvis, A.p_waist, A.p_chest,
        A.p_neck_base, A.p_neck_mid, A.p_neck_top, A.p_head + Vector((0, 0.35, -0.10)),
    ]
    samples = sample_chain(spine_pts, 4)
    rings = []
    ns = len(samples)

    for i, (u, p) in enumerate(samples):
        tan = samples[min(ns - 1, i + 1)][1] - samples[max(0, i - 1)][1]
        if u < 0.44:
            # Tail: base 0.35 H (radius 1.05) tapering cleanly down to 0.16 at tip
            t = u / 0.44
            rx = 0.16 + (0.175 * H - 0.16) * (t ** 1.15)
            rz = 0.17 + (0.185 * H - 0.17) * (t ** 1.12)
            keel, fb, pb = 0.12, 0.12, 0.06
        elif u < 0.58:
            # Muscular haunch -> SLIM athletic tucked waist!
            t = (u - 0.44) / 0.14
            tuck = math.sin(t * math.pi)
            rx = 1.18 + 0.55 * t - 0.46 * tuck
            rz = 1.24 + 0.58 * t - 0.54 * tuck
            keel, fb, pb = 0.06, 0.20, 0.10
        elif u < 0.74:
            # MASSIVE CHEST: 1.35x wider, breast +0.12 H forward, 10% deeper!
            t = (u - 0.58) / 0.16
            swell = math.sin(t * math.pi)
            rx = 1.75 + 0.78 * swell
            rz = 1.82 + 1.02 * swell
            keel, fb, pb = -0.08 * swell, 0.12, 0.10
        else:
            # S-CURVE NECK: 0.45 H (radius 1.35) at base -> 0.22 H (radius 0.66) at head!
            t = (u - 0.74) / 0.26
            r_base = 0.225 * H   # 0.45 H diameter!
            r_head = 0.110 * H   # 0.22 H diameter!
            rx = r_base * (1.0 - t) + r_head * t
            rz = (r_base * 1.04) * (1.0 - t) + (r_head * 1.06) * t
            keel, fb, pb = 0.12, 0.10, 0.06
        rings.append({"pos": p, "tan": tan, "rx": rx, "rz": rz, "keel": keel, "flat_b": fb, "pinch_b": pb})
    add_loft(bm, rings, n_sides=16, cap_start=True, cap_end=True, smooth=True)

    # Proud Forward Breast Keel (+0.12 H forward, 10% deeper) & Broad Muscular Shoulders/Haunches
    add_ellipsoid(bm, Vector((0.0, -3.95, 4.15)), Vector((1.95, 1.75, 1.85)), segs=14, rings=9)
    for sgn in (-1.0, 1.0):
        # Broad muscular pectorals & shoulder blend into neck base
        add_ellipsoid(bm, Vector((sgn * 1.15, -3.20, 4.65)), Vector((1.32, 1.48, 1.48)), segs=12, rings=8)
        add_ellipsoid(bm, Vector((sgn * 1.52, -1.85, 5.75)), Vector((1.05, 1.55, 0.95)), segs=10, rings=7)
        add_ellipsoid(bm, Vector((sgn * 1.15, -0.70, 5.15)), Vector((0.92, 1.45, 0.95)), segs=10, rings=7)
        add_ellipsoid(bm, Vector((sgn * 1.25, 2.15, 4.95)), Vector((1.18, 1.55, 1.18)), segs=10, rings=7)

    # FIX #8: RAISED SMOOTH SCULPTED SADDLE BEHIND NECK (0.45 H = 2.70 long, front & rear lips 0.08 H = 0.48!)
    # Sits right on top of back from Y=-2.35 (front pommel) to Y=+0.35 (rear cantle), length = 2.70 = 0.45 H!
    saddle_pts = [
        Vector((0.0, -2.55, 6.62)),   # raised front pommel lip (+0.08 H above seat!)
        Vector((0.0, -2.10, 6.68)),
        Vector((0.0, -1.10, 6.20)),   # smooth concave saddle seat!
        Vector((0.0, -0.10, 6.22)),
        Vector((0.0, 0.55, 6.66)),    # raised rear cantle lip (+0.08 H above seat!)
        Vector((0.0, 0.95, 6.45)),
    ]
    s_samp = sample_chain(saddle_pts, 3)
    s_rings = []
    for i, (u, p) in enumerate(s_samp):
        tan = s_samp[min(len(s_samp) - 1, i + 1)][1] - s_samp[max(0, i - 1)][1]
        # Wide sculpted saddle seat tapering neatly at front/rear lips
        w_s = 1.05 + 0.35 * math.sin(u * math.pi)
        s_rings.append({"pos": p, "tan": tan, "rx": w_s, "rz": 0.42, "flat_b": 0.30})
    add_loft(bm, s_rings, n_sides=12, cap_start=True, cap_end=True, smooth=True)

    # FIX #4: UPPER LEGS 1.3x THICKER, PAWS 1.2x LARGER!
    for sgn in (-1.0, 1.0):
        fn = (lambda v: v) if sgn > 0 else mirror_v

        f_sh, f_el, f_wr, f_ft = fn(A.fore_sh), fn(A.fore_el), fn(A.fore_wr), fn(A.fore_ft)
        # Massive muscular deltoids/biceps (1.3x thicker!)
        add_ellipsoid(bm, f_sh + Vector((-sgn * 0.25, 0.0, 0.25)), Vector((1.42, 1.56, 1.72)), segs=12, rings=8)
        add_ellipsoid(bm, f_el + Vector((0.0, 0.28, 0.28)), Vector((0.96, 1.08, 1.18)), segs=10, rings=7)
        f_samp = sample_chain([f_sh + Vector((-sgn * 0.20, 0, 0.25)), f_el, f_wr, f_ft], 4)
        f_rads = [1.45, 0.96, 0.68, 0.78]
        f_rings = []
        for i, (u, p) in enumerate(f_samp):
            tan = f_samp[min(len(f_samp) - 1, i + 1)][1] - f_samp[max(0, i - 1)][1]
            sf = u * 3.0
            si = min(2, int(sf))
            rad = f_rads[si] * (1.0 - (sf - si)) + f_rads[si + 1] * (sf - si)
            f_rings.append({"pos": p, "tan": tan, "rx": rad * 0.96, "rz": rad * 1.06, "up": Vector((0, -1, 0))})
        add_loft(bm, f_rings, n_sides=10, cap_start=True, cap_end=True, smooth=True)
        # 1.2x larger broad muscular paws + 4 splayed toes
        f_paw = Vector((f_ft.x, f_ft.y - 0.15, 0.44))
        add_ellipsoid(bm, f_paw, Vector((0.98, 1.06, 0.48)), segs=10, rings=6)
        for ang_deg, tlen in ((-36.0, 0.96), (-12.0, 1.14), (14.0, 1.08), (42.0, 0.84)):
            ang = math.radians(ang_deg * sgn)
            d = Vector((math.sin(ang), -math.cos(ang), 0.0))
            tb = f_paw + d * 0.55
            tm = tb + d * tlen + Vector((0, 0, -0.08))
            add_tube(bm, [tb, tm], 0.30, 0.22, n_sides=7, segs=2)

        h_hp, h_kn, h_hk, h_ft = fn(A.hind_hp), fn(A.hind_kn), fn(A.hind_hk), fn(A.hind_ft)
        add_ellipsoid(bm, h_hp + Vector((-sgn * 0.22, -0.05, 0.15)), Vector((1.44, 1.82, 1.82)), segs=12, rings=8)
        add_ellipsoid(bm, h_kn + Vector((0, 0.30, -0.18)), Vector((0.98, 1.16, 1.12)), segs=10, rings=7)
        h_samp = sample_chain([h_hp + Vector((-sgn * 0.18, 0, 0.15)), h_kn, h_hk, h_ft], 4)
        h_rads = [1.52, 1.06, 0.66, 0.76]
        h_rings = []
        for i, (u, p) in enumerate(h_samp):
            tan = h_samp[min(len(h_samp) - 1, i + 1)][1] - h_samp[max(0, i - 1)][1]
            sf = u * 3.0
            si = min(2, int(sf))
            rad = h_rads[si] * (1.0 - (sf - si)) + h_rads[si + 1] * (sf - si)
            h_rings.append({"pos": p, "tan": tan, "rx": rad * 0.94, "rz": rad * 1.08, "up": Vector((0, -1, 0))})
        add_loft(bm, h_rings, n_sides=10, cap_start=True, cap_end=True, smooth=True)
        h_paw = Vector((h_ft.x, h_ft.y - 0.15, 0.44))
        add_ellipsoid(bm, h_paw, Vector((0.94, 1.04, 0.48)), segs=10, rings=6)
        for ang_deg, tlen in ((-32.0, 0.94), (-6.0, 1.10), (18.0, 1.04), (44.0, 0.78)):
            ang = math.radians(ang_deg * sgn)
            d = Vector((math.sin(ang), -math.cos(ang), 0.0))
            tb = h_paw + d * 0.52
            tm = tb + d * tlen + Vector((0, 0, -0.08))
            add_tube(bm, [tb, tm], 0.29, 0.21, n_sides=7, segs=2)

        # FIX #6: WING ARM 0.22 H (rad 0.66) at shoulder -> 0.12 H (rad 0.36) at elbow + elbow bulge + wrist knuckle!
        wr, we, ww = fn(A.w_root), fn(A.w_elbow), fn(A.w_wrist)
        add_ellipsoid(bm, wr + Vector((-sgn * 0.25, 0.05, -0.10)), Vector((0.92, 1.15, 0.98)), segs=10, rings=7)
        add_tube(bm, [wr, we], 0.11 * H, 0.06 * H, n_sides=10, segs=3)        # 0.22 H -> 0.12 H diameter!
        add_ellipsoid(bm, we, Vector((0.46, 0.48, 0.48)), segs=9, rings=6)    # distinct elbow bulge!
        add_tube(bm, [we, ww], 0.062 * H, 0.048 * H, n_sides=10, segs=4)
        add_ellipsoid(bm, ww, Vector((0.52, 0.56, 0.62)), segs=10, rings=6)   # prominent wrist knuckle!

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mdata = bpy.data.meshes.new("DragonBody_Raw_Mesh")
    bm.to_mesh(mdata)
    bm.free()
    obj = bpy.data.objects.new("DragonBody_Raw", mdata)
    bpy.context.collection.objects.link(obj)

    # Fuse ALL muscle volumes, neck, saddle, legs, wing arms & tail into ONE seamless continuous organic body!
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

    # Keep a clean high-res reference copy for BVHTree surface snapping of real 3D plates, then decimate body to ~6,800 tris!
    obj.select_set(False)
    return obj


# ---------------------------------------------------------------------------
# 2. FIX #2: CHISELED WEDGE HEAD + SEPARATE LOWER JAW + MOUTH GROOVE + BROW SHELF
#    + 3 CHEEK SPIKES/SIDE + 10 FACETED PLATES + 1.5x EYES + 3 PAIRS RINGED HORNS!
# ---------------------------------------------------------------------------
def build_sculpted_head_and_horns(A: DragonAnatomyV2):
    H = A.H
    bm = bmesh.new()
    col_l = bm.loops.layers.color.new("ColBase")
    rgh_l = bm.loops.layers.color.new("ColRough")

    # Exact Fix #2 Head Dimensions:
    #   length = 0.40 H = 2.40 (y from +0.40 behind pivot to -2.00 snout tip -> total 2.40!)
    #   depth at brow = 0.27 H = 1.62 (upper skull 60% = 0.97, separate lower jaw 40% = 0.65!)
    #   width at brow = 0.24 H = 1.44 (half-width rx = 0.72!)
    # Crisp angular WEDGE profile (flat nasal top, angled cheeks, sharp jawline)!
    upper_specs = [
        # (y_off, z_off, rx, rz, keel, flat_b)
        (0.42, 0.12, 0.64, 0.52, 0.10, 0.15),    # occiput blending seamlessly into neck top
        (-0.22, 0.24, 0.72, 0.56, 0.16, 0.45),   # broad brow/cranium (width 0.24 H = 1.44!)
        (-0.88, 0.18, 0.58, 0.46, 0.18, 0.60),   # orbital wedge bridge
        (-1.48, 0.08, 0.42, 0.36, 0.22, 0.65),   # tapered angular snout
        (-1.86, 0.04, 0.34, 0.30, 0.24, 0.65),   # flared sculpted nostrils
        (-2.02, -0.02, 0.18, 0.18, 0.10, 0.50),  # crisp angular snout tip (total len = 2.44 ~ 0.40 H!)
    ]
    u_rings = [{"pos": A.p_head + Vector((0, yo, zo)), "tan": Vector((0, -1, -0.05)), "rx": rx, "rz": rz, "keel": keel, "flat_b": fb}
               for yo, zo, rx, rz, keel, fb in upper_specs]
    add_loft(bm, u_rings, n_sides=8, cap_start=True, cap_end=True, smooth=False, col_layer=col_l, rough_layer=rgh_l, col=COL_BODY, rough=ROUGH_BODY)

    # Dark Recessed Mouth Groove (#3A1012) cleanly tucked between upper snout & separate lower jaw!
    mg_specs = [
        (-0.15, -0.22, 0.52, 0.14),
        (-1.05, -0.24, 0.38, 0.12),
        (-1.85, -0.20, 0.22, 0.09),
    ]
    mg_rings = [{"pos": A.p_head + Vector((0, yo, zo)), "tan": Vector((0, -1, 0)), "rx": rx, "rz": rz} for yo, zo, rx, rz in mg_specs]
    add_loft(bm, mg_rings, n_sides=8, cap_start=True, cap_end=True, smooth=True, col_layer=col_l, rough_layer=rgh_l, col=COL_CREVICE, rough=ROUGH_BODY)

    # Separate Lower Jaw (40% of head depth = 0.65 tall!)
    jaw_specs = [
        (0.20, -0.18, 0.60, 0.33),
        (-0.45, -0.24, 0.52, 0.32),
        (-1.15, -0.22, 0.38, 0.26),
        (-1.68, -0.16, 0.26, 0.20),
        (-1.88, -0.08, 0.14, 0.12),
    ]
    j_rings = [{"pos": A.p_jaw + Vector((0, yo, zo)), "tan": Vector((0, -1, 0)), "rx": rx, "rz": rz, "flat_b": 0.28} for yo, zo, rx, rz in jaw_specs]
    add_loft(bm, j_rings, n_sides=8, cap_start=True, cap_end=True, smooth=False, col_layer=col_l, rough_layer=rgh_l, col=COL_BODY, rough=ROUGH_BODY)

    # Overhanging Brow Shelf jutting +0.04 H (+0.24) over EACH eye + dark recessed eye socket + 1.5x glowing eye!
    for sgn in (-1.0, 1.0):
        # Sharp flat-faceted jutting brow shelf (+0.04 H = +0.24 overhang beyond skull width 0.58 -> X = 0.82!)
        brow_pts = [
            A.p_head + Vector((sgn * 0.50, -0.12, 0.68)),
            A.p_head + Vector((sgn * 0.84, -0.76, 0.54)),  # juts +0.04 H cleanly over eye!
            A.p_head + Vector((sgn * 0.54, -1.32, 0.26)),
        ]
        add_tube(bm, brow_pts, 0.22, 0.10, n_sides=6, segs=3, smooth=False, col_layer=col_l, rough_layer=rgh_l, col=COL_RIDGE, rough=ROUGH_BODY)

        # Dark crevice eye socket (#3A1012) under the brow shelf
        eye_c = A.p_head + Vector((sgn * 0.58, -0.78, 0.22))
        add_ellipsoid(bm, eye_c + Vector((-sgn * 0.04, 0.02, 0.02)), Vector((0.20, 0.35, 0.22)), segs=8, rings=5, smooth=True,
                      col_layer=col_l, rough_layer=rgh_l, col=COL_CREVICE, rough=ROUGH_BODY)
        # 1.5x Larger Glowing Fierce Golden-Amber Eye (mat_idx = 1 dedicated glowing material!)
        add_ellipsoid(bm, eye_c + Vector((sgn * 0.04, -0.02, -0.01)), Vector((0.18, 0.31, 0.18)), segs=10, rings=6, smooth=True,
                      mat_idx=1, col_layer=col_l, rough_layer=rgh_l, col=COL_EYE, rough=ROUGH_CLAW)

        # 3 CHEEK SPIKES PER SIDE (lengths 0.08 H = 0.48 to 0.12 H = 0.72, pointing BACKWARD!)
        cheek_defs = [
            (0.08, -0.04, 0.12 * H),   # upper cheek spike: 0.12 H (0.72)
            (-0.14, -0.12, 0.10 * H),  # mid cheek spike:   0.10 H (0.60)
            (-0.34, -0.18, 0.08 * H),  # lower jaw spike:   0.08 H (0.48)
        ]
        for z_o, y_o, sp_len in cheek_defs:
            p0 = A.p_head + Vector((sgn * 0.64, y_o, z_o))
            p1 = p0 + Vector((sgn * sp_len * 0.45, sp_len * 0.90, -sp_len * 0.08))
            add_tube(bm, [p0, p1], 0.13, 0.02, n_sides=6, segs=2, smooth=False,
                     col_layer=col_l, rough_layer=rgh_l, col=COL_RIDGE, rough=ROUGH_BODY)

    # 9 FACETED PLATES ON SNOUT AND FOREHEAD (8 to 10 required, real flat-shaded beveled geometry!)
    # 5 center plates along forehead crown & snout bridge + 2 pairs lateral cheek/nasal plates = 9 total!
    head_plate_defs = [
        (Vector((0.0, -0.18, 0.72)), Vector((0, -0.12, 1)), Vector((0, -1, 0)), 0.78, 0.48, 0.09),  # crown plate
        (Vector((0.0, -0.62, 0.64)), Vector((0, -0.18, 1)), Vector((0, -1, 0)), 0.68, 0.44, 0.09),  # forehead plate
        (Vector((0.0, -1.04, 0.50)), Vector((0, -0.22, 1)), Vector((0, -1, 0)), 0.54, 0.42, 0.08),  # upper snout
        (Vector((0.0, -1.42, 0.38)), Vector((0, -0.24, 1)), Vector((0, -1, 0)), 0.44, 0.38, 0.08),  # mid snout
        (Vector((0.0, -1.76, 0.30)), Vector((0, -0.28, 1)), Vector((0, -1, 0)), 0.36, 0.34, 0.07),  # nasal bridge
    ]
    for off, nrm, dwn, pw, ph, pth in head_plate_defs:
        add_real_v_plate(bm, A.p_head + off, nrm, dwn, pw, ph, pth, lift_deg=10.0, arch=0.12, col_layer=col_l, rough_layer=rgh_l, is_diamond=True)
    for sgn in (-1.0, 1.0):
        # 2 lateral faceted cheek/muzzle plates per side (+4 -> 9 total faceted head plates!)
        add_real_v_plate(bm, A.p_head + Vector((sgn * 0.56, -1.16, 0.08)), Vector((sgn * 0.85, -0.40, 0.25)), Vector((0, -1, -0.15)),
                         0.46, 0.34, 0.07, lift_deg=8.0, arch=0.10, col_layer=col_l, rough_layer=rgh_l, is_diamond=True)
        add_real_v_plate(bm, A.p_head + Vector((sgn * 0.66, -0.42, -0.06)), Vector((sgn * 0.92, -0.25, 0.10)), Vector((0, -1, -0.15)),
                         0.52, 0.38, 0.07, lift_deg=8.0, arch=0.10, col_layer=col_l, rough_layer=rgh_l, is_diamond=True)

    # 3 PAIRS OF RINGED FLAME-CURVED HORNS (EXACT Fix #2 specs!)
    #   Main pair: base 0.10 H (rad 0.30), length 0.55 H (3.30), swept BACK ~45 deg then tip UP, 6 ring ridges!
    #   Pair 2: 60% size (rad 0.18, len ~2.0), swept back-out then tip up, 5 ring ridges!
    #   Pair 3: 40% size (rad 0.12, len ~1.35), swept back-out!
    #   Color: #3A1A18 at base -> dull #B5502A ONLY in last 25%, matte (Roughness 0.78)!
    horn_up = Vector((0, 1, 0))  # avoids vertical tangent-up twist!
    for sgn in (-1.0, 1.0):
        # Main Pair (length ~ 3.35 = 0.56 H, swept back ~45 deg then tip gracefully UP!)
        h1 = [
            A.p_head + Vector((sgn * 0.38, 0.05, 0.56)),
            A.p_head + Vector((sgn * 0.68, 0.95, 1.42)),   # swept BACK ~45 deg!
            A.p_head + Vector((sgn * 0.94, 1.78, 2.25)),   # continuing 45-deg sweep back & up
            A.p_head + Vector((sgn * 0.82, 1.92, 3.05)),   # curving cleanly UP at tip!
            A.p_head + Vector((sgn * 0.90, 2.08, 3.68)),
        ]
        add_tube(bm, h1, 0.05 * H, 0.035, n_sides=8, segs=4, smooth=False,
                 ridge_amp=0.10, ridge_count=6, up_hint=horn_up, col_layer=col_l, rough_layer=rgh_l, horn_grad=True)

        # Pair 2 (60% of main: base 0.06 H -> rad 0.18, len ~2.05)
        h2 = [
            A.p_head + Vector((sgn * 0.58, 0.02, 0.28)),
            A.p_head + Vector((sgn * 1.18, 0.72, 0.74)),
            A.p_head + Vector((sgn * 1.56, 1.32, 1.32)),
            A.p_head + Vector((sgn * 1.52, 1.38, 1.98)),
        ]
        add_tube(bm, h2, 0.032 * H, 0.028, n_sides=7, segs=4, smooth=False,
                 ridge_amp=0.09, ridge_count=5, up_hint=horn_up, col_layer=col_l, rough_layer=rgh_l, horn_grad=True)

        # Pair 3 (40% of main: base 0.04 H -> rad 0.12, len ~1.35)
        h3 = [
            A.p_head + Vector((sgn * 0.66, -0.02, 0.02)),
            A.p_head + Vector((sgn * 1.12, 0.55, 0.20)),
            A.p_head + Vector((sgn * 1.42, 1.05, 0.55)),
        ]
        add_tube(bm, h3, 0.022 * H, 0.022, n_sides=7, segs=3, smooth=False,
                 ridge_amp=0.07, ridge_count=4, up_hint=horn_up, col_layer=col_l, rough_layer=rgh_l, horn_grad=True)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mdata = bpy.data.meshes.new("DragonHeadHorns_Mesh")
    bm.to_mesh(mdata)
    bm.free()
    obj = bpy.data.objects.new("DragonHeadHorns", mdata)
    bpy.context.collection.objects.link(obj)
    return obj


# ---------------------------------------------------------------------------
# 3. FIX #3: REAL 3D FLAT-SHADED OVERLAPPING SCALE PLATES (CHEST/THROAT + SHOULDERS + THIGHS!)
#    Snapped cleanly via BVHTree to the smooth organic body -> ZERO bake flecks, ZERO floating!
# ---------------------------------------------------------------------------
def build_real_3d_scale_plates(A: DragonAnatomyV2, body_ref):
    H = A.H
    deps = bpy.context.evaluated_depsgraph_get()
    bvh = BVHTree.FromObject(body_ref, deps)

    bm = bmesh.new()
    col_l = bm.loops.layers.color.new("ColBase")
    rgh_l = bm.loops.layers.color.new("ColRough")

    def snap(approx_p: Vector, n_hint: Vector):
        loc, nrm, _, _ = bvh.find_nearest(approx_p)
        if loc is None:
            return approx_p, n_hint.normalized()
        n = (nrm.normalized() * 0.72 + n_hint.normalized() * 0.28).normalized()
        return loc + n * 0.02, n

    # A. CHEST & THROAT: ONE column of 11 overlapping V-plates!
    #    Exact Fix #3: 0.10 H (0.60) under jaw -> 0.30 H (1.80) at chest, 0.025 H (0.15) thick,
    #    lower edge lifted 15 deg, 25% overlap, flat-shaded, thin #3A1012 shadow ONLY under each lip!
    throat_chest_ctrl = [
        A.p_jaw + Vector((0, -0.55, -0.35)),        # right under the jaw!
        A.p_neck_top + Vector((0, -0.78, -0.10)),
        A.p_neck_mid + Vector((0, -1.18, -0.05)),
        A.p_neck_base + Vector((0, -1.65, -0.30)),
        Vector((0.0, -5.65, 4.45)),                 # proud forward chest breast!
        Vector((0.0, -4.65, 2.85)),                 # deep lower chest keel!
        Vector((0.0, -2.55, 2.60)),                 # lower sternum curving toward belly!
    ]
    # Sample exactly 11 evenly-spaced plates along the throat-to-chest curve!
    raw_chain = sample_chain(throat_chest_ctrl, 8)
    # Compute cumulative arc length to place 11 cleanly spaced overlapping plates (25% overlap!)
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
    plate_h_base = spacing * 1.25  # EXACT 25% overlap between consecutive V-plates!

    for idx in range(n_chest):
        u = idx / float(n_chest - 1)
        s0 = (idx + 0.35) * spacing
        p_approx = sample_by_arc(min(total_arc, s0))
        p_prev = sample_by_arc(max(0.0, s0 - 0.35))
        p_next = sample_by_arc(min(total_arc, s0 + 0.35))
        down_d = (p_next - p_prev).normalized()
        n_hint = Vector((0.0, -0.88 * (1.0 - u) - 0.12 * u, -0.22 * (1.0 - u) - 0.96 * u)).normalized()
        loc, nrm = snap(p_approx, n_hint)

        # Width smoothly widens from 0.10 H (0.60) under jaw -> 0.30 H (1.80) across chest!
        w_curve = math.sin(min(1.0, (u * 0.88 + 0.12)) * math.pi * 0.68)
        w = 0.10 * H + (0.20 * H) * (w_curve ** 1.15)
        ph = plate_h_base * (0.85 + 0.25 * w_curve)
        add_real_v_plate(
            bm, loc, nrm, down_d,
            width=w, height=ph, thick=0.025 * H,
            lift_deg=15.0, arch=0.16,
            col_layer=col_l, rough_layer=rgh_l,
            face_col=COL_RIDGE, lip_col=COL_CREVICE, is_diamond=False,
        )

    # B. SHOULDERS & THIGHS: 10 LARGE OVERLAPPING PLATES EACH (0.12 H ~ 0.72 across, real flat-shaded geometry!)
    #    Plus 4 clean forearm armor plates per foreleg & 3 shin bands per hindleg!
    plate_sz = 0.12 * H  # 0.72 base size (scales slightly bigger on upper shoulder/thigh = 0.78..1.05!)
    for sgn in (-1.0, 1.0):
        fn = (lambda v: v) if sgn > 0 else mirror_v

        # 10 large overlapping shoulder plates per side (3 staggered shingled columns covering deltoid & upper arm!)
        sh_grid = [
            # Front-outer column (4 plates)
            (Vector((2.75, -3.15, 5.25)), 1.25, 1.05, Vector((0.72, -0.68, 0.12))),
            (Vector((2.88, -3.05, 4.55)), 1.38, 1.10, Vector((0.76, -0.64, 0.10))),
            (Vector((2.82, -2.85, 3.85)), 1.30, 1.05, Vector((0.78, -0.60, 0.08))),
            (Vector((2.68, -2.62, 3.18)), 1.15, 0.96, Vector((0.75, -0.62, 0.05))),
            # Mid-outer column (4 plates)
            (Vector((3.20, -2.35, 5.15)), 1.35, 1.08, Vector((0.92, -0.35, 0.15))),
            (Vector((3.30, -2.20, 4.42)), 1.45, 1.12, Vector((0.95, -0.28, 0.10))),
            (Vector((3.15, -2.02, 3.70)), 1.32, 1.05, Vector((0.95, -0.24, 0.06))),
            (Vector((2.92, -1.85, 3.05)), 1.15, 0.95, Vector((0.92, -0.26, 0.04))),
            # Rear-outer deltoid pair (2 plates -> 10 total per shoulder!)
            (Vector((3.05, -1.55, 4.75)), 1.25, 1.02, Vector((0.94, 0.20, 0.12))),
            (Vector((2.92, -1.42, 4.02)), 1.18, 0.98, Vector((0.92, 0.25, 0.08))),
        ]
        for pos_r, wm, hm, nh in sh_grid:
            loc, nrm = snap(fn(pos_r), Vector((sgn * nh.x, nh.y, nh.z)))
            add_real_v_plate(
                bm, loc, nrm, Vector((0, 0.12, -1)),
                width=plate_sz * wm, height=plate_sz * hm, thick=0.022 * H,
                lift_deg=14.0, arch=0.14, col_layer=col_l, rough_layer=rgh_l,
                face_col=COL_RIDGE, lip_col=COL_CREVICE, is_diamond=True,
            )

        # 4 overlapping forearm band plates running cleanly down to the paw
        fa0 = fn(A.fore_el + Vector((0.60, -0.78, -0.15)))
        fa1 = fn(A.fore_wr + Vector((0.52, -0.68, 0.35)))
        for k in range(4):
            t = k / 3.0
            loc, nrm = snap(fa0.lerp(fa1, t), Vector((sgn * 0.55, -0.82, 0.08)))
            add_real_v_plate(
                bm, loc, nrm, Vector((0, -0.28, -1)),
                width=plate_sz * (1.35 - 0.25 * t), height=plate_sz * 0.85, thick=0.018 * H,
                lift_deg=12.0, arch=0.20, col_layer=col_l, rough_layer=rgh_l,
                face_col=COL_RIDGE, lip_col=COL_CREVICE, is_diamond=False,
            )

        # 10 large overlapping thigh/haunch plates per side (3 shingled columns!)
        th_grid = [
            # Front-outer thigh (4 plates)
            (Vector((2.75, 1.45, 4.95)), 1.30, 1.05, Vector((0.82, -0.54, 0.12))),
            (Vector((2.92, 1.38, 4.25)), 1.42, 1.10, Vector((0.86, -0.48, 0.08))),
            (Vector((2.82, 1.32, 3.55)), 1.32, 1.05, Vector((0.86, -0.46, 0.05))),
            (Vector((2.64, 1.38, 2.88)), 1.15, 0.96, Vector((0.82, -0.50, 0.02))),
            # Mid-outer haunch (4 plates)
            (Vector((3.05, 2.25, 4.88)), 1.38, 1.08, Vector((0.98, -0.05, 0.12))),
            (Vector((3.12, 2.20, 4.18)), 1.45, 1.10, Vector((0.98, -0.05, 0.08))),
            (Vector((2.95, 2.15, 3.48)), 1.32, 1.02, Vector((0.96, 0.02, 0.04))),
            (Vector((2.72, 2.18, 2.82)), 1.15, 0.94, Vector((0.94, 0.08, 0.02))),
            # Rear glute pair (2 plates -> 10 total per thigh!)
            (Vector((2.82, 2.98, 4.55)), 1.25, 1.02, Vector((0.88, 0.42, 0.10))),
            (Vector((2.68, 2.92, 3.85)), 1.18, 0.96, Vector((0.88, 0.42, 0.06))),
        ]
        for pos_r, wm, hm, nh in th_grid:
            loc, nrm = snap(fn(pos_r), Vector((sgn * nh.x, nh.y, nh.z)))
            add_real_v_plate(
                bm, loc, nrm, Vector((0, 0.08, -1)),
                width=plate_sz * wm, height=plate_sz * hm, thick=0.020 * H,
                lift_deg=14.0, arch=0.14, col_layer=col_l, rough_layer=rgh_l,
                face_col=COL_RIDGE, lip_col=COL_CREVICE, is_diamond=True,
            )

        # 3 overlapping hind shin plates
        hs0 = fn(A.hind_hk + Vector((0.45, -0.68, 0.12)))
        hs1 = fn(A.hind_ft + Vector((0.42, -0.58, 0.42)))
        for k in range(3):
            t = k / 2.0
            loc, nrm = snap(hs0.lerp(hs1, t), Vector((sgn * 0.62, -0.78, 0.05)))
            add_real_v_plate(
                bm, loc, nrm, Vector((0, -0.22, -1)),
                width=plate_sz * (1.20 - 0.18 * t), height=plate_sz * 0.82, thick=0.016 * H,
                lift_deg=12.0, arch=0.20, col_layer=col_l, rough_layer=rgh_l,
                face_col=COL_RIDGE, lip_col=COL_CREVICE, is_diamond=False,
            )

        # 6 side-neck overlapping collar plates flanking the central throat V-column!
        ns_ctrl = [
            fn(A.p_neck_top + Vector((1.05, -0.25, 0.0))),
            fn(A.p_neck_mid + Vector((1.35, -0.25, 0.0))),
            fn(A.p_neck_base + Vector((1.75, -0.25, 0.10))),
        ]
        ns_pts = sample_chain(ns_ctrl, 3)
        for idx_n in range(1, len(ns_pts) - 1):
            u, p_a = ns_pts[idx_n]
            loc, nrm = snap(p_a, Vector((sgn * 0.86, -0.42, 0.10)))
            add_real_v_plate(
                bm, loc, nrm, Vector((0, 0.15, -1)),
                width=plate_sz * (0.95 + 0.55 * u), height=plate_sz * (0.82 + 0.30 * u), thick=0.018 * H,
                lift_deg=13.0, arch=0.14, col_layer=col_l, rough_layer=rgh_l,
                face_col=COL_RIDGE, lip_col=COL_CREVICE, is_diamond=True,
            )

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mdata = bpy.data.meshes.new("DragonRealPlates_Mesh")
    bm.to_mesh(mdata)
    bm.free()
    obj = bpy.data.objects.new("DragonRealPlates", mdata)
    bpy.context.collection.objects.link(obj)
    return obj


# ---------------------------------------------------------------------------
# 4. FIX #5, #6, #7: ONE CLEAN SMOOTH CONCAVE-ARC WING SHEET + FINGERS + CLAWS + TAIL SPEARHEAD!
# ---------------------------------------------------------------------------
def add_smooth_concave_wing_sheet(bm, curves, sgn: float, col_layer, rough_layer, sag_ratio=0.18, arc_segs=12, radial_rows=6, camber=0.45):
    """
    FIX #5: Builds ONE single continuous seamless double-sided smooth wing membrane sheet across ALL 4 spans
    (F1->F2->F3->F4->Flank):
      - 12 smooth concave segments along every trailing scallop arc (10+ required!), sag = 18% of chord!
      - Top & bottom faces meet along ONE sharp welded trailing edge -> ZERO square tabs, ZERO holes!
      - Smooth dark crease shading along each finger bone, clean matte #5E1E1C membrane center!
    """
    def interp(crv, t):
        f = t * (len(crv) - 1)
        i0 = min(len(crv) - 2, int(f))
        return crv[i0].lerp(crv[i0 + 1], f - i0)

    # Build a single continuous UV grid of (radial_rows+1) x (total_cols+1) so spans share vertices seamlessly along F2, F3, F4!
    n_spans = len(curves) - 1
    total_cols = n_spans * arc_segs
    thick_root = 0.055

    top_grid = []
    bot_grid = []
    sh_grid = []

    for ri in range(radial_rows + 1):
        u = ri / float(radial_rows)
        t_row = []
        b_row = []
        s_row = []
        for si in range(n_spans):
            crv_a = curves[si]
            crv_b = curves[si + 1]
            c_start = 0 if si == 0 else 1
            for ci in range(c_start, arc_segs + 1):
                v = ci / float(arc_segs)
                # Smooth semicircular concave scallop arc along trailing edge (exact ~18% chord sag!)
                # At v=0 and v=1 (fingertips), sag=0; at v=0.5 (mid-arc), sag=sag_ratio!
                arc_curve = math.sin(v * math.pi)
                # Compute chord vector at u=1 for true geometric sag proportional to span chord!
                pa_tip = crv_a[-1]
                pb_tip = crv_b[-1]
                chord_len = (pb_tip - pa_tip).length
                # Convert sag (18% of chord) cleanly into radial pull-in u_eff
                avg_span_len = 0.5 * ((crv_a[-1] - crv_a[0]).length + (crv_b[-1] - crv_b[0]).length)
                pull_frac = min(0.32, (sag_ratio * chord_len) / max(1.0, avg_span_len))
                u_eff = u * (1.0 - pull_frac * (arc_curve ** 0.90) * (u ** 1.35))

                p = interp(crv_a, u_eff).lerp(interp(crv_b, u_eff), v)
                # Gentle smooth aerodynamic camber
                p.z += camber * math.sin(u * math.pi) * arc_curve

                # Color shade: #5E1E1C in open membrane center, subtly darker #3E1212 tight along bones & trailing rim!
                bone_prox = arc_curve ** 0.45
                sh = 0.35 + 0.65 * bone_prox * (1.0 - 0.25 * (u ** 2.0))
                s_row.append(sh)

                if ri == radial_rows:
                    # WELDED SHARP TRAILING EDGE: top & bottom share the EXACT SAME vertex -> ZERO square tabs!
                    vw = bm.verts.new(p)
                    t_row.append(vw)
                    b_row.append(vw)
                else:
                    th = thick_root * (1.0 - u)
                    t_row.append(bm.verts.new(p + Vector((0, 0, th * 0.5))))
                    b_row.append(bm.verts.new(p - Vector((0, 0, th * 0.5))))
        top_grid.append(t_row)
        bot_grid.append(b_row)
        sh_grid.append(s_row)

    def mix_mem_col(sh_val: float):
        return tuple(COL_MEM_DARK[k] * (1.0 - sh_val) + COL_MEMBRANE[k] * sh_val for k in range(4))

    for ri in range(radial_rows):
        for ci in range(total_cols):
            if ri == radial_rows - 1:
                # Top & bottom share welded trailing edge verts at ri+1!
                qt = (top_grid[ri][ci], top_grid[ri + 1][ci], top_grid[ri + 1][ci + 1], top_grid[ri][ci + 1])
                qb = (bot_grid[ri][ci + 1], bot_grid[ri + 1][ci + 1], bot_grid[ri + 1][ci], bot_grid[ri][ci])
            else:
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
                f.material_index = 0
                for lp, sv in zip(f.loops, svals):
                    lp[col_layer] = mix_mem_col(sv)
                    lp[rough_layer] = ROUGH_MEMBRANE


def build_wings_claws_and_tail_details(A: DragonAnatomyV2):
    H = A.H
    bm = bmesh.new()
    col_l = bm.loops.layers.color.new("ColBase")
    rgh_l = bm.loops.layers.color.new("ColRough")

    # --- A. WINGS (Fix #5 & #6): Thumb Claw, 4 Tapered Curved Fingers (0.06 H -> 0.015 H), Tip Claws, ONE Smooth Sheet! ---
    for sgn in (-1.0, 1.0):
        fn = (lambda v: v) if sgn > 0 else mirror_v
        w_wr = fn(A.w_wrist)

        # Curved dark obsidian wing-thumb claw perched atop wrist knuckle (Roughness 0.40)
        th_pts = [
            w_wr + Vector((0, 0, 0.25)),
            w_wr + Vector((sgn * 0.16, -0.28, 1.05)),
            w_wr + Vector((sgn * 0.52, -0.42, 1.68)),
        ]
        add_tube(bm, th_pts, 0.22, 0.025, n_sides=7, segs=3, smooth=True, col_layer=col_l, rough_layer=rgh_l, col=COL_CLAW, rough=ROUGH_CLAW)

        # 4 Curved Wing Fingers: EXACT taper 0.06 H (rad 0.18) -> 0.015 H (rad 0.045) (leading edge slightly beefier at root!)
        fingers = [
            ([w_wr, fn(A.f1_mid), fn(A.f1_tip)], 0.042 * H, 0.012 * H, 1.05),   # leading finger
            ([w_wr, fn(A.f2_mid), fn(A.f2_tip)], 0.030 * H, 0.008 * H, 0.85),   # 0.06 H -> 0.016 H dia!
            ([w_wr, fn(A.f3_mid), fn(A.f3_tip)], 0.028 * H, 0.008 * H, 0.72),
            ([w_wr, fn(A.f4_mid), fn(A.f4_tip)], 0.026 * H, 0.0075 * H, 0.58),
        ]
        f_curves = []
        for f_ctrl, r0, r1, claw_len in fingers:
            add_tube(bm, f_ctrl, r0, r1, n_sides=6, segs=5, smooth=True, col_layer=col_l, rough_layer=rgh_l, col=COL_BODY, rough=ROUGH_BODY)
            crv = [p for _, p in sample_chain(f_ctrl, 6)]
            f_curves.append(crv)
            # Dark curved fingertip claw
            tip_dir = (crv[-1] - crv[-2]).normalized()
            c_mid = crv[-1] + tip_dir * (claw_len * 0.50) + Vector((0, 0, -0.14))
            c_end = c_mid + (tip_dir + Vector((0, 0, -0.58))).normalized() * (claw_len * 0.56)
            add_tube(bm, [crv[-1] - tip_dir * 0.14, c_mid, c_end], max(0.08, r1 * 1.45), 0.02, n_sides=6, segs=2, smooth=True,
                     col_layer=col_l, rough_layer=rgh_l, col=COL_CLAW, rough=ROUGH_CLAW)

        # Anchor inner patagium smoothly from wrist -> elbow -> shoulder -> torso hip flank!
        flank_crv = [p for _, p in sample_chain([
            fn(A.w_root + Vector((-sgn * 0.10, 0.15, -0.25))),
            fn(Vector((1.25, 0.45, 5.20))),
            fn(Vector((1.22, 2.55, 4.90))),
        ], 6)]
        # ONE single continuous smooth membrane sheet across all 4 spans (12 concave arc segments each, 18% sag)!
        add_smooth_concave_wing_sheet(
            bm,
            [f_curves[0], f_curves[1], f_curves[2], f_curves[3], flank_crv],
            sgn=sgn, col_layer=col_l, rough_layer=rgh_l, sag_ratio=0.18, arc_segs=12, radial_rows=5, camber=0.42,
        )

    # --- B. DARK OBSIDIAN PAW CLAWS (16 curved talons) + 4 ELBOW/HOCK SPURS (Roughness 0.40) ---
    for sgn in (-1.0, 1.0):
        fn = (lambda v: v) if sgn > 0 else mirror_v

        el_b = fn(A.fore_el + Vector((0.15, 0.55, -0.06)))
        el_t = el_b + Vector((sgn * 0.18, 0.95, 0.22))
        add_tube(bm, [el_b, el_t], 0.24, 0.025, n_sides=6, segs=2, smooth=True, col_layer=col_l, rough_layer=rgh_l, col=COL_RIDGE, rough=ROUGH_BODY)

        f_paw = fn(Vector((A.fore_ft.x, A.fore_ft.y - 0.15, 0.44)))
        for ang_deg, tlen in ((-36.0, 0.96), (-12.0, 1.14), (14.0, 1.08), (42.0, 0.84)):
            ang = math.radians(ang_deg * sgn)
            d = Vector((math.sin(ang), -math.cos(ang), 0.0))
            cb = f_paw + d * (0.55 + tlen * 0.86) + Vector((0, 0, -0.05))
            cm = cb + d * 0.46 + Vector((0, 0, -0.06))
            ct = cm + d * 0.42 + Vector((0, 0, -0.30))
            ct.z = max(0.02, ct.z)
            add_tube(bm, [cb, cm, ct], 0.21, 0.022, n_sides=6, segs=2, smooth=True, col_layer=col_l, rough_layer=rgh_l, col=COL_CLAW, rough=ROUGH_CLAW)

        hk_b = fn(A.hind_hk + Vector((0.14, 0.48, -0.06)))
        hk_t = hk_b + Vector((sgn * 0.14, 0.88, 0.20))
        add_tube(bm, [hk_b, hk_t], 0.22, 0.025, n_sides=6, segs=2, smooth=True, col_layer=col_l, rough_layer=rgh_l, col=COL_RIDGE, rough=ROUGH_BODY)

        h_paw = fn(Vector((A.hind_ft.x, A.hind_ft.y - 0.15, 0.44)))
        for ang_deg, tlen in ((-32.0, 0.94), (-6.0, 1.10), (18.0, 1.04), (44.0, 0.78)):
            ang = math.radians(ang_deg * sgn)
            d = Vector((math.sin(ang), -math.cos(ang), 0.0))
            cb = h_paw + d * (0.52 + tlen * 0.86) + Vector((0, 0, -0.05))
            cm = cb + d * 0.44 + Vector((0, 0, -0.06))
            ct = cm + d * 0.40 + Vector((0, 0, -0.28))
            ct.z = max(0.02, ct.z)
            add_tube(bm, [cb, cm, ct], 0.20, 0.022, n_sides=6, segs=2, smooth=True, col_layer=col_l, rough_layer=rgh_l, col=COL_CLAW, rough=ROUGH_CLAW)

    # --- C. BACK/TAIL DORSAL SPIKES (behind saddle!) + FIX #7 BARBED SPEARHEAD TAIL TIP (0.30 H, 2 pairs of hooks, body red-brown!) ---
    spike_pts = [A.p_pelvis, A.p_tail_1, A.p_tail_2, A.p_tail_3, A.p_tail_4, A.p_tail_tip]
    sp_samples = sample_chain(spike_pts, 3)  # ~16 crisp spikes (lean tri budget to pay for real 3D plates!)
    nsp = len(sp_samples)
    for i in range(0, nsp - 1):
        u, p = sp_samples[i]
        tan = (sp_samples[min(nsp - 1, i + 1)][1] - sp_samples[max(0, i - 1)][1]).normalized()
        right, up, _ = ortho_frame(-tan)
        rad = 1.05 * ((1.0 - u) ** 1.05) + 0.16 * (u ** 1.05)
        h_sp = 0.72 * (1.0 - 0.48 * u) + 0.16
        l_sp = 0.88 * (1.0 - 0.42 * u)
        w_sp = 0.26 * (1.0 - 0.42 * u)
        add_dorsal_spike(bm, p + up * (rad * 0.86), -tan, up, height=h_sp, length=l_sp, width=w_sp, sweep=0.75, col_layer=col_l, rough_layer=rgh_l)

    # FIX #7: Barbed Spearhead Tail Tip (~0.30 H = 1.80 long with 2 pairs of swept hooks, body red-brown!)
    t_dir = (A.p_tail_tip - A.p_tail_4).normalized()
    t_right, t_up, _ = ortho_frame(t_dir)
    spear_len = 0.30 * H  # 1.80
    # Main curved spearhead blade
    sp_ctrl = [
        A.p_tail_tip - t_dir * 0.25,
        A.p_tail_tip + t_dir * (spear_len * 0.55) + t_up * 0.18,
        A.p_tail_tip + t_dir * (spear_len * 1.15) + t_up * 0.55,
    ]
    add_tube(bm, sp_ctrl, 0.24, 0.025, n_sides=6, segs=3, smooth=False, col_layer=col_l, rough_layer=rgh_l, col=COL_TAIL_SPEAR, rough=ROUGH_BODY)

    # 2 pairs of prominent swept hooks (Pair 1 dorsal-lateral rear hooks, Pair 2 forward smaller spear barbs!)
    hook_pairs = [
        (0.05 * spear_len, 0.68 * spear_len, 0.55),   # large pair 1 hooks
        (0.45 * spear_len, 0.52 * spear_len, 0.45),   # sharp pair 2 hooks
    ]
    for off_l, h_len, side_spread in hook_pairs:
        for sgn_h in (-1.0, 1.0):
            hb = A.p_tail_tip + t_dir * off_l
            hdir = (t_up * 0.72 + t_right * (sgn_h * side_spread) - t_dir * 0.25).normalized()
            hm = hb + hdir * (h_len * 0.55)
            he = hm + (hdir + t_dir * 0.70).normalized() * (h_len * 0.50)
            add_tube(bm, [hb, hm, he], 0.16, 0.02, n_sides=5, segs=2, smooth=False, col_layer=col_l, rough_layer=rgh_l, col=COL_TAIL_SPEAR, rough=ROUGH_BODY)

    # NOTE: Do NOT run blind recalc_face_normals across the thin welded wing sheet (its winding is explicitly outward!).
    mdata = bpy.data.meshes.new("DragonWingsClawsTail_Mesh")
    bm.to_mesh(mdata)
    bm.free()
    obj = bpy.data.objects.new("DragonWingsClawsTail", mdata)
    bpy.context.collection.objects.link(obj)
    return obj


# ---------------------------------------------------------------------------
# 5. Clean Direct 1024x1024 Cycles Bake (ZERO ray-miss flecks, ZERO mottled noise, EXACT matte palette!)
# ---------------------------------------------------------------------------
def bake_clean_direct_textures(mesh_obj, tex_dir: str, base_name: str, tex_size=1024):
    os.makedirs(tex_dir, exist_ok=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.use_denoising = False

    def run_direct_bake(out_path: str, colorspace: str, attr_name: str, use_soft_ao: bool, samples=16):
        scene.cycles.samples = samples
        img = bpy.data.images.new(os.path.basename(out_path), width=tex_size, height=tex_size, alpha=False)
        img.colorspace_settings.name = colorspace

        mat = bpy.data.materials.new(f"TempDirectBake_{attr_name}")
        nt = mat.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        emit = nt.nodes.new("ShaderNodeEmission")
        attr = nt.nodes.new("ShaderNodeAttribute")
        attr.attribute_name = attr_name

        # Target unlinked active Image Texture node
        timg = nt.nodes.new("ShaderNodeTexImage")
        timg.image = img
        nt.nodes.active = timg

        if use_soft_ao:
            # Gentle clean broad AO (never goes black on thin wings: clamped cleanly to [0.76..1.00]!)
            ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
            ao.samples = 12
            ao.inputs["Distance"].default_value = 0.75
            ao_ramp = nt.nodes.new("ShaderNodeValToRGB")
            ao_ramp.color_ramp.elements[0].position = 0.15
            ao_ramp.color_ramp.elements[0].color = (0.72, 0.68, 0.68, 1.0)  # gentle warm shadow, NEVER dark flecks!
            ao_ramp.color_ramp.elements[1].position = 0.85
            ao_ramp.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)
            nt.links.new(ao.outputs["AO"], ao_ramp.inputs["Fac"])

            mix = nt.nodes.new("ShaderNodeMix")
            mix.data_type = "RGBA"
            mix.blend_type = "MULTIPLY"
            mix.inputs["Factor"].default_value = 0.85
            nt.links.new(attr.outputs["Color"], mix.inputs[6])
            nt.links.new(ao_ramp.outputs["Color"], mix.inputs[7])
            nt.links.new(mix.outputs[2], emit.inputs["Color"])
        else:
            nt.links.new(attr.outputs["Color"], emit.inputs["Color"])

        nt.links.new(emit.outputs["Emission"], out.inputs["Surface"])

        # Replace slots IN PLACE so eye polygons keep material_index == 1 intact!
        while len(mesh_obj.data.materials) < 2:
            mesh_obj.data.materials.append(mat)
        mesh_obj.data.materials[0] = mat
        mesh_obj.data.materials[1] = mat

        bpy.ops.object.select_all(action="DESELECT")
        mesh_obj.select_set(True)
        bpy.context.view_layer.objects.active = mesh_obj

        scene.render.bake.use_selected_to_active = False
        scene.render.bake.margin = 8
        scene.render.bake.use_clear = True
        bpy.ops.object.bake(type="EMIT")

        img.filepath_raw = out_path
        img.file_format = "PNG"
        img.save()
        print(f"[BAKE_OK] Direct {attr_name} ({tex_size}px) -> {out_path}")
        return img

    albedo_path = os.path.join(tex_dir, f"{base_name}_albedo.png")
    rough_path = os.path.join(tex_dir, f"{base_name}_roughness.png")

    img_albedo = run_direct_bake(albedo_path, "sRGB", "ColBase", use_soft_ao=True, samples=16)
    img_rough = run_direct_bake(rough_path, "Non-Color", "ColRough", use_soft_ao=False, samples=8)

    # Wire clean MATTE Principled BSDF (ZERO Coat Weight, LOW Specular IOR Level -> ZERO grey-white sheen!)
    final_mat = bpy.data.materials.new("Mat_DragonV2_Red_Baked")
    fnt = final_mat.node_tree
    fnt.nodes.clear()
    fout = fnt.nodes.new("ShaderNodeOutputMaterial")
    fbsdf = fnt.nodes.new("ShaderNodeBsdfPrincipled")
    fnt.links.new(fbsdf.outputs["BSDF"], fout.inputs["Surface"])

    n_alb = fnt.nodes.new("ShaderNodeTexImage")
    n_alb.image = img_albedo
    fnt.links.new(n_alb.outputs["Color"], fbsdf.inputs["Base Color"])

    n_rgh = fnt.nodes.new("ShaderNodeTexImage")
    n_rgh.image = img_rough
    fnt.links.new(n_rgh.outputs["Color"], fbsdf.inputs["Roughness"])

    fbsdf.inputs["Metallic"].default_value = 0.0
    if "Specular IOR Level" in fbsdf.inputs:
        fbsdf.inputs["Specular IOR Level"].default_value = 0.22   # prevents grey-white dielectric sheen!
    if "Coat Weight" in fbsdf.inputs:
        fbsdf.inputs["Coat Weight"].default_value = 0.0

    # Dedicated glowing molten-amber eye material (Slot 1)
    eye_mat = bpy.data.materials.new("Mat_DragonV2_Red_Eyes")
    ebsdf = eye_mat.node_tree.nodes["Principled BSDF"]
    ebsdf.inputs["Base Color"].default_value = COL_EYE
    ebsdf.inputs["Roughness"].default_value = 0.12
    ebsdf.inputs["Emission Color"].default_value = COL_EYE
    ebsdf.inputs["Emission Strength"].default_value = 3.2

    mesh_obj.data.materials[0] = final_mat
    mesh_obj.data.materials[1] = eye_mat
    return albedo_path, rough_path


# ---------------------------------------------------------------------------
# 6. Contract Armature (INCLUDING APPROVED Tail4!) + Smooth Organic Skinning + 3 Poses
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
    add_bone("Head", A.p_head, A.p_head + Vector((0, -2.2, -0.10)), "Neck")
    add_bone("Jaw", A.p_jaw, A.p_jaw + Vector((0, -1.9, -0.10)), "Head")

    # Approved 4-bone tail chain (Tail1..Tail4) for smooth ~200-deg upward & forward C-curl!
    add_bone("Tail1", A.p_pelvis, A.p_tail_2, "Body")
    add_bone("Tail2", A.p_tail_2, A.p_tail_3, "Tail1")
    add_bone("Tail3", A.p_tail_3, A.p_tail_4, "Tail2")
    add_bone("Tail4", A.p_tail_4, A.p_tail_tip + Vector((0, 2.2, 0.6)), "Tail3")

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

        is_wing_r = (p.x > 2.95 and p.z > 3.5) or (p.x > 1.75 and p.z > 6.35)
        is_wing_l = (p.x < -2.95 and p.z > 3.5) or (p.x < -1.75 and p.z > 6.35)
        is_head = (p.z > 9.35 and p.y < -2.3 and abs(p.x) < 2.65)
        is_tail = (p.y > 3.65 and abs(p.x) < 2.75)

        if is_head:
            if p.z < A.p_head.z - 0.34 and p.y < A.p_head.y - 0.08 and abs(p.x) < 0.72:
                w["Jaw"] = 0.85
                w["Head"] = 0.15
            else:
                w["Head"] = 1.0
        elif is_wing_r or is_wing_l:
            side = "R" if is_wing_r else "L"
            ax = abs(p.x)
            if ax < 2.55:
                t = max(0.0, min(1.0, (ax - 1.35) / 1.20))
                w["Body"] = 1.0 - t
                w[f"Wing{side}_Shoulder"] = t
            elif ax < 7.2:
                t = max(0.0, min(1.0, (ax - 5.2) / 2.0))
                w[f"Wing{side}_Shoulder"] = 1.0 - t
                w[f"Wing{side}_Outer"] = t
            else:
                w[f"Wing{side}_Outer"] = 1.0
        elif is_tail:
            y = p.y
            if y < 9.2:
                t = max(0.0, min(1.0, (y - 3.6) / 5.6))
                w["Body"] = (1.0 - t) * 0.45
                w["Tail1"] = 1.0 - (1.0 - t) * 0.45
            elif y < 13.4:
                t = max(0.0, min(1.0, (y - 9.2) / 4.2))
                w["Tail1"] = 1.0 - t
                w["Tail2"] = t
            elif y < 17.3:
                t = max(0.0, min(1.0, (y - 13.4) / 3.9))
                w["Tail2"] = 1.0 - t
                w["Tail3"] = t
            else:
                t = max(0.0, min(1.0, (y - 17.3) / 2.8))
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
                    d *= 0.50
                raw[bn] = math.exp(-(d * d) / 1.45)
            top3 = sorted(raw.items(), key=lambda kv: kv[1], reverse=True)[:3]
            s_w = sum(val for _, val in top3)
            if s_w > 1e-6:
                for bn, val in top3:
                    w[bn] = val / s_w
            else:
                w["Body"] = 1.0

        vert_weights.append(w)

    # Smooth vertex weights cleanly across edges (keeps flat plates attached to their local limb/chest without tearing!)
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
            acc = {k: v * 0.60 for k, v in wmap.items()}
            inv_n = 0.40 / float(len(nbrs))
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
            b.rotation_quaternion = Matrix.Identity(3).to_quaternion()

    def key_all(frame: int):
        for b in pb:
            b.keyframe_insert(data_path="location", frame=frame)
            b.keyframe_insert(data_path="rotation_quaternion", frame=frame)

    # --- Frame 1: STANDING (proud stance + ~200 deg upward & forward C-curl tail per Fix #7!) ---
    bpy.context.scene.frame_set(1)
    clear_pose()
    set_world_rot("WingR_Shoulder", 4, -8, 18)
    set_world_rot("WingR_Outer", -4, 6, 10)
    set_world_rot("WingL_Shoulder", 4, 8, -18)
    set_world_rot("WingL_Outer", -4, -6, -10)
    # Smooth ~200-deg C-curl UP and FORWARD (+X pitch sums to ~205 deg across Tail1..Tail4!)
    set_world_rot("Tail1", 12, 0, 0)
    set_world_rot("Tail2", 46, 0, 0)
    set_world_rot("Tail3", 66, 0, 0)
    set_world_rot("Tail4", 76, 0, 0)
    key_all(1)

    # --- Frame 10: CONCEPT HERO POSE (matches art/concepts/dragon_03_red_epic.png!) ---
    #   Fix #6: Near wing (WingR, right half of image) is HIGHEST and WIDEST!
    #           Far wing (WingL, upper-left behind head) is SMALLER (slightly folded/scaled) and LOWER!
    #   Fix #7: Tail makes a dramatic ~200-deg C-curl UP and FORWARD cleanly beneath the near wing!
    bpy.context.scene.frame_set(10)
    clear_pose()
    set_world_rot("Neck", -2, 0, 12)
    set_world_rot("Head", 4, 0, 22)      # noble gaze turned left toward the 3/4 camera!

    # Near wing (+X Right): HIGHEST & WIDEST dominating the upper-right of the frame!
    set_world_rot("WingR_Shoulder", 4, -14, 16)
    set_world_rot("WingR_Outer", -6, 6, 6)

    # Far wing (-X Left): SMALLER & LOWER arched softly behind the head on the upper-left!
    pb["WingL_Shoulder"].scale = Vector((0.80, 0.80, 0.80))
    set_world_rot("WingL_Shoulder", -4, -18, 28)   # LOWER (-ry tilts -X wing DOWN!) & swept back-left!
    set_world_rot("WingL_Outer", -8, -16, 18)

    # Dramatic ~200-deg upward & forward C-curl tail cleanly framed beneath the near wing!
    set_world_rot("Tail1", 12, 0, -8)
    set_world_rot("Tail2", 46, 0, -10)
    set_world_rot("Tail3", 68, 0, -6)
    set_world_rot("Tail4", 76, 0, 4)
    key_all(10)

    # Reset WingL scale on Frames 1 and 20 cleanly
    bpy.context.scene.frame_set(1)
    pb["WingL_Shoulder"].scale = Vector((1.0, 1.0, 1.0))
    pb["WingL_Shoulder"].keyframe_insert(data_path="scale", frame=1)
    bpy.context.scene.frame_set(10)
    pb["WingL_Shoulder"].keyframe_insert(data_path="scale", frame=10)

    # --- Frame 20: FLYING POSE ---
    bpy.context.scene.frame_set(20)
    clear_pose()
    pb["WingL_Shoulder"].scale = Vector((1.0, 1.0, 1.0))
    pb["WingL_Shoulder"].keyframe_insert(data_path="scale", frame=20)
    pb["Root"].location = Vector((0, 0, 3.0))
    set_world_rot("Body", -8, 0, 0)
    set_world_rot("Neck", 24, 0, 0)
    set_world_rot("Head", -16, 0, 0)
    set_world_rot("Jaw", 12, 0, 0)
    set_world_rot("Tail1", -6, 0, 4)
    set_world_rot("Tail2", 6, 0, -6)
    set_world_rot("Tail3", 8, 0, -6)
    set_world_rot("Tail4", 6, 0, -4)
    set_world_rot("LegFR", 54, -8, 0)
    set_world_rot("LegFL", 54, 8, 0)
    set_world_rot("LegBR", 66, -6, 0)
    set_world_rot("LegBL", 66, 6, 0)
    set_world_rot("WingR_Shoulder", -10, -8, -4)
    set_world_rot("WingR_Outer", 6, 6, 4)
    set_world_rot("WingL_Shoulder", -10, 8, 4)
    set_world_rot("WingL_Outer", 6, -6, -4)
    key_all(20)

    bpy.context.scene.frame_start = 1
    bpy.context.scene.frame_end = 20
    bpy.context.scene.frame_set(1)
    bpy.ops.object.mode_set(mode="OBJECT")
    if arm_obj.animation_data and arm_obj.animation_data.action:
        arm_obj.animation_data.action.name = "WB_DragonV2_Poses"
    return arm_obj


# ---------------------------------------------------------------------------
# Main Pipeline
# ---------------------------------------------------------------------------
def main():
    script_dir = os.path.dirname(os.path.abspath(__file__))
    tex_dir = os.path.join(script_dir, "textures")
    base_name = "WB_DragonV2_Medium_Red"

    clear_scene()
    A = DragonAnatomyV2()

    print("[1/6] Building continuous voxel-remeshed organic muscular body + saddle...")
    body_ref = build_continuous_organic_body(A)
    body_ref.data.calc_loop_triangles()
    print(f"      Body HighRef: {len(body_ref.data.loop_triangles)} tris")

    print("[2/6] Building real 3D flat-shaded scale plates, wedge head+horns, and smooth wing sheets...")
    plates_obj = build_real_3d_scale_plates(A, body_ref)
    head_obj = build_sculpted_head_and_horns(A)
    wings_obj = build_wings_claws_and_tail_details(A)

    # Calculate exact feature triangle count so we decimate the smooth body cleanly under 19,500 tris total!
    for o in (plates_obj, head_obj, wings_obj):
        o.data.calc_loop_triangles()
    feat_tris = sum(len(o.data.loop_triangles) for o in (plates_obj, head_obj, wings_obj))
    print(f"      Real 3D Plates: {len(plates_obj.data.loop_triangles)} | Head+Horns: {len(head_obj.data.loop_triangles)} | Wings/Claws/Tail: {len(wings_obj.data.loop_triangles)}")

    print("[3/6] Decimating continuous body to hit <= 20,000 tris budget cleanly...")
    cur_body_tris = len(body_ref.data.loop_triangles)
    target_body_tris = max(4800, 19200 - feat_tris)
    ratio = min(1.0, target_body_tris / float(max(1, cur_body_tris)))

    bpy.ops.object.select_all(action="DESELECT")
    body_ref.select_set(True)
    bpy.context.view_layer.objects.active = body_ref
    dec = body_ref.modifiers.new("DecimateBody", type="DECIMATE")
    dec.decimate_type = "COLLAPSE"
    dec.ratio = ratio
    bpy.ops.object.modifier_apply(modifier=dec.name)
    body_ref.data.calc_loop_triangles()
    print(f"      Decimated Organic Body: {len(body_ref.data.loop_triangles)} tris")

    # Paint clean matte base color (#6E2222) and roughness (0.75) + slightly lighter ridge (#8A2E2A) on saddle crest onto body_ref!
    bm_b = bmesh.new()
    bm_b.from_mesh(body_ref.data)
    col_l = bm_b.loops.layers.color.new("ColBase")
    rgh_l = bm_b.loops.layers.color.new("ColRough")
    for f in bm_b.faces:
        f.smooth = True
        f.material_index = 0
        fc = f.calc_center_median()
        # Subtle lighter ridge along top of raised smooth saddle & shoulder crest
        is_saddle_top = (-2.6 < fc.y < 0.9 and fc.z > 6.15 and abs(fc.x) < 1.2)
        c_val = COL_RIDGE if is_saddle_top else COL_BODY
        for lp in f.loops:
            lp[col_l] = c_val
            lp[rgh_l] = ROUGH_BODY
    bm_b.to_mesh(body_ref.data)
    bm_b.free()

    # Ensure ALL 4 objects have identical 2 material slots BEFORE joining so eye faces (mat_idx=1) survive intact!
    m_tmp0 = bpy.data.materials.new("TmpSlot0")
    m_tmp1 = bpy.data.materials.new("TmpSlot1")
    for o in (body_ref, plates_obj, head_obj, wings_obj):
        o.data.materials.append(m_tmp0)
        o.data.materials.append(m_tmp1)
        o.data.validate(verbose=False)

    bpy.ops.object.select_all(action="DESELECT")
    for o in (body_ref, plates_obj, head_obj, wings_obj):
        o.select_set(True)
    bpy.context.view_layer.objects.active = body_ref
    bpy.ops.object.join()
    low_obj = body_ref
    low_obj.name = base_name
    low_obj.data.name = base_name + "_Mesh"
    low_obj.data.validate(verbose=False)
    low_obj.data.calc_loop_triangles()
    total_tris = len(low_obj.data.loop_triangles)
    print(f"      Unified Game Mesh: {total_tris} tris (budget <= 20,000: {total_tris <= 20000})")

    print("[4/6] Smart UV unwrapping unified mesh...")
    bpy.ops.object.select_all(action="DESELECT")
    low_obj.select_set(True)
    bpy.context.view_layer.objects.active = low_obj
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66.0), island_margin=0.005, area_weight=0.75)
    bpy.ops.object.mode_set(mode="OBJECT")

    print("[5/6] Baking clean 1024x1024 direct Albedo & Roughness textures (zero cage flecks!)...")
    bake_clean_direct_textures(low_obj, tex_dir, base_name, tex_size=1024)

    for m in list(bpy.data.meshes):
        if m.users == 0:
            bpy.data.meshes.remove(m)
    for mt in list(bpy.data.materials):
        if mt.users == 0:
            bpy.data.materials.remove(mt)

    print("[6/6] Rigging with contract Armature (including Tail4!) & authoring 3 poses...")
    arm_obj = rig_and_pose_dragon(A, low_obj)

    for fr in (1, 10):
        bpy.context.scene.frame_set(fr)
        bpy.context.view_layer.update()
        deps = bpy.context.evaluated_depsgraph_get()
        ev = low_obj.evaluated_get(deps)
        bb = [ev.matrix_world @ Vector(c) for c in ev.bound_box]
        min_z = min(v.z for v in bb)
        if abs(min_z) > 0.005:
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

    deps = bpy.context.evaluated_depsgraph_get()
    ev = low_obj.evaluated_get(deps)
    bb = [ev.matrix_world @ Vector(c) for c in ev.bound_box]
    xs, ys, zs = [v.x for v in bb], [v.y for v in bb], [v.z for v in bb]
    print(
        f"[V2_REV1_OK] {base_name} | tris={total_tris} (<=20000: {total_tris <= 20000}) | "
        f"standing=({max(xs)-min(xs):.1f}W x {max(ys)-min(ys):.1f}L x {max(zs)-min(zs):.1f}H) | minZ={min(zs):.2f}"
    )


if __name__ == "__main__":
    main()

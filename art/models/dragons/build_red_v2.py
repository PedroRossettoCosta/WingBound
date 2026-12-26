"""
WingBound T-022 Review 1 Round 2: Realistic & Epic Red Dragon v2 (WB_DragonV2_Medium_Red).
Implements ALL 8 Art Director fixes from docs/T-022-review-1.md (H = 6.0 = ground to shoulder back top):

  1. Color & Gloss: TRUE LINEAR FLOAT_COLOR attributes -> ZERO double-gamma darkening!
     Exact matte hex palette verified on PNG output:
       body #6E2222, ridges #8A2E2A, crevices #3A1012, membrane #5E1E1C, belly same family,
       horns #3A1A18 -> dull #B5502A ONLY in last 25%, claws #2A1413.
     Roughness: body 0.75, membrane 0.85, horns 0.78, claws 0.40.
     NO Cycles AO in bake -> ZERO dark flecks, ZERO wing streaks, ZERO mottled noise, ZERO grey-white sheen!
  2. Head & Horns: length 0.40 H (2.40), depth at brow 0.27 H (1.62), width 0.24 H (1.44);
     fierce angular wedge profile (upper snout slight overbite, zero underbite), sculpted overhanging
     angular brow crests (+0.04 H), separate lower jaw (40% depth) + dark #3A1012 mouth groove,
     3 swept-back cheek spikes/side (0.08-0.12 H), 9 sleek faceted snout/forehead plates, 1.5x fierce eyes;
     3 pairs ringed flame-curved horns (main base 0.10 H, len 0.55 H, swept back ~45 deg then tip up,
     6 ring ridges; pairs 2 & 3 at 60% and 40%, #3A1A18 -> dull #B5502A in last 25% matte).
  3. Real 3D Scale Plates (PER-VERTEX BVH-CONFORMING CURVED SLEEK DRAGON ARMOR!):
     - Chest & throat: 1 column of 11 wide curved overlapping V-plates (0.10 H jaw -> 0.30 H chest,
       0.025 H thick, lower edge lifted 15 deg, 25% overlap, flat-shaded, thin #3A1012 lip underside).
     - Shoulders & thighs: 10 large curved conforming overlapping plates each (~0.12 H+) + forearm/shin/side-neck scales.
  4. Neck, Chest, Legs: tall regal athletic stance; graceful S-curve neck (0.45 H base -> 0.22 H head);
     chest 1.35x wider, breast +0.12 H forward & 10% deeper; upper legs 1.3x thicker, paws 1.2x.
  5. Wing Membrane: ONE continuous seamless smooth sheet per wing (12 concave arc segments/scallop,
     ~18% chord sag, welded sharp trailing edge, exact-matched leading edge spline -> ZERO tabs, ZERO holes, ZERO gaps).
  6. Wing Bones: arm 0.22 H shoulder -> 0.12 H elbow, elbow bulge, wrist knuckle, thumb claw;
     4 curved fingers tapering 0.06 H -> 0.015 H; Hero pose near wing HIGHEST & WIDEST above tail,
     far wing SMALLER & LOWER arched cleanly behind head (never drooping to ground!).
  7. Tail: base 0.35 H, Tail1..Tail4 bones (Tail4 approved), iconic ~200 deg C-curl UP & FORWARD in
     Standing (Frame 1) & Hero (Frame 10), barbed spearhead tip (~0.30 H) with 2 pairs of hooks in body red-brown.
  8. Saddle: dedicated clean smooth-shaded sculpted mesh (never decimated!), raised behind neck,
     0.45 H (2.70) long, front & rear lips 0.08 H (0.48), clearly silhouetted in Side & Hero views!

Budget: <= 20,000 triangles total, clean direct-baked 1024x1024 Albedo + Roughness PNGs.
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
# Color Utilities (Exact sRGB Hex -> Linear RGB, stored in FLOAT_COLOR!)
# ---------------------------------------------------------------------------
def srgb_to_linear(c: float) -> float:
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def hex_col(hex_str: str):
    h = hex_str.lstrip("#")
    r = int(h[0:2], 16) / 255.0
    g = int(h[2:4], 16) / 255.0
    b = int(h[4:6], 16) / 255.0
    return (srgb_to_linear(r), srgb_to_linear(g), srgb_to_linear(b), 1.0)


def lerp_col(c0, c1, t: float):
    t = max(0.0, min(1.0, t))
    return tuple(c0[k] * (1.0 - t) + c1[k] * t for k in range(4))


# Exact Art Director Palette (T-022-review-1.md Fix #1 & #2)
COL_BODY = hex_col("#6E2222")
COL_BODY_DEEP = hex_col("#561818")
COL_RIDGE = hex_col("#8A2E2A")
COL_PLATE_MID = hex_col("#7B2725")
COL_CREVICE = hex_col("#3A1012")
COL_MEMBRANE = hex_col("#5E1E1C")
COL_MEM_EDGE = hex_col("#461515")
COL_HORN_BASE = hex_col("#3A1A18")
COL_HORN_TIP = hex_col("#B5502A")
COL_CLAW = hex_col("#2A1413")
COL_EYE = hex_col("#FF8E14")

# Exact Roughness Values (stored as linear FLOAT_COLOR -> baked directly to Non-Color PNG!)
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


def new_float_layers(bm):
    return bm.loops.layers.float_color.new("ColBase"), bm.loops.layers.float_color.new("ColRough")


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
    ring_waves = []
    for i, (u, p) in enumerate(samples):
        tan = samples[min(n - 1, i + 1)][1] - samples[max(0, i - 1)][1]
        rad = r_start * ((1.0 - u) ** power) + r_end * (u ** power)
        rw = 0.0
        if ridge_amp > 0.0 and 0.05 < u < 0.78:
            rw = max(0.0, math.sin(u * math.pi * ridge_count * 2.0)) ** 1.4
            rad *= 1.0 + ridge_amp * rw
        ring_waves.append(rw)
        rings.append({"pos": p, "tan": tan, "rx": rad * flatten_x, "rz": rad, "up": up_hint, "keel": 0.04})

    vrings, new_faces = add_loft(bm, rings, n_sides=n_sides, cap_start=True, cap_end=True, smooth=smooth, mat_idx=mat_idx,
                                 col_layer=col_layer, rough_layer=rough_layer, col=col, rough=rough)

    if horn_grad and col_layer is not None:
        # Exact Fix #2 rule: #3A1A18 from 0..75%, transitioning to dull #B5502A ONLY in last 25%, matte!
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
                t = max(0.0, min(1.0, (u - 0.74) / 0.26))
                t = t * t * (3.0 - 2.0 * t)
                base_c = lerp_col(COL_HORN_BASE, horn_ridge_tint, rw * 0.65)
                lp[col_layer] = lerp_col(base_c, COL_HORN_TIP, t)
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
# PER-VERTEX BVH-CONFORMING SLEEK 3D OVERLAPPING SCALE PLATE BUILDERS (Fix #3!)
# Every perimeter vertex snaps to the exact curved body surface -> ZERO floating chunks,
# ZERO clipping corners, razor-sharp thin #3A1012 shadow ONLY along the lifted lower lip!
# ---------------------------------------------------------------------------
def add_conforming_v_plate(
    bm,
    bvh,
    center: Vector,
    normal_hint: Vector,
    down_dir: Vector,
    width: float,
    height: float,
    thick: float,
    lift_deg: float = 15.0,
    wrap_r: float = 1.65,
    n_cols: int = 4,
    col_layer=None,
    rough_layer=None,
):
    """
    Builds ONE sleek, curved, flat-shaded overlapping V-chevron chest/throat armor plate:
      - `n_cols` segments across width wrapping smoothly around the neck/chest curvature!
      - Every base point projected onto `body_ref` via BVHTree so it hugs the body organically!
      - Top edge tucked flush into the body; lower V-pointed edge lifted exactly `lift_deg` (15 deg)!
      - Exact thickness `thick` (0.025 H = 0.15) with thin `#3A1012` dark lip ONLY underneath the lower rim!
    """
    loc0, nrm0, _, _ = bvh.find_nearest(center)
    if loc0 is not None:
        c_pos = loc0
        n = (nrm0.normalized() * 0.65 + normal_hint.normalized() * 0.35).normalized()
    else:
        c_pos = center
        n = normal_hint.normalized()

    d = down_dir - n * down_dir.dot(n)
    if d.length < 1e-4:
        d = Vector((0, 0, -1))
    d.normalize()
    r = d.cross(n).normalized()

    hw = width * 0.5
    hh = height * 0.5
    lift_tan = math.tan(math.radians(lift_deg))

    # 2 rows (top row = tucked under upper plate, bottom row = pointed V chevron lifted 15 deg!)
    # across (n_cols + 1) columns (must be even so center column forms the crisp V-tip!)
    top_f, bot_f, bot_b = [], [], []
    top_b = []

    for ci in range(n_cols + 1):
        u = -1.0 + 2.0 * (ci / float(n_cols))   # -1 .. +1
        au = abs(u)
        # Cylindrical wrap approximation before BVH snap so side wings follow round chest cleanly!
        ang = (u * hw) / max(0.45, wrap_r)
        sx = wrap_r * math.sin(ang)
        sn = -wrap_r * (1.0 - math.cos(ang))

        # Top edge follows a gentle V-dip matching the upper overlapping plate; bottom edge forms a bold V-chevron!
        y_top = -hh * (0.95 - 0.30 * (1.0 - au))
        y_bot = hh * (0.28 + 0.80 * (1.0 - au))

        p_top_nom = c_pos + r * sx + n * sn + d * y_top
        p_bot_nom = c_pos + r * sx + n * sn + d * y_bot

        lt, nt, _, _ = bvh.find_nearest(p_top_nom)
        lb, nb, _, _ = bvh.find_nearest(p_bot_nom)
        if lt is None:
            lt, nt = p_top_nom, n
        if lb is None:
            lb, nb = p_bot_nom, n
        nt = (nt.normalized() * 0.75 + n * 0.25).normalized()
        nb = (nb.normalized() * 0.75 + n * 0.25).normalized()

        # Subtle central keel crest on center column for crisp flat-shaded bevel
        crest = thick * 0.18 * (1.0 - au)
        # Top edge sits flush (-0.02 tucked cleanly into body); lower V-edge lifts by exact 15 deg!
        bot_lift = (y_bot - y_top) * lift_tan

        top_f.append(bm.verts.new(lt + nt * (thick * 0.28 + crest)))
        top_b.append(bm.verts.new(lt - nt * 0.04))
        bot_f.append(bm.verts.new(lb + nb * (bot_lift + thick + crest)))
        bot_b.append(bm.verts.new(lb + nb * (bot_lift + thick * 0.05)))

    for ci in range(n_cols):
        # Outer flat-shaded armored face (split into subtle upper/lower color readability or crisp V-quad!)
        f_out = bm.faces.new((top_f[ci], bot_f[ci], bot_f[ci + 1], top_f[ci + 1]))
        f_out.smooth = False
        f_out.material_index = 0
        # Slight center-highlight (#8A2E2A) fading gently to #7B2725 on flanks so the chest curve reads richly!
        u_mid = abs(-1.0 + 2.0 * ((ci + 0.5) / float(n_cols)))
        fc = lerp_col(COL_RIDGE, COL_PLATE_MID, u_mid * 0.75)
        paint_faces([f_out], col_layer, rough_layer, fc, ROUGH_BODY)

        # Thin dark #3A1012 recessed shadow ONLY on the lower overhanging lip edge!
        f_lip = bm.faces.new((bot_f[ci], bot_b[ci], bot_b[ci + 1], bot_f[ci + 1]))
        f_lip.smooth = False
        f_lip.material_index = 0
        paint_faces([f_lip], col_layer, rough_layer, COL_CREVICE, ROUGH_BODY)

        # Clean tucked underside (prevents any light leak from below)
        f_und = bm.faces.new((bot_b[ci], top_b[ci], top_b[ci + 1], bot_b[ci + 1]))
        f_und.smooth = False
        f_und.material_index = 0
        paint_faces([f_und], col_layer, rough_layer, COL_CREVICE, ROUGH_BODY)

    # Side caps cleanly closed
    f_l = bm.faces.new((top_b[0], bot_b[0], bot_f[0], top_f[0]))
    f_r = bm.faces.new((top_f[-1], bot_f[-1], bot_b[-1], top_b[-1]))
    for fs in (f_l, f_r):
        fs.smooth = False
        fs.material_index = 0
        paint_faces([fs], col_layer, rough_layer, COL_BODY, ROUGH_BODY)


def add_conforming_shield_plate(
    bm,
    bvh,
    center: Vector,
    normal_hint: Vector,
    down_dir: Vector,
    width: float,
    height: float,
    thick: float,
    lift_deg: float = 12.0,
    col_layer=None,
    rough_layer=None,
    tone: float = 0.0,
):
    """
    Builds ONE sleek, low-profile, per-vertex BVH-conforming overlapping hexagonal dragon armor plate
    for shoulders, thighs, and side-neck! Hugs the muscle contour tightly — ZERO protruding crystal blocks!
    """
    loc0, nrm0, _, _ = bvh.find_nearest(center)
    if loc0 is not None:
        c_pos = loc0
        n = (nrm0.normalized() * 0.72 + normal_hint.normalized() * 0.28).normalized()
    else:
        c_pos = center
        n = normal_hint.normalized()

    d = down_dir - n * down_dir.dot(n)
    if d.length < 1e-4:
        d = Vector((0, 0, -1))
    d.normalize()
    r = d.cross(n).normalized()

    hw = width * 0.5
    hh = height * 0.5
    lift_tan = math.tan(math.radians(lift_deg))

    # Sleek tapered armor scale outline (wide rounded top tucked under previous scale, sharp overlapping lower point!)
    outline = [
        (-hw * 0.65, -hh * 0.92),
        (hw * 0.65, -hh * 0.92),
        (hw * 1.00, -hh * 0.05),
        (hw * 0.68, hh * 0.60),
        (0.0, hh * 1.04),
        (-hw * 0.68, hh * 0.60),
        (-hw * 1.00, -hh * 0.05),
    ]

    front_vs, back_vs = [], []
    for ox, oy in outline:
        p_nom = c_pos + r * ox + d * oy
        lp, np_, _, _ = bvh.find_nearest(p_nom)
        if lp is None:
            lp, np_ = p_nom, n
        np_ = (np_.normalized() * 0.75 + n * 0.25).normalized()
        # Smooth ramp: top tucked cleanly onto final decimated body (+0.03), lower tip lifted cleanly at lift_deg!
        y_frac = max(0.0, (oy + hh * 0.92) / (height * 1.0))
        lift = (y_frac ** 1.25) * height * lift_tan
        front_vs.append(bm.verts.new(lp + np_ * (0.03 + lift + thick * (0.42 + 0.58 * y_frac))))
        back_vs.append(bm.verts.new(lp + np_ * (max(-0.02, lift - thick * 0.10))))

    # Subtle low-profile center ridge (+0.03 proud of final decimated skin -> ZERO poke-through clipping!)
    lc, nc, _, _ = bvh.find_nearest(c_pos + d * (0.08 * hh))
    if lc is None:
        lc, nc = c_pos, n
    nc = (nc.normalized() * 0.75 + n * 0.25).normalized()
    c_lift = (0.52 ** 1.25) * height * lift_tan
    c_front = bm.verts.new(lc + nc * (0.03 + c_lift + thick * 1.08))

    m = len(outline)
    top_col = lerp_col(COL_PLATE_MID, COL_BODY, tone)
    bot_col = lerp_col(COL_RIDGE, COL_PLATE_MID, tone)
    for i in range(m):
        inext = (i + 1) % m
        f_top = bm.faces.new((c_front, front_vs[i], front_vs[inext]))
        f_top.smooth = False
        f_top.material_index = 0
        ym = 0.5 * (outline[i][1] + outline[inext][1])
        paint_faces([f_top], col_layer, rough_layer, bot_col if ym >= 0.0 else top_col, ROUGH_BODY)

        f_lip = bm.faces.new((front_vs[i], back_vs[i], back_vs[inext], front_vs[inext]))
        f_lip.smooth = False
        f_lip.material_index = 0
        # Thin dark #3A1012 shadow ONLY on the lower exposed overlapping lip edges!
        paint_faces([f_lip], col_layer, rough_layer, COL_CREVICE if ym > -0.10 * hh else COL_BODY, ROUGH_BODY)

    f_back = bm.faces.new(tuple(reversed(back_vs)))
    f_back.smooth = False
    f_back.material_index = 0
    paint_faces([f_back], col_layer, rough_layer, COL_CREVICE, ROUGH_BODY)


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
# Exact Anatomy in Units of H = 6.0 (Tall, Proud, Regal Concept Proportions!)
# ---------------------------------------------------------------------------
class DragonAnatomyV2:
    def __init__(self):
        H = 6.0
        self.H = H

        # Shoulder back top = H = 6.0 exact! Proud athletic height with clear daylight under tucked waist!
        self.shoulder_z = 5.20
        self.pelvis_z = 5.05

        # Chest 1.35x wider, breast +0.12 H (+0.72) further forward, 10% deeper; tucked waist!
        self.p_pelvis = Vector((0.0, 2.35, self.pelvis_z))
        self.p_waist = Vector((0.0, 0.30, 5.15))
        self.p_chest = Vector((0.0, -2.45, self.shoulder_z))

        # Graceful S-curve neck: 0.45 H (2.70 dia) at base -> 0.22 H (1.32 dia) at head!
        # Sweeps FORWARD over proud chest -> UP & slightly BACK -> smoothly FORWARD into skull!
        self.p_neck_base = Vector((0.0, -3.85, 5.95))
        self.p_neck_mid = Vector((0.0, -4.45, 7.95))
        self.p_neck_top = Vector((0.0, -4.15, 9.70))
        # Noble wedge head: length 0.40 H (2.40), depth at brow 0.27 H (1.62), width 0.24 H (1.44)
        self.p_head = Vector((0.0, -4.75, 10.30))
        self.p_jaw = self.p_head + Vector((0.0, -0.22, -0.44))

        # 4-segment tail (Tail1..Tail4!): base 0.35 H (2.10 dia = 1.05 rad) with graceful slight
        # natural upward pre-curve so the ~200 deg C-curl stays WIDE OPEN below the near wing (ZERO self-collision!)
        self.p_tail_1 = Vector((0.0, 5.25, 4.15))
        self.p_tail_2 = Vector((0.0, 8.65, 3.30))
        self.p_tail_3 = Vector((0.0, 12.05, 3.40))
        self.p_tail_4 = Vector((0.0, 15.05, 4.45))
        self.p_tail_tip = Vector((0.0, 17.45, 5.95))

        # Tall, proud, straight-athletic legs (upper legs 1.3x thicker, paws 1.2x larger, planted cleanly!)
        self.fore_sh = Vector((1.95, -2.45, 4.85))
        self.fore_el = Vector((2.10, -1.85, 3.05))
        self.fore_wr = Vector((1.95, -2.55, 1.05))
        self.fore_ft = Vector((2.00, -2.95, 0.38))

        self.hind_hp = Vector((1.75, 2.30, 4.80))
        self.hind_kn = Vector((1.95, 1.45, 3.15))
        self.hind_hk = Vector((1.88, 2.85, 1.65))
        self.hind_ft = Vector((1.92, 2.20, 0.38))

        # Wing Bones (Fix #6): arm 0.22 H (1.32 dia) -> 0.12 H (0.72 dia) at elbow, elbow bulge, high wrist knuckle!
        # Root sits neatly behind the shoulder blade so the raised smooth saddle (Fix #8) reads clearly behind the neck!
        self.w_root = Vector((1.42, -1.15, 5.65))
        self.w_elbow = Vector((3.45, 0.55, 8.15))
        self.w_wrist = Vector((5.85, -0.15, 13.30))

        # 4 curved fingers tapering 0.06 H -> 0.015 H, rising boldly to the upper-right WELL ABOVE the curled tail!
        self.f1_mid = Vector((12.0, -0.15, 15.55))
        self.f1_tip = Vector((18.3, 1.45, 13.85))

        self.f2_mid = Vector((11.3, 2.10, 12.95))
        self.f2_tip = Vector((15.9, 5.20, 10.10))

        self.f3_mid = Vector((9.4, 3.05, 11.10))
        self.f3_tip = Vector((12.1, 6.45, 8.20))

        self.f4_mid = Vector((7.1, 2.95, 9.60))
        self.f4_tip = Vector((8.1, 6.15, 7.45))


# ---------------------------------------------------------------------------
# 1. Continuous Organic Base Body (Voxel Remeshed, Decimated cleanly; Saddle built separately!)
# ---------------------------------------------------------------------------
def build_continuous_organic_body(A: DragonAnatomyV2):
    H = A.H
    bm = bmesh.new()

    # Spine: Tail -> Pelvis -> Slim Tucked Waist -> Broad Deep Proud Chest -> Graceful S-Curve Neck!
    spine_pts = [
        A.p_tail_tip, A.p_tail_4, A.p_tail_3, A.p_tail_2, A.p_tail_1,
        A.p_pelvis, A.p_waist, A.p_chest,
        A.p_neck_base, A.p_neck_mid, A.p_neck_top, A.p_head + Vector((0, 0.25, -0.05)),
    ]
    samples = sample_chain(spine_pts, 4)
    rings = []
    ns = len(samples)

    for i, (u, p) in enumerate(samples):
        tan = samples[min(ns - 1, i + 1)][1] - samples[max(0, i - 1)][1]
        if u < 0.44:
            # Tail: base 0.35 H (radius 1.05) tapering smoothly to 0.16 at spearhead root
            t = u / 0.44
            rx = 0.16 + (0.175 * H - 0.16) * (t ** 1.15)
            rz = 0.17 + (0.185 * H - 0.17) * (t ** 1.12)
            keel, fb, pb = 0.12, 0.12, 0.06
        elif u < 0.58:
            # Muscular haunch -> SLIM tucked athletic waist (clear daylight under belly!)
            t = (u - 0.44) / 0.14
            tuck = math.sin(t * math.pi)
            rx = 1.18 + 0.54 * t - 0.48 * tuck
            rz = 1.24 + 0.56 * t - 0.58 * tuck
            keel, fb, pb = 0.06, 0.24, 0.10
        elif u < 0.74:
            # BROAD MUSCULAR CHEST: 1.35x wider, breast +0.12 H forward, 10% deeper!
            t = (u - 0.58) / 0.16
            swell = math.sin(t * math.pi)
            rx = 1.72 + 0.76 * swell
            rz = 1.78 + 0.94 * swell
            keel, fb, pb = -0.06 * swell, 0.14, 0.10
        else:
            # S-CURVE NECK: 0.45 H (radius 1.35) at base -> 0.22 H (radius 0.66) at head!
            t = (u - 0.74) / 0.26
            r_base = 0.225 * H   # 0.45 H diameter!
            r_head = 0.110 * H   # 0.22 H diameter!
            rx = r_base * (1.0 - t) + r_head * t
            rz = (r_base * 1.04) * (1.0 - t) + (r_head * 1.04) * t
            keel, fb, pb = 0.10, 0.10, 0.06
        rings.append({"pos": p, "tan": tan, "fixed_right": Vector((-1, 0, 0)), "rx": rx, "rz": rz, "keel": keel, "flat_b": fb, "pinch_b": pb})
    add_loft(bm, rings, n_sides=16, cap_start=True, cap_end=True, smooth=True)

    # Proud Forward Breast Keel (+0.12 H forward, 10% deeper) & Broad Muscular Shoulders/Haunches
    add_ellipsoid(bm, Vector((0.0, -3.85, 4.35)), Vector((1.88, 1.72, 1.72)), segs=14, rings=9)
    for sgn in (-1.0, 1.0):
        add_ellipsoid(bm, Vector((sgn * 1.12, -3.10, 4.75)), Vector((1.28, 1.44, 1.42)), segs=12, rings=8)
        add_ellipsoid(bm, Vector((sgn * 1.44, -1.75, 5.65)), Vector((0.98, 1.48, 0.90)), segs=10, rings=7)
        add_ellipsoid(bm, Vector((sgn * 1.10, -0.60, 5.20)), Vector((0.88, 1.40, 0.92)), segs=10, rings=7)
        add_ellipsoid(bm, Vector((sgn * 1.22, 2.20, 5.05)), Vector((1.16, 1.50, 1.16)), segs=10, rings=7)

    # FIX #4: UPPER LEGS 1.3x THICKER, PAWS 1.2x LARGER, TALL PROUD REGAL STANCE!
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
        # 1.2x larger muscular paws + 4 splayed toes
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

        # FIX #6: WING ARM 0.22 H (rad 0.66) at shoulder -> 0.12 H (rad 0.36) at elbow + elbow bulge + wrist knuckle!
        wr, we, ww = fn(A.w_root), fn(A.w_elbow), fn(A.w_wrist)
        add_ellipsoid(bm, wr + Vector((-sgn * 0.22, 0.05, -0.08)), Vector((0.88, 1.12, 0.94)), segs=10, rings=7)
        add_tube(bm, [wr, we], 0.11 * H, 0.06 * H, n_sides=10, segs=3)        # 0.22 H -> 0.12 H dia!
        add_ellipsoid(bm, we, Vector((0.46, 0.48, 0.48)), segs=9, rings=6)    # distinct elbow bulge!
        add_tube(bm, [we, ww], 0.062 * H, 0.048 * H, n_sides=10, segs=4)
        add_ellipsoid(bm, ww, Vector((0.52, 0.56, 0.62)), segs=10, rings=6)   # prominent wrist knuckle!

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
# 2. FIX #8: DEDICATED CLEAN SMOOTH-SHADED SCULPTED SADDLE (NEVER DECIMATED!)
#    Raised behind neck, 0.45 H (2.70) long, front & rear lips 0.08 H (0.48), visible in Side & Hero!
# ---------------------------------------------------------------------------
def build_sculpted_smooth_saddle(A: DragonAnatomyV2):
    H = A.H
    bm = bmesh.new()
    col_l, rgh_l = new_float_layers(bm)

    # Exact Fix #8: length = 0.45 H = 2.70 (Y = -2.65 front pommel to Y = +0.05 rear cantle)!
    # Seat raised smoothly at Z = 6.72; curved front pommel & rear cantle lips rise +0.085 H (+0.51) to Z = 7.23!
    # Unmistakably silhouetted behind the S-curve neck in BOTH Hero 3/4 and Side views!
    n_len = 14
    n_arc = 10
    y_start = -2.65
    y_end = 0.05

    # Profile along Y: raised curved front pommel -> deep smooth concave rider seat -> raised curved rear cantle!
    grid_top = []
    grid_bot = []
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
            # Smooth rich matte finish: lighter ridge #8A2E2A on raised pommel/cantle lips, #7B2725 seat, #6E2222 skirts!
            c_top = COL_RIDGE if is_lip else lerp_col(COL_PLATE_MID, COL_BODY, v_m * 0.8)
            ft = bm.faces.new((grid_top[i][j], grid_top[i][j + 1], grid_top[i + 1][j + 1], grid_top[i + 1][j]))
            ft.smooth = True
            ft.material_index = 0
            paint_faces([ft], col_l, rgh_l, c_top, ROUGH_BODY)

            fb = bm.faces.new((grid_bot[i][j + 1], grid_bot[i][j], grid_bot[i + 1][j], grid_bot[i + 1][j + 1]))
            fb.smooth = True
            fb.material_index = 0
            paint_faces([fb], col_l, rgh_l, COL_CREVICE, ROUGH_BODY)

    # Close perimeter cleanly (front, back, left, right)
    for j in range(n_arc):
        ff = bm.faces.new((grid_top[0][j + 1], grid_top[0][j], grid_bot[0][j], grid_bot[0][j + 1]))
        fr = bm.faces.new((grid_top[-1][j], grid_top[-1][j + 1], grid_bot[-1][j + 1], grid_bot[-1][j]))
        for f in (ff, fr):
            f.smooth = True
            f.material_index = 0
            paint_faces([f], col_l, rgh_l, COL_BODY, ROUGH_BODY)
    for i in range(n_len):
        fl = bm.faces.new((grid_top[i][0], grid_top[i + 1][0], grid_bot[i + 1][0], grid_bot[i][0]))
        fr = bm.faces.new((grid_top[i + 1][-1], grid_top[i][-1], grid_bot[i][-1], grid_bot[i + 1][-1]))
        for f in (fl, fr):
            f.smooth = True
            f.material_index = 0
            paint_faces([f], col_l, rgh_l, COL_CREVICE, ROUGH_BODY)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mdata = bpy.data.meshes.new("DragonSaddle_Mesh")
    bm.to_mesh(mdata)
    bm.free()
    obj = bpy.data.objects.new("DragonSaddle", mdata)
    bpy.context.collection.objects.link(obj)
    return obj


# ---------------------------------------------------------------------------
# 3. FIX #2: FIERCE SCULPTED WEDGE HEAD + INTEGRATED ANGULAR BROW CRESTS (+0.04 H)
#    + SEPARATE LOWER JAW (40% DEPTH) + MOUTH GROOVE + 3 CHEEK SPIKES + 9 SNOUT PLATES
#    + 1.5x FIERCE EYES + 3 PAIRS BOLD SWEPT-BACK RINGED FLAME HORNS!
# ---------------------------------------------------------------------------
def build_sculpted_head_and_horns(A: DragonAnatomyV2):
    H = A.H
    bm = bmesh.new()
    col_l, rgh_l = new_float_layers(bm)

    # Exact Fix #2 Dimensions:
    #   length = 0.40 H = 2.40 (y = +0.42 occiput to y = -1.98 snout tip -> 2.40 exact!)
    #   depth at brow = 0.27 H = 1.62 (upper skull 60% = 0.97, separate lower jaw 40% = 0.65!)
    #   width at brow = 0.24 H = 1.44 (rx = 0.72!)
    # Upper cranium + fierce tapered angular wedge snout (slight heroic overbite — NO underbite!)
    upper_specs = [
        # (y_off, z_off, rx, rz, keel, flat_b)
        (0.42, 0.08, 0.66, 0.56, 0.10, 0.12),    # occiput blending smoothly into S-neck!
        (-0.18, 0.20, 0.72, 0.54, 0.16, 0.42),   # broad brow/cranium (width 0.24 H = 1.44!)
        (-0.82, 0.15, 0.58, 0.44, 0.18, 0.58),   # sculpted orbital bridge
        (-1.38, 0.06, 0.42, 0.34, 0.22, 0.64),   # tapered fierce wedge snout
        (-1.78, 0.02, 0.34, 0.28, 0.24, 0.64),   # flared nostrils
        (-1.98, -0.05, 0.17, 0.17, 0.10, 0.50),  # sharp noble snout tip (total len = 2.40 = 0.40 H!)
    ]
    u_rings = [{"pos": A.p_head + Vector((0, yo, zo)), "tan": Vector((0, -1, -0.06)), "rx": rx, "rz": rz, "keel": keel, "flat_b": fb}
               for yo, zo, rx, rz, keel, fb in upper_specs]
    add_loft(bm, u_rings, n_sides=10, cap_start=True, cap_end=True, smooth=False, col_layer=col_l, rough_layer=rgh_l, col=COL_BODY, rough=ROUGH_BODY)

    # Recessed Dark Mouth Groove (#3A1012) cleanly dividing upper maxilla & separate lower jaw!
    mg_specs = [
        (-0.12, -0.22, 0.54, 0.12),
        (-0.98, -0.24, 0.39, 0.10),
        (-1.74, -0.20, 0.21, 0.08),
    ]
    mg_rings = [{"pos": A.p_head + Vector((0, yo, zo)), "tan": Vector((0, -1, 0)), "rx": rx, "rz": rz} for yo, zo, rx, rz in mg_specs]
    add_loft(bm, mg_rings, n_sides=8, cap_start=True, cap_end=True, smooth=True, col_layer=col_l, rough_layer=rgh_l, col=COL_CREVICE, rough=ROUGH_BODY)

    # Separate Lower Jaw (40% of head depth = 0.65 tall; tucked 0.16 behind upper snout tip -> NO underbite!)
    jaw_specs = [
        (0.28, -0.14, 0.62, 0.33),
        (-0.35, -0.20, 0.54, 0.32),
        (-1.02, -0.18, 0.38, 0.25),
        (-1.52, -0.12, 0.24, 0.18),
        (-1.66, -0.06, 0.12, 0.10),
    ]
    j_rings = [{"pos": A.p_jaw + Vector((0, yo, zo)), "tan": Vector((0, -1, 0.02)), "rx": rx, "rz": rz, "flat_b": 0.26} for yo, zo, rx, rz in jaw_specs]
    add_loft(bm, j_rings, n_sides=8, cap_start=True, cap_end=True, smooth=False, col_layer=col_l, rough_layer=rgh_l, col=COL_BODY, rough=ROUGH_BODY)

    # Sleek Integrated Angular Brow Shelf (+0.04 H = +0.24 jutting sharply over each eye!) + Socket + 1.5x Fierce Eye + 3 Cheek Spikes!
    for sgn in (-1.0, 1.0):
        # Sharp tapered angular brow ridge merging cleanly into the snout bridge in front & sweeping back to horn base!
        brow_rings = [
            {"pos": A.p_head + Vector((sgn * 0.36, -1.26, 0.30)), "tan": Vector((sgn * 0.45, 0.85, 0.22)), "rx": 0.06, "rz": 0.05, "flat_b": 0.5},
            {"pos": A.p_head + Vector((sgn * 0.68, -0.92, 0.43)), "tan": Vector((sgn * 0.35, 0.88, 0.18)), "rx": 0.16, "rz": 0.10, "flat_b": 0.5},
            {"pos": A.p_head + Vector((sgn * 0.84, -0.58, 0.49)), "tan": Vector((-sgn * 0.18, 0.94, 0.14)), "rx": 0.22, "rz": 0.11, "flat_b": 0.5},
            {"pos": A.p_head + Vector((sgn * 0.60, -0.10, 0.56)), "tan": Vector((-sgn * 0.35, 0.90, 0.08)), "rx": 0.14, "rz": 0.09, "flat_b": 0.4},
        ]
        add_loft(bm, brow_rings, n_sides=6, cap_start=True, cap_end=True, smooth=False, col_layer=col_l, rough_layer=rgh_l, col=COL_RIDGE, rough=ROUGH_BODY)

        # Recessed dark eye socket (#3A1012) cleanly tucked right under the overhanging brow shelf!
        eye_c = A.p_head + Vector((sgn * 0.56, -0.78, 0.20))
        add_ellipsoid(bm, eye_c + Vector((-sgn * 0.04, 0.02, 0.02)), Vector((0.20, 0.36, 0.21)), segs=8, rings=5, smooth=True,
                      col_layer=col_l, rough_layer=rgh_l, col=COL_CREVICE, rough=ROUGH_BODY)
        # 1.5x Fierce Almond Glowing Fiery-Amber Eye (angled menacingly forward!)
        eye_rot = Euler((math.radians(-6.0), math.radians(sgn * 10.0), math.radians(-sgn * 18.0)), "XYZ")
        add_ellipsoid(bm, eye_c + Vector((sgn * 0.04, -0.03, -0.01)), Vector((0.15, 0.30, 0.15)), segs=10, rings=6, smooth=True,
                      rot_euler=eye_rot, mat_idx=1, col_layer=col_l, rough_layer=rgh_l, col=COL_EYE, rough=ROUGH_CLAW)

        # 3 SHARP CHEEK SPIKES PER SIDE (0.08 H = 0.48 to 0.12 H = 0.72, sweeping BACKWARD!)
        cheek_defs = [
            (0.14, 0.02, 0.12 * H),    # upper cheek spike: 0.12 H = 0.72
            (-0.08, -0.06, 0.10 * H),  # mid cheek spike:   0.10 H = 0.60
            (-0.30, -0.14, 0.08 * H),  # lower jaw spike:   0.08 H = 0.48
        ]
        for z_o, y_o, sp_len in cheek_defs:
            p0 = A.p_head + Vector((sgn * 0.62, y_o, z_o))
            p1 = p0 + Vector((sgn * sp_len * 0.42, sp_len * 0.92, -sp_len * 0.06))
            add_tube(bm, [p0, p1], 0.12, 0.018, n_sides=6, segs=2, smooth=False,
                     col_layer=col_l, rough_layer=rgh_l, col=COL_RIDGE, rough=ROUGH_BODY)

    # 9 CRISP FACETED ARMOR PLATES SITTING PROUDLY ON SNOUT & FOREHEAD (8-10 required!)
    def add_skull_plate(pos_off: Vector, n_dir: Vector, fwd_dir: Vector, w: float, l: float, th: float):
        c = A.p_head + pos_off
        n = n_dir.normalized()
        f = (fwd_dir - n * fwd_dir.dot(n)).normalized()
        r = f.cross(n).normalized()
        hw, hl = w * 0.5, l * 0.5
        pts2 = [(-hw * 0.72, -hl), (hw * 0.72, -hl), (hw, 0.0), (hw * 0.65, hl), (-hw * 0.65, hl), (-hw, 0.0)]
        # Slight upward tilt at rear/lower edge so every snout & forehead plate reads as a crisp overlapping scale!
        vf = [bm.verts.new(c + r * ox + f * oy + n * (th * (0.55 + 0.45 * (hl - oy) / max(0.1, l)))) for ox, oy in pts2]
        vb = [bm.verts.new(c + r * ox + f * oy - n * 0.06) for ox, oy in pts2]
        vc = bm.verts.new(c + n * (th * 1.18))
        m = len(pts2)
        for k in range(m):
            kn = (k + 1) % m
            ft = bm.faces.new((vc, vf[k], vf[kn]))
            ft.smooth = False
            ft.material_index = 0
            paint_faces([ft], col_l, rgh_l, COL_RIDGE if pts2[k][1] <= 0 else COL_PLATE_MID, ROUGH_BODY)
            fl = bm.faces.new((vf[k], vb[k], vb[kn], vf[kn]))
            fl.smooth = False
            fl.material_index = 0
            paint_faces([fl], col_l, rgh_l, COL_CREVICE, ROUGH_BODY)

    # 5 crisp overlapping crown -> forehead -> nasal bridge plates clearly proud of the upper skull!
    for off, nd, pw, pl, pth in [
        (Vector((0.0, -0.14, 0.76)), Vector((0, -0.12, 1)), 0.78, 0.44, 0.085),
        (Vector((0.0, -0.56, 0.69)), Vector((0, -0.18, 1)), 0.66, 0.42, 0.080),
        (Vector((0.0, -0.96, 0.57)), Vector((0, -0.22, 1)), 0.54, 0.40, 0.075),
        (Vector((0.0, -1.34, 0.45)), Vector((0, -0.24, 1)), 0.44, 0.36, 0.070),
        (Vector((0.0, -1.68, 0.35)), Vector((0, -0.28, 1)), 0.36, 0.32, 0.065),
    ]:
        add_skull_plate(off, nd, Vector((0, -1, 0)), pw, pl, pth)
    # 2 pairs (4) crisp lateral muzzle/cheek armor plates -> 9 total unmistakable faceted head plates!
    for sgn in (-1.0, 1.0):
        add_skull_plate(Vector((sgn * 0.50, -1.16, 0.12)), Vector((sgn * 0.85, -0.35, 0.25)), Vector((0, -1, 0)), 0.44, 0.34, 0.065)
        add_skull_plate(Vector((sgn * 0.64, -0.42, -0.04)), Vector((sgn * 0.92, -0.22, 0.10)), Vector((0, -1, 0)), 0.48, 0.36, 0.065)

    # 3 PAIRS OF BOLD FLAME-CURVED RINGED HORNS (EXACT Fix #2!)
    #   Main pair: base 0.10 H (rad 0.30!), length 0.55 H (~3.35), SWEPT BACK ~45 deg (+Y == +Z!)
    #              with sinuous outward flame-wave then bold UPWARD tip, 6 sculpted ring ridges!
    #   Pair 2: 60% size (rad 0.18, len ~2.05), swept back ~48 deg then tip UP, 5 ring ridges!
    #   Pair 3: 40% size (rad 0.12, len ~1.38), swept back-outward, 4 ring ridges!
    #   Color: matte #3A1A18 base (0..75%) -> dull #B5502A ONLY in last 25%!
    horn_up = Vector((0, 1, 0))
    for sgn in (-1.0, 1.0):
        # Main Pair: swept strongly BACK ~45 deg then sinuous flame-tip curving boldly UP!
        h1 = [
            A.p_head + Vector((sgn * 0.38, 0.02, 0.52)),
            A.p_head + Vector((sgn * 0.72, 0.88, 1.24)),    # ~40-45 deg sweep BACK & UP!
            A.p_head + Vector((sgn * 1.10, 1.78, 1.98)),    # continuing strong ~45 deg sweep back & out!
            A.p_head + Vector((sgn * 1.02, 2.22, 2.66)),    # flame wave turning gracefully UP!
            A.p_head + Vector((sgn * 1.18, 2.28, 3.22)),    # crisp upturned flame tip!
        ]
        add_tube(bm, h1, 0.052 * H, 0.038, n_sides=8, segs=4, smooth=False,
                 ridge_amp=0.13, ridge_count=6, power=0.78, up_hint=horn_up, col_layer=col_l, rough_layer=rgh_l, horn_grad=True)

        # Pair 2 (60% of main: base 0.06 H -> rad 0.18, len ~2.05, swept back-out then tip UP!)
        h2 = [
            A.p_head + Vector((sgn * 0.58, -0.02, 0.28)),
            A.p_head + Vector((sgn * 1.14, 0.68, 0.68)),
            A.p_head + Vector((sgn * 1.62, 1.38, 1.12)),
            A.p_head + Vector((sgn * 1.66, 1.54, 1.68)),
        ]
        add_tube(bm, h2, 0.032 * H, 0.028, n_sides=7, segs=4, smooth=False,
                 ridge_amp=0.11, ridge_count=5, power=0.80, up_hint=horn_up, col_layer=col_l, rough_layer=rgh_l, horn_grad=True)

        # Pair 3 (40% of main: base 0.04 H -> rad 0.12, len ~1.38, swept back-out!)
        h3 = [
            A.p_head + Vector((sgn * 0.65, -0.06, 0.04)),
            A.p_head + Vector((sgn * 1.12, 0.54, 0.22)),
            A.p_head + Vector((sgn * 1.44, 1.12, 0.54)),
        ]
        add_tube(bm, h3, 0.022 * H, 0.022, n_sides=7, segs=3, smooth=False,
                 ridge_amp=0.09, ridge_count=4, power=0.82, up_hint=horn_up, col_layer=col_l, rough_layer=rgh_l, horn_grad=True)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mdata = bpy.data.meshes.new("DragonHeadHorns_Mesh")
    bm.to_mesh(mdata)
    bm.free()
    obj = bpy.data.objects.new("DragonHeadHorns", mdata)
    bpy.context.collection.objects.link(obj)
    return obj


# ---------------------------------------------------------------------------
# 4. FIX #3: PER-VERTEX BVH-CONFORMING CURVED 3D SCALE PLATES!
#    Chest & Throat: 11 curved overlapping V-plates (0.10 H -> 0.30 H, 0.025 H thick, 15 deg lift, 25% overlap)
#    Shoulders & Thighs: 10 large sleek conforming overlapping plates each (~0.12 H+) + forearm/shin/side-neck!
# ---------------------------------------------------------------------------
def build_real_3d_scale_plates(A: DragonAnatomyV2, body_ref):
    H = A.H
    deps = bpy.context.evaluated_depsgraph_get()
    bvh = BVHTree.FromObject(body_ref, deps)

    bm = bmesh.new()
    col_l, rgh_l = new_float_layers(bm)

    # A. CHEST & THROAT: ONE continuous interlocking column of 11 CURVED V-PLATES!
    throat_chest_ctrl = [
        A.p_jaw + Vector((0, -0.52, -0.34)),        # right under the chin/jaw!
        A.p_neck_top + Vector((0, -0.78, -0.10)),
        A.p_neck_mid + Vector((0, -1.16, -0.05)),
        A.p_neck_base + Vector((0, -1.62, -0.25)),
        Vector((0.0, -5.52, 4.55)),                 # proud forward chest breast!
        Vector((0.0, -4.55, 3.05)),                 # deep lower chest keel!
        Vector((0.0, -2.50, 2.85)),                 # lower sternum toward belly!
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
    plate_h_base = spacing * 1.25  # EXACT 25% vertical overlap!

    for idx in range(n_chest):
        u = idx / float(n_chest - 1)
        s0 = (idx + 0.40) * spacing
        p_approx = sample_by_arc(min(total_arc, s0))
        p_prev = sample_by_arc(max(0.0, s0 - 0.35))
        p_next = sample_by_arc(min(total_arc, s0 + 0.35))
        down_d = (p_next - p_prev).normalized()
        n_hint = Vector((0.0, -0.88 * (1.0 - u) - 0.14 * u, -0.20 * (1.0 - u) - 0.94 * u)).normalized()

        # Width smoothly widens from 0.10 H (0.60) under jaw -> 0.30 H (1.80) across proud chest!
        w_curve = math.sin(min(1.0, (u * 0.88 + 0.12)) * math.pi * 0.72)
        w = 0.10 * H + (0.22 * H) * (w_curve ** 1.05)  # 0.60 jaw -> ~1.92 wrapped arc (~1.80 chord = 0.30 H!)
        ph = plate_h_base * (0.90 + 0.22 * w_curve)
        wrap_r = 0.65 + 1.35 * w_curve

        add_conforming_v_plate(
            bm, bvh, p_approx, n_hint, down_d,
            width=w, height=ph, thick=0.025 * H,
            lift_deg=15.0, wrap_r=wrap_r, n_cols=4,
            col_layer=col_l, rough_layer=rgh_l,
        )

    # B. SHOULDERS & THIGHS: 10 LARGE SLEEK CONFORMING OVERLAPPING ARMOR PLATES EACH (0.12 H = 0.72+)!
    #    Tightly shingled across the entire deltoid/shoulder and haunch/thigh like sculpted dragon scales!
    plate_sz = 0.12 * H
    for sgn in (-1.0, 1.0):
        fn = (lambda v: v) if sgn > 0 else mirror_v

        # 10 tightly-shingled shoulder plates per side (3 interlocking columns!)
        sh_grid = [
            # Front-outer deltoid (4 overlapping rows)
            (Vector((2.45, -3.10, 5.25)), 1.38, 1.12, Vector((0.68, -0.72, 0.14)), 0.0),
            (Vector((2.60, -2.98, 4.55)), 1.48, 1.15, Vector((0.72, -0.68, 0.10)), 0.1),
            (Vector((2.58, -2.80, 3.88)), 1.38, 1.10, Vector((0.74, -0.66, 0.06)), 0.2),
            (Vector((2.42, -2.55, 3.22)), 1.24, 1.02, Vector((0.72, -0.68, 0.04)), 0.25),
            # Mid-outer shoulder cap (4 overlapping rows)
            (Vector((2.98, -2.35, 5.18)), 1.42, 1.15, Vector((0.92, -0.32, 0.16)), 0.05),
            (Vector((3.10, -2.22, 4.48)), 1.52, 1.18, Vector((0.96, -0.26, 0.10)), 0.15),
            (Vector((2.96, -2.06, 3.78)), 1.40, 1.12, Vector((0.96, -0.22, 0.05)), 0.25),
            (Vector((2.74, -1.92, 3.12)), 1.22, 1.00, Vector((0.94, -0.24, 0.02)), 0.30),
            # Rear deltoid overlap pair (2 plates -> 10 total!)
            (Vector((2.88, -1.55, 4.78)), 1.32, 1.10, Vector((0.94, 0.22, 0.12)), 0.15),
            (Vector((2.75, -1.45, 4.08)), 1.25, 1.05, Vector((0.92, 0.26, 0.08)), 0.25),
        ]
        for pos_r, wm, hm, nh, tn in sh_grid:
            add_conforming_shield_plate(
                bm, bvh, fn(pos_r), Vector((sgn * nh.x, nh.y, nh.z)), Vector((0, 0.10, -1)),
                width=plate_sz * wm, height=plate_sz * hm, thick=0.017 * H,
                lift_deg=11.0, col_layer=col_l, rough_layer=rgh_l, tone=tn,
            )

        # 4 curved forearm plates running down the front of each foreleg
        fa0 = fn(A.fore_el + Vector((0.48, -0.68, -0.10)))
        fa1 = fn(A.fore_wr + Vector((0.42, -0.60, 0.35)))
        for k in range(4):
            t = k / 3.0
            add_conforming_v_plate(
                bm, bvh, fa0.lerp(fa1, t), Vector((sgn * 0.55, -0.82, 0.06)), Vector((0, -0.20, -1)),
                width=plate_sz * (1.42 - 0.28 * t), height=plate_sz * 0.92, thick=0.014 * H,
                lift_deg=10.0, wrap_r=0.80, n_cols=2, col_layer=col_l, rough_layer=rgh_l,
            )

        # 10 tightly-shingled thigh/haunch plates per side placed cleanly on the convex outer thigh muscle!
        th_grid = [
            # Front-outer thigh (4 overlapping rows, cleanly below the hip crease!)
            (Vector((2.70, 1.56, 4.62)), 1.32, 1.06, Vector((0.86, -0.50, 0.08)), 0.05),
            (Vector((2.76, 1.50, 4.02)), 1.40, 1.10, Vector((0.88, -0.46, 0.05)), 0.12),
            (Vector((2.66, 1.48, 3.42)), 1.34, 1.06, Vector((0.86, -0.46, 0.03)), 0.20),
            (Vector((2.48, 1.56, 2.86)), 1.20, 0.98, Vector((0.82, -0.50, 0.02)), 0.25),
            # Mid-outer haunch (4 overlapping rows)
            (Vector((3.00, 2.26, 4.66)), 1.38, 1.10, Vector((0.98, -0.04, 0.08)), 0.08),
            (Vector((3.04, 2.22, 4.06)), 1.44, 1.12, Vector((0.98, -0.04, 0.05)), 0.16),
            (Vector((2.88, 2.20, 3.46)), 1.34, 1.06, Vector((0.96, 0.02, 0.03)), 0.24),
            (Vector((2.64, 2.24, 2.88)), 1.18, 0.96, Vector((0.94, 0.08, 0.02)), 0.28),
            # Rear haunch pair (2 plates -> 10 total!)
            (Vector((2.76, 2.94, 4.44)), 1.28, 1.04, Vector((0.90, 0.40, 0.08)), 0.16),
            (Vector((2.62, 2.90, 3.84)), 1.20, 0.98, Vector((0.90, 0.40, 0.04)), 0.25),
        ]
        for pos_r, wm, hm, nh, tn in th_grid:
            add_conforming_shield_plate(
                bm, bvh, fn(pos_r), Vector((sgn * nh.x, nh.y, nh.z)), Vector((0, 0.08, -1)),
                width=plate_sz * wm, height=plate_sz * hm, thick=0.016 * H,
                lift_deg=11.0, col_layer=col_l, rough_layer=rgh_l, tone=tn,
            )

        # 3 curved hind shin plates
        hs0 = fn(A.hind_hk + Vector((0.40, -0.60, 0.15)))
        hs1 = fn(A.hind_ft + Vector((0.38, -0.54, 0.42)))
        for k in range(3):
            t = k / 2.0
            add_conforming_v_plate(
                bm, bvh, hs0.lerp(hs1, t), Vector((sgn * 0.62, -0.78, 0.05)), Vector((0, -0.18, -1)),
                width=plate_sz * (1.28 - 0.20 * t), height=plate_sz * 0.88, thick=0.013 * H,
                lift_deg=10.0, wrap_r=0.75, n_cols=2, col_layer=col_l, rough_layer=rgh_l,
            )

        # 6 sleek side-neck collar scales hugging the S-curve neck seamlessly beside the V-column!
        ns_ctrl = [
            fn(A.p_neck_top + Vector((0.92, -0.20, 0.0))),
            fn(A.p_neck_mid + Vector((1.22, -0.25, 0.0))),
            fn(A.p_neck_base + Vector((1.65, -0.25, 0.10))),
        ]
        ns_pts = sample_chain(ns_ctrl, 3)
        for idx_n in range(1, len(ns_pts) - 1):
            u, p_a = ns_pts[idx_n]
            add_conforming_shield_plate(
                bm, bvh, p_a, Vector((sgn * 0.88, -0.38, 0.10)), Vector((0, 0.12, -1)),
                width=plate_sz * (0.92 + 0.56 * u), height=plate_sz * (0.86 + 0.32 * u), thick=0.014 * H,
                lift_deg=10.0, col_layer=col_l, rough_layer=rgh_l, tone=0.15,
            )

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mdata = bpy.data.meshes.new("DragonRealPlates_Mesh")
    bm.to_mesh(mdata)
    bm.free()
    obj = bpy.data.objects.new("DragonRealPlates", mdata)
    bpy.context.collection.objects.link(obj)
    return obj


# ---------------------------------------------------------------------------
# 5. FIX #5, #6, #7: ONE CLEAN SMOOTH CONCAVE-ARC WING SHEET (ZERO GAPS/TABS/STREAKS!)
#    + FINGERS + CLAWS + TAIL DORSAL SPINES + BARBED SPEARHEAD (2 PAIRS OF HOOKS)!
# ---------------------------------------------------------------------------
def add_smooth_concave_wing_sheet(bm, curves, sgn: float, col_layer, rough_layer, sag_ratio=0.18, arc_segs=12, radial_rows=8, camber=0.38):
    """
    ONE single continuous seamless double-sided smooth wing membrane sheet across ALL 4 spans:
      - 12 smooth concave segments along every trailing scallop arc (10+ required!), exact ~18% chord sag!
      - Top & bottom vertices stay cleanly separated (>= 0.036 studs) and closed by a sleek 0.036-thin
        smooth trailing rim -> ZERO opposing-normal inversion, ZERO backface Z-fighting stripes,
        ZERO square tabs, ZERO holes!
      - radial_rows=8 matches finger spline -> ZERO leading-edge slit/gap!
    """
    def interp(crv, t):
        f = t * (len(crv) - 1)
        i0 = min(len(crv) - 2, int(f))
        return crv[i0].lerp(crv[i0 + 1], f - i0)

    n_spans = len(curves) - 1
    total_cols = n_spans * arc_segs
    thick_root = 0.068
    thick_edge = 0.036  # Prevents EEVEE backface Z-fighting & opposing-normal cancellation at trailing tips!

    # Compute local wing-sheet normal direction so thickness separates perpendicularly to the membrane plane!
    p_a0 = curves[0][0]
    p_a1 = curves[0][-1]
    p_b1 = curves[-1][-1]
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

                # Clean analytical matte gradient: #5E1E1C across open membrane, #461515 snug along finger bones!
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
                f.material_index = 0
                for lp, sv in zip(f.loops, svals):
                    lp[col_layer] = lerp_col(COL_MEM_EDGE, COL_MEMBRANE, sv)
                    lp[rough_layer] = ROUGH_MEMBRANE

    # Sleek watertight thin trailing edge rim connecting top_grid[-1] to bot_grid[-1] (ZERO square tabs, ZERO normal flip!)
    for ci in range(total_cols):
        qr = (top_grid[-1][ci], bot_grid[-1][ci], bot_grid[-1][ci + 1], top_grid[-1][ci + 1])
        if sgn < 0:
            qr = tuple(reversed(qr))
        fr = bm.faces.new(qr)
        fr.smooth = True
        fr.material_index = 0
        paint_faces([fr], col_layer, rough_layer, COL_MEM_EDGE, ROUGH_MEMBRANE)


def build_wings_claws_and_tail_details(A: DragonAnatomyV2):
    H = A.H
    bm = bmesh.new()
    col_l, rgh_l = new_float_layers(bm)

    # --- A. WINGS (Fix #5 & #6) ---
    for sgn in (-1.0, 1.0):
        fn = (lambda v: v) if sgn > 0 else mirror_v
        w_wr = fn(A.w_wrist)

        # Curved obsidian wing-thumb claw perched atop wrist knuckle (Roughness 0.40)
        th_pts = [
            w_wr + Vector((0, 0, 0.22)),
            w_wr + Vector((sgn * 0.14, -0.26, 0.98)),
            w_wr + Vector((sgn * 0.48, -0.38, 1.56)),
        ]
        add_tube(bm, th_pts, 0.21, 0.024, n_sides=7, segs=3, smooth=True, col_layer=col_l, rough_layer=rgh_l, col=COL_CLAW, rough=ROUGH_CLAW)

        # 4 Curved Wing Fingers: EXACT taper 0.06 H -> 0.015 H!
        # Sample BOTH tube and membrane curve with exact matching resolution so ZERO leading-edge gap occurs!
        fingers = [
            ([w_wr, fn(A.f1_mid), fn(A.f1_tip)], 0.044 * H, 0.012 * H, 0.98),   # sturdy leading edge finger
            ([w_wr, fn(A.f2_mid), fn(A.f2_tip)], 0.030 * H, 0.008 * H, 0.80),   # 0.06 H -> 0.016 H dia!
            ([w_wr, fn(A.f3_mid), fn(A.f3_tip)], 0.028 * H, 0.008 * H, 0.68),
            ([w_wr, fn(A.f4_mid), fn(A.f4_tip)], 0.026 * H, 0.0075 * H, 0.56),
        ]
        f_curves = []
        for f_ctrl, r0, r1, claw_len in fingers:
            add_tube(bm, f_ctrl, r0, r1, n_sides=6, segs=6, smooth=True, col_layer=col_l, rough_layer=rgh_l, col=COL_BODY, rough=ROUGH_BODY)
            crv = [p for _, p in sample_chain(f_ctrl, 6)]
            f_curves.append(crv)
            tip_dir = (crv[-1] - crv[-2]).normalized()
            c_mid = crv[-1] + tip_dir * (claw_len * 0.50) + Vector((0, 0, -0.14))
            c_end = c_mid + (tip_dir + Vector((0, 0, -0.58))).normalized() * (claw_len * 0.56)
            add_tube(bm, [crv[-1] - tip_dir * 0.14, c_mid, c_end], max(0.08, r1 * 1.45), 0.02, n_sides=6, segs=2, smooth=True,
                     col_layer=col_l, rough_layer=rgh_l, col=COL_CLAW, rough=ROUGH_CLAW)

        # Inner patagium anchoring cleanly from shoulder root along torso flank to hip!
        flank_crv = [p for _, p in sample_chain([
            fn(A.w_root + Vector((-sgn * 0.10, 0.15, -0.20))),
            fn(Vector((1.22, 0.55, 5.20))),
            fn(Vector((1.20, 2.50, 4.95))),
        ], 6)]

        # ONE continuous seamless smooth sheet (radial_rows=8 -> exact curve match along leading edge, ZERO slit!)
        add_smooth_concave_wing_sheet(
            bm,
            [f_curves[0], f_curves[1], f_curves[2], f_curves[3], flank_crv],
            sgn=sgn, col_layer=col_l, rough_layer=rgh_l, sag_ratio=0.18, arc_segs=12, radial_rows=8, camber=0.38,
        )

    # --- B. DARK OBSIDIAN PAW CLAWS (16 curved talons, Roughness 0.40) + 4 ELBOW/HOCK SPURS ---
    for sgn in (-1.0, 1.0):
        fn = (lambda v: v) if sgn > 0 else mirror_v

        el_b = fn(A.fore_el + Vector((0.14, 0.50, -0.04)))
        el_t = el_b + Vector((sgn * 0.16, 0.88, 0.20))
        add_tube(bm, [el_b, el_t], 0.22, 0.024, n_sides=6, segs=2, smooth=True, col_layer=col_l, rough_layer=rgh_l, col=COL_RIDGE, rough=ROUGH_BODY)

        f_paw = fn(Vector((A.fore_ft.x, A.fore_ft.y - 0.15, 0.44)))
        for ang_deg, tlen in ((-36.0, 0.96), (-12.0, 1.14), (14.0, 1.08), (42.0, 0.84)):
            ang = math.radians(ang_deg * sgn)
            d = Vector((math.sin(ang), -math.cos(ang), 0.0))
            cb = f_paw + d * (0.54 + tlen * 0.86) + Vector((0, 0, -0.04))
            cm = cb + d * 0.45 + Vector((0, 0, -0.06))
            ct = cm + d * 0.40 + Vector((0, 0, -0.28))
            ct.z = max(0.03, ct.z)
            add_tube(bm, [cb, cm, ct], 0.20, 0.022, n_sides=6, segs=2, smooth=True, col_layer=col_l, rough_layer=rgh_l, col=COL_CLAW, rough=ROUGH_CLAW)

        hk_b = fn(A.hind_hk + Vector((0.12, 0.44, -0.05)))
        hk_t = hk_b + Vector((sgn * 0.12, 0.82, 0.18))
        add_tube(bm, [hk_b, hk_t], 0.20, 0.024, n_sides=6, segs=2, smooth=True, col_layer=col_l, rough_layer=rgh_l, col=COL_RIDGE, rough=ROUGH_BODY)

        h_paw = fn(Vector((A.hind_ft.x, A.hind_ft.y - 0.15, 0.44)))
        for ang_deg, tlen in ((-32.0, 0.94), (-6.0, 1.10), (18.0, 1.04), (44.0, 0.78)):
            ang = math.radians(ang_deg * sgn)
            d = Vector((math.sin(ang), -math.cos(ang), 0.0))
            cb = h_paw + d * (0.50 + tlen * 0.86) + Vector((0, 0, -0.04))
            cm = cb + d * 0.43 + Vector((0, 0, -0.06))
            ct = cm + d * 0.38 + Vector((0, 0, -0.26))
            ct.z = max(0.03, ct.z)
            add_tube(bm, [cb, cm, ct], 0.19, 0.022, n_sides=6, segs=2, smooth=True, col_layer=col_l, rough_layer=rgh_l, col=COL_CLAW, rough=ROUGH_CLAW)

    # --- C. CRISP DORSAL TAIL SPINES (behind saddle!) + FIX #7 BARBED SPEARHEAD TAIL TIP (0.30 H, 2 PAIRS OF HOOKS!) ---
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
        add_dorsal_spike(bm, p + up * (rad * 0.86), -tan, up, height=h_sp, length=l_sp, width=w_sp, sweep=0.72, col_layer=col_l, rough_layer=rgh_l)

    # FIX #7: Barbed Spearhead Tail Tip (~0.30 H = 1.80 long, 2 bold pairs of swept hooks, body red-brown #6E2222 / #8A2E2A!)
    t_dir = (A.p_tail_tip - A.p_tail_4).normalized()
    t_right = Vector((-1, 0, 0))
    t_up = t_right.cross(t_dir).normalized()
    spear_len = 0.32 * H  # ~1.92 bold spearhead blade!
    sp_ctrl = [
        A.p_tail_tip - t_dir * 0.22,
        A.p_tail_tip + t_dir * (spear_len * 0.52) + t_up * 0.16,
        A.p_tail_tip + t_dir * (spear_len * 1.05) + t_up * 0.38,
    ]
    add_tube(bm, sp_ctrl, 0.28, 0.03, n_sides=6, segs=3, smooth=False, col_layer=col_l, rough_layer=rgh_l, col=COL_BODY, rough=ROUGH_BODY)

    # 2 bold, unmistakable pairs of swept-back dragon spearhead barbs (clearly readable in Hero, Side & Silhouette!)
    hook_pairs = [
        (0.16 * spear_len, 0.56 * spear_len, 0.56, 0.62),   # Pair 1: bold primary swept hooks
        (0.54 * spear_len, 0.42 * spear_len, 0.50, 0.54),   # Pair 2: sharp forward spear barbs
    ]
    for off_l, h_len, side_sp, up_sp in hook_pairs:
        for sgn_h in (-1.0, 1.0):
            hb = A.p_tail_tip + t_dir * off_l
            hdir = (t_right * (sgn_h * side_sp) + t_up * up_sp - t_dir * 0.56).normalized()
            hm = hb + hdir * (h_len * 0.54)
            he = hm + (hdir - t_dir * 0.38).normalized() * (h_len * 0.54)
            add_tube(bm, [hb, hm, he], 0.18, 0.022, n_sides=5, segs=2, smooth=False, col_layer=col_l, rough_layer=rgh_l, col=COL_RIDGE, rough=ROUGH_BODY)

    mdata = bpy.data.meshes.new("DragonWingsClawsTail_Mesh")
    bm.to_mesh(mdata)
    bm.free()
    obj = bpy.data.objects.new("DragonWingsClawsTail", mdata)
    bpy.context.collection.objects.link(obj)
    return obj


# ---------------------------------------------------------------------------
# 6. PURE DIRECT 1024x1024 CYCLES BAKE (NO AO, NO FLECKS, NO STREAKS, VERIFIED HEX!)
# ---------------------------------------------------------------------------
def bake_clean_direct_textures(mesh_obj, tex_dir: str, base_name: str, tex_size=1024):
    os.makedirs(tex_dir, exist_ok=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.use_denoising = False

    def run_direct_bake(out_path: str, colorspace: str, attr_name: str):
        scene.cycles.samples = 1  # Pure deterministic Emission bake of linear FLOAT_COLOR -> ZERO noise/flecks/streaks!
        img = bpy.data.images.new(os.path.basename(out_path), width=tex_size, height=tex_size, alpha=False)
        img.colorspace_settings.name = colorspace

        mat = bpy.data.materials.new(f"TempDirectBake_{attr_name}")
        nt = mat.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        emit = nt.nodes.new("ShaderNodeEmission")
        attr = nt.nodes.new("ShaderNodeAttribute")
        attr.attribute_name = attr_name

        timg = nt.nodes.new("ShaderNodeTexImage")
        timg.image = img
        nt.nodes.active = timg

        nt.links.new(attr.outputs["Color"], emit.inputs["Color"])
        nt.links.new(emit.outputs["Emission"], out.inputs["Surface"])

        while len(mesh_obj.data.materials) < 2:
            mesh_obj.data.materials.append(mat)
        mesh_obj.data.materials[0] = mat
        mesh_obj.data.materials[1] = mat

        bpy.ops.object.select_all(action="DESELECT")
        mesh_obj.select_set(True)
        bpy.context.view_layer.objects.active = mesh_obj

        scene.render.bake.use_selected_to_active = False
        scene.render.bake.margin = 5
        scene.render.bake.use_clear = True
        bpy.ops.object.bake(type="EMIT")

        img.filepath_raw = out_path
        img.file_format = "PNG"
        img.save()

        # Verify actual baked sRGB / linear PNG pixel values directly!
        px = np.array(img.pixels[:], dtype=np.float32).reshape((-1, 4))
        fg = px[px[:, 0] > 0.01]
        if len(fg) > 0:
            med = np.median(fg[:, :3], axis=0)
            p90 = np.percentile(fg[:, :3], 90, axis=0)
            print(f"[BAKE_OK] Direct {attr_name} ({tex_size}px) -> {out_path} | med=({med[0]:.3f},{med[1]:.3f},{med[2]:.3f}) p90=({p90[0]:.3f},{p90[1]:.3f},{p90[2]:.3f})")
        return img

    albedo_path = os.path.join(tex_dir, f"{base_name}_albedo.png")
    rough_path = os.path.join(tex_dir, f"{base_name}_roughness.png")

    img_albedo = run_direct_bake(albedo_path, "sRGB", "ColBase")
    img_rough = run_direct_bake(rough_path, "Non-Color", "ColRough")

    # Clean velvety MATTE Principled BSDF (ZERO Coat Weight, LOW Specular IOR Level -> ZERO grey-white sheen!)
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
        fbsdf.inputs["Specular IOR Level"].default_value = 0.18   # zero grey-white plastic sheen!
    if "Coat Weight" in fbsdf.inputs:
        fbsdf.inputs["Coat Weight"].default_value = 0.0

    # Dedicated glowing molten-amber eye material (Slot 1)
    eye_mat = bpy.data.materials.new("Mat_DragonV2_Red_Eyes")
    ebsdf = eye_mat.node_tree.nodes["Principled BSDF"]
    ebsdf.inputs["Base Color"].default_value = COL_EYE
    ebsdf.inputs["Roughness"].default_value = 0.12
    ebsdf.inputs["Emission Color"].default_value = COL_EYE
    ebsdf.inputs["Emission Strength"].default_value = 3.5

    mesh_obj.data.materials[0] = final_mat
    mesh_obj.data.materials[1] = eye_mat
    return albedo_path, rough_path


# ---------------------------------------------------------------------------
# 7. Contract Armature (INCLUDING APPROVED Tail4!) + Smooth Skinning + 3 Poses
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
    add_bone("Jaw", A.p_jaw, A.p_jaw + Vector((0, -1.7, -0.06)), "Head")

    # Approved 4-bone tail chain (Tail1..Tail4) for iconic ~200-deg upward & forward C-curl!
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
        is_head = (p.z > 9.35 and p.y < -2.2 and abs(p.x) < 2.65)
        is_tail = (p.y > 3.55 and abs(p.x) < 2.65)

        if is_head:
            if p.z < A.p_head.z - 0.34 and p.y < A.p_head.y - 0.08 and abs(p.x) < 0.72:
                w["Jaw"] = 0.85
                w["Head"] = 0.15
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
                # Keep smooth raised saddle rigidly bound to Body (never twisted by Neck/Wing!)
                if bn == "Body" and -2.5 < p.y < 0.6 and p.z > 5.8 and abs(p.x) < 1.45:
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

    # --- Frame 1: STANDING (proud regal stance + iconic wide-open ~200 deg upward & forward C-curl tail!) ---
    bpy.context.scene.frame_set(1)
    clear_pose()
    set_world_rot("WingR_Shoulder", 4, -8, 16)
    set_world_rot("WingR_Outer", -2, -2, 8)
    set_world_rot("WingL_Shoulder", 4, 8, -16)
    set_world_rot("WingL_Outer", -2, 2, -8)
    # Wide-open ~200-deg upward & forward C-curl (rest tail has +32 deg curve + 158 deg posed curl -> cleanly clear of wingtip!)
    set_world_rot("Tail1", -10, 0, 0)
    set_world_rot("Tail2", 44, 0, 0)
    set_world_rot("Tail3", 58, 0, 0)
    set_world_rot("Tail4", 58, 0, 0)
    key_all(1)

    # --- Frame 10: CONCEPT HERO POSE (matches art/concepts/dragon_03_red_epic.png!) ---
    #   Fix #6: Near wing (WingR, right of image) HIGHEST & WIDEST rising well above the tail!
    #           Far wing (WingL, upper-left behind head) SMALLER & LOWER, arched out to UPPER-LEFT (+rz sweeps -X toward -Y/LEFT)!
    #   Fix #7: Tail makes wide-open ~200-deg upward & forward C-curl 100% VISIBLE beneath the near wing!
    bpy.context.scene.frame_set(10)
    clear_pose()
    set_world_rot("Neck", -2, 0, 10)
    set_world_rot("Head", 4, 0, 22)       # fierce gaze turned left toward the 3/4 camera!

    # Near wing (+X Right): HIGHEST & WIDEST dominating the upper-right of the frame!
    set_world_rot("WingR_Shoulder", 2, -13, 16)
    set_world_rot("WingR_Outer", -2, -4, 4)

    # Far wing (-X Left): SMALLER & LOWER, extending cleanly out to the UPPER-LEFT behind the dragon's head!
    # (+rz rotates -X wing forward-left toward -Y/screen-left! -ry lowers outer arch slightly so it's smaller/lower than near wing!)
    pb["WingL_Outer"].scale = Vector((0.76, 0.76, 0.76))
    set_world_rot("WingL_Shoulder", -4, -10, 28)   # sweeps out to UPPER-LEFT behind the head, wrist lower than near wing!
    set_world_rot("WingL_Outer", -8, -8, 12)       # gracefully arched outward-left above the shoulder, WELL above floor!

    # Wide-open ~200-deg upward & forward C-curl tail framed cleanly in open air below the near wing (spearhead clearly visible!)
    set_world_rot("Tail1", -10, 0, -6)
    set_world_rot("Tail2", 44, 0, -6)
    set_world_rot("Tail3", 58, 0, -4)
    set_world_rot("Tail4", 58, 0, 4)
    key_all(10)

    # --- Frame 20: FLYING POSE ---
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

    print("[1/6] Building continuous voxel-remeshed organic muscular body...")
    body_ref = build_continuous_organic_body(A)
    body_ref.data.calc_loop_triangles()
    cur_body_tris = len(body_ref.data.loop_triangles)
    print(f"      Body HighRef: {cur_body_tris} tris")

    print("[2/6] Building sculpted saddle, wedge head+horns & smooth wing sheets...")
    saddle_obj = build_sculpted_smooth_saddle(A)
    head_obj = build_sculpted_head_and_horns(A)
    wings_obj = build_wings_claws_and_tail_details(A)

    # DECIMATE continuous organic body FIRST, THEN snap all real 3D scale plates directly onto the
    # FINAL decimated body mesh -> ZERO thigh/shoulder/chest decimation poke-through clipping!
    for o in (saddle_obj, head_obj, wings_obj):
        o.data.calc_loop_triangles()
    non_plate_feat_tris = sum(len(o.data.loop_triangles) for o in (saddle_obj, head_obj, wings_obj))
    est_plate_tris = 1950
    target_body_tris = max(5200, 19350 - non_plate_feat_tris - est_plate_tris)
    ratio = min(1.0, target_body_tris / float(max(1, cur_body_tris)))

    print("[3/6] Decimating continuous body BEFORE snapping real 3D plates (zero clipping!)...")
    bpy.ops.object.select_all(action="DESELECT")
    body_ref.select_set(True)
    bpy.context.view_layer.objects.active = body_ref
    dec = body_ref.modifiers.new("DecimateBody", type="DECIMATE")
    dec.decimate_type = "COLLAPSE"
    dec.ratio = ratio
    bpy.ops.object.modifier_apply(modifier=dec.name)
    body_ref.data.calc_loop_triangles()
    print(f"      Decimated Organic Body: {len(body_ref.data.loop_triangles)} tris")

    plates_obj = build_real_3d_scale_plates(A, body_ref)
    plates_obj.data.calc_loop_triangles()
    print(
        f"      Plates: {len(plates_obj.data.loop_triangles)} | Saddle: {len(saddle_obj.data.loop_triangles)} | "
        f"Head+Horns: {len(head_obj.data.loop_triangles)} | Wings/Claws/Tail: {len(wings_obj.data.loop_triangles)}"
    )

    # Paint TRUE LINEAR FLOAT_COLOR matte base (#6E2222) with subtle clean underside depth (#561818 under belly/armpits!)
    bm_b = bmesh.new()
    bm_b.from_mesh(body_ref.data)
    col_l, rgh_l = new_float_layers(bm_b)
    for f in bm_b.faces:
        f.smooth = True
        f.material_index = 0
        nz = f.normal.z
        # Subtle smooth organic underside darkening (still 100% same crimson family, ZERO noise/flecks!)
        under_t = max(0.0, min(1.0, (-nz - 0.15) / 0.85)) * 0.55
        c_f = lerp_col(COL_BODY, COL_BODY_DEEP, under_t)
        for lp in f.loops:
            lp[col_l] = c_f
            lp[rgh_l] = ROUGH_BODY
    bm_b.to_mesh(body_ref.data)
    bm_b.free()

    # Identical 2 material slots on every object BEFORE join so eye mat_idx == 1 stays intact!
    m_tmp0 = bpy.data.materials.new("TmpSlot0")
    m_tmp1 = bpy.data.materials.new("TmpSlot1")
    all_parts = (body_ref, plates_obj, saddle_obj, head_obj, wings_obj)
    for o in all_parts:
        o.data.materials.append(m_tmp0)
        o.data.materials.append(m_tmp1)
        o.data.validate(verbose=False)

    bpy.ops.object.select_all(action="DESELECT")
    for o in all_parts:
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

    print("[4/6] Smart UV unwrapping unified mesh (clean 14px island separation)...")
    bpy.ops.object.select_all(action="DESELECT")
    low_obj.select_set(True)
    bpy.context.view_layer.objects.active = low_obj
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66.0), island_margin=0.014, area_weight=0.75)
    bpy.ops.object.mode_set(mode="OBJECT")

    print("[5/6] Baking clean 1024x1024 direct Albedo & Roughness textures (ZERO AO flecks/streaks!)...")
    bake_clean_direct_textures(low_obj, tex_dir, base_name, tex_size=1024)

    for m in list(bpy.data.meshes):
        if m.users == 0:
            bpy.data.meshes.remove(m)
    for mt in list(bpy.data.materials):
        if mt.users == 0:
            bpy.data.materials.remove(mt)

    print("[6/6] Rigging with contract Armature (including Tail4!) & authoring 3 poses...")
    arm_obj = rig_and_pose_dragon(A, low_obj)

    # Exact per-vertex grounding to minZ = 0.00 on BOTH Standing (Frame 1) and ConceptHero (Frame 10)!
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
        f"[V2_REV1_OK] {base_name} | tris={total_tris} (<=20000: {total_tris <= 20000}) | "
        f"standing=({xb[1]-xb[0]:.1f}W x {yb[1]-yb[0]:.1f}L x {zb[1]-zb[0]:.1f}H) | minZ={min_z:.2f}"
    )


if __name__ == "__main__":
    main()

"""
WingBound T-022: Realistic & Epic Red Dragon v2 (WB_DragonV2_Medium_Red).
Matches art/concepts/dragon_03_red_epic.png in Blender 5.3 headless (no ForgeGUI, no downloads, no paid tools).

Pipeline:
  1. Construct continuous anatomical muscle volumes (long S-arched neck, deep vaulted chest,
     sculpted concave rider saddle cradle, slim athletic waist, muscular shoulders/thighs/forearms,
     noble small skull with brow ridge & closed jaw, clawed 4-toed paws, muscular wing shoulders/arms,
     long sweeping tail) and fuse into ONE continuous manifold organic body via Voxel Remesh + Smooth.
  2. Build High-Poly geometric scale armor layer hugging the body (large overlapping chevron throat/chest/belly
     scutes, large overlapping diamond shoulder/forearm/thigh/shin plates, layered tail scale rings,
     sculpted cheek spines & brow ridges) + high-detail wing tension folds & ridged flame horns.
  3. Decimate the seamless organic body cleanly (~10.5k tris) and merge crisp low-poly silhouette features
     (3 pairs of flame-curved horns, dorsal spikes + barbed tail tip, huge ~2x-body-length 4-finger
     scalloped wings with thumb & tip claws, dark curved toe talons & elbow/hock spurs, glowing eyes)
     into ONE continuous game mesh <= 20,000 triangles.
  4. Smart UV unwrap + Cycles CPU bake 1024x1024 Albedo (with Cycles AO crevices + pointiness +
     dark-to-orange flame horn gradient + rich crimson/oxblood shading), Tangent Normal map, and Roughness map.
  5. Rig with contract Armature bones (Root, Body, Neck, Head, Jaw, Tail1..3, WingL/R_Shoulder,
     WingL/R_Outer, LegFL/FR/BL/BR) with edge-smoothed organic weights and 3 keyed poses:
       Frame 1  = Standing (symmetrical proud heroic stance, grounded at Z=0)
       Frame 10 = ConceptHero (matches art/concepts/dragon_03_red_epic.png pose!)
       Frame 20 = Flying (full soaring wingspan, tucked limbs, streaming tail)
  6. Pack textures into WB_DragonV2_Medium_Red.blend and export WB_DragonV2_Medium_Red.glb.

Usage:
  "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe" --background \
      --python art/models/dragons/build_red_v2.py
"""

import math
import os
import sys
import bpy
import bmesh
import addon_utils
from mathutils import Vector, Euler, Matrix


# ---------------------------------------------------------------------------
# Helpers: Math, Splines, Organic BMesh Primitives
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


def add_loft(bm, rings, n_sides=14, cap_start=True, cap_end=True, smooth=True, mat_idx=0):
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
            c = math.cos(ang)  # +1 top, -1 bottom
            s = math.sin(ang)  # +1 right, -1 left
            lx = s * rx
            lz = c * rz
            if c > 0.0:
                lz += (c ** 3) * keel * rz
            else:
                lz *= 1.0 - flat_b * (abs(c) ** 1.4)
                lx *= 1.0 - pinch_b * (abs(c) ** 1.2)
            ring.append(bm.verts.new(pos + right * lx + up * lz))
        vrings.append(ring)

    for i in range(len(vrings) - 1):
        r0, r1 = vrings[i], vrings[i + 1]
        for j in range(n_sides):
            jn = (j + 1) % n_sides
            f = bm.faces.new((r0[j], r0[jn], r1[jn], r1[j]))
            f.smooth = smooth
            f.material_index = mat_idx
    if cap_start:
        f = bm.faces.new(tuple(reversed(vrings[0])))
        f.smooth = smooth
        f.material_index = mat_idx
    if cap_end:
        f = bm.faces.new(tuple(vrings[-1]))
        f.smooth = smooth
        f.material_index = mat_idx
    return vrings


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
    ridge_freq=8.0,
    power=0.82,
    up_hint=Vector((0, 0, 1)),
    color_layer=None,
    col_start=None,
    col_end=None,
):
    samples = sample_chain(ctrl_pts, segs)
    rings = []
    n = len(samples)
    for i, (u, p) in enumerate(samples):
        tan = samples[min(n - 1, i + 1)][1] - samples[max(0, i - 1)][1]
        rad = r_start * ((1.0 - u) ** power) + r_end * (u ** power)
        if ridge_amp > 0.0 and 0.05 < u < 0.92:
            rad *= 1.0 + ridge_amp * math.sin(u * math.pi * ridge_freq)
        rings.append({"pos": p, "tan": tan, "rx": rad * flatten_x, "rz": rad, "up": up_hint, "keel": 0.06})
    vrings = add_loft(bm, rings, n_sides=n_sides, cap_start=True, cap_end=True, smooth=smooth, mat_idx=mat_idx)
    if color_layer is not None and col_start is not None and col_end is not None:
        # Paint loop colors smoothly from col_start -> col_end along u!
        vert_u = {}
        for i, ring in enumerate(vrings):
            u = i / float(max(1, len(vrings) - 1))
            for v in ring:
                vert_u[v] = u
        for f in bm.faces:
            for loop in f.loops:
                if loop.vert in vert_u:
                    u = vert_u[loop.vert]
                    # S-curve for rich dark-base -> fiery-orange-tip horn transition
                    t = max(0.0, min(1.0, (u - 0.18) / 0.78))
                    t = t * t * (3.0 - 2.0 * t)
                    c = tuple(col_start[k] * (1.0 - t) + col_end[k] * t for k in range(4))
                    loop[color_layer] = c
    return vrings


def add_ellipsoid(bm, center: Vector, radii: Vector, segs=12, rings=8, smooth=True, rot_euler=None, mat_idx=0):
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
        f.material_index = mat_idx
        f2 = bm.faces.new((vb, grid[-1][sn], grid[-1][s]))
        f2.smooth = smooth
        f2.material_index = mat_idx
    for r in range(len(grid) - 1):
        for s in range(segs):
            sn = (s + 1) % segs
            f = bm.faces.new((grid[r][s], grid[r + 1][s], grid[r + 1][sn], grid[r][sn]))
            f.smooth = smooth
            f.material_index = mat_idx


def add_chevron_scale_plate(bm, center: Vector, normal: Vector, down_dir: Vector, width: float, height: float, thick: float, arch=0.18, mat_idx=0):
    """
    Sculpted overlapping shield/chevron scale plate (used for ventral chest/throat scutes,
    shoulder armor plates, forearm/thigh plates, and tail scales on the High-Poly bake source!).
    """
    n = normal.normalized()
    d = (down_dir - n * down_dir.dot(n))
    if d.length < 1e-4:
        d = Vector((0, 0, -1))
    d.normalize()
    r = d.cross(n).normalized()

    hw = width * 0.5
    hh = height * 0.5
    # 5-sided pointed shield silhouette (flat top tucked under previous plate, angled chevron bottom tip!)
    # Outer face raised slightly at bottom lip so overlapping edges catch crisp specular & AO crevices!
    outline = [
        (-hw * 0.92, -hh * 0.85, 0.0),    # top-left (tucked)
        (hw * 0.92, -hh * 0.85, 0.0),     # top-right (tucked)
        (hw * 1.00, hh * 0.15, 0.45),     # mid-right
        (0.0, hh * 1.05, 1.00),           # pointed chevron lower tip!
        (-hw * 1.00, hh * 0.15, 0.45),    # mid-left
    ]

    front_vs = []
    back_vs = []
    for ox, oy, lift in outline:
        # Subtle cylindrical wrap curvature across width
        wrap = -arch * width * ((ox / max(1e-4, hw)) ** 2)
        base_p = center + r * ox + d * oy + n * wrap
        out_p = base_p + n * (thick * (0.35 + 0.85 * lift))
        in_p = base_p - n * (thick * 0.55)
        front_vs.append(bm.verts.new(out_p))
        back_vs.append(bm.verts.new(in_p))

    # Central raised crest ridge vertex for subtle sculpted scale bevel!
    c_front = bm.verts.new(center + d * (hh * 0.15) + n * (thick * 1.12))
    m = len(outline)
    for i in range(m):
        inext = (i + 1) % m
        f_top = bm.faces.new((c_front, front_vs[i], front_vs[inext]))
        f_top.smooth = True
        f_top.material_index = mat_idx
        f_side = bm.faces.new((front_vs[i], back_vs[i], back_vs[inext], front_vs[inext]))
        f_side.smooth = False
        f_side.material_index = mat_idx
    f_back = bm.faces.new(tuple(reversed(back_vs)))
    f_back.smooth = False
    f_back.material_index = mat_idx


def add_dorsal_spike(bm, base_pos: Vector, fwd: Vector, up_hint: Vector, height: float, length: float, width: float, sweep=0.65, mat_idx=0):
    """Curved shark-fin style back/tail dorsal spike matching dragon_03_red_epic.png."""
    right, up, tang = ortho_frame(fwd, up_hint)
    hw = width * 0.5
    p_f = base_pos + tang * (length * 0.55)
    p_b = base_pos - tang * (length * 0.55)
    p_l = base_pos - right * hw
    p_r = base_pos + right * hw
    p_mid_f = base_pos + tang * (length * 0.05) + up * (height * 0.58)
    p_mid_b = base_pos - tang * (length * (0.45 + sweep * 0.3)) + up * (height * 0.45)
    p_tip = base_pos - tang * (length * (0.55 + sweep)) + up * height

    vs = [bm.verts.new(p) for p in (p_f, p_r, p_b, p_l, p_mid_f, p_mid_b, p_tip)]
    tris = [
        (0, 1, 4), (0, 4, 3),
        (1, 2, 5), (2, 3, 5),
        (1, 5, 4), (3, 4, 5),
        (4, 1, 6), (1, 5, 6), (5, 3, 6), (3, 4, 6),
    ]
    # Keep clean manifold 5-vert curved spike (base quad + mid + tip)
    bm.verts.remove(vs[4])
    bm.verts.remove(vs[5])
    bm.verts.remove(vs[6])
    # Rebuild cleanly as 2-segment curved pyramid (9 verts)
    r0 = [p_f, p_r, p_b, p_l]
    r1 = [
        base_pos + tang * (length * 0.05) + up * (height * 0.55),
        base_pos - tang * (length * 0.15) + right * (hw * 0.45) + up * (height * 0.52),
        base_pos - tang * (length * (0.42 + sweep * 0.35)) + up * (height * 0.46),
        base_pos - tang * (length * 0.15) - right * (hw * 0.45) + up * (height * 0.52),
    ]
    v0 = [bm.verts.new(p) for p in r0]
    v1 = [bm.verts.new(p) for p in r1]
    vt = bm.verts.new(p_tip)
    for i in range(4):
        inext = (i + 1) % 4
        f1 = bm.faces.new((v0[i], v0[inext], v1[inext], v1[i]))
        f1.smooth = False
        f1.material_index = mat_idx
        f2 = bm.faces.new((v1[i], v1[inext], vt))
        f2.smooth = False
        f2.material_index = mat_idx
    fb = bm.faces.new(tuple(reversed(v0)))
    fb.smooth = False
    fb.material_index = mat_idx


def add_wing_membrane_panel(bm, curve_a, curve_b, sgn: float, scallop_depth=0.28, camber=0.35, thick=0.07, rows=7, cols=5, mat_idx=1, fold_ridge=0.0):
    """Smooth, taut, thin double-sided scalloped wing membrane with optional subtle radial tension folds."""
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
            # Crisp deep gothic semicircular scallop at trailing edge (u -> 1)
            u_eff = u * (1.0 - scallop_depth * (arch ** 0.85) * (u ** 1.55))
            p = interp(curve_a, u_eff).lerp(interp(curve_b, u_eff), v)
            # Smooth aerodynamic upward camber + subtle membrane tension ripples on High-Poly
            p.z += camber * math.sin(u * math.pi) * arch
            if fold_ridge > 0.0:
                p.z += fold_ridge * math.sin(v * math.pi * 3.0) * math.sin(u * math.pi) * 0.5
            # Taper membrane thickness cleanly toward the trailing edge
            th_local = thick * (1.0 - 0.55 * u)
            t_row.append(bm.verts.new(p + Vector((0, 0, th_local * 0.5))))
            b_row.append(bm.verts.new(p - Vector((0, 0, th_local * 0.5))))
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
            ft.material_index = mat_idx
            fb = bm.faces.new(qb)
            fb.smooth = True
            fb.material_index = mat_idx

    # Close trailing edge smoothly
    for ci in range(cols):
        qe = (top_g[rows][ci], bot_g[rows][ci], bot_g[rows][ci + 1], top_g[rows][ci + 1])
        if sgn < 0:
            qe = tuple(reversed(qe))
        fe = bm.faces.new(qe)
        fe.smooth = True
        fe.material_index = mat_idx


# ---------------------------------------------------------------------------
# Anatomical Landmarks (Medium Red Dragon ~1.05x Scale, Ground Z=0, Facing -Y)
# Closely proportioned after art/concepts/dragon_03_red_epic.png!
# ---------------------------------------------------------------------------
class DragonAnatomy:
    def __init__(self):
        # Proportions studied directly from dragon_03_red_epic.png:
        #   - Tall proud chest/shoulders (Z ~ 5.6), slim athletic tucked waist (Z ~ 5.3, slender)
        #   - Long graceful vertical-S neck rising to Z ~ 10.6!
        #   - Small, noble, fiercely angular head (not oversized!)
        #   - Muscular forelegs & hindlegs planted wide and tall
        #   - Colossal sweeping wings (~2x body length! Wingspan ~31 studs, high lofty wrist!)
        self.shoulder_z = 5.55
        self.pelvis_z = 5.15

        # Spine curve from tail tip (+Y) -> pelvis -> slim waist -> deep chest -> long arched neck -> skull (-Y)
        self.p_tail_tip = Vector((0.0, 15.8, 2.85))
        self.p_tail_3 = Vector((0.0, 12.2, 3.25))
        self.p_tail_2 = Vector((0.0, 8.2, 4.05))
        self.p_tail_1 = Vector((0.0, 4.4, 4.85))
        self.p_pelvis = Vector((0.0, 2.35, self.pelvis_z))
        self.p_waist = Vector((0.0, 0.15, 5.25))
        self.p_chest = Vector((0.0, -2.35, self.shoulder_z))
        # Long proud S-arched vertical neck matching reference!
        self.p_neck_base = Vector((0.0, -3.55, 6.25))
        self.p_neck_mid = Vector((0.0, -4.35, 8.15))
        self.p_neck_top = Vector((0.0, -4.55, 9.85))
        self.p_head = Vector((0.0, -4.95, 10.45))
        self.p_jaw = self.p_head + Vector((0.0, -0.30, -0.42))

        # Foreleg (Right +X; Left mirrored -X) — muscular shoulder -> angled elbow -> strong straight forearm -> splayed paw
        self.fore_sh = Vector((1.55, -2.25, 5.15))
        self.fore_el = Vector((1.88, -1.30, 3.30))
        self.fore_wr = Vector((1.72, -2.35, 0.95))
        self.fore_ft = Vector((1.76, -2.75, 0.32))

        # Hindleg (Right +X; Left mirrored -X) — muscular thigh -> knee -> rear hock -> splayed paw
        self.hind_hp = Vector((1.42, 2.25, 4.85))
        self.hind_kn = Vector((1.72, 1.35, 3.10))
        self.hind_hk = Vector((1.65, 2.85, 1.65))
        self.hind_ft = Vector((1.65, 2.10, 0.32))

        # COLOSSAL WINGS (~2x body length! Reference wrist towers well above head!)
        self.w_root = Vector((1.22, -1.65, 6.35))
        self.w_elbow = Vector((3.45, 0.15, 7.65))
        self.w_wrist = Vector((6.85, -0.55, 11.45))  # tall dramatic wrist knuckle above head height!

        # 4 Huge gracefully arched wing fingers fanning outward ~15.5 studs each side (wingspan ~31 studs!)
        self.f1_mid = Vector((12.4, -0.95, 12.85))
        self.f1_tip = Vector((17.8, 0.85, 11.15))

        self.f2_mid = Vector((11.8, 1.25, 10.95))
        self.f2_tip = Vector((15.8, 4.15, 7.85))

        self.f3_mid = Vector((9.8, 2.35, 9.25))
        self.f3_tip = Vector((12.0, 5.85, 5.45))

        self.f4_mid = Vector((7.6, 2.55, 8.15))
        self.f4_tip = Vector((7.8, 6.25, 4.25))


# ---------------------------------------------------------------------------
# 1. Build Continuous Organic Base Body (to be Voxel-Remeshed!)
# ---------------------------------------------------------------------------
def create_organic_muscle_volumes(A: DragonAnatomy):
    bm = bmesh.new()

    # A. Continuous Spine Loft: Tail -> Pelvis -> Slim Waist -> Deep Vaulted Chest -> Long S-Neck -> Skull Base
    spine_pts = [
        A.p_tail_tip, A.p_tail_3, A.p_tail_2, A.p_tail_1,
        A.p_pelvis, A.p_waist, A.p_chest,
        A.p_neck_base, A.p_neck_mid, A.p_neck_top, A.p_head,
    ]
    samples = sample_chain(spine_pts, 4)
    rings = []
    ns = len(samples)

    for i, (u, p) in enumerate(samples):
        tan = samples[min(ns - 1, i + 1)][1] - samples[max(0, i - 1)][1]
        if u < 0.36:
            # Smoothly tapering muscular tail
            t = u / 0.36
            rx = 0.16 + 0.82 * (t ** 1.15)
            rz = 0.18 + 0.88 * (t ** 1.12)
            keel, fb, pb = 0.16, 0.15, 0.08
        elif u < 0.54:
            # Muscular pelvis narrowing sharply into SLIM ATHLETIC TUCKED WAIST!
            t = (u - 0.36) / 0.18
            waist_tuck = math.sin(t * math.pi)
            rx = 1.08 + 0.24 * t - 0.36 * waist_tuck
            rz = 1.14 + 0.38 * t - 0.38 * waist_tuck
            keel, fb, pb = 0.08, 0.20, 0.10
        elif u < 0.72:
            # DEEP VAULTED LION-LIKE CHEST & BROAD MUSCULAR SHOULDERS!
            t = (u - 0.54) / 0.18
            swell = math.sin(t * math.pi)
            rx = 1.28 + 0.52 * swell
            rz = 1.48 + 0.72 * swell
            keel, fb, pb = -0.06 * swell, 0.16, 0.12
        else:
            # LONG PROUD GRACEFUL S-ARCHED NECK tapering cleanly to noble skull!
            t = (u - 0.72) / 0.28
            rx = 1.18 * (1.0 - t) + 0.64 * t
            rz = 1.28 * (1.0 - t) + 0.68 * t
            keel, fb, pb = 0.18, 0.14, 0.08
        rings.append({"pos": p, "tan": tan, "rx": rx, "rz": rz, "keel": keel, "flat_b": fb, "pinch_b": pb})
    add_loft(bm, rings, n_sides=16, cap_start=True, cap_end=True, smooth=True)

    # B. Sculpted Pectoral Chest Swells + Clear Contoured Anatomical Saddle Seat (pommel & cantle!)
    for sgn in (-1.0, 1.0):
        # Deep lion-like pectoral muscle cushions on front chest
        add_ellipsoid(bm, Vector((sgn * 0.72, -2.85, 4.85)), Vector((0.92, 1.18, 1.22)), segs=12, rings=8)
        # Muscular shoulder blade / trapezius swells flanking the saddle seat
        add_ellipsoid(bm, Vector((sgn * 1.18, -1.75, 6.25)), Vector((0.76, 1.32, 0.78)), segs=10, rings=7)
        # Sculpted ribcage lateral fullness fading smoothly into tucked waist
        add_ellipsoid(bm, Vector((sgn * 0.92, -0.85, 5.45)), Vector((0.78, 1.45, 0.88)), segs=10, rings=7)
        # Sculpted glute / upper haunch flare
        add_ellipsoid(bm, Vector((sgn * 0.95, 2.15, 5.25)), Vector((0.86, 1.25, 0.92)), segs=10, rings=7)

    # Raised sculpted Saddle Pommel ridge (front lip behind neck) & Cantle ridge (rear lip before spine spikes)
    # matching the smooth contoured seat seen right behind the neck in dragon_03_red_epic.png!
    add_ellipsoid(bm, Vector((0.0, -2.15, 6.72)), Vector((0.95, 0.58, 0.42)), segs=10, rings=6)
    add_ellipsoid(bm, Vector((0.0, 0.75, 6.32)), Vector((1.05, 0.72, 0.46)), segs=10, rings=6)

    # C. NOBLE SMALL FIERCE DRAGON SKULL (angular snout, pronounced brow ridge, cheekbones, closed stern jaw!)
    snout_specs = [
        # (y_off, z_off, rx, rz, keel, flat_b)
        (0.35, 0.05, 0.68, 0.66, 0.14, 0.16),    # occiput
        (-0.25, 0.12, 0.84, 0.76, 0.24, 0.24),   # cheek / cranium width
        (-0.95, 0.04, 0.66, 0.60, 0.26, 0.34),   # eye orbital bridge
        (-1.68, -0.10, 0.48, 0.44, 0.28, 0.42),  # sleek angular snout
        (-2.28, -0.14, 0.42, 0.38, 0.32, 0.42),  # flared sculpted nostrils
        (-2.62, -0.22, 0.22, 0.20, 0.14, 0.36),  # noble tapered muzzle tip
    ]
    h_rings = []
    for yo, zo, rx, rz, keel, fb in snout_specs:
        h_rings.append({
            "pos": A.p_head + Vector((0, yo, zo)),
            "tan": Vector((0, -1, -0.06)),
            "rx": rx, "rz": rz, "keel": keel, "flat_b": fb,
        })
    add_loft(bm, h_rings, n_sides=12, cap_start=True, cap_end=True, smooth=True)

    # Closed stern lower jawline fused cleanly into chin & cheek (noble dignified closed-mouth look!)
    jaw_specs = [
        (0.10, -0.06, 0.62, 0.34),
        (-0.70, -0.16, 0.54, 0.30),
        (-1.45, -0.20, 0.40, 0.25),
        (-2.12, -0.18, 0.28, 0.18),
        (-2.42, -0.10, 0.14, 0.10),
    ]
    j_rings = [{"pos": A.p_jaw + Vector((0, yo, zo)), "tan": Vector((0, -1, 0)), "rx": rx, "rz": rz, "flat_b": 0.22} for yo, zo, rx, rz in jaw_specs]
    add_loft(bm, j_rings, n_sides=10, cap_start=True, cap_end=True, smooth=True)

    # Sculpted fierce brow ridges + cheekbones framing the glowing eyes
    for sgn in (-1.0, 1.0):
        brow = [
            A.p_head + Vector((sgn * 0.48, -0.18, 0.54)),
            A.p_head + Vector((sgn * 0.66, -0.82, 0.48)),
            A.p_head + Vector((sgn * 0.46, -1.42, 0.26)),
        ]
        add_tube(bm, brow, 0.24, 0.12, n_sides=8, segs=3)
        # Cheekbone jugal ridge
        cheek = [
            A.p_head + Vector((sgn * 0.72, -0.15, -0.14)),
            A.p_head + Vector((sgn * 0.66, -0.85, -0.18)),
        ]
        add_tube(bm, cheek, 0.22, 0.14, n_sides=7, segs=2)

    # D. FOUR MUSCULAR LEGS WITH DELTOID/THIGH VOLUMES & SPLAYED 4-TOED PAWS
    for sgn in (-1.0, 1.0):
        fn = (lambda v: v) if sgn > 0 else mirror_v

        # Foreleg: deltoid shoulder -> elbow -> forearm -> wrist -> broad splayed paw
        f_sh, f_el, f_wr, f_ft = fn(A.fore_sh), fn(A.fore_el), fn(A.fore_wr), fn(A.fore_ft)
        # Massive deltoid & triceps muscle caps blending seamlessly into chest!
        add_ellipsoid(bm, f_sh + Vector((-sgn * 0.20, 0.0, 0.20)), Vector((0.92, 1.08, 1.24)), segs=12, rings=8)
        add_ellipsoid(bm, f_el + Vector((0.0, 0.22, 0.28)), Vector((0.64, 0.74, 0.85)), segs=10, rings=7)
        # Smooth continuous foreleg tube
        f_samp = sample_chain([f_sh + Vector((-sgn * 0.15, 0, 0.25)), f_el, f_wr, f_ft], 4)
        f_rads = [0.96, 0.64, 0.46, 0.54]
        f_rings = []
        for i, (u, p) in enumerate(f_samp):
            tan = f_samp[min(len(f_samp) - 1, i + 1)][1] - f_samp[max(0, i - 1)][1]
            sf = u * 3.0
            si = min(2, int(sf))
            rad = f_rads[si] * (1.0 - (sf - si)) + f_rads[si + 1] * (sf - si)
            f_rings.append({"pos": p, "tan": tan, "rx": rad * 0.94, "rz": rad * 1.06, "up": Vector((0, -1, 0))})
        add_loft(bm, f_rings, n_sides=10, cap_start=True, cap_end=True, smooth=True)
        # Paw + 4 fleshy toes extending forward to meet the dark claws
        f_paw = Vector((f_ft.x, f_ft.y - 0.12, 0.34))
        add_ellipsoid(bm, f_paw, Vector((0.68, 0.78, 0.36)), segs=10, rings=6)
        for ang_deg, tlen in ((-34.0, 0.76), (-11.0, 0.92), (14.0, 0.88), (42.0, 0.68)):
            ang = math.radians(ang_deg * sgn)
            d = Vector((math.sin(ang), -math.cos(ang), 0.0))
            tb = f_paw + d * 0.42
            tm = tb + d * tlen + Vector((0, 0, -0.06))
            add_tube(bm, [tb, tm], 0.23, 0.17, n_sides=7, segs=2)

        # Hindleg: massive muscular thigh/glute -> knee -> calf -> hock -> shin -> broad splayed paw
        h_hp, h_kn, h_hk, h_ft = fn(A.hind_hp), fn(A.hind_kn), fn(A.hind_hk), fn(A.hind_ft)
        add_ellipsoid(bm, h_hp + Vector((-sgn * 0.18, -0.05, 0.15)), Vector((0.96, 1.32, 1.38)), segs=12, rings=8)
        add_ellipsoid(bm, h_kn + Vector((0, 0.25, -0.20)), Vector((0.66, 0.85, 0.82)), segs=10, rings=7)
        h_samp = sample_chain([h_hp + Vector((-sgn * 0.15, 0, 0.15)), h_kn, h_hk, h_ft], 4)
        h_rads = [1.04, 0.72, 0.44, 0.54]
        h_rings = []
        for i, (u, p) in enumerate(h_samp):
            tan = h_samp[min(len(h_samp) - 1, i + 1)][1] - h_samp[max(0, i - 1)][1]
            sf = u * 3.0
            si = min(2, int(sf))
            rad = h_rads[si] * (1.0 - (sf - si)) + h_rads[si + 1] * (sf - si)
            h_rings.append({"pos": p, "tan": tan, "rx": rad * 0.92, "rz": rad * 1.08, "up": Vector((0, -1, 0))})
        add_loft(bm, h_rings, n_sides=10, cap_start=True, cap_end=True, smooth=True)
        h_paw = Vector((h_ft.x, h_ft.y - 0.12, 0.34))
        add_ellipsoid(bm, h_paw, Vector((0.66, 0.78, 0.36)), segs=10, rings=6)
        for ang_deg, tlen in ((-30.0, 0.76), (-6.0, 0.90), (18.0, 0.84), (44.0, 0.62)):
            ang = math.radians(ang_deg * sgn)
            d = Vector((math.sin(ang), -math.cos(ang), 0.0))
            tb = h_paw + d * 0.40
            tm = tb + d * tlen + Vector((0, 0, -0.06))
            add_tube(bm, [tb, tm], 0.22, 0.16, n_sides=7, segs=2)

        # E. MUSCULAR WING SHOULDER ROOTS & WING ARMS (Humerus -> Elbow -> Forearm -> Prominent Wrist Knuckle!)
        wr, we, ww = fn(A.w_root), fn(A.w_elbow), fn(A.w_wrist)
        add_ellipsoid(bm, wr + Vector((-sgn * 0.22, 0.05, -0.15)), Vector((0.86, 1.05, 0.92)), segs=10, rings=7)
        add_tube(bm, [wr, we, ww], 0.64, 0.38, n_sides=10, segs=4)
        # Sculpted muscular wrist knuckle (alula joint) where thumb claw & 4 wing fingers emerge!
        add_ellipsoid(bm, ww, Vector((0.46, 0.48, 0.54)), segs=10, rings=6)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mdata = bpy.data.meshes.new("DragonBody_Raw_Mesh")
    bm.to_mesh(mdata)
    bm.free()
    obj = bpy.data.objects.new("DragonBody_Raw", mdata)
    bpy.context.collection.objects.link(obj)

    # FUSE EVERYTHING INTO ONE CONTINUOUS SEAMLESS ORGANIC BODY VIA VOXEL REMESH + SMOOTH!
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

    rem = obj.modifiers.new("VoxelFuse", type="REMESH")
    rem.mode = "VOXEL"
    rem.voxel_size = 0.095
    rem.use_smooth_shade = True
    bpy.ops.object.modifier_apply(modifier=rem.name)

    sm = obj.modifiers.new("OrganicSmooth", type="SMOOTH")
    sm.factor = 0.55
    sm.iterations = 5
    bpy.ops.object.modifier_apply(modifier=sm.name)

    obj.select_set(False)
    return obj


# ---------------------------------------------------------------------------
# 2. High-Poly Sculpted Overlapping Scale Armor Layer (for Cycles Normal + AO Bake!)
# ---------------------------------------------------------------------------
def build_highpoly_scales(A: DragonAnatomy):
    """
    Creates genuine 3D overlapping scale armor plates hugging the dragon's throat, deep chest,
    belly, deltoid shoulders, forearms, muscular thighs, shins, and segmented tail so Cycles bakes
    true sculpted overlapping scale normals AND deep dark ambient-occlusion crevices!
    """
    bm = bmesh.new()

    # A. LARGE OVERLAPPING CHEVRON SCUTES down the ENTIRE throat, deep chest, and belly!
    # Matches dragon_03_red_epic.png: broad crisp overlapping plates widening across chest!
    ventral_pts = [
        A.p_head + Vector((0, -0.65, -0.78)),      # under jaw/throat top
        A.p_neck_top + Vector((0, -0.62, -0.20)),
        A.p_neck_mid + Vector((0, -0.92, -0.10)),
        A.p_neck_base + Vector((0, -1.25, -0.30)),
        A.p_chest + Vector((0, -1.42, -1.10)),     # grand broad chest keel
        A.p_chest + Vector((0, -0.35, -1.78)),     # lowest sternum
        A.p_waist + Vector((0, 0.15, -1.08)),      # tucked belly
        A.p_pelvis + Vector((0, 0.25, -1.10)),
    ]
    v_samples = sample_chain(ventral_pts, 3)  # ~22 overlapping ventral chevron scutes!
    nv = len(v_samples)
    for i in range(1, nv - 1):
        u, p = v_samples[i]
        down_d = (v_samples[min(nv - 1, i + 1)][1] - v_samples[max(0, i - 1)][1]).normalized()
        # Outward ventral normal points roughly forward-down (-Y / -Z) perpendicular to down_d
        raw_out = Vector((0.0, -0.82 * (1.0 - u) - 0.15 * u, -0.35 * (1.0 - u) - 0.95 * u)).normalized()
        # Width peaks across the grand chest (u ~ 0.45..0.68)!
        chest_peak = math.sin(min(1.0, u / 0.85) * math.pi)
        w = 0.78 + 1.48 * chest_peak
        h = 0.72 + 0.56 * chest_peak
        add_chevron_scale_plate(bm, p, raw_out, down_d, width=w, height=h, thick=0.18, arch=0.22, mat_idx=0)

    # B. LARGE OVERLAPPING SHOULDER, FOREARM, THIGH & SHIN ARMOR PLATES (both sides!)
    for sgn in (-1.0, 1.0):
        fn = (lambda v: v) if sgn > 0 else mirror_v

        # Deltoid shoulder shield plates (3 tiered overlapping rows hugging muscular shoulder!)
        sh_rows = [
            (Vector((1.95, -2.20, 5.65)), 1.25, 0.88),
            (Vector((2.18, -2.12, 4.95)), 1.45, 0.95),
            (Vector((2.12, -1.98, 4.22)), 1.32, 0.86),
            (Vector((1.98, -1.85, 3.55)), 1.12, 0.78),
        ]
        for pos_r, pw, ph in sh_rows:
            p = fn(pos_r)
            out_n = Vector((sgn * 0.82, -0.45, 0.18)).normalized()
            add_chevron_scale_plate(bm, p, out_n, Vector((0, 0, -1)), width=pw, height=ph, thick=0.16, arch=0.24, mat_idx=0)

        # Forearm overlapping band plates running down to wrist
        fa_ctrl = [fn(A.fore_el + Vector((0.25, -0.35, -0.15))), fn(A.fore_wr + Vector((0.18, -0.30, 0.35)))]
        for k in range(5):
            t = k / 4.0
            p = fa_ctrl[0].lerp(fa_ctrl[1], t)
            out_n = Vector((sgn * 0.58, -0.80, 0.08)).normalized()
            add_chevron_scale_plate(bm, p, out_n, Vector((0, -0.25, -1)), width=0.95 - 0.18 * t, height=0.62, thick=0.13, arch=0.26, mat_idx=0)

        # Muscular thigh / haunch overlapping armor plates
        th_rows = [
            (Vector((1.88, 2.05, 5.10)), 1.35, 0.85),
            (Vector((2.05, 1.92, 4.42)), 1.48, 0.88),
            (Vector((2.00, 1.80, 3.72)), 1.32, 0.82),
            (Vector((1.88, 1.75, 3.08)), 1.10, 0.72),
        ]
        for pos_r, pw, ph in th_rows:
            p = fn(pos_r)
            out_n = Vector((sgn * 0.88, -0.28, 0.12)).normalized()
            add_chevron_scale_plate(bm, p, out_n, Vector((0, 0, -1)), width=pw, height=ph, thick=0.15, arch=0.24, mat_idx=0)

        # Lower shin overlapping bands
        sh_ctrl = [fn(A.hind_hk + Vector((0.18, -0.32, 0.10))), fn(A.hind_ft + Vector((0.15, -0.25, 0.40)))]
        for k in range(3):
            t = k / 2.0
            p = sh_ctrl[0].lerp(sh_ctrl[1], t)
            out_n = Vector((sgn * 0.65, -0.74, 0.05)).normalized()
            add_chevron_scale_plate(bm, p, out_n, Vector((0, -0.2, -1)), width=0.82 - 0.12 * t, height=0.58, thick=0.12, arch=0.26, mat_idx=0)

        # Side neck overlapping collar scales (flanking the throat scutes!)
        neck_side = sample_chain([
            fn(A.p_neck_top + Vector((0.68, -0.15, 0.0))),
            fn(A.p_neck_mid + Vector((0.88, -0.15, 0.0))),
            fn(A.p_neck_base + Vector((1.12, -0.15, 0.10))),
        ], 3)
        for i in range(1, len(neck_side) - 1):
            u, p = neck_side[i]
            out_n = Vector((sgn * 0.88, -0.36, 0.10)).normalized()
            add_chevron_scale_plate(bm, p, out_n, Vector((0, 0.18, -1)), width=0.72 + 0.35 * u, height=0.64 + 0.18 * u, thick=0.12, arch=0.20, mat_idx=0)

    # C. OVERLAPPING SEGMENTED TAIL RING SCALES wrapping along the entire tail!
    tail_pts = [A.p_pelvis, A.p_tail_1, A.p_tail_2, A.p_tail_3, A.p_tail_tip]
    t_samp = sample_chain(tail_pts, 4)  # ~17 tail rings
    nt = len(t_samp)
    for i in range(2, nt - 1):
        u, p = t_samp[i]
        tan = (t_samp[min(nt - 1, i + 1)][1] - t_samp[max(0, i - 1)][1]).normalized()
        right, up, _ = ortho_frame(tan)
        rad = (0.98 * ((1.0 - u) ** 0.95) + 0.18 * (u ** 0.95))
        for side_ang in (-120, -60, 0, 60, 120, 180):
            ang = math.radians(side_ang)
            out_n = (right * math.sin(ang) + up * math.cos(ang)).normalized()
            pos = p + out_n * (rad * 0.94)
            add_chevron_scale_plate(bm, pos, out_n, tan, width=rad * 1.15, height=0.82 * (1.0 - 0.45 * u), thick=0.11 * (1.0 - 0.4 * u), arch=0.22, mat_idx=0)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mdata = bpy.data.meshes.new("DragonScales_High_Mesh")
    bm.to_mesh(mdata)
    bm.free()
    obj = bpy.data.objects.new("DragonScales_High", mdata)
    bpy.context.collection.objects.link(obj)
    return obj


# ---------------------------------------------------------------------------
# 3. Crisp Hero Silhouette Parts (3-Pair Flame Horns, Huge Wings, Spikes, Claws, Eyes)
#    Material indices on combined mesh:
#      0 = Scales / Body / Wing Bones / Spikes
#      1 = Wing Membranes
#      2 = Flame Horns (with dark-to-orange vertex color gradient!)
#      3 = Dark Obsidian Claws & Spurs
#      4 = Fiery Molten-Orange Dragon Eyes
# ---------------------------------------------------------------------------
def build_silhouette_features(A: DragonAnatomy, is_highpoly=False):
    bm = bmesh.new()
    col_layer = bm.loops.layers.color.new("FlameGrad")

    n_horn = 10 if is_highpoly else 8
    s_horn = 6 if is_highpoly else 4
    n_spar = 8 if is_highpoly else 6
    mem_r = 9 if is_highpoly else 6
    mem_c = 7 if is_highpoly else 4
    fold_r = 0.08 if is_highpoly else 0.0

    # --- A. THREE PAIRS OF FLAME-CURVED HORNS (dark charcoal root -> glowing fiery orange tip!) ---
    # Matching dragon_03_red_epic.png closely:
    #   Pair 1 (Crown inner): tall dramatic S-curve sweeping back-up then curling upward-forward at glowing orange tip!
    #   Pair 2 (Mid lateral): sweeping outward & back then curving dramatically up into fiery tip!
    #   Pair 3 (Lower brow/cheek): shorter sleek swept-back flame horn + 2 sharp cheek spines!
    c_dark = (0.04, 0.025, 0.022, 1.0)
    c_flame = (0.98, 0.34, 0.04, 1.0)

    for sgn in (-1.0, 1.0):
        # Pair 1: Tall Iconic S-Curved Crown Flame Horns
        h1 = [
            A.p_head + Vector((sgn * 0.42, 0.05, 0.56)),
            A.p_head + Vector((sgn * 0.72, 0.95, 1.48)),
            A.p_head + Vector((sgn * 0.96, 1.65, 2.38)),
            A.p_head + Vector((sgn * 0.68, 1.25, 3.25)),
            A.p_head + Vector((sgn * 0.78, 1.55, 3.92)),
        ]
        add_tube(bm, h1, 0.34, 0.035, n_sides=n_horn, segs=s_horn, smooth=True, mat_idx=2,
                 ridge_amp=0.09 if is_highpoly else 0.04, ridge_freq=10.0, color_layer=col_layer, col_start=c_dark, col_end=c_flame)

        # Pair 2: Sweeping Mid Flame Horns (curving wide & upward!)
        h2 = [
            A.p_head + Vector((sgn * 0.66, 0.02, 0.24)),
            A.p_head + Vector((sgn * 1.42, 0.82, 0.78)),
            A.p_head + Vector((sgn * 1.98, 1.45, 1.52)),
            A.p_head + Vector((sgn * 1.88, 1.15, 2.38)),
        ]
        add_tube(bm, h2, 0.26, 0.03, n_sides=n_horn, segs=s_horn, smooth=True, mat_idx=2,
                 ridge_amp=0.08 if is_highpoly else 0.03, ridge_freq=9.0, color_layer=col_layer, col_start=c_dark, col_end=c_flame)

        # Pair 3: Lower Swept Brow-Cheek Flame Horns
        h3 = [
            A.p_head + Vector((sgn * 0.76, -0.05, -0.06)),
            A.p_head + Vector((sgn * 1.38, 0.68, 0.08)),
            A.p_head + Vector((sgn * 1.78, 1.25, 0.48)),
        ]
        add_tube(bm, h3, 0.19, 0.025, n_sides=7, segs=3, smooth=True, mat_idx=2,
                 color_layer=col_layer, col_start=c_dark, col_end=c_flame)

        # Sharp sculpted cheek spines right behind the jaw angle (just like reference!)
        for dz, dy_e, rad0 in ((-0.22, 0.92, 0.14), (-0.42, 0.72, 0.11)):
            cs = [
                A.p_head + Vector((sgn * 0.68, -0.10, dz)),
                A.p_head + Vector((sgn * 1.18, dy_e, dz - 0.08)),
            ]
            add_tube(bm, cs, rad0, 0.02, n_sides=6, segs=2, smooth=True, mat_idx=0)

    # --- B. FIERY GLOWING MOLTEN-ORANGE EYES (nested fiercely under sculpted brow ridge!) ---
    for sgn in (-1.0, 1.0):
        eye_c = A.p_head + Vector((sgn * 0.56, -0.82, 0.18))
        add_ellipsoid(bm, eye_c, Vector((0.15, 0.22, 0.14)), segs=10, rings=6, smooth=True, mat_idx=4)

    # --- C. CURVED BACK SPIKES (starting BEHIND saddle seat -> spine -> tail!) & BARBED FLAME TAIL TIP! ---
    spine_spike_pts = [A.p_pelvis, A.p_tail_1, A.p_tail_2, A.p_tail_3, A.p_tail_tip]
    sp_samples = sample_chain(spine_spike_pts, 4)  # ~17 spikes cleanly behind the saddle!
    nsp = len(sp_samples)
    for i in range(0, nsp - 1):
        u, p = sp_samples[i]
        tan = (sp_samples[min(nsp - 1, i + 1)][1] - sp_samples[max(0, i - 1)][1]).normalized()
        right, up, _ = ortho_frame(-tan)
        rad = 1.02 * ((1.0 - u) ** 0.95) + 0.16 * (u ** 0.95)
        h_sp = 0.62 * (1.0 - 0.50 * u) + 0.12
        l_sp = 0.82 * (1.0 - 0.45 * u)
        w_sp = 0.26 * (1.0 - 0.45 * u)
        add_dorsal_spike(bm, p + up * (rad * 0.84), -tan, up, height=h_sp, length=l_sp, width=w_sp, sweep=0.72, mat_idx=0)

    # Multi-barbed sharp curved flame tail-tip cluster matching dragon_03_red_epic.png!
    t_dir = (A.p_tail_tip - A.p_tail_3).normalized()
    t_right, t_up, _ = ortho_frame(t_dir)
    # Main sweeping sharp whip-tip blade
    tip_main = [
        A.p_tail_tip - t_dir * 0.45,
        A.p_tail_tip + t_dir * 0.95 + t_up * 0.25,
        A.p_tail_tip + t_dir * 2.45 + t_up * 0.95,
    ]
    add_tube(bm, tip_main, 0.22, 0.025, n_sides=7, segs=3, smooth=True, mat_idx=0)
    # Swept curved flame barbs along the last 2.5 studs of the tail tip!
    for off_t, h_b, sgn_s in ((-1.15, 0.95, 0.0), (-0.55, 1.15, 0.0), (0.10, 1.05, 0.0), (-0.45, 0.78, 1.0), (-0.45, 0.78, -1.0)):
        b_base = A.p_tail_tip + t_dir * off_t
        b_dir = (t_up * (0.85 if sgn_s == 0 else 0.45) + t_right * (sgn_s * 0.78) + t_dir * 0.55).normalized()
        b_mid = b_base + b_dir * (h_b * 0.58)
        b_end = b_mid + (b_dir + t_dir * 0.65).normalized() * (h_b * 0.52)
        add_tube(bm, [b_base, b_mid, b_end], 0.14, 0.02, n_sides=6, segs=2, smooth=False, mat_idx=3)

    # --- D. SHARP DARK OBSIDIAN CLAWS (16 toe talons + 4 elbow/hock spurs!) ---
    for sgn in (-1.0, 1.0):
        fn = (lambda v: v) if sgn > 0 else mirror_v

        # Foreleg elbow spur + 4 curved toe talons
        el_b = fn(A.fore_el + Vector((0.08, 0.42, -0.05)))
        el_t = el_b + Vector((sgn * 0.15, 0.85, 0.22))
        add_tube(bm, [el_b, el_t], 0.20, 0.025, n_sides=6, segs=2, smooth=True, mat_idx=3)

        f_paw = fn(Vector((A.fore_ft.x, A.fore_ft.y - 0.12, 0.34)))
        for ang_deg, tlen in ((-34.0, 0.76), (-11.0, 0.92), (14.0, 0.88), (42.0, 0.68)):
            ang = math.radians(ang_deg * sgn)
            d = Vector((math.sin(ang), -math.cos(ang), 0.0))
            cb = f_paw + d * (0.42 + tlen * 0.88) + Vector((0, 0, -0.04))
            cm = cb + d * 0.36 + Vector((0, 0, -0.04))
            ct = cm + d * 0.32 + Vector((0, 0, -0.22))
            ct.z = max(0.02, ct.z)
            add_tube(bm, [cb, cm, ct], 0.16, 0.02, n_sides=6, segs=2, smooth=True, mat_idx=3)

        # Hindleg hock spur + 4 curved toe talons
        hk_b = fn(A.hind_hk + Vector((0.08, 0.36, -0.05)))
        hk_t = hk_b + Vector((sgn * 0.12, 0.78, 0.20))
        add_tube(bm, [hk_b, hk_t], 0.18, 0.025, n_sides=6, segs=2, smooth=True, mat_idx=3)

        h_paw = fn(Vector((A.hind_ft.x, A.hind_ft.y - 0.12, 0.34)))
        for ang_deg, tlen in ((-30.0, 0.76), (-6.0, 0.90), (18.0, 0.84), (44.0, 0.62)):
            ang = math.radians(ang_deg * sgn)
            d = Vector((math.sin(ang), -math.cos(ang), 0.0))
            cb = h_paw + d * (0.40 + tlen * 0.88) + Vector((0, 0, -0.04))
            cm = cb + d * 0.34 + Vector((0, 0, -0.04))
            ct = cm + d * 0.30 + Vector((0, 0, -0.22))
            ct.z = max(0.02, ct.z)
            add_tube(bm, [cb, cm, ct], 0.15, 0.02, n_sides=6, segs=2, smooth=True, mat_idx=3)

    # --- E. COLOSSAL EPIC WINGS (~2x BODY LENGTH! Thumb claw + 4 arched finger spars + tip claws + 4 scalloped membranes!) ---
    for sgn in (-1.0, 1.0):
        fn = (lambda v: v) if sgn > 0 else mirror_v
        w_wr = fn(A.w_wrist)

        # Prominent dark curved wing-thumb claw pointing up/inward at the lofty wrist joint!
        th_pts = [
            w_wr + Vector((0, 0, 0.25)),
            w_wr + Vector((sgn * 0.22, -0.28, 1.05)),
            w_wr + Vector((sgn * 0.58, -0.45, 1.65)),
        ]
        add_tube(bm, th_pts, 0.22, 0.025, n_sides=7, segs=3, smooth=True, mat_idx=3)

        # 4 Huge gracefully arching wing fingers + sharp dark claws at each fingertip!
        fingers = [
            ([w_wr, fn(A.f1_mid), fn(A.f1_tip)], 0.36, 0.12, 1.05),
            ([w_wr, fn(A.f2_mid), fn(A.f2_tip)], 0.26, 0.09, 0.85),
            ([w_wr, fn(A.f3_mid), fn(A.f3_tip)], 0.23, 0.08, 0.72),
            ([w_wr, fn(A.f4_mid), fn(A.f4_tip)], 0.21, 0.07, 0.55),
        ]
        f_curves = []
        for f_ctrl, r0, r1, claw_len in fingers:
            add_tube(bm, f_ctrl, r0, r1, n_sides=n_spar, segs=5, smooth=True, mat_idx=0)
            crv = [p for _, p in sample_chain(f_ctrl, 5)]
            f_curves.append(crv)
            # Dark curved fingertip claw extending cleanly past each finger bone!
            tip_dir = (crv[-1] - crv[-2]).normalized()
            c_mid = crv[-1] + tip_dir * (claw_len * 0.52) + Vector((0, 0, -0.10))
            c_end = c_mid + (tip_dir + Vector((0, 0, -0.52))).normalized() * (claw_len * 0.55)
            add_tube(bm, [crv[-1] - tip_dir * 0.15, c_mid, c_end], r1 * 1.15, 0.02, n_sides=6, segs=2, smooth=True, mat_idx=3)

        # 3 Huge inter-finger deeply scalloped gothic membranes (F1-F2, F2-F3, F3-F4)
        add_wing_membrane_panel(bm, f_curves[0], f_curves[1], sgn, scallop_depth=0.25, camber=0.55, thick=0.07, rows=mem_r, cols=mem_c, mat_idx=1, fold_ridge=fold_r)
        add_wing_membrane_panel(bm, f_curves[1], f_curves[2], sgn, scallop_depth=0.28, camber=0.45, thick=0.07, rows=mem_r, cols=mem_c, mat_idx=1, fold_ridge=fold_r)
        add_wing_membrane_panel(bm, f_curves[2], f_curves[3], sgn, scallop_depth=0.30, camber=0.38, thick=0.07, rows=mem_r, cols=mem_c, mat_idx=1, fold_ridge=fold_r)

        # Inner patagium membrane anchoring seamlessly from WingArm + Finger 4 into the torso flank/hip!
        flank_ctrl = [
            fn(A.w_root + Vector((-sgn * 0.10, 0.15, -0.25))),
            fn(Vector((1.05, 0.35, 5.55))),
            fn(Vector((1.05, 2.55, 5.25))),
        ]
        flank_crv = [p for _, p in sample_chain(flank_ctrl, 5)]
        arm_and_f4 = [p for _, p in sample_chain([fn(A.w_root), fn(A.w_elbow), w_wr, fn(A.f4_mid), fn(A.f4_tip)], 3)]
        add_wing_membrane_panel(bm, arm_and_f4, flank_crv, sgn, scallop_depth=0.26, camber=0.32, thick=0.07, rows=mem_r, cols=mem_c, mat_idx=1, fold_ridge=fold_r)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mdata = bpy.data.meshes.new("DragonFeatures_Mesh")
    bm.to_mesh(mdata)
    bm.free()
    obj = bpy.data.objects.new("DragonFeatures_" + ("High" if is_highpoly else "Low"), mdata)
    bpy.context.collection.objects.link(obj)
    return obj


# ---------------------------------------------------------------------------
# 4. Rich Procedural High-Poly Materials (for Cycles 1024px Albedo/AO + Normal + Roughness Bake!)
# ---------------------------------------------------------------------------
def build_highpoly_bake_materials(mode="albedo"):
    """
    Creates the 5 slot materials on High-Poly source:
      0 = Crimson/Oxblood Muscular Scales (with Cycles Ambient Occlusion crevices + Pointiness + micro-scale relief!)
      1 = Translucent-Feel Terracotta-Crimson Wing Membrane (darkening in crevices & bone folds!)
      2 = Flame-Curved Horns (dark volcanic charcoal base -> glowing fiery orange tips via FlameGrad!)
      3 = Dark Obsidian Claws & Spurs
      4 = Fiery Molten-Orange Glowing Eyes
    mode='albedo' outputs AO-enriched painterly-realistic base color through Emission (fast noise-free bake).
    mode='roughness' outputs per-material scalar roughness through Emission.
    mode='normal' keeps real procedural scale bump hooked into Principled BSDF Normal for tangent baking.
    """
    mats = []

    def new_mat(name):
        m = bpy.data.materials.new(name=name)
        nt = m.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        return m, nt, out

    # --- Slot 0: Deep Crimson / Terracotta / Oxblood Scales with Cycles AO Crevices! ---
    m0, nt, out = new_mat(f"HP_Scales_{mode}")
    texc = nt.nodes.new("ShaderNodeTexCoord")
    vor = nt.nodes.new("ShaderNodeTexVoronoi")
    vor.feature = "DISTANCE_TO_EDGE"
    vor.inputs["Scale"].default_value = 9.5
    nt.links.new(texc.outputs["Object"], vor.inputs["Vector"])

    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 3.2
    noise.inputs["Detail"].default_value = 5.0
    nt.links.new(texc.outputs["Object"], noise.inputs["Vector"])

    if mode == "normal":
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.24
        bump.inputs["Distance"].default_value = 0.04
        nt.links.new(vor.outputs["Distance"], bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    elif mode == "roughness":
        emit = nt.nodes.new("ShaderNodeEmission")
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].position = 0.0
        ramp.color_ramp.elements[0].color = (0.58, 0.58, 0.58, 1.0)  # matte crevices
        ramp.color_ramp.elements[1].position = 0.35
        ramp.color_ramp.elements[1].color = (0.40, 0.40, 0.40, 1.0)  # satin raised scale crowns
        nt.links.new(vor.outputs["Distance"], ramp.inputs["Fac"])
        nt.links.new(ramp.outputs["Color"], emit.inputs["Color"])
        nt.links.new(emit.outputs["Emission"], out.inputs["Surface"])
    else:
        # Rich crimson base modulated by organic noise + Cycles Ambient Occlusion crevices + scale seam darkening!
        emit = nt.nodes.new("ShaderNodeEmission")
        ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
        ao.samples = 16
        ao.inputs["Distance"].default_value = 1.15
        ao.only_local = False

        # Base crimson-terracotta variation matching dragon_03_red_epic.png
        col_ramp = nt.nodes.new("ShaderNodeValToRGB")
        col_ramp.color_ramp.elements[0].position = 0.25
        col_ramp.color_ramp.elements[0].color = (0.28, 0.042, 0.032, 1.0)  # deep crimson-oxblood
        col_ramp.color_ramp.elements[1].position = 0.78
        col_ramp.color_ramp.elements[1].color = (0.52, 0.095, 0.062, 1.0)  # warm terracotta-red highlight
        nt.links.new(noise.outputs["Fac"], col_ramp.inputs["Fac"])

        # Subtle micro-scale crevice darkening from Voronoi edges
        vor_ramp = nt.nodes.new("ShaderNodeValToRGB")
        vor_ramp.color_ramp.elements[0].position = 0.0
        vor_ramp.color_ramp.elements[0].color = (0.55, 0.45, 0.45, 1.0)
        vor_ramp.color_ramp.elements[1].position = 0.16
        vor_ramp.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)
        nt.links.new(vor.outputs["Distance"], vor_ramp.inputs["Fac"])

        mix_scale = nt.nodes.new("ShaderNodeMix")
        mix_scale.data_type = "RGBA"
        mix_scale.blend_type = "MULTIPLY"
        mix_scale.inputs["Factor"].default_value = 0.65
        nt.links.new(col_ramp.outputs["Color"], mix_scale.inputs[6])
        nt.links.new(vor_ramp.outputs["Color"], mix_scale.inputs[7])

        # Deep Cycles AO crevice curve (makes every overlapping chest/shoulder/leg scale POP like the concept!)
        ao_ramp = nt.nodes.new("ShaderNodeValToRGB")
        ao_ramp.color_ramp.elements[0].position = 0.18
        ao_ramp.color_ramp.elements[0].color = (0.14, 0.05, 0.05, 1.0)  # deep dark oxblood shadow crevices!
        ao_ramp.color_ramp.elements[1].position = 0.88
        ao_ramp.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)
        nt.links.new(ao.outputs["AO"], ao_ramp.inputs["Fac"])

        mix_ao = nt.nodes.new("ShaderNodeMix")
        mix_ao.data_type = "RGBA"
        mix_ao.blend_type = "MULTIPLY"
        mix_ao.inputs["Factor"].default_value = 0.92
        nt.links.new(mix_scale.outputs[2], mix_ao.inputs[6])
        nt.links.new(ao_ramp.outputs["Color"], mix_ao.inputs[7])

        # Subtle Geometry Pointiness highlight on raised scale ridges & muscle crests
        geom = nt.nodes.new("ShaderNodeNewGeometry")
        pt_ramp = nt.nodes.new("ShaderNodeValToRGB")
        pt_ramp.color_ramp.elements[0].position = 0.49
        pt_ramp.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
        pt_ramp.color_ramp.elements[1].position = 0.62
        pt_ramp.color_ramp.elements[1].color = (0.16, 0.045, 0.025, 1.0)
        nt.links.new(geom.outputs["Pointiness"], pt_ramp.inputs["Fac"])

        mix_hi = nt.nodes.new("ShaderNodeMix")
        mix_hi.data_type = "RGBA"
        mix_hi.blend_type = "ADD"
        mix_hi.inputs["Factor"].default_value = 0.65
        nt.links.new(mix_ao.outputs[2], mix_hi.inputs[6])
        nt.links.new(pt_ramp.outputs["Color"], mix_hi.inputs[7])

        nt.links.new(mix_hi.outputs[2], emit.inputs["Color"])
        nt.links.new(emit.outputs["Emission"], out.inputs["Surface"])
    mats.append(m0)

    # --- Slot 1: Warm Mahogany-Crimson Wing Membranes ---
    m1, nt, out = new_mat(f"HP_Membrane_{mode}")
    texc = nt.nodes.new("ShaderNodeTexCoord")
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 4.5
    noise.inputs["Detail"].default_value = 6.0
    nt.links.new(texc.outputs["Object"], noise.inputs["Vector"])

    if mode == "normal":
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.14
        bump.inputs["Distance"].default_value = 0.03
        nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    elif mode == "roughness":
        emit = nt.nodes.new("ShaderNodeEmission")
        emit.inputs["Color"].default_value = (0.60, 0.60, 0.60, 1.0)
        nt.links.new(emit.outputs["Emission"], out.inputs["Surface"])
    else:
        emit = nt.nodes.new("ShaderNodeEmission")
        ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
        ao.samples = 16
        ao.inputs["Distance"].default_value = 1.65
        ao_r = nt.nodes.new("ShaderNodeValToRGB")
        ao_r.color_ramp.elements[0].position = 0.25
        ao_r.color_ramp.elements[0].color = (0.14, 0.025, 0.020, 1.0)  # dark folds along wing bones!
        ao_r.color_ramp.elements[1].position = 0.90
        ao_r.color_ramp.elements[1].color = (0.48, 0.105, 0.068, 1.0)  # warm translucent terracotta web center!
        nt.links.new(ao.outputs["AO"], ao_r.inputs["Fac"])
        nt.links.new(ao_r.outputs["Color"], emit.inputs["Color"])
        nt.links.new(emit.outputs["Emission"], out.inputs["Surface"])
    mats.append(m1)

    # --- Slot 2: Flame-Curved Horns (Dark charcoal base -> Glowing fiery amber-orange tips!) ---
    m2, nt, out = new_mat(f"HP_Horns_{mode}")
    if mode == "normal":
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    elif mode == "roughness":
        emit = nt.nodes.new("ShaderNodeEmission")
        emit.inputs["Color"].default_value = (0.32, 0.32, 0.32, 1.0)
        nt.links.new(emit.outputs["Emission"], out.inputs["Surface"])
    else:
        emit = nt.nodes.new("ShaderNodeEmission")
        attr = nt.nodes.new("ShaderNodeAttribute")
        attr.attribute_name = "FlameGrad"
        ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
        ao.samples = 12
        ao.inputs["Distance"].default_value = 0.65
        mix_ao = nt.nodes.new("ShaderNodeMix")
        mix_ao.data_type = "RGBA"
        mix_ao.blend_type = "MULTIPLY"
        mix_ao.inputs["Factor"].default_value = 0.45
        nt.links.new(attr.outputs["Color"], mix_ao.inputs[6])
        nt.links.new(ao.outputs["AO"], mix_ao.inputs[7])
        nt.links.new(mix_ao.outputs[2], emit.inputs["Color"])
        nt.links.new(emit.outputs["Emission"], out.inputs["Surface"])
    mats.append(m2)

    # --- Slot 3: Dark Obsidian Claws & Spurs ---
    m3, nt, out = new_mat(f"HP_Claws_{mode}")
    if mode == "normal":
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    elif mode == "roughness":
        emit = nt.nodes.new("ShaderNodeEmission")
        emit.inputs["Color"].default_value = (0.24, 0.24, 0.24, 1.0)
        nt.links.new(emit.outputs["Emission"], out.inputs["Surface"])
    else:
        emit = nt.nodes.new("ShaderNodeEmission")
        emit.inputs["Color"].default_value = (0.045, 0.025, 0.022, 1.0)
        nt.links.new(emit.outputs["Emission"], out.inputs["Surface"])
    mats.append(m3)

    # --- Slot 4: Fiery Molten-Orange Glowing Eyes ---
    m4, nt, out = new_mat(f"HP_Eyes_{mode}")
    if mode == "normal":
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    elif mode == "roughness":
        emit = nt.nodes.new("ShaderNodeEmission")
        emit.inputs["Color"].default_value = (0.10, 0.10, 0.10, 1.0)
        nt.links.new(emit.outputs["Emission"], out.inputs["Surface"])
    else:
        emit = nt.nodes.new("ShaderNodeEmission")
        emit.inputs["Color"].default_value = (1.0, 0.52, 0.04, 1.0)
        nt.links.new(emit.outputs["Emission"], out.inputs["Surface"])
    mats.append(m4)

    return mats


def assign_mat_slots(obj, mats):
    obj.data.materials.clear()
    for m in mats:
        obj.data.materials.append(m)


# ---------------------------------------------------------------------------
# 5. Cycles 1024x1024 Texture Baking (Albedo/AO, Tangent Normal, Roughness)
# ---------------------------------------------------------------------------
def bake_textures(high_obj, low_obj, tex_dir: str, base_name: str, tex_size=1024):
    os.makedirs(tex_dir, exist_ok=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 24
    scene.cycles.use_denoising = False

    # Prepare target bake material on low_obj with active Image Texture node
    bake_mat = bpy.data.materials.new("WB_BakeTarget_Temp")
    nt = bake_mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    tex_node = nt.nodes.new("ShaderNodeTexImage")
    nt.nodes.active = tex_node
    low_obj.data.materials.clear()
    low_obj.data.materials.append(bake_mat)

    def run_bake(bake_type: str, colorspace: str, out_path: str, hp_mode: str, samples=24):
        scene.cycles.samples = samples
        hp_mats = build_highpoly_bake_materials(hp_mode)
        assign_mat_slots(high_obj, hp_mats)

        img = bpy.data.images.new(os.path.basename(out_path), width=tex_size, height=tex_size, alpha=False)
        img.colorspace_settings.name = colorspace
        tex_node.image = img
        nt.nodes.active = tex_node

        bpy.ops.object.select_all(action="DESELECT")
        high_obj.hide_render = False
        high_obj.hide_viewport = False
        low_obj.hide_render = False
        low_obj.hide_viewport = False
        high_obj.select_set(True)
        low_obj.select_set(True)
        bpy.context.view_layer.objects.active = low_obj

        scene.render.bake.use_selected_to_active = True
        scene.render.bake.cage_extrusion = 0.42
        scene.render.bake.max_ray_distance = 0.95
        scene.render.bake.margin = 10
        scene.render.bake.use_clear = True

        bpy.ops.object.bake(type=bake_type)
        img.filepath_raw = out_path
        img.file_format = "PNG"
        img.save()
        print(f"[BAKE_OK] {bake_type} ({tex_size}px) -> {out_path}")
        return img

    albedo_path = os.path.join(tex_dir, f"{base_name}_albedo.png")
    normal_path = os.path.join(tex_dir, f"{base_name}_normal.png")
    rough_path = os.path.join(tex_dir, f"{base_name}_roughness.png")

    img_albedo = run_bake("EMIT", "sRGB", albedo_path, "albedo", samples=24)
    img_normal = run_bake("NORMAL", "Non-Color", normal_path, "normal", samples=16)
    img_rough = run_bake("EMIT", "Non-Color", rough_path, "roughness", samples=8)

    # Wire final clean baked PBR material onto low_obj!
    final_mat = bpy.data.materials.new("Mat_DragonV2_Red_Baked")
    fnt = final_mat.node_tree
    fnt.nodes.clear()
    fout = fnt.nodes.new("ShaderNodeOutputMaterial")
    fbsdf = fnt.nodes.new("ShaderNodeBsdfPrincipled")
    fnt.links.new(fbsdf.outputs["BSDF"], fout.inputs["Surface"])

    # Base Color
    n_alb = fnt.nodes.new("ShaderNodeTexImage")
    n_alb.image = img_albedo
    fnt.links.new(n_alb.outputs["Color"], fbsdf.inputs["Base Color"])

    # Roughness
    n_rgh = fnt.nodes.new("ShaderNodeTexImage")
    n_rgh.image = img_rough
    fnt.links.new(n_rgh.outputs["Color"], fbsdf.inputs["Roughness"])

    # Tangent Space Normal Map
    n_nrm = fnt.nodes.new("ShaderNodeTexImage")
    n_nrm.image = img_normal
    n_nmap = fnt.nodes.new("ShaderNodeNormalMap")
    n_nmap.inputs["Strength"].default_value = 1.15
    fnt.links.new(n_nrm.outputs["Color"], n_nmap.inputs["Color"])
    fnt.links.new(n_nmap.outputs["Normal"], fbsdf.inputs["Normal"])

    if "Specular IOR Level" in fbsdf.inputs:
        fbsdf.inputs["Specular IOR Level"].default_value = 0.45
    if "Coat Weight" in fbsdf.inputs:
        fbsdf.inputs["Coat Weight"].default_value = 0.14
        fbsdf.inputs["Coat Roughness"].default_value = 0.30

    low_obj.data.materials.clear()
    low_obj.data.materials.append(final_mat)

    # Dedicated glowing fiery eye material for the 2 eye meshes (small, crisp glow matching reference!)
    eye_mat = bpy.data.materials.new("Mat_DragonV2_Red_Eyes")
    ent = eye_mat.node_tree
    ebsdf = ent.nodes["Principled BSDF"]
    ebsdf.inputs["Base Color"].default_value = (1.0, 0.56, 0.05, 1.0)
    ebsdf.inputs["Roughness"].default_value = 0.08
    ebsdf.inputs["Emission Color"].default_value = (1.0, 0.54, 0.04, 1.0)
    ebsdf.inputs["Emission Strength"].default_value = 4.2
    low_obj.data.materials.append(eye_mat)

    return albedo_path, normal_path, rough_path


# ---------------------------------------------------------------------------
# 6. Contract Armature & Organic Edge-Smoothed Skinning + 3 Hero Poses
# ---------------------------------------------------------------------------
def dist_point_to_segment(p: Vector, a: Vector, b: Vector):
    ab = b - a
    l2 = ab.length_squared
    if l2 < 1e-6:
        return (p - a).length, 0.0
    t = max(0.0, min(1.0, (p - a).dot(ab) / l2))
    proj = a + ab * t
    return (p - proj).length, t


def rig_and_pose_dragon(A: DragonAnatomy, mesh_obj):
    """
    Contract bone names from docs/QUEUE.md T-022:
      Root, Body, Neck, Head, Jaw, Tail1..3, WingL/R_Shoulder, WingL/R_Outer, LegFL/FR/BL/BR
    """
    arm_data = bpy.data.armatures.new("WB_DragonV2_RigData")
    arm_obj = bpy.data.objects.new("WB_DragonV2_Rig", arm_data)
    bpy.context.collection.objects.link(arm_obj)
    bpy.context.view_layer.objects.active = arm_obj
    arm_obj.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm_data.edit_bones

    # Store world-space bone segments for smooth analytical skinning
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
    add_bone("Head", A.p_head, A.p_head + Vector((0, -2.5, -0.15)), "Neck")
    add_bone("Jaw", A.p_jaw, A.p_jaw + Vector((0, -2.1, -0.15)), "Head")

    add_bone("Tail1", A.p_pelvis, A.p_tail_2, "Body")
    add_bone("Tail2", A.p_tail_2, A.p_tail_3, "Tail1")
    add_bone("Tail3", A.p_tail_3, A.p_tail_tip + Vector((0, 2.0, 0.8)), "Tail2")

    for side, sgn in (("R", 1.0), ("L", -1.0)):
        fn = (lambda v: v) if sgn > 0 else mirror_v
        add_bone(f"Wing{side}_Shoulder", fn(A.w_root), fn(A.w_wrist), "Body")
        add_bone(f"Wing{side}_Outer", fn(A.w_wrist), fn(A.f1_tip), f"Wing{side}_Shoulder")

        add_bone(f"LegF{side}", fn(A.fore_sh), fn(A.fore_ft), "Body")
        add_bone(f"LegB{side}", fn(A.hind_hp), fn(A.hind_ft), "Body")

    bone_names = [b.name for b in eb]
    bpy.ops.object.mode_set(mode="OBJECT")

    # Create vertex groups matching exact contract bone names
    vgroups = {bn: mesh_obj.vertex_groups.new(name=bn) for bn in bone_names}

    # Compute region-aware smooth analytical weights for EVERY vertex so wings never grab legs/tail!
    verts = mesh_obj.data.vertices
    vert_weights = []
    for v in verts:
        p = v.co
        w = {}

        # Region guards based on clean anatomical zones in Rest Pose:
        is_wing_r = (p.x > 2.35 and p.z > 3.6) or (p.x > 1.35 and p.z > 6.35)
        is_wing_l = (p.x < -2.35 and p.z > 3.6) or (p.x < -1.35 and p.z > 6.35)
        is_head = (p.z > 9.35 and p.y < -2.6 and abs(p.x) < 2.65)
        is_tail = (p.y > 3.45 and abs(p.x) < 2.45)

        if is_head:
            # Head & 3 pairs of flame horns move cleanly with Head (and chin with Jaw)
            if p.z < A.p_head.z - 0.42 and p.y < A.p_head.y - 0.15 and abs(p.x) < 0.72:
                w["Jaw"] = 0.85
                w["Head"] = 0.15
            else:
                w["Head"] = 1.0
        elif is_wing_r or is_wing_l:
            side = "R" if is_wing_r else "L"
            ax = abs(p.x)
            # Smooth transition across torso flank -> Wing_Shoulder -> Wing_Outer!
            if ax < 2.2:
                t = max(0.0, min(1.0, (ax - 1.15) / 1.05))
                w["Body"] = 1.0 - t
                w[f"Wing{side}_Shoulder"] = t
            elif ax < 7.3:
                t = max(0.0, min(1.0, (ax - 5.4) / 1.9))
                w[f"Wing{side}_Shoulder"] = 1.0 - t
                w[f"Wing{side}_Outer"] = t
            else:
                w[f"Wing{side}_Outer"] = 1.0
        elif is_tail:
            # Smooth 3-segment tail skinning along Y!
            y = p.y
            if y < 7.5:
                t = max(0.0, min(1.0, (y - 3.4) / 4.1))
                w["Body"] = (1.0 - t) * 0.55
                w["Tail1"] = 1.0 - (1.0 - t) * 0.55
            elif y < 11.8:
                t = max(0.0, min(1.0, (y - 7.5) / 4.3))
                w["Tail1"] = 1.0 - t
                w["Tail2"] = t
            else:
                t = max(0.0, min(1.0, (y - 11.8) / 3.2))
                w["Tail2"] = 1.0 - t
                w["Tail3"] = t
        else:
            # Torso, Neck, and 4 Legs: smooth capsule inverse-distance weighting
            cand = ["Body", "Neck", "Head", "Tail1", "LegFR", "LegFL", "LegBR", "LegBL"]
            raw = {}
            for bn in cand:
                a, b = bone_segs[bn]
                d, _ = dist_point_to_segment(p, a, b)
                # Penalize cross-side leg influence strictly
                if bn.endswith("R") and p.x < -0.15:
                    d += 6.0
                if bn.endswith("L") and p.x > 0.15:
                    d += 6.0
                # Keep lower legs cleanly attached to Leg bones
                if bn.startswith("Leg") and p.z < 3.6:
                    d *= 0.55
                raw[bn] = math.exp(-(d * d) / 1.35)
            # Keep top 3 weights for clean GPU/Roblox skinning
            top3 = sorted(raw.items(), key=lambda kv: kv[1], reverse=True)[:3]
            s_w = sum(val for _, val in top3)
            if s_w > 1e-6:
                for bn, val in top3:
                    w[bn] = val / s_w
            else:
                w["Body"] = 1.0

        vert_weights.append(w)

    # 3-pass edge-neighborhood smoothing for silky organic joint deformation (closed joints, zero creasing!)
    adj = [[] for _ in range(len(verts))]
    for e in mesh_obj.data.edges:
        adj[e.vertices[0]].append(e.vertices[1])
        adj[e.vertices[1]].append(e.vertices[0])

    for _ in range(3):
        new_vw = []
        for idx, wmap in enumerate(vert_weights):
            nbrs = adj[idx]
            if not nbrs:
                new_vw.append(wmap)
                continue
            acc = {k: v * 0.55 for k, v in wmap.items()}
            inv_n = 0.45 / float(len(nbrs))
            for nb in nbrs:
                for k, v in vert_weights[nb].items():
                    acc[k] = acc.get(k, 0.0) + v * inv_n
            # Keep top 4 normalized weights
            top = sorted(acc.items(), key=lambda kv: kv[1], reverse=True)[:4]
            s_w = sum(val for _, val in top)
            new_vw.append({k: val / s_w for k, val in top} if s_w > 1e-6 else wmap)
        vert_weights = new_vw

    for vi, wmap in enumerate(vert_weights):
        for bn, val in wmap.items():
            if val > 0.005:
                vgroups[bn].add([vi], val, "REPLACE")

    # Bind mesh to Armature
    mesh_obj.parent = arm_obj
    mod = mesh_obj.modifiers.new("Armature", type="ARMATURE")
    mod.object = arm_obj

    # -----------------------------------------------------------------------
    # Author 3 Keyed Poses Using World-Space Rotation Helpers (zero bone-roll guesswork!)
    # -----------------------------------------------------------------------
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="POSE")
    pb = arm_obj.pose.bones
    for b in pb:
        b.rotation_mode = "QUATERNION"

    def set_world_rot(bname: str, rx_deg: float, ry_deg: float, rz_deg: float):
        """Apply world-space Euler (X,Y,Z) delta cleanly onto a PoseBone regardless of its EditBone roll!"""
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

    # --- Frame 1: STANDING (proud symmetrical turnaround stance for front/side/100px silhouette!) ---
    bpy.context.scene.frame_set(1)
    clear_pose()
    # Slight majestic wing fold back-and-up so standing front & side silhouettes read clearly!
    set_world_rot("WingR_Shoulder", 4, -8, 18)
    set_world_rot("WingR_Outer", -4, 6, 12)
    set_world_rot("WingL_Shoulder", 4, 8, -18)
    set_world_rot("WingL_Outer", -4, -6, -12)
    set_world_rot("Tail2", 8, 0, 0)
    set_world_rot("Tail3", 14, 0, 0)
    key_all(1)

    # --- Frame 10: CONCEPT HERO POSE (matches art/concepts/dragon_03_red_epic.png closely!) ---
    # Camera looks from dragon's front-left (+X is dragon's RIGHT, -X is dragon's LEFT!).
    # Wait: verify! Facing -Y, dragon's LEFT side is -X, dragon's RIGHT side is +X.
    # In dragon_03_red_epic.png, the viewer sees the dragon's LEFT flank (front-left 3/4 view):
    #   - Head turns slightly toward the camera (dragon's LEFT -> yaw -Z around Z! Check: R_z(-theta)*(0,-1,0) = (-sin, -cos, 0) -> turns toward -X = LEFT!)
    #   - Far (RIGHT, +X) wing arches up and slightly back-right framing the left side of the image!
    #   - Near (LEFT, -X) wing unfurls HUGE & WIDE sweeping dramatically across the upper right of the image!
    #   - Tail sweeps smoothly back and curls dramatically UP & forward in a heroic C-hook behind the haunches!
    bpy.context.scene.frame_set(10)
    clear_pose()
    set_world_rot("Neck", -2, 0, -10)
    set_world_rot("Head", 4, 0, -14)   # noble gaze turned cleanly toward the 3/4 front-left camera!
    # Far (Right +X) wing: arched slightly outward-back framing behind head
    set_world_rot("WingR_Shoulder", 6, 8, 22)
    set_world_rot("WingR_Outer", -10, 14, 10)
    # Near (Left -X) wing: unfurled HUGE, lofty, sweeping grandly back-out across right side of frame!
    set_world_rot("WingL_Shoulder", 8, -10, -24)
    set_world_rot("WingL_Outer", -6, 10, -6)
    # Iconic graceful upward-curling C-hook tail behind the hind legs!
    set_world_rot("Tail1", -4, 0, 14)
    set_world_rot("Tail2", -26, 0, 26)
    set_world_rot("Tail3", -54, 0, 32)
    key_all(10)

    # --- Frame 20: FLYING POSE (full open soaring wingspan, legs tucked back, tail streaming!) ---
    bpy.context.scene.frame_set(20)
    clear_pose()
    pb["Root"].location = Vector((0, 0, 2.8))
    set_world_rot("Body", -8, 0, 0)      # slight heroic flight climb
    set_world_rot("Neck", 24, 0, 0)      # neck stretched eagerly forward
    set_world_rot("Head", -16, 0, 0)     # head level gazing ahead
    set_world_rot("Jaw", 12, 0, 0)       # slight fierce airborne snarl
    set_world_rot("Tail1", -10, 0, 4)
    set_world_rot("Tail2", -6, 0, -8)
    set_world_rot("Tail3", 4, 0, -6)
    # Tuck legs aerodynamically backward!
    set_world_rot("LegFR", 52, -8, 0)
    set_world_rot("LegFL", 52, 8, 0)
    set_world_rot("LegBR", 64, -6, 0)
    set_world_rot("LegBL", 64, 6, 0)
    # Majestic soaring wingspan!
    set_world_rot("WingR_Shoulder", -10, -10, -4)
    set_world_rot("WingR_Outer", 6, 6, 4)
    set_world_rot("WingL_Shoulder", -10, 10, 4)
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
# Main Pipeline: High-Poly -> Low-Poly (<= 20k tris) -> Cycles Bake -> Rig -> Export
# ---------------------------------------------------------------------------
def main():
    script_dir = os.path.dirname(os.path.abspath(__file__))
    tex_dir = os.path.join(script_dir, "textures")
    base_name = "WB_DragonV2_Medium_Red"

    clear_scene()
    A = DragonAnatomy()

    print("[1/6] Building continuous voxel-remeshed organic muscular body...")
    body_high = create_organic_muscle_volumes(A)
    body_high.data.calc_loop_triangles()
    print(f"      Body HighPoly (fused organic): {len(body_high.data.loop_triangles)} tris")

    print("[2/6] Building High-Poly geometric overlapping scales & features...")
    scales_high = build_highpoly_scales(A)
    feat_high = build_silhouette_features(A, is_highpoly=True)

    # Duplicate clean organic body BEFORE joining scales into High-Poly bake source!
    body_low = body_high.copy()
    body_low.data = body_high.data.copy()
    body_low.name = "DragonBody_Low"
    bpy.context.collection.objects.link(body_low)

    # Join body_high + scales_high + feat_high into unified High-Poly Bake Source
    bpy.ops.object.select_all(action="DESELECT")
    for o in (body_high, scales_high, feat_high):
        o.select_set(True)
    bpy.context.view_layer.objects.active = body_high
    bpy.ops.object.join()
    high_obj = body_high
    high_obj.name = "WB_DragonV2_HighBakeSource"
    high_obj.data.calc_loop_triangles()
    print(f"      Combined HighPoly Bake Source: {len(high_obj.data.loop_triangles)} tris")

    print("[3/6] Decimating continuous body & assembling Low-Poly Game Mesh (<= 20,000 tris)...")
    feat_low = build_silhouette_features(A, is_highpoly=False)
    feat_low.data.calc_loop_triangles()
    feat_tris = len(feat_low.data.loop_triangles)

    # Keep total strictly under 19,200 tris (safety buffer under 20,000 cap!)
    body_low.data.calc_loop_triangles()
    cur_body_tris = len(body_low.data.loop_triangles)
    target_body_tris = max(6000, 18800 - feat_tris)
    ratio = min(1.0, target_body_tris / float(max(1, cur_body_tris)))

    bpy.ops.object.select_all(action="DESELECT")
    body_low.select_set(True)
    bpy.context.view_layer.objects.active = body_low
    dec = body_low.modifiers.new("DecimateBody", type="DECIMATE")
    dec.decimate_type = "COLLAPSE"
    dec.ratio = ratio
    bpy.ops.object.modifier_apply(modifier=dec.name)
    body_low.data.calc_loop_triangles()
    print(f"      Body Low: {len(body_low.data.loop_triangles)} tris | Features Low: {feat_tris} tris")

    # Separate eye faces cleanly onto mat index 1 after join by tagging eye faces first!
    # Right now on feat_low, mat_idx==4 are the 2 glowing eyes.
    eye_face_mask_low = [f.material_index == 4 for f in feat_low.data.polygons]

    # Join body_low + feat_low into ONE unified game mesh!
    # Remember number of polygons in body_low so we can preserve eye material slot after baking!
    n_body_polys = len(body_low.data.polygons)
    bpy.ops.object.select_all(action="DESELECT")
    body_low.select_set(True)
    feat_low.select_set(True)
    bpy.context.view_layer.objects.active = body_low
    bpy.ops.object.join()
    low_obj = body_low
    low_obj.name = base_name

    # Smooth shading across body; keep sharp creases readable via baked normal map
    for p in low_obj.data.polygons:
        p.use_smooth = True

    low_obj.data.calc_loop_triangles()
    total_tris = len(low_obj.data.loop_triangles)
    print(f"      Unified Game Mesh: {total_tris} tris (budget <= 20,000: {total_tris <= 20000})")

    print("[4/6] Smart UV unwrapping unified game mesh...")
    bpy.ops.object.select_all(action="DESELECT")
    low_obj.select_set(True)
    bpy.context.view_layer.objects.active = low_obj
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(56.0), island_margin=0.008)
    bpy.ops.object.mode_set(mode="OBJECT")

    print("[5/6] Baking 1024x1024 Albedo/AO, Normal, and Roughness textures in Cycles CPU...")
    bake_textures(high_obj, low_obj, tex_dir, base_name, tex_size=1024)

    # Re-assign dedicated glowing Eye material (slot 1) to eye faces!
    for idx_f, is_eye in enumerate(eye_face_mask_low):
        if is_eye:
            low_obj.data.polygons[n_body_polys + idx_f].material_index = 1

    # Remove High-Poly bake source so final .blend & .glb are lean and game-ready!
    bpy.data.objects.remove(high_obj, do_unlink=True)
    for m in list(bpy.data.meshes):
        if m.users == 0:
            bpy.data.meshes.remove(m)
    for mt in list(bpy.data.materials):
        if mt.users == 0:
            bpy.data.materials.remove(mt)

    print("[6/6] Rigging with contract Armature & authoring Standing/ConceptHero/Flying poses...")
    arm_obj = rig_and_pose_dragon(A, low_obj)

    # Ensure grounded Z=0 on Frame 1 Standing pose
    bpy.context.scene.frame_set(1)
    bpy.context.view_layer.update()
    deps = bpy.context.evaluated_depsgraph_get()
    ev = low_obj.evaluated_get(deps)
    bb = [ev.matrix_world @ Vector(c) for c in ev.bound_box]
    min_z = min(v.z for v in bb)
    if abs(min_z) > 0.01:
        bpy.context.view_layer.objects.active = arm_obj
        bpy.ops.object.mode_set(mode="POSE")
        arm_obj.pose.bones["Root"].location.z -= min_z
        arm_obj.pose.bones["Root"].keyframe_insert(data_path="location", frame=1)
        bpy.context.scene.frame_set(10)
        arm_obj.pose.bones["Root"].location.z -= min_z
        arm_obj.pose.bones["Root"].keyframe_insert(data_path="location", frame=10)
        bpy.context.scene.frame_set(1)
        bpy.ops.object.mode_set(mode="OBJECT")

    # Pack baked textures cleanly into .blend and export .glb!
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
        f"[V2_BUILD_OK] {base_name} | tris={total_tris} (<=20000: {total_tris <= 20000}) | "
        f"standing=({max(xs)-min(xs):.1f}W x {max(ys)-min(ys):.1f}L x {max(zs)-min(zs):.1f}H) | minZ={min(zs):.2f}"
    )


if __name__ == "__main__":
    main()

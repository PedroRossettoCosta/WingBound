"""
WingBound T-022: Realistic & Epic Red Dragon v2 (WB_DragonV2_Medium_Red) — Round 2 Upgrade.
Matches art/concepts/dragon_03_red_epic.png in Blender 5.3 headless (no ForgeGUI, no downloads, no paid tools).

Round 2 improvements from Round 1 side-by-side critique:
  - Fixed material-slot & vertex-color preservation across join() so flame horns (dark->orange),
    obsidian claws, wing membranes, and crimson scales all bake with exact per-zone shading!
  - Calibrated deep rich crimson-oxblood linear RGB palette + painted scale-rim shadow masks
    for crisp overlapping shield-scale crevices across throat, chest, shoulders, forearms, thighs & tail.
  - Sculpted deeper vaulted leonine chest, slimmer tucked waist, stockier muscular legs, fiercer browed head.
  - Rebuilt 3 pairs of thick sinuous S-curved flame horns (dark base -> fiery orange tips).
  - Enlarged towering lofty wings (~2x body length) with thicker muscular arm, tall wrist & thumb claw,
    broad convex arched leading edge, deep gothic membrane chord, and curved tip claws.
  - Fixed Frame 10 ConceptHero pose: camera front-right (+44 deg -> dragon faces LEFT like reference!),
    far wing proudly framing upper-left behind horns, near wing dominating upper-right,
    and tail curling cleanly UPWARD (+X rotation) into the iconic barbed C-hook!
  - Improved Smart UV unwrap (angle_limit=66 deg, area_weight=0.75) for larger, sharper texture islands.
"""

import math
import os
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


def ensure_placeholder_slots(obj, count=5):
    """CRITICAL: Assign placeholder material slots BEFORE join() so Blender preserves every face material_index!"""
    for i in range(count):
        name = f"Slot_Temp_{i}"
        m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
        obj.data.materials.append(m)


def ensure_color_attr(mesh, name: str, default_rgba=(1.0, 1.0, 1.0, 1.0)):
    if name not in mesh.color_attributes:
        attr = mesh.color_attributes.new(name=name, type="BYTE_COLOR", domain="CORNER")
        for c in attr.data:
            c.color = default_rgba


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
    ridge_freq=8.0,
    power=0.80,
    up_hint=Vector((0, 0, 1)),
    color_layer=None,
    col_start=None,
    col_mid=None,
    col_end=None,
):
    samples = sample_chain(ctrl_pts, segs)
    rings = []
    n = len(samples)
    for i, (u, p) in enumerate(samples):
        tan = samples[min(n - 1, i + 1)][1] - samples[max(0, i - 1)][1]
        rad = r_start * ((1.0 - u) ** power) + r_end * (u ** power)
        if ridge_amp > 0.0 and 0.04 < u < 0.94:
            rad *= 1.0 + ridge_amp * math.sin(u * math.pi * ridge_freq)
        rings.append({"pos": p, "tan": tan, "rx": rad * flatten_x, "rz": rad, "up": up_hint, "keel": 0.08})
    vrings, new_faces = add_loft(bm, rings, n_sides=n_sides, cap_start=True, cap_end=True, smooth=smooth, mat_idx=mat_idx)

    if color_layer is not None and col_start is not None and col_end is not None:
        vert_u = {}
        for i, ring in enumerate(vrings):
            u = i / float(max(1, len(vrings) - 1))
            for v in ring:
                vert_u[v] = u
        for f in new_faces:
            for loop in f.loops:
                u = vert_u.get(loop.vert, 0.0)
                if col_mid is not None:
                    if u < 0.58:
                        t = max(0.0, min(1.0, (u - 0.12) / 0.46))
                        t = t * t * (3.0 - 2.0 * t)
                        c = tuple(col_start[k] * (1.0 - t) + col_mid[k] * t for k in range(4))
                    else:
                        t = max(0.0, min(1.0, (u - 0.58) / 0.38))
                        t = t * t * (3.0 - 2.0 * t)
                        c = tuple(col_mid[k] * (1.0 - t) + col_end[k] * t for k in range(4))
                else:
                    t = u * u * (3.0 - 2.0 * u)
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


def add_chevron_scale_plate(
    bm,
    center: Vector,
    normal: Vector,
    down_dir: Vector,
    width: float,
    height: float,
    thick: float,
    arch=0.22,
    mat_idx=0,
    rim_layer=None,
):
    """
    Bold, beveled, overlapping armor scale shield with dark rim-shadow tagging on the beveled sides!
    Matches the dramatic overlapping chest, shoulder, forearm, thigh & tail armor plates in dragon_03_red_epic.png.
    """
    n = normal.normalized()
    d = down_dir - n * down_dir.dot(n)
    if d.length < 1e-4:
        d = Vector((0, 0, -1))
    d.normalize()
    r = d.cross(n).normalized()

    hw = width * 0.5
    hh = height * 0.5
    outline = [
        (-hw * 0.90, -hh * 0.88, 0.05),   # top-left tucked under plate above
        (hw * 0.90, -hh * 0.88, 0.05),    # top-right tucked
        (hw * 1.02, hh * 0.14, 0.58),     # bold wide mid-right flare
        (0.0, hh * 1.08, 1.00),           # crisp proud pointed chevron tip!
        (-hw * 1.02, hh * 0.14, 0.58),    # bold wide mid-left flare
    ]

    front_vs = []
    back_vs = []
    for ox, oy, lift in outline:
        wrap = -arch * width * ((ox / max(1e-4, hw)) ** 2)
        base_p = center + r * ox + d * oy + n * wrap
        out_p = base_p + n * (thick * (0.28 + 0.92 * lift))
        in_p = base_p - n * (thick * 0.65)
        front_vs.append(bm.verts.new(out_p))
        back_vs.append(bm.verts.new(in_p))

    c_front = bm.verts.new(center + d * (hh * 0.12) + n * (thick * 1.22))
    m = len(outline)
    for i in range(m):
        inext = (i + 1) % m
        f_top = bm.faces.new((c_front, front_vs[i], front_vs[inext]))
        f_top.smooth = True
        f_top.material_index = mat_idx
        f_side = bm.faces.new((front_vs[i], back_vs[i], back_vs[inext], front_vs[inext]))
        f_side.smooth = False
        f_side.material_index = mat_idx
        if rim_layer is not None:
            # Bright crown on scale face, dark graphic-crevice rim on the thick beveled overlap edges!
            for loop in f_top.loops:
                loop[rim_layer] = (1.0, 1.0, 1.0, 1.0) if loop.vert == c_front else (0.72, 0.72, 0.72, 1.0)
            for loop in f_side.loops:
                loop[rim_layer] = (0.10, 0.10, 0.10, 1.0)
    f_back = bm.faces.new(tuple(reversed(back_vs)))
    f_back.smooth = False
    f_back.material_index = mat_idx
    if rim_layer is not None:
        for loop in f_back.loops:
            loop[rim_layer] = (0.10, 0.10, 0.10, 1.0)


def add_dorsal_spike(bm, base_pos: Vector, fwd: Vector, up_hint: Vector, height: float, length: float, width: float, sweep=0.72, mat_idx=0):
    """Curved shark-fin style back/tail dorsal spike matching dragon_03_red_epic.png."""
    right, up, tang = ortho_frame(fwd, up_hint)
    hw = width * 0.5
    p_f = base_pos + tang * (length * 0.58)
    p_b = base_pos - tang * (length * 0.58)
    p_l = base_pos - right * hw
    p_r = base_pos + right * hw
    p_tip = base_pos - tang * (length * (0.52 + sweep)) + up * height

    r1 = [
        base_pos + tang * (length * 0.08) + up * (height * 0.55),
        base_pos - tang * (length * 0.12) + right * (hw * 0.45) + up * (height * 0.50),
        base_pos - tang * (length * (0.40 + sweep * 0.35)) + up * (height * 0.45),
        base_pos - tang * (length * 0.12) - right * (hw * 0.45) + up * (height * 0.50),
    ]
    v0 = [bm.verts.new(p) for p in (p_f, p_r, p_b, p_l)]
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


def add_wing_membrane_panel(bm, curve_a, curve_b, sgn: float, scallop_depth=0.28, camber=0.45, thick=0.07, rows=7, cols=5, mat_idx=1, fold_ridge=0.0, rim_layer=None):
    """Smooth, taut, thin double-sided scalloped wing membrane with darker bone-edge folding."""
    def interp(crv, t):
        f = t * (len(crv) - 1)
        i0 = min(len(crv) - 2, int(f))
        return crv[i0].lerp(crv[i0 + 1], f - i0)

    top_g, bot_g, v_uv = [], [], []
    for ri in range(rows + 1):
        u = ri / float(rows)
        t_row, b_row, uv_row = [], [], []
        for ci in range(cols + 1):
            v = ci / float(cols)
            arch = math.sin(v * math.pi)
            u_eff = u * (1.0 - scallop_depth * (arch ** 0.85) * (u ** 1.45))
            p = interp(curve_a, u_eff).lerp(interp(curve_b, u_eff), v)
            p.z += camber * math.sin(u * math.pi) * arch
            if fold_ridge > 0.0:
                p.z += fold_ridge * math.sin(v * math.pi * 3.0) * math.sin(u * math.pi) * 0.55
            th_local = thick * (1.0 - 0.52 * u)
            t_row.append(bm.verts.new(p + Vector((0, 0, th_local * 0.5))))
            b_row.append(bm.verts.new(p - Vector((0, 0, th_local * 0.5))))
            # Brighter warm translucent center of each membrane web, darker along bone edges (v=0, v=1) & trailing edge (u=1)!
            shade = 0.40 + 0.60 * (arch ** 0.65) * (1.0 - 0.35 * (u ** 1.8))
            uv_row.append(shade)
        top_g.append(t_row)
        bot_g.append(b_row)
        v_uv.append(uv_row)

    def paint_face(f, shades):
        if rim_layer is not None:
            for loop, sh in zip(f.loops, shades):
                loop[rim_layer] = (sh, sh, sh, 1.0)

    for ri in range(rows):
        for ci in range(cols):
            qt = (top_g[ri][ci], top_g[ri + 1][ci], top_g[ri + 1][ci + 1], top_g[ri][ci + 1])
            qb = (bot_g[ri][ci + 1], bot_g[ri + 1][ci + 1], bot_g[ri + 1][ci], bot_g[ri][ci])
            st = (v_uv[ri][ci], v_uv[ri + 1][ci], v_uv[ri + 1][ci + 1], v_uv[ri][ci + 1])
            sb = (v_uv[ri][ci + 1], v_uv[ri + 1][ci + 1], v_uv[ri + 1][ci], v_uv[ri][ci])
            if sgn < 0:
                qt, st = tuple(reversed(qt)), tuple(reversed(st))
                qb, sb = tuple(reversed(qb)), tuple(reversed(sb))
            ft = bm.faces.new(qt)
            ft.smooth = True
            ft.material_index = mat_idx
            paint_face(ft, st)
            fb = bm.faces.new(qb)
            fb.smooth = True
            fb.material_index = mat_idx
            paint_face(fb, sb)

    for ci in range(cols):
        qe = (top_g[rows][ci], bot_g[rows][ci], bot_g[rows][ci + 1], top_g[rows][ci + 1])
        if sgn < 0:
            qe = tuple(reversed(qe))
        fe = bm.faces.new(qe)
        fe.smooth = True
        fe.material_index = mat_idx
        if rim_layer is not None:
            for loop in fe.loops:
                loop[rim_layer] = (0.20, 0.20, 0.20, 1.0)


# ---------------------------------------------------------------------------
# Refined Anatomical Proportions (studied directly from dragon_03_red_epic.png!)
# ---------------------------------------------------------------------------
class DragonAnatomy:
    def __init__(self):
        # Round 2 refined proportions vs Round 1:
        #   - Slightly lower, deeper, more leonine chest & stockier muscular legs
        #   - Slimmer visibly tucked waist
        #   - Longer tail (+2 studs) for full dramatic upward C-hook curl beneath wing
        #   - MUCH TALLER lofty wing wrist (Z = 12.8!) and HUGE ~20-stud wingspan per wing (~40 studs open!)
        self.shoulder_z = 5.35
        self.pelvis_z = 4.95

        self.p_tail_tip = Vector((0.0, 17.6, 2.95))
        self.p_tail_3 = Vector((0.0, 13.6, 3.25))
        self.p_tail_2 = Vector((0.0, 9.0, 3.95))
        self.p_tail_1 = Vector((0.0, 4.6, 4.70))
        self.p_pelvis = Vector((0.0, 2.30, self.pelvis_z))
        self.p_waist = Vector((0.0, 0.15, 5.15))
        self.p_chest = Vector((0.0, -2.35, self.shoulder_z))

        # Proud, muscular, gracefully vertical-S arched neck
        self.p_neck_base = Vector((0.0, -3.55, 6.15))
        self.p_neck_mid = Vector((0.0, -4.35, 8.10))
        self.p_neck_top = Vector((0.0, -4.50, 9.80))
        self.p_head = Vector((0.0, -4.90, 10.42))
        self.p_jaw = self.p_head + Vector((0.0, -0.28, -0.44))

        # Heavier, stockier, muscular draconic forelegs & hindlegs!
        self.fore_sh = Vector((1.65, -2.25, 4.95))
        self.fore_el = Vector((1.95, -1.35, 3.10))
        self.fore_wr = Vector((1.78, -2.35, 0.95))
        self.fore_ft = Vector((1.82, -2.78, 0.34))

        self.hind_hp = Vector((1.48, 2.25, 4.70))
        self.hind_kn = Vector((1.80, 1.30, 3.00))
        self.hind_hk = Vector((1.70, 2.85, 1.62))
        self.hind_ft = Vector((1.72, 2.08, 0.34))

        # COLOSSAL LOFTY WINGS (~2x body length! Lofty wrist towers well above head!)
        self.w_root = Vector((1.28, -1.55, 6.25))
        self.w_elbow = Vector((3.30, 0.10, 8.15))
        self.w_wrist = Vector((6.20, -0.35, 12.75))  # lofty heroic wrist towering over horns!

        # 4 Huge gracefully arched wing fingers with broad convex leading edge & deep trailing chord!
        self.f1_mid = Vector((13.4, -0.75, 14.55))
        self.f1_tip = Vector((20.4, 1.45, 11.95))

        self.f2_mid = Vector((12.4, 1.85, 12.10))
        self.f2_tip = Vector((17.4, 5.55, 7.65))

        self.f3_mid = Vector((10.0, 3.05, 9.95))
        self.f3_tip = Vector((12.8, 7.35, 4.95))

        self.f4_mid = Vector((7.6, 3.15, 8.45))
        self.f4_tip = Vector((8.0, 7.45, 3.85))


# ---------------------------------------------------------------------------
# 1. Continuous Organic Voxel-Remeshed Muscular Body
# ---------------------------------------------------------------------------
def create_organic_muscle_volumes(A: DragonAnatomy):
    bm = bmesh.new()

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
        if u < 0.38:
            t = u / 0.38
            rx = 0.16 + 0.88 * (t ** 1.12)
            rz = 0.18 + 0.94 * (t ** 1.10)
            keel, fb, pb = 0.18, 0.14, 0.08
        elif u < 0.55:
            # Muscular haunch narrowing clearly into SLIM ATHLETIC TUCKED WAIST!
            t = (u - 0.38) / 0.17
            tuck = math.sin(t * math.pi)
            rx = 1.12 + 0.28 * t - 0.42 * tuck
            rz = 1.18 + 0.44 * t - 0.48 * tuck
            keel, fb, pb = 0.08, 0.22, 0.12
        elif u < 0.72:
            # MASSIVE DEEP BARREL-VAULTED LION CHEST & MUSCULAR SHOULDERS!
            t = (u - 0.55) / 0.17
            swell = math.sin(t * math.pi)
            rx = 1.38 + 0.62 * swell
            rz = 1.62 + 0.95 * swell
            keel, fb, pb = -0.06 * swell, 0.14, 0.14
        else:
            # Thick strong neck base tapering smoothly up into proud noble throat!
            t = (u - 0.72) / 0.28
            rx = 1.32 * (1.0 - t) + 0.68 * t
            rz = 1.42 * (1.0 - t) + 0.72 * t
            keel, fb, pb = 0.18, 0.14, 0.08
        rings.append({"pos": p, "tan": tan, "rx": rx, "rz": rz, "keel": keel, "flat_b": fb, "pinch_b": pb})
    add_loft(bm, rings, n_sides=16, cap_start=True, cap_end=True, smooth=True)

    # Deep leonine pectoral chest keel & muscular body anatomy
    add_ellipsoid(bm, Vector((0.0, -3.15, 4.35)), Vector((1.55, 1.55, 1.62)), segs=14, rings=9)
    for sgn in (-1.0, 1.0):
        add_ellipsoid(bm, Vector((sgn * 0.85, -2.85, 4.70)), Vector((1.05, 1.30, 1.35)), segs=12, rings=8)
        add_ellipsoid(bm, Vector((sgn * 1.28, -1.65, 6.15)), Vector((0.85, 1.40, 0.85)), segs=10, rings=7)
        add_ellipsoid(bm, Vector((sgn * 0.96, -0.75, 5.30)), Vector((0.82, 1.45, 0.92)), segs=10, rings=7)
        add_ellipsoid(bm, Vector((sgn * 1.04, 2.15, 5.05)), Vector((0.96, 1.36, 1.02)), segs=10, rings=7)

    # Clear sculpted Rider Saddle Seat right behind the neck (distinct smooth raised front pommel & rear cantle!)
    add_ellipsoid(bm, Vector((0.0, -2.15, 6.82)), Vector((1.05, 0.65, 0.52)), segs=12, rings=7)
    add_ellipsoid(bm, Vector((0.0, 0.85, 6.28)), Vector((1.12, 0.78, 0.52)), segs=12, rings=7)

    # Noble, fiercely sculpted small angular skull with heavy furrowed brow & closed stern jaw
    snout_specs = [
        (0.38, 0.04, 0.74, 0.72, 0.16, 0.16),
        (-0.22, 0.14, 0.92, 0.82, 0.26, 0.24),
        (-0.92, 0.04, 0.72, 0.66, 0.28, 0.34),
        (-1.62, -0.10, 0.54, 0.48, 0.32, 0.42),
        (-2.18, -0.14, 0.46, 0.42, 0.36, 0.42),
        (-2.50, -0.22, 0.24, 0.22, 0.16, 0.36),
    ]
    h_rings = [{"pos": A.p_head + Vector((0, yo, zo)), "tan": Vector((0, -1, -0.06)), "rx": rx, "rz": rz, "keel": keel, "flat_b": fb}
               for yo, zo, rx, rz, keel, fb in snout_specs]
    add_loft(bm, h_rings, n_sides=12, cap_start=True, cap_end=True, smooth=True)

    jaw_specs = [
        (0.12, -0.04, 0.68, 0.38),
        (-0.68, -0.14, 0.60, 0.34),
        (-1.40, -0.18, 0.45, 0.28),
        (-2.02, -0.16, 0.32, 0.20),
        (-2.30, -0.08, 0.16, 0.12),
    ]
    j_rings = [{"pos": A.p_jaw + Vector((0, yo, zo)), "tan": Vector((0, -1, 0)), "rx": rx, "rz": rz, "flat_b": 0.22}
               for yo, zo, rx, rz in jaw_specs]
    add_loft(bm, j_rings, n_sides=10, cap_start=True, cap_end=True, smooth=True)

    for sgn in (-1.0, 1.0):
        # Heavy fierce brow ridge angled down toward the bridge of the snout!
        brow = [
            A.p_head + Vector((sgn * 0.52, -0.15, 0.62)),
            A.p_head + Vector((sgn * 0.72, -0.82, 0.52)),
            A.p_head + Vector((sgn * 0.48, -1.42, 0.24)),
        ]
        add_tube(bm, brow, 0.28, 0.14, n_sides=8, segs=3)
        cheek = [
            A.p_head + Vector((sgn * 0.78, -0.15, -0.14)),
            A.p_head + Vector((sgn * 0.72, -0.86, -0.20)),
        ]
        add_tube(bm, cheek, 0.25, 0.16, n_sides=7, segs=2)

    # Stockier, heavier, muscular draconic legs + splayed 4-toed paws!
    for sgn in (-1.0, 1.0):
        fn = (lambda v: v) if sgn > 0 else mirror_v

        f_sh, f_el, f_wr, f_ft = fn(A.fore_sh), fn(A.fore_el), fn(A.fore_wr), fn(A.fore_ft)
        add_ellipsoid(bm, f_sh + Vector((-sgn * 0.20, 0.0, 0.18)), Vector((1.08, 1.24, 1.38)), segs=12, rings=8)
        add_ellipsoid(bm, f_el + Vector((0.0, 0.24, 0.26)), Vector((0.76, 0.86, 0.96)), segs=10, rings=7)
        f_samp = sample_chain([f_sh + Vector((-sgn * 0.15, 0, 0.25)), f_el, f_wr, f_ft], 4)
        f_rads = [1.12, 0.78, 0.58, 0.66]
        f_rings = []
        for i, (u, p) in enumerate(f_samp):
            tan = f_samp[min(len(f_samp) - 1, i + 1)][1] - f_samp[max(0, i - 1)][1]
            sf = u * 3.0
            si = min(2, int(sf))
            rad = f_rads[si] * (1.0 - (sf - si)) + f_rads[si + 1] * (sf - si)
            f_rings.append({"pos": p, "tan": tan, "rx": rad * 0.96, "rz": rad * 1.06, "up": Vector((0, -1, 0))})
        add_loft(bm, f_rings, n_sides=10, cap_start=True, cap_end=True, smooth=True)
        f_paw = Vector((f_ft.x, f_ft.y - 0.12, 0.38))
        add_ellipsoid(bm, f_paw, Vector((0.80, 0.88, 0.42)), segs=10, rings=6)
        for ang_deg, tlen in ((-34.0, 0.82), (-11.0, 0.98), (14.0, 0.92), (42.0, 0.72)):
            ang = math.radians(ang_deg * sgn)
            d = Vector((math.sin(ang), -math.cos(ang), 0.0))
            tb = f_paw + d * 0.48
            tm = tb + d * tlen + Vector((0, 0, -0.06))
            add_tube(bm, [tb, tm], 0.26, 0.19, n_sides=7, segs=2)

        h_hp, h_kn, h_hk, h_ft = fn(A.hind_hp), fn(A.hind_kn), fn(A.hind_hk), fn(A.hind_ft)
        add_ellipsoid(bm, h_hp + Vector((-sgn * 0.18, -0.05, 0.15)), Vector((1.12, 1.48, 1.50)), segs=12, rings=8)
        add_ellipsoid(bm, h_kn + Vector((0, 0.26, -0.18)), Vector((0.78, 0.96, 0.92)), segs=10, rings=7)
        h_samp = sample_chain([h_hp + Vector((-sgn * 0.15, 0, 0.15)), h_kn, h_hk, h_ft], 4)
        h_rads = [1.18, 0.86, 0.56, 0.64]
        h_rings = []
        for i, (u, p) in enumerate(h_samp):
            tan = h_samp[min(len(h_samp) - 1, i + 1)][1] - h_samp[max(0, i - 1)][1]
            sf = u * 3.0
            si = min(2, int(sf))
            rad = h_rads[si] * (1.0 - (sf - si)) + h_rads[si + 1] * (sf - si)
            h_rings.append({"pos": p, "tan": tan, "rx": rad * 0.94, "rz": rad * 1.08, "up": Vector((0, -1, 0))})
        add_loft(bm, h_rings, n_sides=10, cap_start=True, cap_end=True, smooth=True)
        h_paw = Vector((h_ft.x, h_ft.y - 0.12, 0.38))
        add_ellipsoid(bm, h_paw, Vector((0.78, 0.86, 0.42)), segs=10, rings=6)
        for ang_deg, tlen in ((-30.0, 0.80), (-6.0, 0.95), (18.0, 0.88), (44.0, 0.66)):
            ang = math.radians(ang_deg * sgn)
            d = Vector((math.sin(ang), -math.cos(ang), 0.0))
            tb = h_paw + d * 0.46
            tm = tb + d * tlen + Vector((0, 0, -0.06))
            add_tube(bm, [tb, tm], 0.25, 0.18, n_sides=7, segs=2)

        # Thick muscular lofty wing shoulder & wing arm rising high to towering wrist knuckle!
        wr, we, ww = fn(A.w_root), fn(A.w_elbow), fn(A.w_wrist)
        add_ellipsoid(bm, wr + Vector((-sgn * 0.20, 0.05, -0.10)), Vector((0.98, 1.18, 1.05)), segs=10, rings=7)
        add_tube(bm, [wr, we, ww], 0.78, 0.46, n_sides=10, segs=5)
        add_ellipsoid(bm, ww, Vector((0.56, 0.58, 0.68)), segs=10, rings=6)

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
    rem.voxel_size = 0.095
    rem.use_smooth_shade = True
    bpy.ops.object.modifier_apply(modifier=rem.name)

    sm = obj.modifiers.new("OrganicSmooth", type="SMOOTH")
    sm.factor = 0.55
    sm.iterations = 6
    bpy.ops.object.modifier_apply(modifier=sm.name)

    obj.select_set(False)
    return obj


# ---------------------------------------------------------------------------
# 2. High-Poly Bold Overlapping Scale Armor Layer (with Rim-Shadow Tagging!)
# ---------------------------------------------------------------------------
def build_highpoly_scales(A: DragonAnatomy):
    bm = bmesh.new()
    rim_layer = bm.loops.layers.color.new("ScaleRim")

    # A. BOLD OVERLAPPING CHEVRON VENTRAL SCUTES from throat down the grand chest & belly!
    ventral_pts = [
        A.p_head + Vector((0, -0.68, -0.78)),
        A.p_neck_top + Vector((0, -0.72, -0.18)),
        A.p_neck_mid + Vector((0, -1.04, -0.08)),
        A.p_neck_base + Vector((0, -1.42, -0.35)),
        A.p_chest + Vector((0, -1.85, -1.25)),    # grand protruding chest scutes
        A.p_chest + Vector((0, -0.45, -2.02)),    # lowest chest curve
        A.p_waist + Vector((0, 0.15, -1.08)),
        A.p_pelvis + Vector((0, 0.25, -1.12)),
    ]
    v_samples = sample_chain(ventral_pts, 3)
    nv = len(v_samples)
    for i in range(1, nv - 1):
        u, p = v_samples[i]
        down_d = (v_samples[min(nv - 1, i + 1)][1] - v_samples[max(0, i - 1)][1]).normalized()
        raw_out = Vector((0.0, -0.84 * (1.0 - u) - 0.12 * u, -0.32 * (1.0 - u) - 0.96 * u)).normalized()
        chest_peak = math.sin(min(1.0, u / 0.85) * math.pi)
        w = 0.95 + 1.85 * chest_peak
        h = 0.82 + 0.66 * chest_peak
        add_chevron_scale_plate(bm, p + raw_out * 0.08, raw_out, down_d, width=w, height=h, thick=0.26, arch=0.22, mat_idx=0, rim_layer=rim_layer)

    # B. LARGE BOLD OVERLAPPING SHOULDER, FOREARM, THIGH, SHIN & NECK-COLLAR PLATES!
    for sgn in (-1.0, 1.0):
        fn = (lambda v: v) if sgn > 0 else mirror_v

        sh_rows = [
            (Vector((2.15, -2.22, 5.55)), 1.55, 1.02),
            (Vector((2.42, -2.14, 4.78)), 1.78, 1.08),
            (Vector((2.38, -1.98, 4.00)), 1.62, 0.98),
            (Vector((2.20, -1.82, 3.30)), 1.38, 0.88),
        ]
        for pos_r, pw, ph in sh_rows:
            p = fn(pos_r)
            out_n = Vector((sgn * 0.84, -0.44, 0.15)).normalized()
            add_chevron_scale_plate(bm, p, out_n, Vector((0, 0, -1)), width=pw, height=ph, thick=0.24, arch=0.24, mat_idx=0, rim_layer=rim_layer)

        fa_ctrl = [fn(A.fore_el + Vector((0.36, -0.44, -0.10))), fn(A.fore_wr + Vector((0.28, -0.38, 0.35)))]
        for k in range(5):
            t = k / 4.0
            p = fa_ctrl[0].lerp(fa_ctrl[1], t)
            out_n = Vector((sgn * 0.60, -0.78, 0.06)).normalized()
            add_chevron_scale_plate(bm, p, out_n, Vector((0, -0.25, -1)), width=1.18 - 0.22 * t, height=0.68, thick=0.19, arch=0.26, mat_idx=0, rim_layer=rim_layer)

        th_rows = [
            (Vector((2.08, 2.02, 4.95)), 1.58, 0.96),
            (Vector((2.28, 1.88, 4.25)), 1.74, 1.00),
            (Vector((2.22, 1.78, 3.52)), 1.55, 0.92),
            (Vector((2.06, 1.72, 2.88)), 1.32, 0.82),
        ]
        for pos_r, pw, ph in th_rows:
            p = fn(pos_r)
            out_n = Vector((sgn * 0.88, -0.26, 0.10)).normalized()
            add_chevron_scale_plate(bm, p, out_n, Vector((0, 0, -1)), width=pw, height=ph, thick=0.22, arch=0.24, mat_idx=0, rim_layer=rim_layer)

        sh_ctrl = [fn(A.hind_hk + Vector((0.28, -0.40, 0.10))), fn(A.hind_ft + Vector((0.24, -0.32, 0.42)))]
        for k in range(3):
            t = k / 2.0
            p = sh_ctrl[0].lerp(sh_ctrl[1], t)
            out_n = Vector((sgn * 0.65, -0.74, 0.05)).normalized()
            add_chevron_scale_plate(bm, p, out_n, Vector((0, -0.2, -1)), width=1.02 - 0.15 * t, height=0.65, thick=0.18, arch=0.26, mat_idx=0, rim_layer=rim_layer)

        neck_side = sample_chain([
            fn(A.p_neck_top + Vector((0.76, -0.15, 0.0))),
            fn(A.p_neck_mid + Vector((0.98, -0.15, 0.0))),
            fn(A.p_neck_base + Vector((1.24, -0.15, 0.10))),
        ], 3)
        for i in range(1, len(neck_side) - 1):
            u, p = neck_side[i]
            out_n = Vector((sgn * 0.88, -0.36, 0.10)).normalized()
            add_chevron_scale_plate(bm, p, out_n, Vector((0, 0.18, -1)), width=0.88 + 0.42 * u, height=0.72 + 0.22 * u, thick=0.18, arch=0.22, mat_idx=0, rim_layer=rim_layer)

    # C. SEGMENTED OVERLAPPING TAIL RING SCALES
    tail_pts = [A.p_pelvis, A.p_tail_1, A.p_tail_2, A.p_tail_3, A.p_tail_tip]
    t_samp = sample_chain(tail_pts, 4)
    nt = len(t_samp)
    for i in range(2, nt - 1):
        u, p = t_samp[i]
        tan = (t_samp[min(nt - 1, i + 1)][1] - t_samp[max(0, i - 1)][1]).normalized()
        right, up, _ = ortho_frame(tan)
        rad = 1.04 * ((1.0 - u) ** 0.95) + 0.18 * (u ** 0.95)
        for side_ang in (-120, -60, 0, 60, 120, 180):
            ang = math.radians(side_ang)
            out_n = (right * math.sin(ang) + up * math.cos(ang)).normalized()
            pos = p + out_n * (rad * 0.96)
            add_chevron_scale_plate(bm, pos, out_n, tan, width=rad * 1.24, height=0.92 * (1.0 - 0.42 * u), thick=0.16 * (1.0 - 0.35 * u), arch=0.24, mat_idx=0, rim_layer=rim_layer)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mdata = bpy.data.meshes.new("DragonScales_High_Mesh")
    bm.to_mesh(mdata)
    bm.free()
    obj = bpy.data.objects.new("DragonScales_High", mdata)
    bpy.context.collection.objects.link(obj)
    return obj


# ---------------------------------------------------------------------------
# 3. Crisp Hero Silhouette Parts (Bold Flame Horns, Colossal Wings, Spikes, Claws, Eyes)
# ---------------------------------------------------------------------------
def build_silhouette_features(A: DragonAnatomy, is_highpoly=False):
    bm = bmesh.new()
    col_layer = bm.loops.layers.color.new("FlameGrad")
    rim_layer = bm.loops.layers.color.new("ScaleRim")

    n_horn = 10 if is_highpoly else 8
    s_horn = 6 if is_highpoly else 4
    n_spar = 8 if is_highpoly else 6
    mem_r = 9 if is_highpoly else 6
    mem_c = 7 if is_highpoly else 4
    fold_r = 0.09 if is_highpoly else 0.0

    # --- A. THREE PAIRS OF BOLD THICK S-CURVED FLAME HORNS (dark charcoal -> bronze -> glowing orange tips!) ---
    c_dark = (0.018, 0.012, 0.011, 1.0)
    c_mid = (0.14, 0.036, 0.012, 1.0)
    c_flame = (0.98, 0.28, 0.025, 1.0)

    for sgn in (-1.0, 1.0):
        # Pair 1: Bold Upper Crown S-Curved Flame Horns (sweep BACK-OUT first, then curl dramatically UP!)
        h1 = [
            A.p_head + Vector((sgn * 0.44, 0.05, 0.58)),
            A.p_head + Vector((sgn * 0.95, 1.15, 1.32)),
            A.p_head + Vector((sgn * 1.42, 1.85, 2.15)),
            A.p_head + Vector((sgn * 1.08, 1.55, 3.05)),
            A.p_head + Vector((sgn * 1.38, 1.98, 3.72)),
        ]
        add_tube(bm, h1, 0.44, 0.04, n_sides=n_horn, segs=s_horn, smooth=True, mat_idx=2,
                 ridge_amp=0.09 if is_highpoly else 0.04, ridge_freq=10.0,
                 color_layer=col_layer, col_start=c_dark, col_mid=c_mid, col_end=c_flame)

        # Pair 2: Sweeping Wide Mid Flame Horns (sweeping generously OUT & BACK then flicking UP in flame tip!)
        h2 = [
            A.p_head + Vector((sgn * 0.72, 0.02, 0.24)),
            A.p_head + Vector((sgn * 1.58, 0.95, 0.72)),
            A.p_head + Vector((sgn * 2.28, 1.65, 1.32)),
            A.p_head + Vector((sgn * 2.22, 1.40, 2.25)),
        ]
        add_tube(bm, h2, 0.34, 0.035, n_sides=n_horn, segs=s_horn, smooth=True, mat_idx=2,
                 ridge_amp=0.08 if is_highpoly else 0.03, ridge_freq=9.0,
                 color_layer=col_layer, col_start=c_dark, col_mid=c_mid, col_end=c_flame)

        # Pair 3: Bold Lower Swept Brow-Cheek Flame Horns
        h3 = [
            A.p_head + Vector((sgn * 0.80, -0.05, -0.08)),
            A.p_head + Vector((sgn * 1.52, 0.78, 0.04)),
            A.p_head + Vector((sgn * 1.98, 1.38, 0.46)),
        ]
        add_tube(bm, h3, 0.24, 0.03, n_sides=7, segs=3, smooth=True, mat_idx=2,
                 color_layer=col_layer, col_start=c_dark, col_mid=c_mid, col_end=c_flame)

        # Sharp sculpted cheek spines right behind jaw corner
        for dz, dy_e, rad0 in ((-0.26, 1.02, 0.16), (-0.48, 0.80, 0.13)):
            cs = [
                A.p_head + Vector((sgn * 0.74, -0.10, dz)),
                A.p_head + Vector((sgn * 1.32, dy_e, dz - 0.08)),
            ]
            add_tube(bm, cs, rad0, 0.02, n_sides=6, segs=2, smooth=True, mat_idx=3)

    # --- B. FIERY MOLTEN-ORANGE EYES (nested fiercely under dark-shadowed brow!) ---
    for sgn in (-1.0, 1.0):
        eye_c = A.p_head + Vector((sgn * 0.62, -0.82, 0.16))
        add_ellipsoid(bm, eye_c, Vector((0.16, 0.24, 0.14)), segs=10, rings=6, smooth=True, mat_idx=4)

    # --- C. BOLD CURVED BACK SPIKES (behind saddle -> spine -> tail!) & BARBED FLAME TAIL TIP! ---
    spine_spike_pts = [A.p_pelvis, A.p_tail_1, A.p_tail_2, A.p_tail_3, A.p_tail_tip]
    sp_samples = sample_chain(spine_spike_pts, 4)
    nsp = len(sp_samples)
    for i in range(0, nsp - 1):
        u, p = sp_samples[i]
        tan = (sp_samples[min(nsp - 1, i + 1)][1] - sp_samples[max(0, i - 1)][1]).normalized()
        right, up, _ = ortho_frame(-tan)
        rad = 1.08 * ((1.0 - u) ** 0.95) + 0.16 * (u ** 0.95)
        h_sp = 0.78 * (1.0 - 0.45 * u) + 0.16
        l_sp = 0.95 * (1.0 - 0.40 * u)
        w_sp = 0.30 * (1.0 - 0.40 * u)
        add_dorsal_spike(bm, p + up * (rad * 0.86), -tan, up, height=h_sp, length=l_sp, width=w_sp, sweep=0.78, mat_idx=0)

    # Dramatic Multi-Barbed Sharp Curved Flame Tail-Tip matching dragon_03_red_epic.png!
    t_dir = (A.p_tail_tip - A.p_tail_3).normalized()
    t_right, t_up, _ = ortho_frame(t_dir)
    tip_main = [
        A.p_tail_tip - t_dir * 0.55,
        A.p_tail_tip + t_dir * 1.15 + t_up * 0.35,
        A.p_tail_tip + t_dir * 2.95 + t_up * 1.35,
    ]
    add_tube(bm, tip_main, 0.26, 0.025, n_sides=7, segs=3, smooth=True, mat_idx=3)
    for off_t, h_b, sgn_s in ((-1.35, 1.15, 0.0), (-0.65, 1.45, 0.0), (0.15, 1.30, 0.0), (-0.55, 0.95, 1.0), (-0.55, 0.95, -1.0)):
        b_base = A.p_tail_tip + t_dir * off_t
        b_dir = (t_up * (0.88 if sgn_s == 0 else 0.48) + t_right * (sgn_s * 0.82) + t_dir * 0.55).normalized()
        b_mid = b_base + b_dir * (h_b * 0.58)
        b_end = b_mid + (b_dir + t_dir * 0.72).normalized() * (h_b * 0.55)
        add_tube(bm, [b_base, b_mid, b_end], 0.17, 0.02, n_sides=6, segs=2, smooth=False, mat_idx=3)

    # --- D. GLOSSY DARK OBSIDIAN CLAWS (16 curved toe talons + 4 bold elbow/hock spurs!) ---
    for sgn in (-1.0, 1.0):
        fn = (lambda v: v) if sgn > 0 else mirror_v

        el_b = fn(A.fore_el + Vector((0.12, 0.48, -0.06)))
        el_t = el_b + Vector((sgn * 0.18, 0.98, 0.24))
        add_tube(bm, [el_b, el_t], 0.24, 0.025, n_sides=6, segs=2, smooth=True, mat_idx=3)

        f_paw = fn(Vector((A.fore_ft.x, A.fore_ft.y - 0.12, 0.38)))
        for ang_deg, tlen in ((-34.0, 0.82), (-11.0, 0.98), (14.0, 0.92), (42.0, 0.72)):
            ang = math.radians(ang_deg * sgn)
            d = Vector((math.sin(ang), -math.cos(ang), 0.0))
            cb = f_paw + d * (0.48 + tlen * 0.88) + Vector((0, 0, -0.04))
            cm = cb + d * 0.42 + Vector((0, 0, -0.05))
            ct = cm + d * 0.38 + Vector((0, 0, -0.26))
            ct.z = max(0.02, ct.z)
            add_tube(bm, [cb, cm, ct], 0.19, 0.02, n_sides=6, segs=2, smooth=True, mat_idx=3)

        hk_b = fn(A.hind_hk + Vector((0.12, 0.42, -0.06)))
        hk_t = hk_b + Vector((sgn * 0.14, 0.90, 0.22))
        add_tube(bm, [hk_b, hk_t], 0.22, 0.025, n_sides=6, segs=2, smooth=True, mat_idx=3)

        h_paw = fn(Vector((A.hind_ft.x, A.hind_ft.y - 0.12, 0.38)))
        for ang_deg, tlen in ((-30.0, 0.80), (-6.0, 0.95), (18.0, 0.88), (44.0, 0.66)):
            ang = math.radians(ang_deg * sgn)
            d = Vector((math.sin(ang), -math.cos(ang), 0.0))
            cb = h_paw + d * (0.46 + tlen * 0.88) + Vector((0, 0, -0.04))
            cm = cb + d * 0.40 + Vector((0, 0, -0.05))
            ct = cm + d * 0.35 + Vector((0, 0, -0.25))
            ct.z = max(0.02, ct.z)
            add_tube(bm, [cb, cm, ct], 0.18, 0.02, n_sides=6, segs=2, smooth=True, mat_idx=3)

    # --- E. COLOSSAL EPIC WINGS (~2x BODY LENGTH! Towering wrist, dark thumb & tip claws, deep scalloped gothic webs!) ---
    for sgn in (-1.0, 1.0):
        fn = (lambda v: v) if sgn > 0 else mirror_v
        w_wr = fn(A.w_wrist)

        # Prominent dark curved wing-thumb claw perched proudly atop the tall wrist knuckle!
        th_pts = [
            w_wr + Vector((0, 0, 0.30)),
            w_wr + Vector((sgn * 0.18, -0.30, 1.18)),
            w_wr + Vector((sgn * 0.58, -0.45, 1.88)),
        ]
        add_tube(bm, th_pts, 0.26, 0.025, n_sides=7, segs=3, smooth=True, mat_idx=3)

        fingers = [
            ([w_wr, fn(A.f1_mid), fn(A.f1_tip)], 0.44, 0.14, 1.25),
            ([w_wr, fn(A.f2_mid), fn(A.f2_tip)], 0.30, 0.10, 1.00),
            ([w_wr, fn(A.f3_mid), fn(A.f3_tip)], 0.26, 0.09, 0.85),
            ([w_wr, fn(A.f4_mid), fn(A.f4_tip)], 0.24, 0.08, 0.68),
        ]
        f_curves = []
        for f_ctrl, r0, r1, claw_len in fingers:
            add_tube(bm, f_ctrl, r0, r1, n_sides=n_spar, segs=5, smooth=True, mat_idx=0)
            crv = [p for _, p in sample_chain(f_ctrl, 5)]
            f_curves.append(crv)
            tip_dir = (crv[-1] - crv[-2]).normalized()
            c_mid = crv[-1] + tip_dir * (claw_len * 0.52) + Vector((0, 0, -0.14))
            c_end = c_mid + (tip_dir + Vector((0, 0, -0.56))).normalized() * (claw_len * 0.58)
            add_tube(bm, [crv[-1] - tip_dir * 0.18, c_mid, c_end], r1 * 1.20, 0.02, n_sides=6, segs=2, smooth=True, mat_idx=3)

        add_wing_membrane_panel(bm, f_curves[0], f_curves[1], sgn, scallop_depth=0.27, camber=0.62, thick=0.075, rows=mem_r, cols=mem_c, mat_idx=1, fold_ridge=fold_r, rim_layer=rim_layer)
        add_wing_membrane_panel(bm, f_curves[1], f_curves[2], sgn, scallop_depth=0.30, camber=0.52, thick=0.075, rows=mem_r, cols=mem_c, mat_idx=1, fold_ridge=fold_r, rim_layer=rim_layer)
        add_wing_membrane_panel(bm, f_curves[2], f_curves[3], sgn, scallop_depth=0.32, camber=0.44, thick=0.075, rows=mem_r, cols=mem_c, mat_idx=1, fold_ridge=fold_r, rim_layer=rim_layer)

        flank_ctrl = [
            fn(A.w_root + Vector((-sgn * 0.12, 0.15, -0.25))),
            fn(Vector((1.08, 0.35, 5.45))),
            fn(Vector((1.08, 2.55, 5.15))),
        ]
        flank_crv = [p for _, p in sample_chain(flank_ctrl, 5)]
        arm_and_f4 = [p for _, p in sample_chain([fn(A.w_root), fn(A.w_elbow), w_wr, fn(A.f4_mid), fn(A.f4_tip)], 3)]
        add_wing_membrane_panel(bm, arm_and_f4, flank_crv, sgn, scallop_depth=0.28, camber=0.36, thick=0.075, rows=mem_r, cols=mem_c, mat_idx=1, fold_ridge=fold_r, rim_layer=rim_layer)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mdata = bpy.data.meshes.new("DragonFeatures_Mesh")
    bm.to_mesh(mdata)
    bm.free()
    obj = bpy.data.objects.new("DragonFeatures_" + ("High" if is_highpoly else "Low"), mdata)
    bpy.context.collection.objects.link(obj)
    return obj


# ---------------------------------------------------------------------------
# 4. Calibrated Deep Crimson/Oxblood High-Poly Bake Shaders (matching dragon_03_red_epic.png!)
# ---------------------------------------------------------------------------
def build_highpoly_bake_materials(mode="albedo"):
    mats = []

    def new_mat(name):
        m = bpy.data.materials.new(name=name)
        nt = m.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        return m, nt, out

    # --- Slot 0: Rich Deep Crimson-Oxblood Scales with Bold AO + ScaleRim Crevices! ---
    m0, nt, out = new_mat(f"HP_Scales_{mode}")
    texc = nt.nodes.new("ShaderNodeTexCoord")
    vor = nt.nodes.new("ShaderNodeTexVoronoi")
    vor.feature = "DISTANCE_TO_EDGE"
    vor.inputs["Scale"].default_value = 8.5
    nt.links.new(texc.outputs["Object"], vor.inputs["Vector"])

    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 2.8
    noise.inputs["Detail"].default_value = 5.0
    nt.links.new(texc.outputs["Object"], noise.inputs["Vector"])

    if mode == "normal":
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.28
        bump.inputs["Distance"].default_value = 0.045
        nt.links.new(vor.outputs["Distance"], bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    elif mode == "roughness":
        emit = nt.nodes.new("ShaderNodeEmission")
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].position = 0.0
        ramp.color_ramp.elements[0].color = (0.62, 0.62, 0.62, 1.0)
        ramp.color_ramp.elements[1].position = 0.30
        ramp.color_ramp.elements[1].color = (0.42, 0.42, 0.42, 1.0)
        nt.links.new(vor.outputs["Distance"], ramp.inputs["Fac"])
        nt.links.new(ramp.outputs["Color"], emit.inputs["Color"])
        nt.links.new(emit.outputs["Emission"], out.inputs["Surface"])
    else:
        emit = nt.nodes.new("ShaderNodeEmission")
        ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
        ao.samples = 16
        ao.inputs["Distance"].default_value = 0.95
        ao.only_local = False

        # Calibrated deep crimson linear RGB (matches dragon_03_red_epic.png rich oxblood/crimson!)
        col_ramp = nt.nodes.new("ShaderNodeValToRGB")
        col_ramp.color_ramp.elements[0].position = 0.22
        col_ramp.color_ramp.elements[0].color = (0.145, 0.014, 0.011, 1.0)   # rich deep crimson
        col_ramp.color_ramp.elements[1].position = 0.80
        col_ramp.color_ramp.elements[1].color = (0.310, 0.036, 0.022, 1.0)   # warm terracotta-red crest
        nt.links.new(noise.outputs["Fac"], col_ramp.inputs["Fac"])

        # Micro-scale seam lines
        vor_ramp = nt.nodes.new("ShaderNodeValToRGB")
        vor_ramp.color_ramp.elements[0].position = 0.0
        vor_ramp.color_ramp.elements[0].color = (0.42, 0.34, 0.34, 1.0)
        vor_ramp.color_ramp.elements[1].position = 0.14
        vor_ramp.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)
        nt.links.new(vor.outputs["Distance"], vor_ramp.inputs["Fac"])

        mix1 = nt.nodes.new("ShaderNodeMix")
        mix1.data_type = "RGBA"
        mix1.blend_type = "MULTIPLY"
        mix1.inputs["Factor"].default_value = 0.55
        nt.links.new(col_ramp.outputs["Color"], mix1.inputs[6])
        nt.links.new(vor_ramp.outputs["Color"], mix1.inputs[7])

        # Multiply ScaleRim (paints crisp dark crevice line underneath every overlapping armor plate!)
        rim_attr = nt.nodes.new("ShaderNodeAttribute")
        rim_attr.attribute_name = "ScaleRim"
        mix_rim = nt.nodes.new("ShaderNodeMix")
        mix_rim.data_type = "RGBA"
        mix_rim.blend_type = "MULTIPLY"
        mix_rim.inputs["Factor"].default_value = 0.92
        nt.links.new(mix1.outputs[2], mix_rim.inputs[6])
        nt.links.new(rim_attr.outputs["Color"], mix_rim.inputs[7])

        # Deep crisp Cycles Ambient Occlusion crevices
        ao_ramp = nt.nodes.new("ShaderNodeValToRGB")
        ao_ramp.color_ramp.elements[0].position = 0.22
        ao_ramp.color_ramp.elements[0].color = (0.06, 0.015, 0.015, 1.0)     # rich dark oxblood shadow!
        ao_ramp.color_ramp.elements[1].position = 0.88
        ao_ramp.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)
        nt.links.new(ao.outputs["AO"], ao_ramp.inputs["Fac"])

        mix_ao = nt.nodes.new("ShaderNodeMix")
        mix_ao.data_type = "RGBA"
        mix_ao.blend_type = "MULTIPLY"
        mix_ao.inputs["Factor"].default_value = 0.95
        nt.links.new(mix_rim.outputs[2], mix_ao.inputs[6])
        nt.links.new(ao_ramp.outputs["Color"], mix_ao.inputs[7])

        # Warm sunlit ridge highlight via Geometry Pointiness
        geom = nt.nodes.new("ShaderNodeNewGeometry")
        pt_ramp = nt.nodes.new("ShaderNodeValToRGB")
        pt_ramp.color_ramp.elements[0].position = 0.50
        pt_ramp.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
        pt_ramp.color_ramp.elements[1].position = 0.62
        pt_ramp.color_ramp.elements[1].color = (0.14, 0.032, 0.016, 1.0)
        nt.links.new(geom.outputs["Pointiness"], pt_ramp.inputs["Fac"])

        mix_hi = nt.nodes.new("ShaderNodeMix")
        mix_hi.data_type = "RGBA"
        mix_hi.blend_type = "ADD"
        mix_hi.inputs["Factor"].default_value = 0.55
        nt.links.new(mix_ao.outputs[2], mix_hi.inputs[6])
        nt.links.new(pt_ramp.outputs["Color"], mix_hi.inputs[7])

        nt.links.new(mix_hi.outputs[2], emit.inputs["Color"])
        nt.links.new(emit.outputs["Emission"], out.inputs["Surface"])
    mats.append(m0)

    # --- Slot 1: Deep Mahogany-Crimson Translucent-Look Wing Membranes ---
    m1, nt, out = new_mat(f"HP_Membrane_{mode}")
    texc = nt.nodes.new("ShaderNodeTexCoord")
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 5.0
    noise.inputs["Detail"].default_value = 6.0
    nt.links.new(texc.outputs["Object"], noise.inputs["Vector"])

    if mode == "normal":
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.16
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
        ao.inputs["Distance"].default_value = 1.85
        ao_r = nt.nodes.new("ShaderNodeValToRGB")
        ao_r.color_ramp.elements[0].position = 0.25
        ao_r.color_ramp.elements[0].color = (0.045, 0.007, 0.006, 1.0)
        ao_r.color_ramp.elements[1].position = 0.90
        ao_r.color_ramp.elements[1].color = (0.26, 0.042, 0.025, 1.0)
        nt.links.new(ao.outputs["AO"], ao_r.inputs["Fac"])

        rim_attr = nt.nodes.new("ShaderNodeAttribute")
        rim_attr.attribute_name = "ScaleRim"
        mix_w = nt.nodes.new("ShaderNodeMix")
        mix_w.data_type = "RGBA"
        mix_w.blend_type = "MULTIPLY"
        mix_w.inputs["Factor"].default_value = 0.72
        nt.links.new(ao_r.outputs["Color"], mix_w.inputs[6])
        nt.links.new(rim_attr.outputs["Color"], mix_w.inputs[7])
        nt.links.new(mix_w.outputs[2], emit.inputs["Color"])
        nt.links.new(emit.outputs["Emission"], out.inputs["Surface"])
    mats.append(m1)

    # --- Slot 2: Flame-Curved Horns (Dark volcanic charcoal base -> burnt bronze -> fiery glowing orange tips!) ---
    m2, nt, out = new_mat(f"HP_Horns_{mode}")
    if mode == "normal":
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    elif mode == "roughness":
        emit = nt.nodes.new("ShaderNodeEmission")
        emit.inputs["Color"].default_value = (0.30, 0.30, 0.30, 1.0)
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
        mix_ao.inputs["Factor"].default_value = 0.35
        nt.links.new(attr.outputs["Color"], mix_ao.inputs[6])
        nt.links.new(ao.outputs["AO"], mix_ao.inputs[7])
        nt.links.new(mix_ao.outputs[2], emit.inputs["Color"])
        nt.links.new(emit.outputs["Emission"], out.inputs["Surface"])
    mats.append(m2)

    # --- Slot 3: Dark Obsidian Claws, Wing-Thumb Claws, Tip Claws & Spurs ---
    m3, nt, out = new_mat(f"HP_Claws_{mode}")
    if mode == "normal":
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    elif mode == "roughness":
        emit = nt.nodes.new("ShaderNodeEmission")
        emit.inputs["Color"].default_value = (0.22, 0.22, 0.22, 1.0)
        nt.links.new(emit.outputs["Emission"], out.inputs["Surface"])
    else:
        emit = nt.nodes.new("ShaderNodeEmission")
        emit.inputs["Color"].default_value = (0.022, 0.015, 0.014, 1.0)
        nt.links.new(emit.outputs["Emission"], out.inputs["Surface"])
    mats.append(m3)

    # --- Slot 4: Fiery Molten-Orange Glowing Eyes ---
    m4, nt, out = new_mat(f"HP_Eyes_{mode}")
    if mode == "normal":
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    elif mode == "roughness":
        emit = nt.nodes.new("ShaderNodeEmission")
        emit.inputs["Color"].default_value = (0.08, 0.08, 0.08, 1.0)
        nt.links.new(emit.outputs["Emission"], out.inputs["Surface"])
    else:
        emit = nt.nodes.new("ShaderNodeEmission")
        emit.inputs["Color"].default_value = (1.0, 0.50, 0.04, 1.0)
        nt.links.new(emit.outputs["Emission"], out.inputs["Surface"])
    mats.append(m4)

    return mats


def assign_mat_slots(obj, mats):
    obj.data.materials.clear()
    for m in mats:
        obj.data.materials.append(m)


# ---------------------------------------------------------------------------
# 5. Cycles 1024x1024 Texture Baking
# ---------------------------------------------------------------------------
def bake_textures(high_obj, low_obj, tex_dir: str, base_name: str, tex_size=1024):
    os.makedirs(tex_dir, exist_ok=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.use_denoising = False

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
        scene.render.bake.cage_extrusion = 0.55
        scene.render.bake.max_ray_distance = 1.15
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

    n_nrm = fnt.nodes.new("ShaderNodeTexImage")
    n_nrm.image = img_normal
    n_nmap = fnt.nodes.new("ShaderNodeNormalMap")
    n_nmap.inputs["Strength"].default_value = 1.35
    fnt.links.new(n_nrm.outputs["Color"], n_nmap.inputs["Color"])
    fnt.links.new(n_nmap.outputs["Normal"], fbsdf.inputs["Normal"])

    if "Specular IOR Level" in fbsdf.inputs:
        fbsdf.inputs["Specular IOR Level"].default_value = 0.48
    if "Coat Weight" in fbsdf.inputs:
        fbsdf.inputs["Coat Weight"].default_value = 0.16
        fbsdf.inputs["Coat Roughness"].default_value = 0.28

    low_obj.data.materials.clear()
    low_obj.data.materials.append(final_mat)

    eye_mat = bpy.data.materials.new("Mat_DragonV2_Red_Eyes")
    ebsdf = eye_mat.node_tree.nodes["Principled BSDF"]
    ebsdf.inputs["Base Color"].default_value = (1.0, 0.56, 0.04, 1.0)
    ebsdf.inputs["Roughness"].default_value = 0.06
    ebsdf.inputs["Emission Color"].default_value = (1.0, 0.54, 0.03, 1.0)
    ebsdf.inputs["Emission Strength"].default_value = 5.0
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
    add_bone("Head", A.p_head, A.p_head + Vector((0, -2.5, -0.15)), "Neck")
    add_bone("Jaw", A.p_jaw, A.p_jaw + Vector((0, -2.1, -0.15)), "Head")

    add_bone("Tail1", A.p_pelvis, A.p_tail_2, "Body")
    add_bone("Tail2", A.p_tail_2, A.p_tail_3, "Tail1")
    add_bone("Tail3", A.p_tail_3, A.p_tail_tip + Vector((0, 2.4, 1.0)), "Tail2")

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

        is_wing_r = (p.x > 2.45 and p.z > 3.2) or (p.x > 1.40 and p.z > 6.30)
        is_wing_l = (p.x < -2.45 and p.z > 3.2) or (p.x < -1.40 and p.z > 6.30)
        is_head = (p.z > 9.35 and p.y < -2.4 and abs(p.x) < 2.95)
        is_tail = (p.y > 3.55 and abs(p.x) < 2.55)

        if is_head:
            if p.z < A.p_head.z - 0.42 and p.y < A.p_head.y - 0.15 and abs(p.x) < 0.78:
                w["Jaw"] = 0.85
                w["Head"] = 0.15
            else:
                w["Head"] = 1.0
        elif is_wing_r or is_wing_l:
            side = "R" if is_wing_r else "L"
            ax = abs(p.x)
            if ax < 2.25:
                t = max(0.0, min(1.0, (ax - 1.15) / 1.10))
                w["Body"] = 1.0 - t
                w[f"Wing{side}_Shoulder"] = t
            elif ax < 6.8:
                t = max(0.0, min(1.0, (ax - 5.0) / 1.8))
                w[f"Wing{side}_Shoulder"] = 1.0 - t
                w[f"Wing{side}_Outer"] = t
            else:
                w[f"Wing{side}_Outer"] = 1.0
        elif is_tail:
            y = p.y
            if y < 8.4:
                t = max(0.0, min(1.0, (y - 3.5) / 4.9))
                w["Body"] = (1.0 - t) * 0.55
                w["Tail1"] = 1.0 - (1.0 - t) * 0.55
            elif y < 13.0:
                t = max(0.0, min(1.0, (y - 8.4) / 4.6))
                w["Tail1"] = 1.0 - t
                w["Tail2"] = t
            else:
                t = max(0.0, min(1.0, (y - 13.0) / 3.8))
                w["Tail2"] = 1.0 - t
                w["Tail3"] = t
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
                if bn.startswith("Leg") and p.z < 3.5:
                    d *= 0.52
                raw[bn] = math.exp(-(d * d) / 1.35)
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

    # --- Frame 1: STANDING (symmetrical proud turnaround stance) ---
    bpy.context.scene.frame_set(1)
    clear_pose()
    set_world_rot("WingR_Shoulder", 4, -6, 18)
    set_world_rot("WingR_Outer", -4, 6, 10)
    set_world_rot("WingL_Shoulder", 4, 6, -18)
    set_world_rot("WingL_Outer", -4, -6, -10)
    set_world_rot("Tail2", 18, 0, 0)
    set_world_rot("Tail3", 28, 0, 0)
    key_all(1)

    # --- Frame 10: CONCEPT HERO POSE (Camera at azim=+44 deg -> dragon faces LEFT like dragon_03_red_epic.png!) ---
    #   - Near wing (+X Right): unfurled HUGE & HIGH sweeping dramatically across the upper-right of the image!
    #   - Far wing (-X Left): arched proudly OUTWARD & UPWARD behind the horns on the upper-left!
    #   - Head: turned proudly slightly toward camera (+Z yaw turns -Y snout toward +X camera!)
    #   - Tail: sweeps backward then curls gracefully UPWARD (+X pitch!) into the iconic barbed C-hook!
    bpy.context.scene.frame_set(10)
    clear_pose()
    set_world_rot("Neck", -2, 0, 10)
    set_world_rot("Head", 4, 0, 16)
    # Near wing (+X Right): sweeping high, open & back-right across upper right half of frame!
    set_world_rot("WingR_Shoulder", 4, -8, 16)
    set_world_rot("WingR_Outer", -6, 4, 8)
    # Far wing (-X Left): proudly spread back-left behind horns so full upper-left wing arch shows!
    set_world_rot("WingL_Shoulder", -6, 14, -12)
    set_world_rot("WingL_Outer", -8, -14, -18)
    # Iconic upward-curling C-hook tail (+X rotation lifts +Y tail UPWARD!)
    set_world_rot("Tail1", 10, 0, -10)
    set_world_rot("Tail2", 44, 0, -18)
    set_world_rot("Tail3", 66, 0, -14)
    key_all(10)

    # --- Frame 20: FLYING POSE ---
    bpy.context.scene.frame_set(20)
    clear_pose()
    pb["Root"].location = Vector((0, 0, 3.0))
    set_world_rot("Body", -8, 0, 0)
    set_world_rot("Neck", 24, 0, 0)
    set_world_rot("Head", -16, 0, 0)
    set_world_rot("Jaw", 12, 0, 0)
    set_world_rot("Tail1", -6, 0, 4)
    set_world_rot("Tail2", 6, 0, -8)
    set_world_rot("Tail3", 10, 0, -6)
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
    A = DragonAnatomy()

    print("[1/6] Building continuous voxel-remeshed organic muscular body...")
    body_high = create_organic_muscle_volumes(A)
    body_high.data.calc_loop_triangles()
    print(f"      Body HighPoly (fused organic): {len(body_high.data.loop_triangles)} tris")

    print("[2/6] Building High-Poly bold overlapping scale armor & features...")
    scales_high = build_highpoly_scales(A)
    feat_high = build_silhouette_features(A, is_highpoly=True)

    # Duplicate clean organic body BEFORE assigning temp slots & joining scales!
    body_low = body_high.copy()
    body_low.data = body_high.data.copy()
    body_low.name = "DragonBody_Low"
    bpy.context.collection.objects.link(body_low)

    # CRITICAL FIX: Ensure all 3 High-Poly objects share identical 5 material slots & color attributes BEFORE join()!
    for o in (body_high, scales_high, feat_high):
        ensure_placeholder_slots(o, 5)
        ensure_color_attr(o.data, "FlameGrad", (1.0, 1.0, 1.0, 1.0))
        ensure_color_attr(o.data, "ScaleRim", (1.0, 1.0, 1.0, 1.0))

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

    eye_face_mask_low = [f.material_index == 4 for f in feat_low.data.polygons]
    n_body_polys = len(body_low.data.polygons)

    bpy.ops.object.select_all(action="DESELECT")
    body_low.select_set(True)
    feat_low.select_set(True)
    bpy.context.view_layer.objects.active = body_low
    bpy.ops.object.join()
    low_obj = body_low
    low_obj.name = base_name

    for p in low_obj.data.polygons:
        p.use_smooth = True

    low_obj.data.calc_loop_triangles()
    total_tris = len(low_obj.data.loop_triangles)
    print(f"      Unified Game Mesh: {total_tris} tris (budget <= 20,000: {total_tris <= 20000})")

    print("[4/6] Smart UV unwrapping unified game mesh (larger continuous islands)...")
    bpy.ops.object.select_all(action="DESELECT")
    low_obj.select_set(True)
    bpy.context.view_layer.objects.active = low_obj
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66.0), island_margin=0.005, area_weight=0.75)
    bpy.ops.object.mode_set(mode="OBJECT")

    print("[5/6] Baking 1024x1024 Albedo/AO, Normal, and Roughness textures in Cycles CPU...")
    bake_textures(high_obj, low_obj, tex_dir, base_name, tex_size=1024)

    for idx_f, is_eye in enumerate(eye_face_mask_low):
        if is_eye:
            low_obj.data.polygons[n_body_polys + idx_f].material_index = 1

    bpy.data.objects.remove(high_obj, do_unlink=True)
    for m in list(bpy.data.meshes):
        if m.users == 0:
            bpy.data.meshes.remove(m)
    for mt in list(bpy.data.materials):
        if mt.users == 0:
            bpy.data.materials.remove(mt)

    print("[6/6] Rigging with contract Armature & authoring Standing/ConceptHero/Flying poses...")
    arm_obj = rig_and_pose_dragon(A, low_obj)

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

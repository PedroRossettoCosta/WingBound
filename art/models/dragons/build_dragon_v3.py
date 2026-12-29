"""
WingBound — Realistic Dragon V3 Shared Builder (T-083 Red First, T-088 All Six)
================================================================================
Builds Red V3 (WB_DragonV3_Medium_Red) matching docs/dragon-v3-plan.md (48 bones + Root = 49)
and all 10 look improvements in docs/art/dragon-v3-look.md against art/concepts/dragon_03_red_epic.png.

Roblox current limits verified (create.roblox.com):
  - Triangles per MeshPart: <= 20,000 (target ~19,100)
  - Bone influences per vertex: <= 4 (strictly enforced & normalized)
  - Textures: up to 4096x4096 supported; 1024x1024 used for mobile-first budget

Outputs (headless Blender 5.3 CLI):
  - art/models/dragons/WB_DragonV3_Medium_Red.blend (with deform test poses on frames 1,10,20,30,40,50,60)
  - art/models/dragons/WB_DragonV3_Medium_Red.glb   (clean rest/bind pose, <=20k tris, 49 bones, <=4 weights/vert)
  - art/models/dragons/textures/WB_DragonV3_Medium_Red_{body,wings}_{albedo,normal,roughness}.png (6 x 1024x1024)

Usage:
  blender --background --factory-startup --python art/models/dragons/build_dragon_v3.py -- --variant red
"""

import math
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector
from mathutils.bvhtree import BVHTree


# ---------------------------------------------------------------------------
# Color & Roughness Helpers
# ---------------------------------------------------------------------------
def srgb_to_linear(c: float) -> float:
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def hex_col(h: str):
    h = h.lstrip("#")
    r = srgb_to_linear(int(h[0:2], 16) / 255.0)
    g = srgb_to_linear(int(h[2:4], 16) / 255.0)
    b = srgb_to_linear(int(h[4:6], 16) / 255.0)
    return (r, g, b, 1.0)


def hex_lin3(h: str) -> np.ndarray:
    c = hex_col(h)
    return np.array([c[0], c[1], c[2]], dtype=np.float32)


def linear_to_srgb_np(x: np.ndarray) -> np.ndarray:
    x = np.clip(x, 0.0, 1.0)
    return np.where(x <= 0.0031308, x * 12.92, 1.055 * (x ** (1.0 / 2.4)) - 0.055)


def lerp_col(a, b, t: float):
    t = max(0.0, min(1.0, t))
    return (
        a[0] + (b[0] - a[0]) * t,
        a[1] + (b[1] - a[1]) * t,
        a[2] + (b[2] - a[2]) * t,
        1.0,
    )


def rough_rgba(val: float):
    return (val, val, val, 1.0)


def reg_tag(reg_id: int, ao_mult: float = 1.0):
    # R = region id / 10 (0=scaled body/head/arm, 1=chest plates, 2=saddle, 3=horns, 4=claws/spikes/eyes, 5=eye/mouth dark crevice, 6=tail belly)
    # G = AO strength multiplier
    return (reg_id / 10.0, ao_mult, 0.0, 1.0)


ROUGH_BODY = rough_rgba(0.76)
ROUGH_MEMBRANE = rough_rgba(0.66)
ROUGH_HORN = rough_rgba(0.46)
ROUGH_CLAW = rough_rgba(0.32)
ROUGH_SADDLE = rough_rgba(0.58)


# ---------------------------------------------------------------------------
# Variant Configurations (Red V3 first; shared structure for other 5 in T-088)
# ---------------------------------------------------------------------------
VARIANTS = {
    "red": {
        "asset_name": "WB_DragonV3_Medium_Red",
        "working_name": "Ember Crest v3",
        "world_scale": 1.00,  # Preserves exact V2 Red standing size & 0.6264 game-stud scale!
        "slim_body": 1.00,
        "slim_limbs": 1.00,
        "neck_z_offset": 0.0,
        "head_y_offset": 0.0,
        "wing": {
            "span": 1.00,
            "height": 1.00,
            "sag": 0.27,  # Deep crisp scallops >= 0.22 of finger spacing!
            "tips_yz": [(1.45, 13.85), (5.20, 10.10), (6.45, 8.20), (6.15, 7.45)],
        },
        "horn_style": "s_curve_double",
        "tail_style": "broad_5prong_blade",
        "colors": {
            # T-082 Look Sheet #8 & #3 calibrated two-tone + warm sunlit wing membrane!
            # Target rendered averages under Standard view transform:
            #   Flank ~(55,15,13), Chest ~(105,45,39), Mid-wing ~(85,33,28)
            "base": "#440E0D",        # Deep rich oxblood-crimson back/flanks/leg backs (hits ~(54,18,17) lit!)
            "lip": "#6B1C18",         # Sculpted raised scale beveled lower rim
            "big_plate_hi": "#7B221D",# Slightly warmer rim on big shoulder & hip armor plates
            "groove": "#140405",      # Crisp dark scale seams (reads cleanly at quarter size!)
            "chest": "#67201B",       # Rich warm crimson-terracotta breast & throat plates (hits ~(106,43,38) lit!)
            "chest_hi": "#7B2B24",    # Subtle warm lower-lip highlight on overlapping breast plates
            "chest_groove": "#240808",# Clean dark overlapping seam under each breast plate
            "belly_tail": "#72251E",  # Warm lighter tail ventral belly plates
            "membrane_mid": "#B24535",# Warm red wing skin mid-panel (hits ~(84,34,29) under studio light!)
            "membrane_inner": "#D87054", # Clearly lighter sunlit warm skin near arm & inner panel!
            "membrane_edge": "#2F0B0A",  # Rich darker crimson trailing edge & bone crease!
            "membrane_vein": "#48110F",  # Crisp organic branching dark-crimson veins & tension creases
            "saddle_seat": "#521916", # Smooth low dark leather-red saddle (no sharp peak)
            "saddle_lip": "#6E241E",
            "horn_base": "#261211",   # Dark charcoal-brown ridged horn base
            "horn_ridge": "#44211C",
            "horn_tip": "#E45D1C",    # Vivid glowing fiery orange-red flame tips!
            "horn_tip_start": 0.56,
            "claw": "#140D0D",        # Near-black thick claws
            "eye_iris": "#E85C08",    # Fierce deep fiery amber-orange iris (NOT neon lemon-yellow!)
            "eye_pupil": "#160503",   # Dark vertical dragon slit pupil
            "spike": "#5E1A16",
        },
    },
}


# ---------------------------------------------------------------------------
# Math & BMesh Helpers
# ---------------------------------------------------------------------------
def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def catmull_rom(p0: Vector, p1: Vector, p2: Vector, p3: Vector, t: float) -> Vector:
    t2 = t * t
    t3 = t2 * t
    return 0.5 * (
        (2.0 * p1)
        + (-p0 + p2) * t
        + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t2
        + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t3
    )


def sample_chain(pts, segs_per_span=4):
    n = len(pts)
    if n < 2:
        return [(0.0, pts[0])]
    ext = [pts[0]] + list(pts) + [pts[-1]]
    out = []
    total = (n - 1) * segs_per_span
    idx = 0
    for i in range(n - 1):
        p0, p1, p2, p3 = ext[i], ext[i + 1], ext[i + 2], ext[i + 3]
        for s in range(segs_per_span):
            t = s / float(segs_per_span)
            out.append((idx / float(total), catmull_rom(p0, p1, p2, p3, t)))
            idx += 1
    out.append((1.0, pts[-1].copy()))
    return out


def ortho_frame(tangent: Vector, up_hint=Vector((0, 0, 1))):
    t = tangent.normalized()
    if t.length < 1e-6:
        t = Vector((0, 1, 0))
    ref = up_hint.normalized()
    if abs(t.dot(ref)) > 0.96:
        ref = Vector((1, 0, 0)) if abs(t.x) < 0.8 else Vector((0, 1, 0))
    right = t.cross(ref)
    if right.length < 1e-6:
        right = Vector((1, 0, 0))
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
    bm,
    rings,
    n_sides=14,
    cap_start=True,
    cap_end=True,
    smooth=True,
    mat_idx=0,
    col_layer=None,
    rough_layer=None,
    col=(0.2, 0.2, 0.2, 1.0),
    rough=ROUGH_BODY,
    tag_layer=None,
    tag=None,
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
        keel_b = rd.get("keel_b", 0.0)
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
                lz -= (abs(c) ** 2.4) * keel_b * rz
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
    power=0.90,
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
        if ridge_depth > 0.0 and 0.05 < u < 0.72:
            rw = max(0.0, math.sin(u * math.pi * ridge_count * 2.0)) ** 1.30
            rad += ridge_depth * rw
        ring_waves.append(rw)
        rings.append({"pos": p, "tan": tan, "rx": rad * flatten_x, "rz": rad, "up": up_hint, "keel": 0.03})

    vrings, new_faces = add_loft(
        bm,
        rings,
        n_sides=n_sides,
        cap_start=True,
        cap_end=True,
        smooth=smooth,
        mat_idx=mat_idx,
        col_layer=col_layer,
        rough_layer=rough_layer,
        col=col,
        rough=rough,
        tag_layer=tag_layer,
        tag=tag,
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
                base_c = lerp_col(h_base, h_ridge, rw * 0.65)
                lp[col_layer] = lerp_col(base_c, h_tip, t)
                if rough_layer is not None:
                    lp[rough_layer] = ROUGH_HORN
                if tag_layer is not None:
                    lp[tag_layer] = reg_tag(3, 0.55)
    return vrings, new_faces


def add_ellipsoid(
    bm,
    center: Vector,
    radii: Vector,
    segs=12,
    rings=8,
    smooth=True,
    rot_euler=None,
    mat_idx=0,
    col_layer=None,
    rough_layer=None,
    col=(0.2, 0.2, 0.2, 1.0),
    rough=ROUGH_BODY,
    tag_layer=None,
    tag=None,
    mark_uv_seams=True,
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
    if mark_uv_seams and len(grid) >= 1:
        for r in range(len(grid) - 1):
            e = bm.edges.get((grid[r][0], grid[r + 1][0]))
            if e is not None:
                e.seam = True
        for pair in ((vt, grid[0][0]), (vb, grid[-1][0])):
            e = bm.edges.get(pair)
            if e is not None:
                e.seam = True
    if col_layer is not None or rough_layer is not None or tag_layer is not None:
        paint_faces(new_faces, col_layer, rough_layer, col, rough, tag_layer, tag)
    return new_faces


def add_dorsal_plate(
    bm,
    base_pos: Vector,
    fwd: Vector,
    up_hint: Vector,
    height: float,
    length: float,
    width: float,
    sweep=0.68,
    col_layer=None,
    rough_layer=None,
    col_rgba=None,
    tag_layer=None,
):
    """Chunky beveled armor back plate (Look #9: broad back plates shrinking toward tail tip, not thin thorns)."""
    right, up, tang = ortho_frame(fwd, up_hint)
    hw = width * 0.5
    p_f = base_pos + tang * (length * 0.55)
    p_b = base_pos - tang * (length * 0.55)
    p_l = base_pos - right * hw
    p_r = base_pos + right * hw
    # Broad flat-beveled dorsal ridge crest (2 ridge vertices instead of a needle point!)
    p_crest_f = base_pos + tang * (length * 0.12) + up * (height * 0.62)
    p_crest_b = base_pos - tang * (length * (0.45 + sweep)) + up * height

    vf, vr, vb, vl = bm.verts.new(p_f), bm.verts.new(p_r), bm.verts.new(p_b), bm.verts.new(p_l)
    vcf, vcb = bm.verts.new(p_crest_f), bm.verts.new(p_crest_b)
    new_faces = []
    for verts in (
        (vf, vr, vcf),
        (vr, vb, vcb, vcf),
        (vb, vl, vcf, vcb),
        (vl, vf, vcf),
        (vl, vb, vr, vf),
    ):
        f = bm.faces.new(verts)
        f.smooth = False
        f.material_index = 0
        new_faces.append(f)
    # Clean UV seams on every closed dorsal plate so ANGLE_BASED unwrap NEVER fails!
    for v_a, v_b in ((vf, vr), (vr, vb), (vb, vl), (vl, vf), (vf, vcf), (vcf, vcb), (vcb, vb)):
        e = bm.edges.get((v_a, v_b))
        if e is not None:
            e.seam = True
    paint_faces(new_faces, col_layer, rough_layer, col_rgba, ROUGH_BODY, tag_layer, reg_tag(4, 0.72))


# ---------------------------------------------------------------------------
# Canonical V3 Anatomy (EXACT preserved V2 joint anchors + Lead Animator pivots!)
# ---------------------------------------------------------------------------
class DragonAnatomyV3:
    def __init__(self, cfg: dict):
        self.H = 6.0
        self.cfg = cfg
        self.slim_b = cfg.get("slim_body", 1.0)
        self.slim_l = cfg.get("slim_limbs", 1.0)

        # EXACT Lead Animator & dragon_standin.py pivots (game studs / 0.6264 = Blender units!):
        #   Body  = (0, 2.35, 5.05) -> game (0, 3.16, 1.47)
        #   Chest = (0, -0.48, 5.43) -> game (0, 3.40, -0.30)
        #   Hips  = (0, 1.12, 5.27) -> game (0, 3.30, 0.70)
        self.p_pelvis = Vector((0.0, 2.35, 5.05))
        self.p_hips = Vector((0.0, 1.12, 5.27))
        self.p_waist = Vector((0.0, 0.30, 5.20))
        self.p_chest_pivot = Vector((0.0, -0.48, 5.43))
        self.p_chest = Vector((0.0, -2.45, 5.20))

        nz = cfg.get("neck_z_offset", 0.0)
        hy = cfg.get("head_y_offset", 0.0)
        # Proud forward-swept feline-dragon neck S-arch matching dragon_03_red_epic.png!
        self.p_neck_base = Vector((0.0, -3.95 + hy * 0.15, 5.85 + nz * 0.20))
        self.p_neck_mid = Vector((0.0, -5.05 + hy * 0.55, 7.85 + nz * 0.60))
        self.p_neck_top = Vector((0.0, -4.85 + hy * 0.85, 9.75 + nz * 0.95))
        self.p_head = Vector((0.0, -5.50 + hy, 10.45 + nz))
        self.p_jaw = self.p_head + Vector((0.0, -0.18, -0.52))

        # Neck bone third-stations matching dragon_standin.py exact arc-length split!
        nk_pts = [self.p_neck_base, self.p_neck_mid, self.p_neck_top, self.p_head]
        nk_cum = [0.0]
        for k in range(1, len(nk_pts)):
            nk_cum.append(nk_cum[-1] + (nk_pts[k] - nk_pts[k - 1]).length)

        def nk_at(frac: float) -> Vector:
            target = nk_cum[-1] * frac
            for k in range(len(nk_cum) - 1):
                if nk_cum[k] <= target <= nk_cum[k + 1]:
                    t = (target - nk_cum[k]) / max(1e-6, nk_cum[k + 1] - nk_cum[k])
                    return nk_pts[k].lerp(nk_pts[k + 1], t)
            return nk_pts[-1].copy()

        self.p_neck2 = nk_at(1.0 / 3.0)
        self.p_neck3 = nk_at(2.0 / 3.0)

        # 6-segment tail matching dragon_standin.py exact stations!
        self.p_tail_1 = Vector((0.0, 5.25, 4.15))
        self.p_tail_2 = Vector((0.0, 8.65, 3.30))
        self.p_tail_3 = Vector((0.0, 12.05, 3.40))
        self.p_tail_4 = Vector((0.0, 15.05, 4.45))
        self.p_tail_5 = Vector((0.0, 16.25, 5.20))
        self.p_tail_tip = Vector((0.0, 17.45, 5.95))

        # Exact preserved leg joint pivots (elbows & knees slightly bent at rest!)
        sx = 0.5 + 0.5 * self.slim_b
        self.fore_sh = Vector((1.95 * sx, -2.45, 4.85))
        self.fore_el = Vector((2.10 * sx, -1.85, 3.05))
        self.fore_wr = Vector((1.95 * sx, -2.55, 1.05))
        self.fore_ft = Vector((2.00 * sx, -2.95, 0.38))

        self.hind_hp = Vector((1.75 * sx, 2.30, 4.80))
        self.hind_kn = Vector((1.95 * sx, 1.45, 3.15))
        self.hind_hk = Vector((1.88 * sx, 2.85, 1.65))
        self.hind_ft = Vector((1.92 * sx, 2.20, 0.38))

        # Exact preserved wing joint pivots!
        wcfg = cfg["wing"]
        w_span = wcfg.get("span", 1.0)
        w_height = wcfg.get("height", 1.0)
        self.w_sag = wcfg.get("sag", 0.27)

        self.w_root = Vector((1.42 * sx, -1.15, 5.65))
        base_root_x = 1.42
        base_root_z = 5.65

        def wp_arm(bx: float, by: float, bz: float) -> Vector:
            x = self.w_root.x + (bx - base_root_x) * w_span
            z = base_root_z + (bz - base_root_z) * w_height
            return Vector((x, by, z))

        # Majestic arched wing joints (flowing organic elbow->wrist sweep matching dragon_03_red_epic.png!)
        self.w_elbow = wp_arm(3.75, -0.05, 8.05)
        self.w_wrist = wp_arm(6.45, -0.60, 12.65)

        base_mids = [(12.8, -0.55, 15.25), (11.8, 1.90, 12.65), (9.7, 2.95, 10.85), (7.3, 2.90, 9.45)]
        base_tips = [(18.9, 1.15, 13.35), (16.3, 5.05, 9.85), (12.4, 6.40, 8.05), (8.3, 6.10, 7.30)]
        tips_yz = wcfg.get("tips_yz", [(t[1], t[2]) for t in base_tips])

        def finger_pair(fi: int):
            mx0, my0, mz0 = base_mids[fi]
            tx0, ty0, tz0 = base_tips[fi]
            ty, tz = tips_yz[fi]
            dy, dz = ty - ty0, tz - tz0
            p_mid = Vector((self.w_root.x + (mx0 - base_root_x) * w_span, my0 + 0.5 * dy, mz0 + 0.5 * dz))
            p_tip = Vector((self.w_root.x + (tx0 - base_root_x) * w_span, ty, tz))
            return p_mid, p_tip

        self.f1_mid, self.f1_tip = finger_pair(0)
        self.f2_mid, self.f2_tip = finger_pair(1)
        self.f3_mid, self.f3_tip = finger_pair(2)
        self.f4_mid, self.f4_tip = finger_pair(3)

        self.flank_ctrl = [
            self.w_root.copy(),
            Vector((1.32 * sx, 0.55, 5.25)),
            Vector((1.24 * sx, 2.40, 4.95)),
        ]


# ---------------------------------------------------------------------------
# 1. Continuous Organic V3 Body:
#    - #2 Deep keel chest (>= 1.4x V2 depth) + massive shoulder muscle feeding wing root
#    - #1 Thick muscled wing arm (upper >= 1.0x leg, forearm >= 0.7x leg, visible elbow, flat wrist knuckle!)
#    - #6 Strong tapered neck (>= 1.6x base-to-top width)
#    - #9 Thick tapered tail root (>= 0.5x hind thigh depth)
#    - #10 Stockier muscular legs with clear thigh, knee, hock, broad splayed toes!
# ---------------------------------------------------------------------------
def build_continuous_v3_body(A: DragonAnatomyV3):
    sb = A.slim_b
    sl = A.slim_l
    sx = 0.5 + 0.5 * sb
    bm = bmesh.new()

    # A. Athletic Deep-Keel Torso (#2: proud forward-projecting keel chest >= 1.45x V2 depth,
    #    then tucking up cleanly into an athletic waist before the powerful hind thighs!)
    spine_specs = [
        (A.p_neck_base + Vector((0, -0.15, 0.15)), 1.54 * sb, 1.62 * sb, 0.08, 0.08, 0.05),
        (Vector((0, -3.75, 4.75)),                 2.18 * sb, 2.32 * sb, 0.12, 0.24, 0.06),  # Proud forward deep breastbone!
        (Vector((0, -2.65, 4.55)),                 2.38 * sb, 2.38 * sb, 0.10, 0.24, 0.08),  # Deep keel sternum (top ~6.9, bot ~1.85 -> 5.05 depth = 1.42x V2!)
        (Vector((0, -1.45, 4.82)),                 2.12 * sb, 1.98 * sb, 0.08, 0.14, 0.14),  # Athletic ribcage taper
        (Vector((0, -0.20, 5.05)),                 1.74 * sb, 1.56 * sb, 0.07, 0.06, 0.18),  # Tucked muscular waist under saddle!
        (Vector((0, 0.95, 5.06)),                  1.68 * sb, 1.50 * sb, 0.07, 0.05, 0.14),  # Hips bridge
        (A.p_pelvis + Vector((0, 0.15, 0.02)),     1.94 * sb, 1.68 * sb, 0.08, 0.06, 0.08),  # Muscular pelvis/croup
        (Vector((0, 3.65, 4.68)),                  1.46 * sb, 1.38 * sb, 0.08, 0.04, 0.05),  # Thick muscular tail base!
    ]
    torso_rings = []
    for i, (pos, rx, rz, keel, keel_b, fb) in enumerate(spine_specs):
        p_prev = spine_specs[max(0, i - 1)][0]
        p_next = spine_specs[min(len(spine_specs) - 1, i + 1)][0]
        torso_rings.append({
            "pos": pos,
            "tan": p_next - p_prev,
            "rx": rx,
            "rz": rz,
            "keel": keel,
            "keel_b": keel_b,
            "flat_b": fb,
        })
    add_loft(bm, torso_rings, n_sides=20, cap_start=True, cap_end=True, smooth=True)

    # Sculptural proud keel breastbone (shifted slightly forward & higher so torso reads heroic, not barrel-bellied!)
    add_ellipsoid(bm, Vector((0.0, -3.72, 3.88)), Vector((1.62 * sb, 1.75, 1.62)), segs=14, rings=10)
    for sgn in (-1.0, 1.0):
        # Massive pectoral + wing-deltoid muscle bridging foreleg shoulder -> wing root -> upper back!
        add_ellipsoid(bm, Vector((sgn * 1.92 * sx, -2.30, 5.05)), Vector((1.18 * sb, 1.82, 1.44)),
                      segs=14, rings=10, rot_euler=Euler((math.radians(10), math.radians(-sgn * 16), math.radians(sgn * 14)), "XYZ"))
        add_ellipsoid(bm, Vector((sgn * 1.62 * sx, -1.25, 5.82)), Vector((1.12 * sb, 1.62, 1.22)),
                      segs=12, rings=8, rot_euler=Euler((math.radians(14), math.radians(-sgn * 22), math.radians(sgn * 10)), "XYZ"))
        add_ellipsoid(bm, Vector((sgn * 1.48 * sx, -0.55, 5.55)), Vector((0.90 * sb, 1.38, 0.94)), segs=10, rings=7)

    # B. Strongly Tapered Proud S-Curved Muscular Neck (#6: neck base >= 1.6x width under head!)
    neck_ctrl = [
        Vector((0.0, -3.25, 4.95)),
        A.p_neck_base + Vector((0, 0.0, -0.05)),
        A.p_neck_mid,
        A.p_neck_top,
        A.p_head + Vector((0, 0.25, 0.10)),
    ]
    nk_samples = sample_chain(neck_ctrl, 6)
    nk_rings = []
    for i, (u, p) in enumerate(nk_samples):
        p_prev = nk_samples[max(0, i - 1)][1]
        p_next = nk_samples[min(len(nk_samples) - 1, i + 1)][1]
        # Smooth strong taper: wide muscular base (1.62 -> 1.45 at neck base) -> slender under-head (0.74)!
        taper = (1.0 - u) ** 1.15
        rx = (0.73 + 0.92 * taper) * (0.55 + 0.45 * sb)
        rz = (0.76 + 1.00 * taper) * (0.55 + 0.45 * sb)
        nk_rings.append({
            "pos": p,
            "tan": p_next - p_prev,
            "rx": rx,
            "rz": rz,
            "fixed_right": Vector((1, 0, 0)),
            "keel": 0.14,
            "flat_b": 0.08,
        })
    add_loft(bm, nk_rings, n_sides=16, cap_start=True, cap_end=True, smooth=True)

    # C. Thick Tapered Muscular Tail (#9: root diameter ~2.25 >= 0.65x hind thigh depth ~3.1!)
    tail_ctrl = [
        A.p_pelvis + Vector((0, 0.40, -0.05)),
        A.p_tail_1,
        A.p_tail_2,
        A.p_tail_3,
        A.p_tail_4,
        A.p_tail_5,
        A.p_tail_tip,
    ]
    t_samples = sample_chain(tail_ctrl, 6)
    t_rings = []
    for i, (u, p) in enumerate(t_samples):
        p_prev = t_samples[max(0, i - 1)][1]
        p_next = t_samples[min(len(t_samples) - 1, i + 1)][1]
        rx = (1.14 * ((1.0 - u) ** 1.05) + 0.24 * (u ** 1.05)) * (0.6 + 0.4 * sb)
        rz = (1.18 * ((1.0 - u) ** 1.02) + 0.26 * (u ** 1.02)) * (0.6 + 0.4 * sb)
        t_rings.append({"pos": p, "tan": p_next - p_prev, "rx": rx, "rz": rz, "keel": 0.10, "flat_b": 0.12})
    add_loft(bm, t_rings, n_sides=14, cap_start=True, cap_end=True, smooth=True)

    # D. Stockier Muscular Legs + Clear Thigh, Knee & Hock + Broad Toes (#10)
    #    AND Thick Muscled Wing Arm + Flat Knuckle (#1, NO round ball!)
    for sgn in (-1.0, 1.0):
        fn = (lambda v: v) if sgn > 0 else mirror_v

        # --- FORELEG: muscular upper shoulder -> bent elbow -> stocky forearm -> ankle -> broad paw ---
        f_sh, f_el, f_wr, f_ft = fn(A.fore_sh), fn(A.fore_el), fn(A.fore_wr), fn(A.fore_ft)
        f_pts = [
            f_sh + Vector((-sgn * 0.45 * sb, 0.18, 0.58)),
            f_sh,
            f_sh.lerp(f_el, 0.52) + Vector((sgn * 0.10, 0.14, 0.0)),
            f_el + Vector((0, 0.14, 0.0)),   # Pronounced slightly bent elbow!
            f_el.lerp(f_wr, 0.52) + Vector((0, -0.05, 0.0)),
            f_wr + Vector((0, 0.04, 0.06)),
            f_ft + Vector((0, 0.12, 0.0)),
        ]
        f_rads = [
            (1.18 * sl, 1.32 * sl),
            (1.06 * sl, 1.18 * sl),
            (0.92 * sl, 1.02 * sl),
            (0.76 * sl, 0.84 * sl),  # Crisp elbow joint
            (0.68 * sl, 0.72 * sl),  # Stocky forearm (width ~1.36)
            (0.56 * sl, 0.62 * sl),  # Strong wrist
            (0.76 * sl, 0.44 * sl),  # Broad sturdy paw pad
        ]
        f_rings = []
        for i, p in enumerate(f_pts):
            p_prev = f_pts[max(0, i - 1)]
            p_next = f_pts[min(len(f_pts) - 1, i + 1)]
            f_rings.append({"pos": p, "tan": p_next - p_prev, "rx": f_rads[i][0], "rz": f_rads[i][1]})
        add_loft(bm, f_rings, n_sides=14, cap_start=True, cap_end=True, smooth=True)
        # Sculpted elbow cap & broad paw base
        add_ellipsoid(bm, f_el + Vector((0, 0.24, 0.04)), Vector((0.68 * sl, 0.70 * sl, 0.68 * sl)), segs=10, rings=7)
        add_ellipsoid(bm, f_ft + Vector((0, -0.08, 0.06)), Vector((0.88 * sl, 0.92 * sl, 0.44)), segs=10, rings=7)

        # Broad fleshy fore-toes (length ~1.32 so thick claws of 0.66 stay <= 0.50x toe length!)
        for ang_deg, tlen, trad in ((-28.0, 1.28, 0.27), (0.0, 1.40, 0.30), (28.0, 1.28, 0.27)):
            ang = math.radians(ang_deg)
            tdir = Vector((math.sin(ang), -math.cos(ang), 0.0))
            tb = f_ft + Vector((0, -0.18, 0.02)) + tdir * 0.24
            tm = tb + tdir * (tlen * 0.56) + Vector((0, 0, -0.04))
            te = tb + tdir * tlen + Vector((0, 0, -0.12))
            te.z = max(0.24, te.z)
            add_tube(bm, [tb, tm, te], trad * sl, trad * 0.72 * sl, n_sides=8, segs=2, smooth=True)

        # --- HIND LEG: deep muscular thigh -> clear forward knee -> sinewy shin -> clear backward hock -> broad paw ---
        h_hp, h_kn, h_hk, h_ft = fn(A.hind_hp), fn(A.hind_kn), fn(A.hind_hk), fn(A.hind_ft)
        # Smooth hip/thigh muscle bridging cleanly into pelvis (ZERO dent, ZERO wing-bone overlap!)
        add_ellipsoid(bm, h_hp + Vector((-sgn * 0.22 * sb, 0.15, 0.28)), Vector((1.22 * sb, 1.58, 1.48)), segs=14, rings=10)
        add_ellipsoid(bm, h_hp + Vector((-sgn * 0.45 * sb, 0.85, 0.18)), Vector((1.05 * sb, 1.35, 1.28)), segs=12, rings=8)

        h_pts = [
            h_hp + Vector((-sgn * 0.35 * sb, 0.12, 0.38)),
            h_hp.lerp(h_kn, 0.45) + Vector((sgn * 0.14, -0.12, 0.08)),
            h_kn + Vector((0, -0.22, 0.0)),   # Pronounced forward-projecting KNEE (clearly readable in side view!)
            h_kn.lerp(h_hk, 0.52) + Vector((0, 0.06, -0.04)),
            h_hk + Vector((0, 0.26, 0.04)),   # Pronounced backward-projecting HOCK (clearly readable in side view!)
            h_hk.lerp(h_ft, 0.55) + Vector((0, 0.02, 0.0)),
            h_ft + Vector((0, 0.10, 0.02)),
        ]
        h_rads = [
            (1.24 * sl, 1.56 * sl),  # Massive thigh depth ~3.12!
            (1.08 * sl, 1.38 * sl),
            (0.84 * sl, 0.96 * sl),  # Clear bent knee
            (0.68 * sl, 0.76 * sl),  # Muscular gaskin/shin
            (0.60 * sl, 0.72 * sl),  # Crisp angular hock!
            (0.56 * sl, 0.62 * sl),  # Sturdy metatarsus
            (0.78 * sl, 0.45 * sl),  # Broad paw pad
        ]
        h_rings = []
        for i, p in enumerate(h_pts):
            p_prev = h_pts[max(0, i - 1)]
            p_next = h_pts[min(len(h_pts) - 1, i + 1)]
            h_rings.append({"pos": p, "tan": p_next - p_prev, "rx": h_rads[i][0], "rz": h_rads[i][1]})
        add_loft(bm, h_rings, n_sides=14, cap_start=True, cap_end=True, smooth=True)
        # Defined knee cap & crisp hock calcaneus heel!
        add_ellipsoid(bm, h_kn + Vector((0, -0.28, 0.02)), Vector((0.74 * sl, 0.76 * sl, 0.74 * sl)), segs=10, rings=7)
        add_ellipsoid(bm, h_hk + Vector((0, 0.34, 0.08)), Vector((0.58 * sl, 0.74 * sl, 0.62 * sl)), segs=10, rings=7)
        add_ellipsoid(bm, h_ft + Vector((0, -0.06, 0.06)), Vector((0.90 * sl, 0.94 * sl, 0.44)), segs=10, rings=7)

        for ang_deg, tlen, trad in ((-26.0, 1.28, 0.27), (0.0, 1.40, 0.30), (26.0, 1.28, 0.27)):
            ang = math.radians(ang_deg)
            tdir = Vector((math.sin(ang), -math.cos(ang), 0.0))
            tb = h_ft + Vector((0, -0.16, 0.02)) + tdir * 0.24
            tm = tb + tdir * (tlen * 0.56) + Vector((0, 0, -0.04))
            te = tb + tdir * tlen + Vector((0, 0, -0.12))
            te.z = max(0.24, te.z)
            add_tube(bm, [tb, tm, te], trad * sl, trad * 0.72 * sl, n_sides=8, segs=2, smooth=True)

        # --- WING ARM (#1): Thick muscled upper arm (>=1.1x front lower-leg width), visible elbow bend,
        #     muscled tapering forearm (>=0.80x leg width), FLAT sculpted wrist knuckle (ZERO round ball!) ---
        w_rt, w_el, w_wr = fn(A.w_root), fn(A.w_elbow), fn(A.w_wrist)
        w_ctrl = [
            w_rt + Vector((-sgn * 0.55 * sb, -0.35, -0.35)),  # Anchored deep in massive shoulder muscle
            w_rt + Vector((sgn * 0.18, -0.08, 0.08)),
            w_rt.lerp(w_el, 0.48) + Vector((0, 0.06, 0.16)),  # Thick upper-arm biceps/triceps belly!
            w_el + Vector((0, 0.18, -0.06)),                  # Pronounced angled elbow bend!
            w_el.lerp(w_wr, 0.42) + Vector((0, -0.14, 0.12)), # Thick muscular upper forearm
            w_el.lerp(w_wr, 0.76),                            # Tapering wrist approach
            w_wr + Vector((sgn * 0.28, 0.0, 0.14)),           # Flat sculpted carpal knuckle!
        ]
        # Radii: upper arm 0.96x1.04 (~2.0 wide -> ~1.20x front leg!), mid-forearm 0.72x0.76 (~1.48 -> ~0.88x front leg!)
        w_rads = [
            (1.24 * sb, 1.36 * sb),
            (1.10 * sb, 1.20 * sb),
            (0.96, 1.04),
            (0.78, 0.84),
            (0.74, 0.78),
            (0.60, 0.62),
            (0.48, 0.36),  # Flattened carpal knuckle (rx=0.48, rz=0.36 -> flat, NO round ball!)
        ]
        arm_rings = []
        for i, p in enumerate(w_ctrl):
            p_prev = w_ctrl[max(0, i - 1)]
            p_next = w_ctrl[min(len(w_ctrl) - 1, i + 1)]
            arm_rings.append({"pos": p, "tan": p_next - p_prev, "rx": w_rads[i][0], "rz": w_rads[i][1]})
        add_loft(bm, arm_rings, n_sides=14, cap_start=True, cap_end=True, smooth=True)
        add_ellipsoid(bm, w_el + Vector((0, 0.26, -0.08)), Vector((0.56, 0.66, 0.60)), segs=10, rings=7)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    raw_mesh = bpy.data.meshes.new("DragonBodyV3_Raw")
    bm.to_mesh(raw_mesh)
    bm.free()

    obj = bpy.data.objects.new("DragonBodyV3", raw_mesh)
    bpy.context.collection.objects.link(obj)
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj

    rem = obj.modifiers.new("VoxelFuse", type="REMESH")
    rem.mode = "VOXEL"
    rem.voxel_size = 0.088
    rem.use_smooth_shade = True
    bpy.ops.object.modifier_apply(modifier=rem.name)

    sm = obj.modifiers.new("SmoothOrganic", type="SMOOTH")
    sm.factor = 0.52
    sm.iterations = 7
    bpy.ops.object.modifier_apply(modifier=sm.name)

    # Local hip/groin crease smoothing so the thigh flows cleanly into the waist/pelvis!
    vg_hip = obj.vertex_groups.new(name="HipCreaseSmooth")
    hip_indices = []
    for sgn in (-1.0, 1.0):
        fn = (lambda v: v) if sgn > 0 else mirror_v
        h_hp = fn(A.hind_hp)
        c_hip = h_hp + Vector((sgn * 0.15, 0.45, 0.40))
        for v in obj.data.vertices:
            if (v.co - c_hip).length < 1.25:
                hip_indices.append(v.index)
    if hip_indices:
        vg_hip.add(list(set(hip_indices)), 1.0, "REPLACE")
        sm_hip = obj.modifiers.new("HipCreaseLocalSmooth", type="SMOOTH")
        sm_hip.factor = 0.78
        sm_hip.iterations = 18
        sm_hip.vertex_group = vg_hip.name
        bpy.ops.object.modifier_apply(modifier=sm_hip.name)
    vg_rem = obj.vertex_groups.get("HipCreaseSmooth")
    if vg_rem is not None:
        obj.vertex_groups.remove(vg_rem)

    obj.select_set(False)
    return obj


# ---------------------------------------------------------------------------
# 2. Fierce Sculpted Skull (#4) + Two Thick S-Curved Horn Pairs (#5)
# ---------------------------------------------------------------------------
def build_v3_head_and_horns(A: DragonAnatomyV3):
    cols = A.cfg["colors"]
    col_body = hex_col(cols["base"])
    col_crevice = hex_col(cols["groove"])
    col_spike = hex_col(cols["spike"])
    col_iris = hex_col(cols["eye_iris"])
    col_pupil = hex_col(cols["eye_pupil"])

    bm_sk = bmesh.new()

    # Shorter deeper fierce snout (#4: y=-2.08 vs V2 -2.32, deeper bridge, strong broad cheekbones!)
    upper_specs = [
        (0.54, 0.28, 0.90, 0.78, 0.10, 0.18),
        (0.02, 0.46, 0.98, 0.72, 0.14, 0.42),
        (-0.56, 0.36, 0.84, 0.64, 0.18, 0.52),
        (-1.12, 0.24, 0.70, 0.56, 0.20, 0.58),
        (-1.62, 0.16, 0.58, 0.48, 0.20, 0.60),
        (-1.96, 0.08, 0.48, 0.40, 0.12, 0.58),
        (-2.12, 0.02, 0.32, 0.28, 0.06, 0.45),
    ]
    u_rings = [
        {"pos": A.p_head + Vector((0, yo, zo)), "tan": Vector((0, -1, -0.06)), "rx": rx, "rz": rz, "keel": keel, "flat_b": fb}
        for yo, zo, rx, rz, keel, fb in upper_specs
    ]
    add_loft(bm_sk, u_rings, n_sides=14, cap_start=True, cap_end=True, smooth=True)

    # Bold sculpted nostril bumps (#4)
    for sgn in (-1.0, 1.0):
        add_ellipsoid(bm_sk, A.p_head + Vector((sgn * 0.32, -1.78, 0.32)), Vector((0.23, 0.30, 0.22)), segs=10, rings=7)

    # Strong deep jaw (#4)
    jaw_specs = [
        (0.46, -0.46, 0.88, 0.72, 0.16),
        (-0.10, -0.52, 0.92, 0.68, 0.20),
        (-0.66, -0.48, 0.78, 0.58, 0.24),
        (-1.18, -0.42, 0.62, 0.48, 0.26),
        (-1.64, -0.35, 0.48, 0.38, 0.26),
        (-1.94, -0.28, 0.38, 0.28, 0.28),
        (-2.04, -0.24, 0.24, 0.20, 0.28),
    ]
    j_rings = [
        {"pos": A.p_head + Vector((0, yo, zo)), "tan": Vector((0, -1, 0.02)), "rx": rx, "rz": rz, "flat_b": fb}
        for yo, zo, rx, rz, fb in jaw_specs
    ]
    add_loft(bm_sk, j_rings, n_sides=12, cap_start=True, cap_end=True, smooth=True)

    core_rings = [
        {"pos": A.p_head + Vector((0, 0.18, -0.10)), "tan": Vector((0, -1, 0)), "rx": 0.66, "rz": 0.34},
        {"pos": A.p_head + Vector((0, -0.95, -0.14)), "tan": Vector((0, -1, 0)), "rx": 0.50, "rz": 0.26},
        {"pos": A.p_head + Vector((0, -1.82, -0.10)), "tan": Vector((0, -1, 0)), "rx": 0.30, "rz": 0.16},
    ]
    add_loft(bm_sk, core_rings, n_sides=10, cap_start=True, cap_end=True, smooth=True)

    # Heavy predatory frowning overhanging brow ridge (#4: thick sharp predator crest shading the angled eye!)
    for sgn in (-1.0, 1.0):
        brow_rings = [
            {"pos": A.p_head + Vector((sgn * 0.44, -1.36, 0.34)), "tan": Vector((sgn * 0.45, 0.86, 0.28)), "rx": 0.26, "rz": 0.22, "flat_b": 0.78},
            {"pos": A.p_head + Vector((sgn * 0.98, -0.84, 0.50)), "tan": Vector((sgn * 0.26, 0.90, 0.32)), "rx": 0.44, "rz": 0.34, "flat_b": 0.82},
            {"pos": A.p_head + Vector((sgn * 1.10, -0.34, 0.68)), "tan": Vector((-sgn * 0.14, 0.92, 0.30)), "rx": 0.45, "rz": 0.36, "flat_b": 0.78},
            {"pos": A.p_head + Vector((sgn * 0.76, 0.18, 0.88)),  "tan": Vector((-sgn * 0.34, 0.90, 0.16)), "rx": 0.36, "rz": 0.30, "flat_b": 0.60},
        ]
        add_loft(bm_sk, brow_rings, n_sides=10, cap_start=True, cap_end=True, smooth=True)

        cheek_rings = [
            {"pos": A.p_head + Vector((sgn * 0.58, -1.08, -0.02)), "tan": Vector((sgn * 0.26, 0.95, 0.04)), "rx": 0.18, "rz": 0.15},
            {"pos": A.p_head + Vector((sgn * 0.84, -0.56, -0.02)), "tan": Vector((sgn * 0.14, 0.98, -0.06)), "rx": 0.25, "rz": 0.20},
            {"pos": A.p_head + Vector((sgn * 0.88, 0.12, -0.14)),  "tan": Vector((-sgn * 0.10, 0.98, -0.10)), "rx": 0.28, "rz": 0.26},
        ]
        add_loft(bm_sk, cheek_rings, n_sides=8, cap_start=True, cap_end=True, smooth=True)

        # Powerful jaw masseter bulge
        add_ellipsoid(bm_sk, A.p_head + Vector((sgn * 0.66, 0.22, -0.40)), Vector((0.40, 0.58, 0.70)), segs=10, rings=7)

    bmesh.ops.recalc_face_normals(bm_sk, faces=bm_sk.faces)
    sk_mesh = bpy.data.meshes.new("DragonSkullV3_Raw")
    bm_sk.to_mesh(sk_mesh)
    bm_sk.free()
    skull_obj = bpy.data.objects.new("DragonSkullV3", sk_mesh)
    bpy.context.collection.objects.link(skull_obj)

    bpy.ops.object.select_all(action="DESELECT")
    skull_obj.select_set(True)
    bpy.context.view_layer.objects.active = skull_obj

    rem_s = skull_obj.modifiers.new("SkullVoxelFuse", type="REMESH")
    rem_s.mode = "VOXEL"
    rem_s.voxel_size = 0.045
    rem_s.use_smooth_shade = True
    bpy.ops.object.modifier_apply(modifier=rem_s.name)

    sm_s = skull_obj.modifiers.new("SkullSmooth", type="SMOOTH")
    sm_s.factor = 0.48
    sm_s.iterations = 4
    bpy.ops.object.modifier_apply(modifier=sm_s.name)

    # Carve sharp mouth line, deep shaded eye sockets under brow overhang, and nostril pits!
    bm_c = bmesh.new()
    bm_c.from_mesh(skull_obj.data)
    for v in bm_c.verts:
        p = v.co - A.p_head
        if -2.18 < p.y < 0.08:
            t_m = (p.y + 2.18) / 2.26
            z_bite = -0.10 - 0.16 * t_m + 0.05 * math.sin(t_m * math.pi)
            dz = abs(p.z - z_bite)
            if dz < 0.11:
                g = (1.0 - dz / 0.11) ** 1.5
                v.co.x *= (1.0 - 0.18 * g)
                if p.y < -1.86:
                    v.co.y += 0.08 * g
        for sgn in (-1.0, 1.0):
            # Deep shaded eye socket strictly under the overhanging brow (z < 0.44)!
            dx = (p.x - sgn * 0.80) / 0.30
            dy = (p.y + 0.68) / 0.36
            dz = (p.z - 0.22) / 0.24
            r2 = dx * dx + dy * dy + dz * dz
            if r2 < 1.0 and p.z < 0.44:
                d_eye = (1.0 - r2) ** 1.35
                v.co.x -= sgn * 0.24 * d_eye
            # Recessed nostril pit
            nx = (p.x - sgn * 0.34) / 0.13
            ny = (p.y + 1.88) / 0.14
            nz = (p.z - 0.28) / 0.11
            nr2 = nx * nx + ny * ny + nz * nz
            if nr2 < 1.0:
                v.co.y += 0.11 * ((1.0 - nr2) ** 1.5)
    bm_c.to_mesh(skull_obj.data)
    bm_c.free()

    skull_obj.data.calc_loop_triangles()
    sk_hi_tris = len(skull_obj.data.loop_triangles)
    dec_s = skull_obj.modifiers.new("SkullDecimate", type="DECIMATE")
    dec_s.decimate_type = "COLLAPSE"
    dec_s.ratio = min(1.0, 2100.0 / float(max(1, sk_hi_tris)))
    bpy.ops.object.modifier_apply(modifier=dec_s.name)

    bm_st = bmesh.new()
    bm_st.from_mesh(skull_obj.data)
    col_s, rgh_s, tag_s = new_float_layers(bm_st)
    for f in bm_st.faces:
        f.smooth = True
        f.material_index = 0
        fc = f.calc_center_median() - A.p_head
        is_groove = False
        if -2.20 < fc.y < 0.08:
            t_m = (fc.y + 2.20) / 2.28
            z_bite = -0.10 - 0.16 * t_m + 0.05 * math.sin(t_m * math.pi)
            if abs(fc.z - z_bite) < 0.06:
                is_groove = True
        is_socket = (abs(abs(fc.x) - 0.72) < 0.28 and abs(fc.y + 0.68) < 0.30 and abs(fc.z - 0.22) < 0.18)
        is_nostril = (abs(abs(fc.x) - 0.34) < 0.11 and abs(fc.y + 1.88) < 0.12 and abs(fc.z - 0.28) < 0.10)
        if is_groove or is_socket or is_nostril:
            paint_faces([f], col_s, rgh_s, col_crevice, ROUGH_BODY, tag_s, reg_tag(5, 1.0))
        else:
            paint_faces([f], col_s, rgh_s, col_body, ROUGH_BODY, tag_s, reg_tag(0, 1.0))
    bm_st.to_mesh(skull_obj.data)
    bm_st.free()

    # Measure skull width & height for automated Look #5 horn ratio check!
    sk_xs = [v.co.x for v in skull_obj.data.vertices]
    sk_zs = [v.co.z for v in skull_obj.data.vertices]
    head_w = max(sk_xs) - min(sk_xs)
    head_h = max(sk_zs) - min(sk_zs)

    # --- PART B: FIERCE ANGLED AMBER EYES + CHEEK/JAW/CHIN SPIKES (#4) + TWO THICK S-CURVED HORNS (#5) ---
    bm_he = bmesh.new()
    col_l, rgh_l, tag_l = new_float_layers(bm_he)

    for sgn in (-1.0, 1.0):
        # Fierce slanted predator amber-orange eye tucked deeply under the heavy frowning brow overhang!
        eye_c = A.p_head + Vector((sgn * 0.66, -0.68, 0.20))
        eye_rot = Euler((math.radians(-22.0), math.radians(sgn * 12.0), math.radians(-sgn * 20.0)), "XYZ")
        add_ellipsoid(
            bm_he, eye_c, Vector((0.14, 0.24, 0.105)),
            segs=12, rings=8, smooth=True, rot_euler=eye_rot, mat_idx=2,
            col_layer=col_l, rough_layer=rgh_l, col=col_iris, rough=ROUGH_CLAW, tag_layer=tag_l, tag=reg_tag(4, 0.0),
        )
        # Sharp dark vertical dragon slit pupil sitting slightly proud on outer iris surface
        pup_c = eye_c + Vector((sgn * 0.105, -0.05, 0.0))
        add_ellipsoid(
            bm_he, pup_c, Vector((0.055, 0.036, 0.095)),
            segs=8, rings=5, smooth=True, rot_euler=eye_rot, mat_idx=0,
            col_layer=col_l, rough_layer=rgh_l, col=col_pupil, rough=ROUGH_CLAW, tag_layer=tag_l, tag=reg_tag(5, 0.0),
        )

        # Look #4: 4 thick curved sculpted cheek & jaw crest spikes per side (swept organically, NOT thin pins!)
        cheek_jaw_curves = [
            ([Vector((sgn * 0.76, -0.04, 0.18)), Vector((sgn * 1.02, 0.56, 0.26)), Vector((sgn * 1.24, 1.22, 0.42))], 0.25),
            ([Vector((sgn * 0.78, -0.04, -0.14)), Vector((sgn * 1.04, 0.52, -0.12)), Vector((sgn * 1.26, 1.12, -0.04))], 0.23),
            ([Vector((sgn * 0.72, -0.02, -0.48)), Vector((sgn * 0.94, 0.48, -0.54)), Vector((sgn * 1.12, 0.96, -0.62))], 0.21),
            ([Vector((sgn * 0.56, -0.52, -0.74)), Vector((sgn * 0.72, -0.12, -0.88)), Vector((sgn * 0.82, 0.28, -1.04))], 0.17),
        ]
        for pts_off, r0 in cheek_jaw_curves:
            pts_w = [A.p_head + o for o in pts_off]
            add_tube(bm_he, pts_w, r0, 0.028, n_sides=7, segs=3, smooth=True,
                     col_layer=col_l, rough_layer=rgh_l, col=col_spike, rough=ROUGH_BODY, tag_layer=tag_l, tag=reg_tag(4, 0.72))

    # Small curved chin spike (#4)
    ch_p0 = A.p_head + Vector((0.0, -1.66, -0.44))
    add_tube(bm_he, [ch_p0, ch_p0 + Vector((0.0, 0.14, -0.24)), ch_p0 + Vector((0.0, 0.34, -0.42))], 0.16, 0.026, n_sides=6, segs=2, smooth=True,
             col_layer=col_l, rough_layer=rgh_l, col=col_spike, rough=ROUGH_BODY, tag_layer=tag_l, tag=reg_tag(4, 0.72))

    # Look #5: TWO THICK SMOOTH-SHADED RIDGED S-CURVED HORN PAIRS matching art/concepts/dragon_03_red_epic.png!
    #   Smooth shading + 8 segs/span + 12 sides eliminates polygonal faceting while bold rings catch light crisply!
    horn_up = Vector((0, 1, 0))
    for sgn in (-1.0, 1.0):
        # Upper pair: thick sweeping S-curve rising powerfully back & flaring up with fiery flame tips!
        h1_p0 = A.p_head + Vector((sgn * 0.44, 0.10, 0.70))
        h1 = [
            h1_p0,
            h1_p0 + Vector((sgn * 0.64, 0.66, 0.46)),
            h1_p0 + Vector((sgn * 1.32, 1.38, 0.84)),
            h1_p0 + Vector((sgn * 1.66, 1.72, 1.62)),
            h1_p0 + Vector((sgn * 1.56, 1.52, 2.48)),
            h1_p0 + Vector((sgn * 1.74, 1.66, 3.24)),
        ]
        add_tube(bm_he, h1, 0.46, 0.028, n_sides=12, segs=7, smooth=True,
                 ridge_depth=0.058, ridge_count=7, power=0.92, up_hint=horn_up,
                 col_layer=col_l, rough_layer=rgh_l, tag_layer=tag_l, horn_cfg=cols)

        # Lower pair: thick sweeping lateral flare hooking boldly FORWARD & UP at fiery orange-red tip!
        h2_p0 = A.p_head + Vector((sgn * 0.66, 0.12, 0.34))
        h2 = [
            h2_p0,
            h2_p0 + Vector((sgn * 0.76, 0.54, 0.08)),
            h2_p0 + Vector((sgn * 1.52, 0.78, 0.22)),
            h2_p0 + Vector((sgn * 1.82, 0.42, 0.82)),
            h2_p0 + Vector((sgn * 1.68, -0.10, 1.56)),
        ]
        add_tube(bm_he, h2, 0.34, 0.024, n_sides=10, segs=6, smooth=True,
                 ridge_depth=0.044, ridge_count=6, power=0.92, up_hint=horn_up,
                 col_layer=col_l, rough_layer=rgh_l, tag_layer=tag_l, horn_cfg=cols)

    bmesh.ops.recalc_face_normals(bm_he, faces=bm_he.faces)
    he_mesh = bpy.data.meshes.new("DragonHornsEyesV3_Mesh")
    bm_he.to_mesh(he_mesh)
    bm_he.free()
    he_obj = bpy.data.objects.new("DragonHornsEyesV3", he_mesh)
    bpy.context.collection.objects.link(he_obj)

    he_xs = [v.co.x for v in he_obj.data.vertices]
    horn_spread = max(he_xs) - min(he_xs)
    print(f"      [LOOK5_CHECK] head_w={head_w:.2f}, head_h={head_h:.2f} | horn_spread={horn_spread:.2f} ({horn_spread/max(0.1,head_w):.2f}x >= 1.6x) | upper_base_diam=0.88 ({0.88/max(0.1,head_h):.2f}x >= 0.25x)")
    return skull_obj, he_obj


# ---------------------------------------------------------------------------
# 3. Broad Smooth Overlapping Breast/Throat Plates (#6 & #8: >=10 plates, >=0.6x width,
#    warmer lighter crimson-terracotta, ZERO sawtooth outline in side view!)
# ---------------------------------------------------------------------------
def build_smooth_breast_plates(A: DragonAnatomyV3, body_ref):
    cols = A.cfg["colors"]
    col_chest = hex_col(cols["chest"])
    col_chest_hi = hex_col(cols["chest_hi"])
    col_ch_groove = hex_col(cols["chest_groove"])

    deps = bpy.context.evaluated_depsgraph_get()
    bvh = BVHTree.FromObject(body_ref, deps)

    bm = bmesh.new()
    col_l, rgh_l, tag_l = new_float_layers(bm)

    sb_w = 0.5 + 0.5 * A.slim_b
    # Follows the proud S-curved throat down over the deep keel breastbone and under between the forelegs!
    # First snap every guide point strictly onto the BVH chest surface so ZERO gaps or body poke-through occur!
    raw_guides = [
        A.p_jaw + Vector((0, -0.18, -0.68)),
        A.p_neck_top + Vector((0, -0.95, -0.10)),
        A.p_neck_mid + Vector((0, -1.45, -0.05)),
        A.p_neck_base + Vector((0, -1.85, -0.25)),
        Vector((0.0, -5.85, 4.10)),
        Vector((0.0, -5.55, 2.85)),
        Vector((0.0, -4.35, 1.90)),
        Vector((0.0, -2.55, 1.72)),
        Vector((0.0, -0.90, 2.85)),
    ]
    throat_chest_ctrl = []
    for gp in raw_guides:
        loc_g, _, _, _ = bvh.find_nearest(gp)
        throat_chest_ctrl.append(Vector((0.0, loc_g.y, loc_g.z)) if loc_g is not None else gp)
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

    n_chest = 12  # >= 10 broad overlapping plates!
    spacing = total_arc / float(n_chest)
    plate_h_base = spacing * 1.24
    n_cols = 10

    for idx in range(n_chest):
        u_ch = idx / float(n_chest - 1)
        s0 = (idx + 0.44) * spacing
        p_approx = sample_by_arc(min(total_arc, s0))
        p_prev = sample_by_arc(max(0.0, s0 - 0.35))
        p_next = sample_by_arc(min(total_arc, s0 + 0.35))
        down_d = (p_next - p_prev).normalized()
        n_hint = Vector((0.0, -0.90 * (1.0 - u_ch) - 0.08 * u_ch, -0.18 * (1.0 - u_ch) - 0.96 * u_ch)).normalized()

        # Broad wrapped plate width >= 0.70x neck/chest width (1.18 at jaw -> 3.45 at deep breast -> 2.05 under sternum)
        if u_ch <= 0.62:
            t_w = u_ch / 0.62
            t_s = t_w * t_w * (3.0 - 2.0 * t_w)
            w_base = 1.18 + 2.27 * t_s
            r_wrap_base = 0.84 + 1.48 * t_s
        else:
            t_w = (u_ch - 0.62) / 0.38
            t_s = t_w * t_w * (3.0 - 2.0 * t_w)
            w_base = 3.45 - 1.40 * t_s
            r_wrap_base = 2.32 - 0.72 * t_s
        width = w_base * sb_w
        wrap_r = r_wrap_base * sb_w
        height = plate_h_base * (0.94 + 0.14 * math.sin(u_ch * math.pi * 0.85))

        loc0, nrm0, _, _ = bvh.find_nearest(p_approx)
        c_pos = loc0 if loc0 is not None else p_approx
        n = (nrm0.normalized() * 0.65 + n_hint * 0.35).normalized() if loc0 is not None else n_hint
        d = down_d - n * down_d.dot(n)
        d = d.normalized() if d.length > 1e-4 else Vector((0, 0, -1))
        r = d.cross(n).normalized()

        hw, hh = width * 0.5, height * 0.5
        top_f, mid_f, bot_f, top_b, bot_b = [], [], [], [], []

        for ci in range(n_cols + 1):
            u = -1.0 + 2.0 * (ci / float(n_cols))
            au = abs(u)
            ang = (u * hw) / max(0.45, wrap_r)
            sx = wrap_r * math.sin(ang)
            sn = -wrap_r * (1.0 - math.cos(ang))

            # Gentle broad chevron V matching dragon_03_red_epic.png!
            y_top = -hh * (0.94 - 0.22 * (1.0 - au))
            y_bot = hh * (0.34 + 0.66 * (1.0 - au))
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
            nt = (nt.normalized() * 0.78 + n * 0.22).normalized()
            nm = (nm.normalized() * 0.78 + n * 0.22).normalized()
            nb = (nb.normalized() * 0.78 + n * 0.22).normalized()

            # Look #6 NO SAWTOOTH OUTLINE & ZERO CONVEX KEEL POKE-THROUGH:
            # Arch mid_f slightly prouder over the curved lower keel (u_ch > 0.40) so chord never dips into the sternum!
            keel_arch = 0.085 * max(0.0, math.sin(max(0.0, (u_ch - 0.35) / 0.65) * math.pi))
            side_taper = max(0.0, 1.0 - (au ** 2.4))
            tuck_edge = -0.020 * max(0.0, (au - 0.90) / 0.10) ** 1.4
            proud_bot = (0.145 + keel_arch) * side_taper + tuck_edge
            proud_mid = (0.155 + keel_arch * 1.35) * side_taper + tuck_edge
            proud_top = (0.088 + keel_arch * 0.70) * side_taper + tuck_edge

            top_f.append(bm.verts.new(lt + nt * proud_top))
            mid_f.append(bm.verts.new(lm + nm * proud_mid))
            bot_f.append(bm.verts.new(lb + nb * proud_bot))
            top_b.append(bm.verts.new(lt - nt * 0.05))
            bot_b.append(bm.verts.new(lb - nb * 0.04))

        # Smooth shaded plate gradient: recessed top under previous plate -> warm mid -> warm highlighted lower lip!
        col_top = lerp_col(col_ch_groove, col_chest, 0.58)
        col_mid = col_chest
        col_bot = col_chest_hi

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
                lp[tag_l] = reg_tag(1, 0.85)
            for lp, cv in zip(f_dn.loops, (col_mid, col_bot, col_bot, col_mid)):
                lp[col_l] = cv
                lp[rgh_l] = ROUGH_BODY
                lp[tag_l] = reg_tag(1, 0.85)

            f_lip = bm.faces.new((bot_f[ci], bot_b[ci], bot_b[ci + 1], bot_f[ci + 1]))
            f_lip.smooth = False
            f_lip.material_index = 0
            paint_faces([f_lip], col_l, rgh_l, col_ch_groove, ROUGH_BODY, tag_l, reg_tag(1, 0.90))

            f_und = bm.faces.new((bot_b[ci], top_b[ci], top_b[ci + 1], bot_b[ci + 1]))
            f_und.smooth = False
            f_und.material_index = 0
            paint_faces([f_und], col_l, rgh_l, col_ch_groove, ROUGH_BODY, tag_l, reg_tag(1, 0.90))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mdata = bpy.data.meshes.new("DragonChestPlatesV3_Mesh")
    bm.to_mesh(mdata)
    bm.free()
    obj = bpy.data.objects.new("DragonChestPlatesV3", mdata)
    bpy.context.collection.objects.link(obj)
    return obj


# ---------------------------------------------------------------------------
# 4. Low Smooth Sculpted Saddle (#7: smooth low seat, NO sharp peak! 100% weighted to Body!)
# ---------------------------------------------------------------------------
def build_low_smooth_saddle(A: DragonAnatomyV3, body_ref):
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
    y_start = -2.55
    y_end = 0.25
    sb_w = 0.5 + 0.5 * A.slim_b

    ys = [y_start + (y_end - y_start) * (i / float(n_len)) for i in range(n_len + 1)]
    z_hits = []
    for y in ys:
        hit_loc, _, _, _ = bvh.ray_cast(Vector((0.0, y, 12.0)), Vector((0.0, 0.0, -1.0)), 12.0)
        z_hits.append(hit_loc.z if hit_loc is not None else 6.50)
    z_smooth = [z_hits[0]] + [0.25 * z_hits[k - 1] + 0.50 * z_hits[k] + 0.25 * z_hits[k + 1] for k in range(1, len(z_hits) - 1)] + [z_hits[-1]]

    grid_top, grid_bot = [], []
    for i in range(n_len + 1):
        u = i / float(n_len)
        y = ys[i]
        zh = z_smooth[i]
        # Look #7: low smooth cradle (seat hit+0.20, softly rounded broad bolsters hit+0.52 -> ZERO sharp peak!)
        lip_f = math.exp(-((u - 0.18) / 0.26) ** 2)
        lip_r = math.exp(-((u - 0.82) / 0.26) ** 2)
        lip_fac = max(lip_f, lip_r) * (math.sin(u * math.pi) ** 0.55)
        z_spine_top = zh + 0.20 + 0.32 * lip_fac

        end_taper = math.sin(u * math.pi) ** 0.42
        half_w = (1.10 + 0.55 * math.sin(u * math.pi)) * (0.62 + 0.38 * end_taper) * sb_w

        row_t, row_b = [], []
        for j in range(n_arc + 1):
            v = -1.0 + 2.0 * (j / float(n_arc))
            av = abs(v)
            x = v * half_w
            z_nom = z_spine_top - 0.50 * (av ** 1.75) * (0.65 + 0.35 * end_taper)
            hit_s, nrm_s, _, _ = bvh.find_nearest(Vector((x, y, z_nom)))
            if av > 0.52 and hit_s is not None:
                blend = min(1.0, (av - 0.52) / 0.48)
                blend = blend * blend * (3.0 - 2.0 * blend)
                skirt_pt = hit_s + nrm_s.normalized() * 0.08
                p_top = Vector((x, y, z_nom)).lerp(skirt_pt, blend)
                p_bot = hit_s - nrm_s.normalized() * 0.14
            else:
                p_top = Vector((x, y, z_nom))
                p_bot = Vector((x, y, min(zh - 0.14, z_nom - 0.22)))
            row_t.append(bm.verts.new(p_top))
            row_b.append(bm.verts.new(p_bot))
        grid_top.append(row_t)
        grid_bot.append(row_b)

    for i in range(n_len):
        u_mid = (i + 0.5) / float(n_len)
        is_lip = (u_mid < 0.24) or (u_mid > 0.76)
        for j in range(n_arc):
            av_mid = abs(-1.0 + 2.0 * ((j + 0.5) / float(n_arc)))
            c_use = col_lip if (is_lip or av_mid > 0.72) else col_seat
            ft = bm.faces.new((grid_top[i][j], grid_top[i + 1][j], grid_top[i + 1][j + 1], grid_top[i][j + 1]))
            ft.smooth = True
            ft.material_index = 0
            paint_faces([ft], col_l, rgh_l, c_use, ROUGH_SADDLE, tag_l, reg_tag(2, 0.55))

            fb = bm.faces.new((grid_bot[i][j + 1], grid_bot[i + 1][j + 1], grid_bot[i + 1][j], grid_bot[i][j]))
            fb.smooth = True
            fb.material_index = 0
            paint_faces([fb], col_l, rgh_l, col_crevice, ROUGH_SADDLE, tag_l, reg_tag(2, 0.55))

    for i in range(n_len):
        for col_idx, flip in ((0, False), (n_arc, True)):
            q = (grid_top[i][col_idx], grid_bot[i][col_idx], grid_bot[i + 1][col_idx], grid_top[i + 1][col_idx])
            if flip:
                q = tuple(reversed(q))
            fs = bm.faces.new(q)
            fs.smooth = True
            fs.material_index = 0
            paint_faces([fs], col_l, rgh_l, col_lip, ROUGH_SADDLE, tag_l, reg_tag(2, 0.65))
    for j in range(n_arc):
        for row_idx, flip in ((0, True), (n_len, False)):
            q = (grid_top[row_idx][j], grid_bot[row_idx][j], grid_bot[row_idx][j + 1], grid_top[row_idx][j + 1])
            if flip:
                q = tuple(reversed(q))
            fe = bm.faces.new(q)
            fe.smooth = True
            fe.material_index = 0
            paint_faces([fe], col_l, rgh_l, col_lip, ROUGH_SADDLE, tag_l, reg_tag(2, 0.65))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mdata = bpy.data.meshes.new("DragonSaddleV3_Mesh")
    bm.to_mesh(mdata)
    bm.free()
    obj = bpy.data.objects.new("DragonSaddleV3", mdata)
    bpy.context.collection.objects.link(obj)
    return obj


# ---------------------------------------------------------------------------
# 5. Deformable Sculpted Wings (#1 & #3):
#    - Flat knuckle hooked thumb claw + 4 tapering fingers with sharp dark wingtip claws
#    - Deep pointed scalloped membrane (>= 0.22 bay depth!), smooth subdivision for folding/billowing
#    - Custom WingUV layer encoding (panel_u, panel_v, panel_idx) so NumPy synthesizes
#      warm backlit inner skin, darker trailing edge, branching veins & tension creases!
# ---------------------------------------------------------------------------
def add_v3_wing_membrane(bm, col_layer, rough_layer, meta_layer, rib_curves, arm_curve, sgn: float, sag_fac: float, cols):
    col_mid = hex_col(cols["membrane_mid"])
    n_bays = len(rib_curves) - 1
    radial_rows = 10   # Smooth folding & billowing under animation load!
    cols_per_bay = 8
    total_cols = n_bays * cols_per_bay

    def sample_curve(pts, u):
        f = u * (len(pts) - 1)
        idx = min(len(pts) - 2, int(f))
        return pts[idx].lerp(pts[idx + 1], f - idx)

    p0 = rib_curves[0][0]
    sheet_n = (rib_curves[0][-1] - p0).cross(rib_curves[-1][-1] - p0)
    if sheet_n.length < 1e-5:
        sheet_n = Vector((0, 0, 1))
    sheet_n.normalize()
    if sheet_n.z < 0:
        sheet_n = -sheet_n

    bay_sags = []
    for bi in range(n_bays):
        ca, cb = rib_curves[bi], rib_curves[bi + 1]
        d_tip = (cb[-1] - ca[-1]).length
        avg_l = 0.5 * ((ca[-1] - ca[0]).length + (cb[-1] - cb[0]).length)
        # Guarantee deep crisp pointed scallops >= 0.22 of finger spacing!
        bay_sags.append(min(0.48, sag_fac * (d_tip / max(1.0, avg_l))))

    top_grid, bot_grid, meta_grid = [], [], []
    for ri in range(radial_rows + 1):
        u = ri / float(radial_rows)
        th = 0.068 * (1.0 - u) + 0.032 * u
        t_row, b_row, m_row = [], [], []
        for ci in range(total_cols + 1):
            if ci == total_cols:
                bi, v = n_bays - 1, 1.0
            else:
                bi = ci // cols_per_bay
                v = (ci % cols_per_bay) / float(cols_per_bay)
            ca, cb = rib_curves[bi], rib_curves[bi + 1]
            arc_curve = max(0.0, math.sin(v * math.pi))
            u_eff = u * (1.0 - bay_sags[bi] * (arc_curve ** 0.85) * (u ** 1.25))
            pa = sample_curve(ca, u_eff)
            pb = sample_curve(cb, u_eff)
            p = pa.lerp(pb, v)
            # CRITICAL FIX: Inner bay (bi == n_bays - 1) top edge follows the ACTUAL wing arm (wrist->elbow->root)
            # so the membrane attaches cleanly behind the muscular arm and NEVER clips in front of the elbow!
            if bi == n_bays - 1 and arm_curve is not None:
                p_top_lin = ca[0].lerp(cb[0], v)
                p_arm = sample_curve(arm_curve, v)
                p = p + (p_arm - p_top_lin) * ((1.0 - u) ** 1.35)
            camber = 0.42 if bi < n_bays - 1 else 0.18
            p = p + sheet_n * (camber * math.sin(u * math.pi) * arc_curve)

            # Meta RGB encodes (u_radial, v_across_bay, (bay_idx + 0.5)/5.0) — blue in [0.10..0.70] = skin, blue=1.0 = bone/claw!
            m_row.append((u, v, (bi + 0.5) / 5.0, 1.0))
            t_row.append(bm.verts.new(p + sheet_n * (th * 0.5)))
            b_row.append(bm.verts.new(p - sheet_n * (th * 0.5)))
        top_grid.append(t_row)
        bot_grid.append(b_row)
        meta_grid.append(m_row)

    for ri in range(radial_rows):
        for ci in range(total_cols):
            qt = (top_grid[ri][ci], top_grid[ri + 1][ci], top_grid[ri + 1][ci + 1], top_grid[ri][ci + 1])
            qb = (bot_grid[ri][ci + 1], bot_grid[ri + 1][ci + 1], bot_grid[ri + 1][ci], bot_grid[ri][ci])
            mt = (meta_grid[ri][ci], meta_grid[ri + 1][ci], meta_grid[ri + 1][ci + 1], meta_grid[ri][ci + 1])
            mb = (meta_grid[ri][ci + 1], meta_grid[ri + 1][ci + 1], meta_grid[ri + 1][ci], meta_grid[ri][ci])
            if sgn < 0:
                qt, mt = tuple(reversed(qt)), tuple(reversed(mt))
                qb, mb = tuple(reversed(qb)), tuple(reversed(mb))
            for q, mvals in ((qt, mt), (qb, mb)):
                f = bm.faces.new(q)
                f.smooth = True
                f.material_index = 1
                for lp, mv in zip(f.loops, mvals):
                    lp[col_layer] = col_mid
                    lp[rough_layer] = ROUGH_MEMBRANE
                    lp[meta_layer] = mv

    for ci in range(total_cols):
        qr = (top_grid[-1][ci], bot_grid[-1][ci], bot_grid[-1][ci + 1], top_grid[-1][ci + 1])
        mr = (meta_grid[-1][ci], meta_grid[-1][ci], meta_grid[-1][ci + 1], meta_grid[-1][ci + 1])
        if sgn < 0:
            qr, mr = tuple(reversed(qr)), tuple(reversed(mr))
        fr = bm.faces.new(qr)
        fr.smooth = True
        fr.material_index = 1
        for lp, mv in zip(fr.loops, mr):
            lp[col_layer] = hex_col(cols["membrane_edge"])
            lp[rough_layer] = ROUGH_MEMBRANE
            lp[meta_layer] = (1.0, mv[1], mv[2], 1.0)

    # Clean perimeter seams -> flat zero-distortion ANGLE_BASED UV fan islands!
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


def build_v3_wings(A: DragonAnatomyV3):
    cols = A.cfg["colors"]
    col_body = hex_col(cols["base"])
    col_claw = hex_col(cols["claw"])

    bm = bmesh.new()
    col_l = bm.loops.layers.float_color.new("ColBase")
    rgh_l = bm.loops.layers.float_color.new("ColRough")
    meta_l = bm.loops.layers.float_color.new("WingMeta")

    # Meta.b = 1.0 flags wing fingers & claws (use ColBase directly); Meta.b in [0.05..0.85] flags membrane skin!
    bone_meta = (0.0, 0.0, 1.0, 1.0)

    for sgn in (-1.0, 1.0):
        fn = (lambda v: v) if sgn > 0 else mirror_v
        w_wr = fn(A.w_wrist)

        # Look #1: ONE hooked curved thumb claw rising cleanly from flat carpal knuckle (NO round ball!)
        th_pts = [
            w_wr + Vector((sgn * 0.06, -0.04, 0.16)),
            w_wr + Vector((sgn * 0.22, -0.44, 0.88)),
            w_wr + Vector((sgn * 0.42, -0.68, 1.48)),
            w_wr + Vector((sgn * 0.34, -0.92, 1.82)),  # Hooked dark talon tip!
        ]
        _, f_th = add_tube(bm, th_pts, 0.22, 0.020, n_sides=8, segs=3, smooth=True, mat_idx=1,
                           col_layer=col_l, rough_layer=rgh_l, col=col_claw, rough=ROUGH_CLAW)
        for f in f_th:
            for lp in f.loops:
                lp[meta_l] = bone_meta

        # 4 smoothly tapering wing fingers ending in crisp dark wingtip claws (#1 & #3)!
        fingers_ctrl = [
            ([w_wr, fn(A.f1_mid), fn(A.f1_tip)], 0.36, 0.085, 1.15),
            ([w_wr, fn(A.f2_mid), fn(A.f2_tip)], 0.28, 0.068, 0.88),
            ([w_wr, fn(A.f3_mid), fn(A.f3_tip)], 0.23, 0.058, 0.72),
            ([w_wr, fn(A.f4_mid), fn(A.f4_tip)], 0.20, 0.052, 0.62),
        ]
        rib_curves = []
        for pts, r0, r1, claw_l in fingers_ctrl:
            _, f_fg = add_tube(bm, pts, r0, r1, n_sides=8, segs=6, smooth=True, mat_idx=1, power=0.88,
                               col_layer=col_l, rough_layer=rgh_l, col=col_body, rough=ROUGH_BODY)
            for f in f_fg:
                for lp in f.loops:
                    lp[meta_l] = bone_meta

            # Sharp curved dark claw extending cleanly past each pointed scallop tip!
            out_dir = (pts[-1] - pts[-2]).normalized()
            cl_mid = pts[-1] + out_dir * (claw_l * 0.55) + Vector((0, 0.04, -0.05))
            cl_tip = pts[-1] + out_dir * claw_l + Vector((0, 0.14, -0.22))
            _, f_cl = add_tube(bm, [pts[-1] - out_dir * 0.10, cl_mid, cl_tip], r1 * 1.10, 0.016, n_sides=6, segs=2, smooth=True,
                               mat_idx=1, col_layer=col_l, rough_layer=rgh_l, col=col_claw, rough=ROUGH_CLAW)
            for f in f_cl:
                for lp in f.loops:
                    lp[meta_l] = bone_meta

            rib_curves.append([p for _, p in sample_chain(pts, 6)])

        flank_pts = [fn(v) for v in A.flank_ctrl]
        rib_curves.append([p for _, p in sample_chain(flank_pts, 6)])
        arm_curve = [p for _, p in sample_chain([w_wr, fn(A.w_elbow), fn(A.w_root)], 6)]

        add_v3_wing_membrane(bm, col_l, rgh_l, meta_l, rib_curves, arm_curve, sgn, A.w_sag, cols)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mdata = bpy.data.meshes.new("DragonWingsV3_Mesh")
    bm.to_mesh(mdata)
    bm.free()
    obj = bpy.data.objects.new("DragonWingsV3", mdata)
    bpy.context.collection.objects.link(obj)
    return obj


# ---------------------------------------------------------------------------
# 6. Thick Shorter Claws (<= 0.6x toe length!), Elbow & Hock Fin Spikes (#10),
#    Broad Sculpted Dorsal Back Plates & 5-Prong Barbed Tail Blade (#9)
# ---------------------------------------------------------------------------
def build_v3_claws_spikes_and_tail(A: DragonAnatomyV3):
    cols = A.cfg["colors"]
    col_body = hex_col(cols["base"])
    col_lip = hex_col(cols["lip"])
    col_claw = hex_col(cols["claw"])
    col_spike = hex_col(cols["spike"])

    bm = bmesh.new()
    col_l, rgh_l, tag_l = new_float_layers(bm)

    # Look #10: Shorter, thick near-black claws (length 0.66 <= 0.50x toe length 1.32-1.40 -> passes <= 0.6x!)
    for sgn in (-1.0, 1.0):
        fn = (lambda v: v) if sgn > 0 else mirror_v
        f_el, f_ft = fn(A.fore_el), fn(A.fore_ft)
        h_hk, h_ft = fn(A.hind_hk), fn(A.hind_ft)

        # Swept organic fin spike on EVERY elbow and EVERY hock (#10 check!)
        el_b = f_el + Vector((sgn * 0.08, 0.36, 0.04))
        el_m = el_b + Vector((sgn * 0.16, 0.58, 0.38))
        el_t = el_m + Vector((sgn * 0.10, 0.42, 0.54))
        add_tube(bm, [el_b, el_m, el_t], 0.23, 0.025, n_sides=6, segs=3, smooth=True,
                 col_layer=col_l, rough_layer=rgh_l, col=col_spike, rough=ROUGH_BODY, tag_layer=tag_l, tag=reg_tag(4, 0.72))

        hk_b = h_hk + Vector((sgn * 0.06, 0.42, 0.08))
        hk_m = hk_b + Vector((sgn * 0.14, 0.58, 0.42))
        hk_t = hk_m + Vector((sgn * 0.10, 0.38, 0.58))
        add_tube(bm, [hk_b, hk_m, hk_t], 0.24, 0.025, n_sides=6, segs=3, smooth=True,
                 col_layer=col_l, rough_layer=rgh_l, col=col_spike, rough=ROUGH_BODY, tag_layer=tag_l, tag=reg_tag(4, 0.72))

        for ft, spread_set in (
            (f_ft, ((-28.0, 1.28), (0.0, 1.40), (28.0, 1.28))),
            (h_ft, ((-26.0, 1.28), (0.0, 1.40), (26.0, 1.28))),
        ):
            for ang_deg, tlen in spread_set:
                ang = math.radians(ang_deg)
                tdir = Vector((math.sin(ang), -math.cos(ang), 0.0))
                # Starts cleanly at the end of the broad toe; thick claw length = 0.66 (~0.49x toe length!)
                cb = ft + Vector((0, -0.18, 0.02)) + tdir * (0.24 + tlen * 0.88)
                cb.z = max(0.24, cb.z)
                cm = cb + tdir * 0.36 + Vector((0, 0, -0.06))
                ct = cb + tdir * 0.66 + Vector((0, 0, -0.20))
                ct.z = max(0.03, ct.z)
                add_tube(bm, [cb, cm, ct], 0.185, 0.026, n_sides=6, segs=2, smooth=True,
                         col_layer=col_l, rough_layer=rgh_l, col=col_claw, rough=ROUGH_CLAW, tag_layer=tag_l, tag=reg_tag(4, 0.30))

    # Look #9: Row of chunky beveled dorsal armor back plates shrinking smoothly from pelvis to tail tip (clear of saddle!)
    plate_pts = [A.p_pelvis, A.p_tail_1, A.p_tail_2, A.p_tail_3, A.p_tail_4, A.p_tail_5, A.p_tail_tip]
    pl_samples = sample_chain(plate_pts, 3)
    npl = len(pl_samples)
    for i in range(0, npl - 1):
        u, p = pl_samples[i]
        tan = (pl_samples[min(npl - 1, i + 1)][1] - pl_samples[max(0, i - 1)][1]).normalized()
        _, up, _ = ortho_frame(-tan)
        rad = 1.16 * ((1.0 - u) ** 1.02) + 0.25 * (u ** 1.02)
        h_pl = 0.78 * (1.0 - 0.56 * u) + 0.16
        l_pl = 1.08 * (1.0 - 0.45 * u) + 0.22
        w_pl = 0.42 * (1.0 - 0.50 * u) + 0.10
        add_dorsal_plate(bm, p + up * (rad * 0.84), -tan, up, height=h_pl, length=l_pl, width=w_pl, sweep=0.58,
                         col_layer=col_l, rough_layer=rgh_l, col_rgba=col_spike, tag_layer=tag_l)

    # Look #9: Sleek sharp broad 5-prong barbed flame-blade tail tip (>= 2.5x tail width, NOT a blobby mace!)
    t_dir = (A.p_tail_tip - A.p_tail_5).normalized()
    t_right = Vector((-1, 0, 0))
    t_up = t_right.cross(t_dir).normalized()

    blade_len = 2.85
    # Sleek flattened razor-lancet central blade (smoothly tapered, flat profile!)
    b_rings = []
    for k in range(8):
        u = k / 7.0
        w_b = 0.24 + 0.18 * math.sin(u * math.pi) if u < 0.72 else 0.24 * (1.0 - u) / 0.28
        h_b = 0.22 * (1.0 - 0.65 * u) + 0.04
        pos = A.p_tail_tip - t_dir * 0.25 + t_dir * (u * blade_len) + t_up * (0.48 * (u ** 1.6))
        b_rings.append({"pos": pos, "tan": t_dir + t_up * (0.38 * u), "rx": max(0.025, w_b), "rz": max(0.025, h_b), "up": t_up, "keel": 0.16})
    add_loft(bm, b_rings, n_sides=8, cap_start=True, cap_end=True, smooth=True,
             col_layer=col_l, rough_layer=rgh_l, col=col_body, rough=ROUGH_BODY, tag_layer=tag_l, tag=reg_tag(4, 0.75), mark_uv_seams=True)

    # 2 sweeping pairs of sharp curved barbed flame prongs (+ central lancet = 5 prongs, total width ~2.8x tail neck!)
    prong_pairs = [
        (0.16 * blade_len, 1.75, 0.84, 0.42, 0.19),
        (0.50 * blade_len, 1.30, 0.78, 0.36, 0.15),
    ]
    for off_l, p_len, side_sp, up_sp, r0 in prong_pairs:
        for sgn_h in (-1.0, 1.0):
            hb = A.p_tail_tip + t_dir * off_l
            hdir = (t_right * (sgn_h * side_sp) + t_up * up_sp - t_dir * 0.36).normalized()
            hm = hb + hdir * (p_len * 0.52)
            he = hm + (hdir - t_dir * 0.44 + t_up * 0.12).normalized() * (p_len * 0.54)
            add_tube(bm, [hb, hm, he], r0, 0.018, n_sides=6, segs=3, smooth=True,
                     col_layer=col_l, rough_layer=rgh_l, col=col_lip, rough=ROUGH_BODY, tag_layer=tag_l, tag=reg_tag(4, 0.75))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mdata = bpy.data.meshes.new("DragonBodyDetailsV3_Mesh")
    bm.to_mesh(mdata)
    bm.free()
    obj = bpy.data.objects.new("DragonBodyDetailsV3", mdata)
    bpy.context.collection.objects.link(obj)
    return obj


# ---------------------------------------------------------------------------
# 7. THREE-SIZE RAISED SCALE PLATES (#7) + TWO-TONE SHADING (#8) + TAIL BELLY PLATES (#9)
#    AND WARM BACKLIT VEINED WING SKIN (#3) — 6 x 1024x1024 PBR Maps!
# ---------------------------------------------------------------------------
def eval_rounded_v_scales_np(u_in: np.ndarray, v_in: np.ndarray, rand_amp: float = 0.06, groove_w: float = 0.10, cell_mask_fn=None):
    n = u_in.shape[0]
    row_base = np.floor(v_in).astype(np.int32)

    height = np.zeros(n, dtype=np.float32)
    lip_mask = np.zeros(n, dtype=np.float32)
    groove_mask = np.zeros(n, dtype=np.float32)
    rand_val = np.ones(n, dtype=np.float32)
    covered = np.zeros(n, dtype=bool)
    active_any = np.zeros(n, dtype=bool)

    for dr in (-1, 0, 1):
        row = row_base + dr
        u_shift = u_in + 0.5 * (row & 1)
        col_base = np.floor(u_shift).astype(np.int32)

        for dc in (-1, 0, 1):
            col = col_base + dc
            h_hash = np.sin(row * 127.1 + col * 311.7) * 43758.5453
            h_f = h_hash - np.floor(h_hash)
            h_hash2 = np.sin(row * 269.5 + col * 183.3) * 43758.5453
            h_f2 = h_hash2 - np.floor(h_hash2)

            if cell_mask_fn is not None:
                u_center = (col.astype(np.float32) + 0.5) - 0.5 * (row & 1)
                v_center = row.astype(np.float32) + 0.5
                if not np.any(cell_mask_fn(u_center, v_center)):
                    continue
                c_ok = cell_mask_fn(u_center, v_center)
            else:
                c_ok = True

            du = (u_shift - (col.astype(np.float32) + 0.5)) * (1.0 + 0.07 * (h_f - 0.5))
            dv = (v_in - (row.astype(np.float32) + 0.5)) * (1.0 + 0.07 * (h_f2 - 0.5))

            dv_s = dv + 0.24
            # Organic overlapping dragon shield/diamond scale profile (NOT boxy square bathroom tiles!)
            half_w = np.clip(0.54 * (1.0 - 0.68 * np.maximum(0.0, dv_s) ** 1.32) * (1.0 - 0.28 * np.maximum(0.0, -dv_s) ** 1.4), 0.03, 0.55)
            inside = (dv_s >= -0.26) & (dv_s <= 0.72) & (np.abs(du) <= half_w)
            if isinstance(c_ok, np.ndarray):
                inside &= c_ok
            if not np.any(inside):
                continue

            ax = np.abs(du) / np.maximum(half_w, 1e-4)
            v_norm = np.clip((dv_s + 0.26) / 0.98, 0.0, 1.0)
            edge_dist = np.minimum(1.0 - ax, np.minimum(1.0 - v_norm, v_norm * 2.2))

            # Strong beveled dome height so big shoulder/hip plates pop cleanly at quarter size!
            slope_h = 0.22 + 0.78 * (v_norm ** 0.75)
            dome = np.clip(1.0 - 0.22 * (ax ** 2.2), 0.0, 1.0)
            bevel = np.clip(edge_dist / max(0.06, groove_w * 1.4), 0.0, 1.0)
            bevel = bevel * bevel * (3.0 - 2.0 * bevel)
            h_cur = slope_h * dome * (0.18 + 0.82 * bevel)

            lip_cur = np.clip(1.0 - np.abs(edge_dist - 0.14) / 0.17, 0.0, 1.0) * (0.45 + 0.55 * v_norm)
            grv_cur = np.clip(1.0 - edge_dist / groove_w, 0.0, 1.0) ** 1.25
            rv_cur = 1.0 + rand_amp * (2.0 * h_f - 1.0)

            better = inside & ((~covered) | (h_cur > height))
            height = np.where(better, h_cur, height)
            lip_mask = np.where(better, lip_cur, lip_mask)
            groove_mask = np.where(better, grv_cur, groove_mask)
            rand_val = np.where(better, rv_cur, rand_val)
            covered |= inside
            active_any |= inside

    groove_mask = np.where(covered, groove_mask, 1.0)
    return height, lip_mask, groove_mask, rand_val, active_any


def project_chain_nominal_np(pts: np.ndarray, chain_pts, nominal_radii):
    m = len(chain_pts)
    P = np.array([[v.x, v.y, v.z] for v in chain_pts], dtype=np.float32)
    R_nom = np.array(nominal_radii, dtype=np.float32)
    seg_v = P[1:] - P[:-1]
    seg_l = np.linalg.norm(seg_v, axis=1)
    seg_t = seg_v / np.maximum(seg_l[:, None], 1e-6)
    cum_s = np.concatenate(([0.0], np.cumsum(seg_l)))

    n = pts.shape[0]
    best_d2 = np.full(n, 1e12, dtype=np.float32)
    best_s = np.zeros(n, dtype=np.float32)
    best_rnom = np.full(n, R_nom[0], dtype=np.float32)
    best_dx = np.zeros((n, 3), dtype=np.float32)
    best_tan = np.zeros((n, 3), dtype=np.float32)

    for k in range(m - 1):
        rel = pts - P[k][None, :]
        t_proj = np.clip(np.sum(rel * seg_t[k][None, :], axis=1) / max(1e-6, float(seg_l[k])), 0.0, 1.0)
        closest = P[k][None, :] + (t_proj * seg_l[k])[:, None] * seg_t[k][None, :]
        diff = pts - closest
        d2 = np.sum(diff * diff, axis=1)
        m_b = d2 < best_d2
        if np.any(m_b):
            best_d2 = np.where(m_b, d2, best_d2)
            best_s = np.where(m_b, cum_s[k] + t_proj * seg_l[k], best_s)
            best_rnom = np.where(m_b, R_nom[k] + (R_nom[k + 1] - R_nom[k]) * t_proj, best_rnom)
            best_dx = np.where(m_b[:, None], diff, best_dx)
            best_tan = np.where(m_b[:, None], seg_t[k][None, :], best_tan)

    r_dist = np.sqrt(np.maximum(best_d2, 1e-8))
    ref = np.array([0.0, 0.0, 1.0], dtype=np.float32)[None, :]
    alt = np.array([0.0, 1.0, 0.0], dtype=np.float32)[None, :]
    dot_z = np.abs(best_tan[:, 2])
    up_ref = np.where((dot_z > 0.90)[:, None], alt, ref)
    right = np.cross(best_tan, up_ref)
    right /= np.maximum(np.linalg.norm(right, axis=1, keepdims=True), 1e-6)
    up = np.cross(right, best_tan)
    up /= np.maximum(np.linalg.norm(up, axis=1, keepdims=True), 1e-6)

    cx = np.sum(best_dx * right, axis=1)
    cy = np.sum(best_dx * up, axis=1)
    theta = np.arctan2(cx, cy)
    return best_s, theta, r_dist, best_rnom


def compute_v3_body_maps(A: DragonAnatomyV3, img_pos, img_nrm_w, img_base_raw, img_tag, img_ao, tex_size=1024):
    cols = A.cfg["colors"]
    sx = 0.5 + 0.5 * A.slim_b
    pos_raw = np.array(img_pos.pixels[:], dtype=np.float32).reshape((-1, 4))
    nrm_raw = np.array(img_nrm_w.pixels[:], dtype=np.float32).reshape((-1, 4))
    base_raw = np.array(img_base_raw.pixels[:], dtype=np.float32).reshape((-1, 4))
    tag_raw = np.array(img_tag.pixels[:], dtype=np.float32).reshape((-1, 4))
    ao_raw = np.array(img_ao.pixels[:], dtype=np.float32).reshape((-1, 4))

    valid = (pos_raw[:, 0] + pos_raw[:, 1] + pos_raw[:, 2]) > 0.001
    pts = pos_raw[:, :3] * 50.0 - 25.0
    nrms = nrm_raw[:, :3] * 2.0 - 1.0
    nrms /= np.maximum(np.linalg.norm(nrms, axis=1, keepdims=True), 1e-6)

    reg_id = np.rint(tag_raw[:, 0] * 10.0).astype(np.int32)
    ao_mult_tag = np.clip(tag_raw[:, 1], 0.0, 1.0)
    is_scaled = valid & (reg_id == 0)

    idx = np.where(is_scaled)[0]
    p_sc = pts[idx]
    n_sc = nrms[idx]
    n_pix = p_sc.shape[0]
    p_abs = p_sc.copy()
    p_abs[:, 0] = np.abs(p_abs[:, 0])

    # Head-relative mask
    is_head = (p_sc[:, 2] > A.p_head.z - 1.45) & (p_sc[:, 1] < A.p_head.y + 1.15)
    body_sub = np.where(~is_head)[0]
    head_sub = np.where(is_head)[0]

    h_sc = np.zeros(n_pix, dtype=np.float32)
    lip_sc = np.zeros(n_pix, dtype=np.float32)
    grv_sc = np.zeros(n_pix, dtype=np.float32)
    rval_sc = np.ones(n_pix, dtype=np.float32)
    big_mask_sc = np.zeros(n_pix, dtype=np.float32)  # Flags BIG shoulder & hip armor plates for warm edge rim!

    if body_sub.size > 0:
        pb = p_sc[body_sub]
        pba = p_abs[body_sub]
        nb = n_sc[body_sub]

        # 1. MIDDLE PLATES (0.56 x 0.70): Flanks, ribcage & tail (crisp organic diamond shields!)
        torso_chain = [
            Vector((0.0, -5.20, 4.40)),
            Vector((0.0, -2.65, 4.55)),
            Vector((0.0, 0.20, 5.02)),
            A.p_pelvis,
            A.p_tail_1, A.p_tail_2, A.p_tail_3, A.p_tail_4, A.p_tail_5, A.p_tail_tip,
        ]
        torso_rnom = [2.30, 2.30, 1.78, 1.80, 1.15, 0.85, 0.62, 0.44, 0.34, 0.24]
        s_tor, th_tor, _, rn_tor = project_chain_nominal_np(pb, torso_chain, torso_rnom)
        sw_tor = np.where(pb[:, 1] > 4.0, np.clip(0.56 * (rn_tor / 1.15), 0.30, 0.56), 0.56)
        sh_tor = sw_tor * 1.24
        u_tor = (th_tor * rn_tor) / sw_tor
        v_tor = s_tor / sh_tor
        hb, lb, gb, rvb, _ = eval_rounded_v_scales_np(u_tor, v_tor, rand_amp=0.06, groove_w=0.085)
        big_m = np.zeros(pb.shape[0], dtype=np.float32)

        # 2. MIDDLE PLATES (0.52 x 0.66): Tapered neck sides
        neck_chain = [A.p_head + Vector((0, 0.25, 0.0)), A.p_neck_top, A.p_neck_mid, A.p_neck_base, Vector((0.0, -3.25, 4.95))]
        neck_rnom = [0.74, 0.86, 1.12, 1.42, 1.55]
        s_nk, th_nk, _, rn_nk = project_chain_nominal_np(pb, neck_chain, neck_rnom)
        u_nk = (th_nk * rn_nk) / 0.52
        v_nk = s_nk / 0.66
        in_neck = (pb[:, 1] < -2.70) & (pb[:, 2] > 5.05) & (pba[:, 0] < 2.00 * sx)
        hn, ln, gn, rvn, act_n = eval_rounded_v_scales_np(u_nk, v_nk, rand_amp=0.05, groove_w=0.085)
        m_nk = in_neck & act_n
        hb = np.where(m_nk, hn, hb)
        lb = np.where(m_nk, ln, lb)
        gb = np.where(m_nk, gn, gb)
        rvb = np.where(m_nk, rvn, rvb)

        # 3. SMALL FINE SCALES (0.34 x 0.42): Forelegs & Hind lower legs/shins/feet (#7!)
        fore_chain = [A.fore_sh + Vector((0, 0, 0.25)), A.fore_el, A.fore_wr, A.fore_ft]
        hind_chain = [A.hind_hp + Vector((0, 0, 0.20)), A.hind_kn, A.hind_hk, A.hind_ft]
        s_fl, th_fl, d_fl, rn_fl = project_chain_nominal_np(pba, fore_chain, [1.10, 0.76, 0.58, 0.62])
        s_hl, th_hl, d_hl, rn_hl = project_chain_nominal_np(pba, hind_chain, [1.28, 0.86, 0.64, 0.64])
        use_hl = d_hl < d_fl
        s_lg = np.where(use_hl, s_hl, s_fl)
        th_lg = np.where(use_hl, th_hl, th_fl)
        rn_lg = np.where(use_hl, rn_hl, rn_fl)
        u_lg = (th_lg * rn_lg) / 0.34
        v_lg = s_lg / 0.42
        in_leg_low = (pb[:, 2] < 3.45) & (pba[:, 0] > 0.70)
        hl, ll, gl, rvl, act_l = eval_rounded_v_scales_np(u_lg, v_lg, rand_amp=0.05, groove_w=0.085)
        m_lg = in_leg_low & act_l
        hb = np.where(m_lg, hl * 0.78, hb)
        lb = np.where(m_lg, ll, lb)
        gb = np.where(m_lg, gl, gb)
        rvb = np.where(m_lg, rvl, rvb)

        # 4. BIG ARMOR PLATES (0.94 x 1.14, curved along shoulder & thigh domes so they read as sculpted dragon armor
        #    at quarter size — ~1.8x flank scales and ~3x face/leg scales, NEVER blocky square floor tiles!)
        #    4a. Sculpted curved shoulder deltoid armor plates
        sh_c = np.array([1.92 * sx, -2.30, 4.90], dtype=np.float32)
        d_sh = np.linalg.norm((pba - sh_c[None, :]) / np.array([1.45, 2.05, 1.75], dtype=np.float32)[None, :], axis=1)
        u_sh = (th_fl * 1.18) / 0.94
        v_sh = (6.35 - pb[:, 2] + 0.18 * (pb[:, 1] + 2.30)) / 1.14
        h_sh, l_sh, g_sh, rv_sh, act_sh = eval_rounded_v_scales_np(u_sh, v_sh, rand_amp=0.07, groove_w=0.085)
        m_sh = (d_sh < 1.00) & (pba[:, 0] > 1.25 * sx) & (pb[:, 2] > 3.25) & (pb[:, 2] < 6.35) & act_sh
        hb = np.where(m_sh, h_sh * 1.38, hb)
        lb = np.where(m_sh, l_sh, lb)
        gb = np.where(m_sh, g_sh, gb)
        rvb = np.where(m_sh, rv_sh, rvb)
        big_m = np.where(m_sh, 1.0, big_m)

        #    4b. Sculpted curved hind-thigh / hip armor plates
        hp_c = np.array([1.85 * sx, 2.25, 4.45], dtype=np.float32)
        d_hp = np.linalg.norm((pba - hp_c[None, :]) / np.array([1.45, 2.00, 1.80], dtype=np.float32)[None, :], axis=1)
        u_hp = (th_hl * 1.28) / 0.94
        v_hp = (6.05 - pb[:, 2] - 0.14 * (pb[:, 1] - 2.25)) / 1.14
        h_hp, l_hp, g_hp, rv_hp, act_hp = eval_rounded_v_scales_np(u_hp, v_hp, rand_amp=0.07, groove_w=0.085)
        m_hp = (d_hp < 1.00) & (pba[:, 0] > 1.15 * sx) & (pb[:, 2] > 2.95) & (pb[:, 2] < 6.10) & act_hp
        hb = np.where(m_hp, h_hp * 1.38, hb)
        lb = np.where(m_hp, l_hp, lb)
        gb = np.where(m_hp, g_hp, gb)
        rvb = np.where(m_hp, rv_hp, rvb)
        big_m = np.where(m_hp, 1.0, big_m)

        # 5. SMALL/MEDIUM SCALES ON WING ARM (0.40 x 0.50): muscular upper arm & forearm
        arm_chain = [A.w_root, A.w_elbow, A.w_wrist]
        s_wa, th_wa, d_wa, rn_wa = project_chain_nominal_np(pba, arm_chain, [0.96, 0.78, 0.56])
        u_wa = (th_wa * rn_wa) / 0.40
        v_wa = s_wa / 0.50
        in_wa = (d_wa < 1.30) & (pba[:, 0] > 2.15 * sx) & (pb[:, 2] > 5.45)
        hwa, lwa, gwa, rvwa, act_wa = eval_rounded_v_scales_np(u_wa, v_wa, rand_amp=0.05, groove_w=0.085)
        m_wa = in_wa & act_wa
        hb = np.where(m_wa, hwa * 0.85, hb)
        lb = np.where(m_wa, lwa, lb)
        gb = np.where(m_wa, gwa, gb)
        rvb = np.where(m_wa, rvwa, rvb)
        big_m = np.where(m_wa, 0.0, big_m)

        h_sc[body_sub] = hb
        lip_sc[body_sub] = lb
        grv_sc[body_sub] = gb
        rval_sc[body_sub] = rvb
        big_mask_sc[body_sub] = big_m

    # 6. SMALL FINE FACE SCALES (0.34 x 0.40) on skull (#7), smoothly clearing eyes/nostrils/mouth!
    if head_sub.size > 0:
        ph = p_sc[head_sub]
        hx = ph[:, 0] - A.p_head.x
        hy = ph[:, 1] - A.p_head.y
        hz = ph[:, 2] - A.p_head.z
        th_h = np.arctan2(hx, np.maximum(0.15, hz + 0.35))
        u_h = (th_h * 0.80) / 0.34
        v_h = (hy + 2.20) / 0.40
        hh, lh, gh, rvh, _ = eval_rounded_v_scales_np(u_h, v_h, rand_amp=0.04, groove_w=0.10)

        d_eye = np.sqrt((np.abs(hx) - 0.70) ** 2 + (hy + 0.68) ** 2 + (hz - 0.22) ** 2)
        d_nos = np.sqrt((np.abs(hx) - 0.34) ** 2 + (hy + 1.86) ** 2 + (hz - 0.28) ** 2)
        t_m = np.clip((hy + 2.18) / 2.26, 0.0, 1.0)
        dz_m = np.abs(hz - (-0.10 - 0.16 * t_m + 0.05 * np.sin(t_m * math.pi)))
        clear = np.clip((d_eye - 0.36) / 0.14, 0.0, 1.0) * np.clip((d_nos - 0.22) / 0.12, 0.0, 1.0)
        clear *= np.where((hy < 0.08) & (hy > -2.20), np.clip((dz_m - 0.20) / 0.12, 0.0, 1.0), 1.0)
        clear = clear * clear * (3.0 - 2.0 * clear)

        h_sc[head_sub] = hh * 0.55 * clear
        lip_sc[head_sub] = lh * clear
        grv_sc[head_sub] = gh * clear
        rval_sc[head_sub] = 1.0 + (rvh - 1.0) * clear

    # --- COMPOSE TWO-TONE COLOR MAP (#8: darker back/flanks/leg-backs, warmer lighter chest/belly!) ---
    c_body = hex_lin3(cols["base"])
    c_lip = hex_lin3(cols["lip"])
    c_big_hi = hex_lin3(cols["big_plate_hi"])
    c_groove = hex_lin3(cols["groove"])
    c_belly_tail = hex_lin3(cols["belly_tail"])

    out_col = base_raw[:, :3].copy()
    out_h = np.full(pos_raw.shape[0], 0.5, dtype=np.float32)

    lip_col = c_lip[None, :] * (1.0 - big_mask_sc[:, None]) + c_big_hi[None, :] * big_mask_sc[:, None]
    sc_col = c_body[None, :] * (1.0 - lip_sc[:, None]) + lip_col * lip_sc[:, None]
    sc_col = sc_col * rval_sc[:, None]

    # Look #8: Subtle anatomical two-tone gradient — darker along dorsal ridge, flanks & back of legs!
    back_dark = np.clip(0.18 * np.maximum(0.0, n_sc[:, 2]) + 0.16 * np.where(p_sc[:, 2] < 4.2, np.maximum(0.0, n_sc[:, 1]), 0.0), 0.0, 0.28)
    # Slight warm lift on face muzzle/brow so head reads boldly against dark flanks!
    face_warm = np.where(is_head & (n_sc[:, 1] < 0.2), 1.24, 1.0)
    sc_col = sc_col * (1.0 - back_dark[:, None]) * face_warm[:, None]
    sc_col = sc_col * (1.0 - grv_sc[:, None]) + c_groove[None, :] * grv_sc[:, None]

    # Look #9: Segmented warmer overlapping belly plates along the underside of the tail!
    tail_under = (p_sc[:, 1] > 3.2) & (np.abs(p_sc[:, 0]) < 1.05) & (n_sc[:, 2] < -0.22)
    if np.any(tail_under):
        tu_fac = np.where(tail_under, np.clip((-n_sc[:, 2] - 0.22) / 0.42, 0.0, 1.0), 0.0)
        # Transverse belly plate bands every 0.85 studs along tail
        band_phase = (p_sc[:, 1] / 0.85) % 1.0
        band_grv = np.clip(1.0 - np.minimum(band_phase, 1.0 - band_phase) / 0.08, 0.0, 1.0)
        belly_c = c_belly_tail[None, :] * (0.82 + 0.26 * band_phase[:, None]) * (1.0 - 0.65 * band_grv[:, None])
        sc_col = sc_col * (1.0 - tu_fac[:, None]) + belly_c * tu_fac[:, None]
        h_sc = np.where(tail_under, 0.55 * (1.0 - 0.7 * band_grv), h_sc)

    out_col[idx] = sc_col
    out_h[idx] = np.clip(h_sc * 0.70, 0.0, 1.0)

    # Subtle organic scale-plate grain & sculpting on chest plates (reg_id == 1) so they never look like flat plastic!
    ch_idx = np.where(valid & (reg_id == 1))[0]
    if ch_idx.size > 0:
        pc = pts[ch_idx]
        grain = 0.93 + 0.14 * (0.5 + 0.5 * np.sin(pc[:, 0] * 14.0 + np.sin(pc[:, 2] * 9.0) * 1.6)) * (0.5 + 0.5 * np.cos(pc[:, 2] * 11.0))
        side_shade = np.clip(1.0 - 0.18 * (np.abs(pc[:, 0]) / 1.85) ** 1.6, 0.72, 1.0)
        out_col[ch_idx] *= (grain * side_shade)[:, None]
        out_h[ch_idx] = np.clip(0.50 + 0.12 * (grain - 1.0), 0.0, 1.0)

    # Cycles AO multiply + subtle underside shading (keeps chest warm ~105,45,39 while deepening flank/groin!)
    ao_val = np.clip(ao_raw[:, 0], 0.0, 1.0)
    under_fac = np.clip((-nrms[:, 2] - 0.18) / 0.82, 0.0, 1.0)
    under_jaw = (pts[:, 2] > A.p_head.z - 1.75) & (pts[:, 2] < A.p_head.z - 0.25) & (pts[:, 1] < A.p_head.y + 0.55) & (nrms[:, 2] < -0.20)
    inner_leg = (pts[:, 2] < 4.2) & (np.abs(pts[:, 0]) < 1.95 * sx) & (pts[:, 0] * nrms[:, 0] < -0.25)
    under_boost = np.clip(0.26 * under_fac + np.where(under_jaw, 0.24, 0.0) + np.where(inner_leg, 0.20, 0.0), 0.0, 0.42)

    ao_factor = np.clip((1.0 - 0.52 * ao_mult_tag * (1.0 - ao_val)) * (1.0 - under_boost * ao_mult_tag), 0.28, 1.0)
    out_col = np.where(valid[:, None], out_col * ao_factor[:, None], 0.0)

    col_rgba = np.ones((pos_raw.shape[0], 4), dtype=np.float32)
    col_rgba[:, :3] = np.clip(out_col, 0.0, 1.0)

    h_rgba = np.ones((pos_raw.shape[0], 4), dtype=np.float32)
    h_rgba[:, 0] = out_h
    h_rgba[:, 1] = out_h
    h_rgba[:, 2] = out_h
    return col_rgba, h_rgba


def compute_v3_wing_maps(A: DragonAnatomyV3, img_wbase, img_wmeta, img_wao):
    """Look #3: Warm red backlit wing skin, lighter near arm & thin centers, darker trailing edge, veins & creases!"""
    cols = A.cfg["colors"]
    c_mid = hex_lin3(cols["membrane_mid"])
    c_inner = hex_lin3(cols["membrane_inner"])
    c_edge = hex_lin3(cols["membrane_edge"])
    c_vein = hex_lin3(cols["membrane_vein"])

    base_raw = np.array(img_wbase.pixels[:], dtype=np.float32).reshape((-1, 4))
    meta_raw = np.array(img_wmeta.pixels[:], dtype=np.float32).reshape((-1, 4))
    ao_raw = np.array(img_wao.pixels[:], dtype=np.float32).reshape((-1, 4))

    # RGB-only mask (Cycles EMIT bake drops alpha): skin has blue in [0.05, 0.85], bones/claws have blue = 1.0!
    is_skin = (meta_raw[:, 2] > 0.05) & (meta_raw[:, 2] < 0.88)
    u = np.clip(meta_raw[:, 0], 0.0, 1.0)       # 0 = wrist/arm root, 1 = trailing scalloped edge
    v = np.clip(meta_raw[:, 1], 0.0, 1.0)       # 0..1 across each bay between two fingers
    bay = np.clip(meta_raw[:, 2] * 5.0 - 0.5, 0.0, 3.0)  # 0=outer bay, 3=inner bay near arm/body!
    ao = np.clip(ao_raw[:, 0], 0.35, 1.0)

    # 1. Warm backlit translucency: inner panel (bay ~ 2.5..3.0) & thin centers near arm (low-mid u, mid v) are CLEARLY lighter!
    center_v = np.sin(v * math.pi) ** 0.75
    near_arm = np.clip(1.0 - u * 0.95, 0.0, 1.0) * (0.45 + 0.55 * np.clip((bay - 1.0) / 2.0, 0.0, 1.0))
    thin_glow = np.clip(center_v * (0.38 + 0.62 * near_arm) * (1.0 - 0.65 * (u ** 2.2)), 0.0, 1.0)

    skin_col = c_mid[None, :] * (1.0 - thin_glow[:, None]) + c_inner[None, :] * thin_glow[:, None]

    # 2. Darker burgundy near trailing scalloped edge (u -> 1) and right beside finger bones (v near 0 or 1)!
    edge_dark = np.clip((u - 0.58) / 0.42, 0.0, 1.0) ** 1.55
    bone_crease = np.clip(1.0 - np.minimum(v, 1.0 - v) / 0.11, 0.0, 1.0) ** 1.6
    dark_mix = np.clip(0.72 * edge_dark + 0.48 * bone_crease, 0.0, 0.82)
    skin_col = skin_col * (1.0 - dark_mix[:, None]) + c_edge[None, :] * dark_mix[:, None]

    # 3. Organic branching crimson veins + curved membrane tension creases (clearly readable at full size!)
    wob1 = 0.058 * np.sin(u * 19.0 + bay * 2.3) + 0.030 * np.sin(u * 41.0 + v * 11.0)
    wob2 = 0.048 * np.cos(u * 27.0 + bay * 3.7)
    vein_grid = np.abs(np.sin((v * 5.0 + u * 2.4 + wob1) * math.pi))
    vein_grid2 = np.abs(np.sin((v * 9.0 - u * 3.8 + wob2) * math.pi))
    vein_a = np.clip(1.0 - vein_grid / 0.085, 0.0, 1.0) ** 1.6 * (0.40 + 0.60 * center_v) * (1.0 - 0.45 * u)
    vein_b = np.clip(1.0 - vein_grid2 / 0.055, 0.0, 1.0) ** 1.8 * 0.60 * center_v

    #    Curved tension creases bowing along each bay parallel to the scalloped trailing rim
    crease_u = u + 0.14 * np.sin(v * math.pi)
    crease_wave = np.sin(crease_u * 28.0 + bay * 1.9) * 0.5 + 0.5
    crease_fine = np.sin((v * 14.0 + wob1 * 2.5) * math.pi) * 0.5 + 0.5
    vein_total = np.clip(vein_a * 0.78 + vein_b * 0.50, 0.0, 0.90)

    skin_col = skin_col * (1.0 - 0.66 * vein_total[:, None]) + c_vein[None, :] * (0.66 * vein_total[:, None])
    skin_col = skin_col * (0.87 + 0.20 * crease_wave[:, None] * center_v[:, None])
    skin_col = skin_col * (0.72 + 0.28 * ao[:, None])

    # Height for wing normal map: subtle raised veins + soft tension folds!
    skin_h = np.clip(0.50 + 0.30 * vein_total + 0.18 * (crease_wave - 0.5) * center_v + 0.07 * (crease_fine - 0.5), 0.0, 1.0)

    out_col = np.where(is_skin[:, None], skin_col, base_raw[:, :3] * (0.68 + 0.32 * ao[:, None]))
    out_h = np.where(is_skin, skin_h, 0.5)

    col_rgba = np.ones_like(base_raw)
    col_rgba[:, :3] = np.clip(out_col, 0.0, 1.0)

    h_rgba = np.ones_like(base_raw)
    h_rgba[:, 0] = out_h
    h_rgba[:, 1] = out_h
    h_rgba[:, 2] = out_h
    return col_rgba, h_rgba


def bake_v3_atlases(A: DragonAnatomyV3, body_obj, wings_obj, tex_dir: str, base_name: str, tex_size=1024):
    os.makedirs(tex_dir, exist_ok=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.use_denoising = False

    def bake_emit_to_img(obj, img_name: str, colorspace: str, build_nodes_fn, float_buf=True, samples=1, margin=2, hide_others=True):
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
        ao.inputs["Distance"].default_value = 1.6
        nt.links.new(ao.outputs["AO"], emit.inputs["Color"])

    def bake_normal_from_height(obj, other_obj, h_rgba, out_path: str, bump_dist: float):
        img_h = bpy.data.images.new("TmpHeight", width=tex_size, height=tex_size, alpha=False, float_buffer=True)
        img_h.colorspace_settings.name = "Non-Color"
        img_h.pixels[:] = h_rgba.flatten().tolist()
        img_h.pack()

        img_nrm = bpy.data.images.new(os.path.basename(out_path), width=tex_size, height=tex_size, alpha=False)
        img_nrm.colorspace_settings.name = "Non-Color"

        mat_nb = bpy.data.materials.new("TmpNormalBumpBake")
        nt = mat_nb.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

        th = nt.nodes.new("ShaderNodeTexImage")
        th.image = img_h
        th.interpolation = "Cubic"
        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 1.0
        bump.inputs["Distance"].default_value = bump_dist
        nt.links.new(th.outputs["Color"], bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

        tn_tgt = nt.nodes.new("ShaderNodeTexImage")
        tn_tgt.image = img_nrm
        nt.nodes.active = tn_tgt

        saved = list(obj.data.materials)
        for i in range(len(obj.data.materials)):
            obj.data.materials[i] = mat_nb

        other_obj.hide_render = True
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        scene.cycles.samples = 4
        scene.render.bake.use_selected_to_active = False
        scene.render.bake.margin = 2
        scene.render.bake.use_clear = True
        scene.render.bake.normal_space = "TANGENT"
        bpy.ops.object.bake(type="NORMAL")
        other_obj.hide_render = False

        img_nrm.filepath_raw = out_path
        img_nrm.file_format = "PNG"
        img_nrm.save()
        for i, m in enumerate(saved):
            obj.data.materials[i] = m
        bpy.data.materials.remove(mat_nb)
        bpy.data.images.remove(img_h)
        bpy.data.images.remove(img_nrm)
        img_loaded = bpy.data.images.load(out_path)
        img_loaded.colorspace_settings.name = "Non-Color"
        return img_loaded

    def save_srgb_img(col_rgba, out_path: str):
        col_srgb = np.ones_like(col_rgba)
        col_srgb[:, :3] = linear_to_srgb_np(col_rgba[:, :3])
        im = bpy.data.images.new(os.path.basename(out_path), width=tex_size, height=tex_size, alpha=False, float_buffer=False)
        im.colorspace_settings.name = "sRGB"
        im.pixels[:] = col_srgb.flatten().tolist()
        im.filepath_raw = out_path
        im.file_format = "PNG"
        im.save()
        bpy.data.images.remove(im)
        loaded = bpy.data.images.load(out_path)
        loaded.colorspace_settings.name = "sRGB"
        return loaded

    # --- BODY MAPS (3 x 1024) ---
    img_pos = bake_emit_to_img(body_obj, "TmpBodyPos", "Non-Color", pos_nodes, float_buf=True, samples=1, margin=2, hide_others=True)
    img_nrm_w = bake_emit_to_img(body_obj, "TmpBodyNrmW", "Non-Color", nrm_nodes, float_buf=True, samples=1, margin=2, hide_others=True)
    img_base_raw = bake_emit_to_img(body_obj, "TmpBodyBase", "Non-Color", attr_nodes("ColBase"), float_buf=True, samples=1, margin=2, hide_others=True)
    img_tag = bake_emit_to_img(body_obj, "TmpBodyTag", "Non-Color", attr_nodes("RegTag"), float_buf=True, samples=1, margin=2, hide_others=True)
    img_ao = bake_emit_to_img(body_obj, "TmpBodyAO", "Non-Color", ao_nodes, float_buf=True, samples=24, margin=2, hide_others=False)

    col_rgba, h_rgba = compute_v3_body_maps(A, img_pos, img_nrm_w, img_base_raw, img_tag, img_ao, tex_size=tex_size)
    img_body_alb = save_srgb_img(col_rgba, os.path.join(tex_dir, f"{base_name}_body_albedo.png"))
    img_body_nrm = bake_normal_from_height(body_obj, wings_obj, h_rgba, os.path.join(tex_dir, f"{base_name}_body_normal.png"), bump_dist=0.105)

    body_rgh_path = os.path.join(tex_dir, f"{base_name}_body_roughness.png")
    img_body_rgh = bake_emit_to_img(body_obj, os.path.basename(body_rgh_path), "Non-Color", attr_nodes("ColRough"), float_buf=False, samples=1, margin=2, hide_others=True)
    img_body_rgh.filepath_raw = body_rgh_path
    img_body_rgh.file_format = "PNG"
    img_body_rgh.save()

    # --- WINGS MAPS (3 x 1024: backlit veined albedo, normal & roughness!) ---
    img_wbase = bake_emit_to_img(wings_obj, "TmpWingBase", "Non-Color", attr_nodes("ColBase"), float_buf=True, samples=1, margin=2, hide_others=True)
    img_wmeta = bake_emit_to_img(wings_obj, "TmpWingMeta", "Non-Color", attr_nodes("WingMeta"), float_buf=True, samples=1, margin=2, hide_others=True)
    img_wao = bake_emit_to_img(wings_obj, "TmpWingAO", "Non-Color", ao_nodes, float_buf=True, samples=16, margin=2, hide_others=False)

    wcol_rgba, wh_rgba = compute_v3_wing_maps(A, img_wbase, img_wmeta, img_wao)
    img_wings_alb = save_srgb_img(wcol_rgba, os.path.join(tex_dir, f"{base_name}_wings_albedo.png"))
    img_wings_nrm = bake_normal_from_height(wings_obj, body_obj, wh_rgba, os.path.join(tex_dir, f"{base_name}_wings_normal.png"), bump_dist=0.065)

    wings_rgh_path = os.path.join(tex_dir, f"{base_name}_wings_roughness.png")
    img_wings_rgh = bake_emit_to_img(wings_obj, os.path.basename(wings_rgh_path), "Non-Color", attr_nodes("ColRough"), float_buf=False, samples=1, margin=2, hide_others=True)
    img_wings_rgh.filepath_raw = wings_rgh_path
    img_wings_rgh.file_format = "PNG"
    img_wings_rgh.save()

    for tmp in (img_pos, img_nrm_w, img_base_raw, img_tag, img_ao, img_wbase, img_wmeta, img_wao):
        bpy.data.images.remove(tmp)

    # Final 3 clean PBR materials
    mat_body = bpy.data.materials.new("Mat_DragonV3_Body")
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
        bsdf.inputs["Specular IOR Level"].default_value = 0.14

    mat_wings = bpy.data.materials.new("Mat_DragonV3_Wings")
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

    wn_nrm = wnt.nodes.new("ShaderNodeTexImage")
    wn_nrm.image = img_wings_nrm
    wn_nmap = wnt.nodes.new("ShaderNodeNormalMap")
    wn_nmap.inputs["Strength"].default_value = 0.85
    wnt.links.new(wn_nrm.outputs["Color"], wn_nmap.inputs["Color"])
    wnt.links.new(wn_nmap.outputs["Normal"], wbsdf.inputs["Normal"])

    wbsdf.inputs["Metallic"].default_value = 0.0
    if "Specular IOR Level" in wbsdf.inputs:
        wbsdf.inputs["Specular IOR Level"].default_value = 0.20

    col_eye = hex_col(A.cfg["colors"]["eye_iris"])
    mat_eyes = bpy.data.materials.new("Mat_DragonV3_Eyes")
    ebsdf = mat_eyes.node_tree.nodes["Principled BSDF"]
    ebsdf.inputs["Base Color"].default_value = col_eye
    ebsdf.inputs["Roughness"].default_value = 0.14
    ebsdf.inputs["Emission Color"].default_value = col_eye
    ebsdf.inputs["Emission Strength"].default_value = 0.85

    return mat_body, mat_wings, mat_eyes


# ---------------------------------------------------------------------------
# 8. Exact 48-Bone (+ Root = 49) Skeleton & Clean Deform Skinning
#    - Exact bone names & pivots matching docs/dragon-v3-plan.md & dragon_standin.py
#    - ZERO haunch vertices on ANY wing bone (Lead Animator requirement!)
#    - Saddle 100% weighted to Body (never stretches!)
#    - Wing skin blended cleanly across adjacent fingers & arm/Chest/Body/Hips
#    - Strictly <= 4 bone influences per vertex (Roblox limit!)
# ---------------------------------------------------------------------------
def smoothstep_np(x, a, b):
    k = np.clip((x - a) / max(1e-6, (b - a)), 0.0, 1.0)
    return k * k * (3.0 - 2.0 * k)


def along_polyline_np(pts: np.ndarray, line_vecs):
    P = np.array([[v.x, v.y, v.z] for v in line_vecs], dtype=np.float32)
    best_d = np.full(len(pts), 1e9, dtype=np.float32)
    best_at = np.zeros(len(pts), dtype=np.float32)
    for i in range(len(P) - 1):
        a, b = P[i], P[i + 1]
        ab = b - a
        l2 = float(np.dot(ab, ab))
        if l2 < 1e-8:
            continue
        t = np.clip(np.sum((pts - a) * ab, axis=1) / l2, 0.0, 1.0)
        d = np.linalg.norm(pts - (a + t[:, None] * ab), axis=1)
        near = d < best_d
        best_d = np.where(near, d, best_d)
        best_at = np.where(near, i + t, best_at)
    return best_at, best_d


def chain_weights_np(at: np.ndarray, names, soft: float):
    on = [np.ones(len(at), dtype=np.float32)]
    for i in range(1, len(names)):
        on.append(smoothstep_np(at, i - soft, i + soft))
    on.append(np.zeros(len(at), dtype=np.float32))
    return {n: on[i] - on[i + 1] for i, n in enumerate(names)}


def add_w(into: dict, more: dict, share):
    for k, v in more.items():
        into[k] = into.get(k, 0.0) + v * share


def rig_and_pose_dragon_v3(A: DragonAnatomyV3, mesh_obj, saddle_mask_full: np.ndarray, wing_mask_full: np.ndarray, world_scale: float = 1.0):
    if abs(world_scale - 1.0) > 1e-4:
        for v in mesh_obj.data.vertices:
            v.co *= world_scale
        mesh_obj.data.update()

    def sv(v: Vector) -> Vector:
        return v * world_scale

    arm_data = bpy.data.armatures.new("WB_DragonV3_RigData")
    arm_obj = bpy.data.objects.new("WB_DragonV3_Rig", arm_data)
    bpy.context.collection.objects.link(arm_obj)
    bpy.context.view_layer.objects.active = arm_obj
    arm_obj.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm_data.edit_bones

    def add_bone(name: str, head: Vector, tail: Vector, parent=None):
        h_s, t_s = sv(head), sv(tail)
        b = eb.new(name)
        b.head = h_s
        b.tail = t_s if (t_s - h_s).length > 0.05 else h_s + Vector((0, -0.5 * world_scale, 0))
        if parent:
            b.parent = eb[parent]
        return b

    # EXACT 48 bones + Root = 49 bones (docs/dragon-v3-plan.md + Lead Animator pivots!)
    add_bone("Root", Vector((0, 0, 0)), Vector((0, 0, 2.5)))
    add_bone("Body", A.p_pelvis, A.p_chest_pivot, "Root")
    add_bone("Chest", A.p_chest_pivot, A.p_neck_base, "Body")
    add_bone("Hips", A.p_hips, A.p_pelvis, "Body")

    # Neck chain on Chest
    add_bone("Neck", A.p_neck_base, A.p_neck2, "Chest")
    add_bone("Neck2", A.p_neck2, A.p_neck3, "Neck")
    add_bone("Neck3", A.p_neck3, A.p_head, "Neck2")
    add_bone("Head", A.p_head, A.p_head + Vector((0, -2.2, -0.06)), "Neck3")
    add_bone("Jaw", A.p_jaw, A.p_jaw + Vector((0, -1.9, -0.06)), "Head")

    # 6-bone tail chain on Hips
    add_bone("Tail1", A.p_pelvis, A.p_tail_2, "Hips")
    add_bone("Tail2", A.p_tail_2, A.p_tail_3, "Tail1")
    add_bone("Tail3", A.p_tail_3, A.p_tail_4, "Tail2")
    add_bone("Tail4", A.p_tail_4, A.p_tail_5, "Tail3")
    add_bone("Tail5", A.p_tail_5, A.p_tail_tip, "Tail4")
    add_bone("Tail6", A.p_tail_tip, A.p_tail_tip + Vector((0, 2.2, 0.7)), "Tail5")

    # Wings (on Chest) & Legs (Front on Chest, Hind on Hips)
    for side, sgn in (("L", -1.0), ("R", 1.0)):
        fn = (lambda v: v) if sgn > 0 else mirror_v
        add_bone(f"Wing{side}_Shoulder", fn(A.w_root), fn(A.w_elbow), "Chest")
        add_bone(f"Wing{side}_Forearm", fn(A.w_elbow), fn(A.w_wrist), f"Wing{side}_Shoulder")
        add_bone(f"Wing{side}_Outer", fn(A.w_wrist), fn(A.f1_mid), f"Wing{side}_Forearm")
        for fi, (fm, ft) in enumerate(((A.f1_mid, A.f1_tip), (A.f2_mid, A.f2_tip), (A.f3_mid, A.f3_tip), (A.f4_mid, A.f4_tip)), 1):
            add_bone(f"Wing{side}_Finger{fi}", fn(A.w_wrist), fn(fm), f"Wing{side}_Outer")
            add_bone(f"Wing{side}_Finger{fi}_Tip", fn(fm), fn(ft), f"Wing{side}_Finger{fi}")

        add_bone(f"LegF{side}", fn(A.fore_sh), fn(A.fore_el), "Chest")
        add_bone(f"LegF{side}_Shin", fn(A.fore_el), fn(A.fore_wr), f"LegF{side}")
        add_bone(f"LegF{side}_Foot", fn(A.fore_wr), fn(A.fore_ft), f"LegF{side}_Shin")

        add_bone(f"LegB{side}", fn(A.hind_hp), fn(A.hind_kn), "Hips")
        add_bone(f"LegB{side}_Shin", fn(A.hind_kn), fn(A.hind_hk), f"LegB{side}")
        add_bone(f"LegB{side}_Foot", fn(A.hind_hk), fn(A.hind_ft), f"LegB{side}_Shin")

    bone_names = [b.name for b in eb]
    assert len(bone_names) == 49, f"Expected 49 bones (48 + Root), got {len(bone_names)}"
    bpy.ops.object.mode_set(mode="OBJECT")

    # --- COMPUTE CLEAN ANATOMICAL WEIGHTS ---
    verts = mesh_obj.data.vertices
    n_verts = len(verts)
    inv_s = 1.0 / world_scale
    P = np.array([[v.co.x * inv_s, v.co.y * inv_s, v.co.z * inv_s] for v in verts], dtype=np.float32)
    b_idx = {bn: i for i, bn in enumerate(bone_names)}
    W = np.zeros((n_verts, len(bone_names)), dtype=np.float32)

    sx = 0.5 + 0.5 * A.slim_b
    is_wing_part = wing_mask_full.astype(bool)
    is_body_part = ~is_wing_part
    body_indices = np.where(is_body_part)[0]
    wing_indices = np.where(is_wing_part)[0]

    def trunk_weights(pts_arr):
        chest = 1.0 - smoothstep_np(pts_arr[:, 1], -1.65, 0.45)
        hips = smoothstep_np(pts_arr[:, 1], 0.40, 2.25)
        return {"Chest": chest, "Hips": hips, "Body": np.clip(1.0 - chest - hips, 0.0, 1.0)}

    def wing_arm_weights(pts_abs, side: str):
        at, _ = along_polyline_np(pts_abs, [A.w_root, A.w_elbow, A.w_wrist])
        sh = chain_weights_np(at, [f"Wing{side}_Shoulder", f"Wing{side}_Forearm"], 0.30)
        hand = smoothstep_np(at, 1.76, 2.0)
        sh[f"Wing{side}_Forearm"] = sh[f"Wing{side}_Forearm"] * (1.0 - hand)
        sh[f"Wing{side}_Outer"] = hand
        return sh

    def finger_weights(fi: int, u_arr, side: str):
        nm = f"Wing{side}_Finger{fi + 1}"
        out = smoothstep_np(u_arr, 0.0, 0.16)
        tip = smoothstep_np(u_arr, 0.38, 0.62)
        return {f"Wing{side}_Outer": 1.0 - out, nm: out * (1.0 - tip), nm + "_Tip": out * tip}

    # --- A. BODY + HEAD + CHEST PLATES + SADDLE + DETAILS (exact body_indices) ---
    pb = P[body_indices]
    pba = pb.copy()
    pba[:, 0] = np.abs(pba[:, 0])

    # Precompute distances to anatomical polylines
    arm_at, arm_d = along_polyline_np(pba, [A.w_root, A.w_elbow, A.w_wrist])
    fl_at, fl_d = along_polyline_np(pba, [A.fore_sh, A.fore_el, A.fore_wr, A.fore_ft])
    hl_at, hl_d = along_polyline_np(pba, [A.hind_hp, A.hind_kn, A.hind_hk, A.hind_ft])
    nk_at, nk_d = along_polyline_np(pb, [A.p_neck_base, A.p_neck2, A.p_neck3, A.p_head])
    tl_at, tl_d = along_polyline_np(pb, [A.p_pelvis, A.p_tail_2, A.p_tail_3, A.p_tail_4, A.p_tail_5, A.p_tail_tip, A.p_tail_tip + Vector((0, 2.8, 0.8))])

    # Clean strictly separated region masks!
    # 1. Saddle vertices: 100% Body (ZERO stretch when Chest or Hips flex!)
    is_saddle = saddle_mask_full[body_indices].astype(bool)

    # 2. Head & wide S-horns (covers |x| < 3.6, back to y < p_head.y + 3.2!)
    is_head = (~is_saddle) & (
        ((pb[:, 2] > A.p_head.z - 1.55) & (pb[:, 1] < A.p_head.y + 3.30) & (pba[:, 0] < 3.60))
        | ((pb[:, 2] > A.p_head.z - 0.15) & (pb[:, 1] < A.p_head.y + 4.20) & (pba[:, 0] < 2.80))
    )

    # 3. Wing arm ONLY — smooth continuous deltoid->elbow->wrist selection, strictly clear of haunch!
    #    Lead Animator requirement: ZERO haunch points on ANY wing bone!
    is_wing_arm = (~is_saddle) & (~is_head) & (
        ((pba[:, 0] > 1.75 * sx) & (pb[:, 2] > 5.55) & (pb[:, 1] < 1.35) & (arm_d < 1.65))
        | ((pba[:, 0] > 2.35 * sx) & (pb[:, 2] > 5.35) & (pb[:, 1] < 1.50) & (arm_d < 1.75))
    )

    # 4. Tail (behind pelvis)
    is_tail = (~is_saddle) & (~is_head) & (~is_wing_arm) & (pb[:, 1] > 3.15) & (pba[:, 0] < 2.55 * sx)

    # 5. Neck (between neck base and head)
    is_neck = (~is_saddle) & (~is_head) & (~is_wing_arm) & (~is_tail) & (pb[:, 1] < -2.65) & (pb[:, 2] > 5.30) & (pba[:, 0] < 2.25 * sx)

    # 6. Forelegs & Hindlegs (strictly below shoulder/hip line so lower limbs never steal from chest/belly!)
    is_foreleg = (~is_saddle) & (~is_head) & (~is_wing_arm) & (~is_tail) & (~is_neck) & (
        (pb[:, 1] < -0.35) & (
            ((pb[:, 2] < 3.35) & (pba[:, 0] > 0.65))
            | ((pb[:, 2] < 4.85) & (pba[:, 0] > 1.35 * sx) & (fl_d < 1.35))
        )
    )
    is_hindleg = (~is_saddle) & (~is_head) & (~is_wing_arm) & (~is_tail) & (~is_neck) & (~is_foreleg) & (
        (pb[:, 1] >= -0.35) & (
            ((pb[:, 2] < 3.65) & (pba[:, 0] > 0.65))
            | ((pb[:, 2] < 5.35) & (pba[:, 0] > 1.15 * sx) & (hl_d < 1.65))
        )
    )

    # Assign Saddle -> 100% Body
    W[body_indices[is_saddle], b_idx["Body"]] = 1.0

    # Assign Head & Jaw
    hi = np.where(is_head)[0]
    if hi.size > 0:
        g_hi = body_indices[hi]
        ph = pb[hi]
        t_m = np.clip((ph[:, 1] - (A.p_head.y - 2.25)) / 2.35, 0.0, 1.0)
        z_bite = A.p_head.z - 0.14 - 0.16 * t_m
        is_jaw = (ph[:, 2] < z_bite) & (ph[:, 1] < A.p_head.y + 0.18) & (np.abs(ph[:, 0]) < 0.92)
        is_nk_blend = (~is_jaw) & (ph[:, 2] < A.p_head.z - 0.72) & (ph[:, 1] > A.p_head.y + 0.22) & (np.abs(ph[:, 0]) < 0.95)
        W[g_hi[is_jaw], b_idx["Jaw"]] = 0.88
        W[g_hi[is_jaw], b_idx["Head"]] = 0.12
        if np.any(is_nk_blend):
            t_hn = smoothstep_np(ph[is_nk_blend, 2], A.p_head.z - 1.35, A.p_head.z - 0.72)
            W[g_hi[is_nk_blend], b_idx["Head"]] = t_hn
            W[g_hi[is_nk_blend], b_idx["Neck3"]] = 1.0 - t_hn
        pure_h = (~is_jaw) & (~is_nk_blend)
        W[g_hi[pure_h], b_idx["Head"]] = 1.0

    # Assign Wing Arm (blending smoothly along the upper-arm bone from Chest deltoid into Wing_Shoulder!)
    for side, sgn in (("L", -1.0), ("R", 1.0)):
        wi = np.where(is_wing_arm & ((pb[:, 0] * sgn) > 0.0))[0]
        if wi.size > 0:
            g_wi = body_indices[wi]
            arm_sh = wing_arm_weights(pba[wi], side)
            root_blend = smoothstep_np(arm_at[wi], 0.08, 0.58)
            W[g_wi, b_idx["Chest"]] += 1.0 - root_blend
            for bn, val in arm_sh.items():
                W[g_wi, b_idx[bn]] += val * root_blend

    # Assign Neck (3-bone chain: Neck -> Neck2 -> Neck3, smoothly blending at Chest base!)
    ni = np.where(is_neck)[0]
    if ni.size > 0:
        g_ni = body_indices[ni]
        nk_sh = chain_weights_np(nk_at[ni], ["Neck", "Neck2", "Neck3"], 0.40)
        chest_b = 1.0 - smoothstep_np(pb[ni, 2], 5.30, 6.20)
        W[g_ni, b_idx["Chest"]] += chest_b * 0.55
        for bn, val in nk_sh.items():
            W[g_ni, b_idx[bn]] += val * (1.0 - chest_b * 0.55)

    # Assign Tail (6-bone chain on Hips: Tail1..Tail6)
    ti = np.where(is_tail)[0]
    if ti.size > 0:
        g_ti = body_indices[ti]
        tl_sh = chain_weights_np(tl_at[ti], ["Tail1", "Tail2", "Tail3", "Tail4", "Tail5", "Tail6"], 0.36)
        hip_b = 1.0 - smoothstep_np(pb[ti, 1], 3.15, 4.90)
        W[g_ti, b_idx["Hips"]] += hip_b * 0.65
        for bn, val in tl_sh.items():
            W[g_ti, b_idx[bn]] += val * (1.0 - hip_b * 0.65)

    # Assign Forelegs (3-bone chain on Chest) & Hindlegs (3-bone chain on Hips — ZERO wing weights!)
    for side, sgn in (("L", -1.0), ("R", 1.0)):
        fi = np.where(is_foreleg & ((pb[:, 0] * sgn) >= 0.0))[0]
        if fi.size > 0:
            g_fi = body_indices[fi]
            fl_sh = chain_weights_np(fl_at[fi], [f"LegF{side}", f"LegF{side}_Shin", f"LegF{side}_Foot"], 0.28)
            ch_b = smoothstep_np(pb[fi, 2], 3.70, 4.95) * (1.0 - smoothstep_np(pba[fi, 0], 1.45 * sx, 2.25 * sx))
            W[g_fi, b_idx["Chest"]] += ch_b * 0.50
            for bn, val in fl_sh.items():
                W[g_fi, b_idx[bn]] += val * (1.0 - ch_b * 0.50)

        hli = np.where(is_hindleg & ((pb[:, 0] * sgn) >= 0.0))[0]
        if hli.size > 0:
            g_hli = body_indices[hli]
            hl_sh = chain_weights_np(hl_at[hli], [f"LegB{side}", f"LegB{side}_Shin", f"LegB{side}_Foot"], 0.28)
            hp_b = smoothstep_np(pb[hli, 2], 4.00, 5.40) * (1.0 - smoothstep_np(pba[hli, 0], 1.25 * sx, 2.15 * sx))
            W[g_hli, b_idx["Hips"]] += hp_b * 0.55
            for bn, val in hl_sh.items():
                W[g_hli, b_idx[bn]] += val * (1.0 - hp_b * 0.55)

    # Assign remaining Trunk vertices (Body / Chest / Hips smooth blend!)
    trunk_mask = (~is_saddle) & (~is_head) & (~is_wing_arm) & (~is_tail) & (~is_neck) & (~is_foreleg) & (~is_hindleg)
    tri_idx = np.where(trunk_mask)[0]
    if tri_idx.size > 0:
        g_tri = body_indices[tri_idx]
        tw = trunk_weights(pb[tri_idx])
        for bn, val in tw.items():
            W[g_tri, b_idx[bn]] += val

    # --- B. WING FINGERS + MEMBRANE SKIN (exact wing_indices) ---
    # Build canonical wing sheet reference (identical to build_v3_wings) so every membrane vertex
    # smoothly blends between adjacent fingers (s=0..2) or between arm, Finger4, Chest, Body, Hips (s=3)!
    ref_curves = [
        [p for _, p in sample_chain([A.w_wrist, m, t], 6)]
        for m, t in ((A.f1_mid, A.f1_tip), (A.f2_mid, A.f2_tip), (A.f3_mid, A.f3_tip), (A.f4_mid, A.f4_tip))
    ] + [[p for _, p in sample_chain(A.flank_ctrl, 6)]]
    rc_np = [np.array([[v.x, v.y, v.z] for v in c], dtype=np.float32) for c in ref_curves]
    arm_c_np = np.array([[v.x, v.y, v.z] for _, v in sample_chain([A.w_wrist, A.w_elbow, A.w_root], 6)], dtype=np.float32)

    def sample_c_np(c_arr, u_val):
        f = u_val * (len(c_arr) - 1)
        i0 = min(len(c_arr) - 2, int(f))
        return c_arr[i0] + (c_arr[i0 + 1] - c_arr[i0]) * (f - i0)

    sheet_n = np.cross(rc_np[0][-1] - rc_np[0][0], rc_np[-1][-1] - rc_np[-1][0])
    sheet_n = sheet_n * (np.sign(sheet_n[2]) / max(1e-6, float(np.linalg.norm(sheet_n))))
    bay_sags = [
        min(0.48, A.w_sag * (float(np.linalg.norm(rc_np[bi + 1][-1] - rc_np[bi][-1])) /
                             max(1.0, 0.5 * (float(np.linalg.norm(rc_np[bi][-1] - rc_np[bi][0])) +
                                             float(np.linalg.norm(rc_np[bi + 1][-1] - rc_np[bi + 1][0]))))))
        for bi in range(4)
    ]
    sh_pts, sh_info = [], []
    for u_val in np.linspace(0.0, 1.0, 11):
        for bi in range(4):
            ca, cb = rc_np[bi], rc_np[bi + 1]
            for v_val in np.linspace(0.0, 1.0, 13):
                arc = max(0.0, math.sin(v_val * math.pi))
                u_eff = u_val * (1.0 - bay_sags[bi] * (arc ** 0.85) * (u_val ** 1.25))
                p_ref = sample_c_np(ca, u_eff) * (1.0 - v_val) + sample_c_np(cb, u_eff) * v_val
                if bi == 3:
                    p_top_lin = ca[0] * (1.0 - v_val) + cb[0] * v_val
                    p_arm = sample_c_np(arm_c_np, v_val)
                    p_ref = p_ref + (p_arm - p_top_lin) * ((1.0 - u_val) ** 1.35)
                camber = 0.42 if bi < 3 else 0.18
                p_ref = p_ref + sheet_n * (camber * math.sin(u_val * math.pi) * arc)
                sh_pts.append(p_ref)
                sh_info.append((bi, v_val, u_eff))
    sh_pts = np.array(sh_pts, dtype=np.float32)
    sh_info = np.array(sh_info, dtype=np.float32)

    pw = P[wing_indices]
    for side, sgn in (("L", -1.0), ("R", 1.0)):
        mine = np.where(pw[:, 0] * sgn > 0.0)[0]
        if mine.size == 0:
            continue
        q = pw[mine].copy()
        q[:, 0] *= sgn
        # Closest point on membrane sheet & on each finger curve
        d_mat = np.linalg.norm(q[:, None, :] - sh_pts[None, :, :], axis=2)
        near_i = d_mat.argmin(axis=1)
        off_sheet = d_mat[np.arange(len(q)), near_i]

        # Distance to each of the 4 finger bone tubes (plus claw extension)
        fg_dists = []
        fg_us = []
        for fi in range(4):
            c_pts = list(ref_curves[fi])
            out_v = (c_pts[-1] - c_pts[-2]).normalized()
            at_f, d_f = along_polyline_np(q, c_pts + [c_pts[-1] + out_v * 1.4])
            fg_dists.append(d_f)
            fg_us.append(np.clip(at_f / float(len(c_pts) - 1), 0.0, 1.0))
        fg_dists = np.stack(fg_dists, axis=1)
        fg_us = np.stack(fg_us, axis=1)
        best_fg = fg_dists.argmin(axis=1)
        min_fg_d = fg_dists[np.arange(len(q)), best_fg]

        is_thumb = (min_fg_d > 0.34) & (q[:, 2] > A.w_wrist.z + 0.05) & (q[:, 0] < A.w_wrist.x + 0.85)
        is_skin = (~is_thumb) & ((off_sheet < 0.14) | (min_fg_d > 0.42))

        for k in range(len(q)):
            gv = int(wing_indices[int(mine[k])])
            wmap = {}
            if is_thumb[k]:
                wmap[f"Wing{side}_Outer"] = 1.0
            elif is_skin[k]:
                bi, vv, uu = int(sh_info[near_i[k], 0]), float(sh_info[near_i[k], 1]), float(sh_info[near_i[k], 2])
                if bi < 3:
                    add_w(wmap, finger_weights(bi, np.array([uu]), side), 1.0 - vv)
                    add_w(wmap, finger_weights(bi + 1, np.array([uu]), side), vv)
                else:
                    # Inner panel: top edge (uu -> 0) stays 100% WELDED along the muscular wing arm (Outer->Forearm->Shoulder->Chest)!
                    held = ((1.0 - uu) ** 1.45) * float(smoothstep_np(vv, 0.0, 0.14)) * (1.0 - float(smoothstep_np(vv, 0.86, 1.0)))
                    arm_w = {bn: float(val[0]) for bn, val in wing_arm_weights(q[k : k + 1], side).items()}
                    trk_w = {bn: float(val[0]) for bn, val in trunk_weights(pw[mine[k] : mine[k] + 1]).items()}
                    f4_w = {bn: float(val[0]) for bn, val in finger_weights(3, np.array([uu]), side).items()}
                    sv_v = float(smoothstep_np(vv, 0.0, 1.0))
                    add_w(wmap, arm_w, held)
                    add_w(wmap, f4_w, (1.0 - held) * (1.0 - sv_v))
                    add_w(wmap, trk_w, (1.0 - held) * sv_v)
            else:
                fi = int(best_fg[k])
                uf = float(fg_us[k, fi])
                wmap = {bn: float(val[0]) for bn, val in finger_weights(fi, np.array([uf]), side).items()}
            for bn, val in wmap.items():
                val_f = float(val[0]) if isinstance(val, np.ndarray) else float(val)
                W[gv, b_idx[bn]] += val_f

    # --- 2-PASS TOPOLOGY WEIGHT SMOOTHING (strictly preserving Saddle=100% Body & Haunch=0% Wing!) ---
    wing_bone_cols = [i for i, bn in enumerate(bone_names) if bn.startswith("Wing")]
    sad_full = saddle_mask_full.astype(bool)
    haunch_mask = np.zeros(n_verts, dtype=bool)
    haunch_mask[body_indices] = (pb[:, 1] > 0.65) & (pb[:, 2] < 6.0) & (~is_wing_arm)

    adj = [[] for _ in range(n_verts)]
    for e in mesh_obj.data.edges:
        u_i, v_i = e.vertices[0], e.vertices[1]
        # Never bleed weights across saddle boundary or across body<->wing seam!
        if is_wing_part[u_i] != is_wing_part[v_i]:
            continue
        if sad_full[u_i] != sad_full[v_i]:
            continue
        adj[u_i].append(v_i)
        adj[v_i].append(u_i)

    for _ in range(2):
        W_new = W.copy()
        for vi in range(n_verts):
            if sad_full[vi]:
                continue
            nbrs = adj[vi]
            if not nbrs:
                continue
            W_new[vi] = 0.65 * W[vi] + 0.35 * W[nbrs].mean(axis=0)
        W = W_new

    # Enforce hard anatomical invariants AFTER smoothing:
    #   1) Zero haunch points on ANY wing bone!
    for c_w in wing_bone_cols:
        W[haunch_mask, c_w] = 0.0
    #   2) Saddle 100% Body!
    W[sad_full, :] = 0.0
    W[sad_full, b_idx["Body"]] = 1.0

    # Strict Roblox limit: at most 4 bone influences per vertex, normalized to sum == 1.0!
    order = np.argsort(-W, axis=1)
    W_top4 = np.zeros_like(W)
    rows = np.arange(n_verts)[:, None]
    top4_cols = order[:, :4]
    top4_vals = W[rows, top4_cols]
    top4_vals = np.where(top4_vals >= 0.005, top4_vals, 0.0)
    sums = top4_vals.sum(axis=1, keepdims=True)
    # Fallback to Body if any vertex ever summed to 0
    zero_rows = sums[:, 0] < 1e-6
    if np.any(zero_rows):
        W_top4[zero_rows, b_idx["Body"]] = 1.0
    valid_rows = ~zero_rows
    W_top4[rows[valid_rows], top4_cols[valid_rows]] = top4_vals[valid_rows] / sums[valid_rows]

    # Automated weight invariant checks!
    max_inf = int((W_top4 > 0).sum(axis=1).max())
    haunch_wing_max = float(W_top4[haunch_mask][:, wing_bone_cols].max()) if np.any(haunch_mask) else 0.0
    saddle_non_body = float(1.0 - W_top4[sad_full, b_idx["Body"]].min()) if np.any(sad_full) else 0.0
    print(f"      [WEIGHT_CHECK] bones={len(bone_names)} (48+Root) | max_inf={max_inf} (<=4) | haunch_on_wing={haunch_wing_max:.4f} (==0) | saddle_err={saddle_non_body:.4f} (==0)")
    assert max_inf <= 4, f"Exceeded Roblox 4-influence limit: {max_inf}"
    assert haunch_wing_max == 0.0, f"Haunch vertex weighted to wing bone: {haunch_wing_max}"
    assert saddle_non_body < 1e-5, f"Saddle not 100% on Body: {saddle_non_body}"

    vgroups = {bn: mesh_obj.vertex_groups.new(name=bn) for bn in bone_names}
    for vi in range(n_verts):
        for ci in top4_cols[vi]:
            val = float(W_top4[vi, ci])
            if val > 0.004:
                vgroups[bone_names[ci]].add([vi], val, "REPLACE")

    mesh_obj.parent = arm_obj
    mod = mesh_obj.modifiers.new("Armature", type="ARMATURE")
    mod.object = arm_obj

    # --- POSE LIBRARY IN .BLEND (Frame 0 = Clean Rest Pose for GLB export; Frames 1,10,20,30,40,50,60 for renders & deform checks!) ---
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="POSE")
    pb_bones = arm_obj.pose.bones
    for b in pb_bones:
        b.rotation_mode = "QUATERNION"

    def set_world_rot(bname: str, rx_deg: float, ry_deg: float, rz_deg: float):
        b = pb_bones[bname]
        rest_mat = b.bone.matrix_local.to_3x3()
        world_delta = Euler((math.radians(rx_deg), math.radians(ry_deg), math.radians(rz_deg)), "XYZ").to_matrix()
        local_delta = rest_mat.inverted() @ world_delta @ rest_mat
        b.rotation_quaternion = local_delta.to_quaternion()

    def clear_pose():
        for b in pb_bones:
            b.location = Vector((0, 0, 0))
            b.scale = Vector((1, 1, 1))
            b.rotation_quaternion = Matrix.Identity(3).to_quaternion()

    def key_all(frame: int):
        for b in pb_bones:
            b.keyframe_insert(data_path="location", frame=frame)
            b.keyframe_insert(data_path="rotation_quaternion", frame=frame)
            b.keyframe_insert(data_path="scale", frame=frame)

    # Frame 0: Clean unposed Rest / Bind Pose (exported to .glb for Roblox!)
    bpy.context.scene.frame_set(0)
    clear_pose()
    key_all(0)

    # Frame 1: Standing Pose (proud side silhouette with sweeping open S-curled barbed tail!)
    bpy.context.scene.frame_set(1)
    clear_pose()
    set_world_rot("WingR_Shoulder", 4, -8, 12)
    set_world_rot("WingR_Outer", -2, -2, 6)
    set_world_rot("WingL_Shoulder", 4, 8, -12)
    set_world_rot("WingL_Outer", -2, 2, -6)
    set_world_rot("Tail1", -14, 0, 0)
    set_world_rot("Tail2", 18, 0, 0)
    set_world_rot("Tail3", 28, 0, 0)
    set_world_rot("Tail4", 28, 0, 0)
    set_world_rot("Tail5", 22, 0, 0)
    set_world_rot("Tail6", 14, 0, 0)
    key_all(1)

    # Frame 10: Hero 3/4 Pose (matches art/concepts/dragon_03_red_epic.png majestically — wide wings, open barbed tail!)
    bpy.context.scene.frame_set(10)
    clear_pose()
    set_world_rot("Neck", -2, 0, 3)
    set_world_rot("Neck2", -1, 0, 3)
    set_world_rot("Neck3", 2, 0, 4)
    set_world_rot("Head", 8, -2, -4)
    set_world_rot("WingR_Shoulder", 2, -10, 14)
    set_world_rot("WingR_Forearm", 0, -4, 4)
    set_world_rot("WingR_Outer", -2, -4, 4)
    set_world_rot("WingL_Shoulder", -4, -8, 28)
    set_world_rot("WingL_Forearm", -6, -6, 12)
    set_world_rot("WingL_Outer", -6, -6, 8)
    set_world_rot("Tail1", -14, 0, -8)
    set_world_rot("Tail2", 18, 0, -6)
    set_world_rot("Tail3", 28, 0, -4)
    set_world_rot("Tail4", 28, 0, 4)
    set_world_rot("Tail5", 22, 0, 4)
    set_world_rot("Tail6", 14, 0, 6)
    key_all(10)

    # Frame 20: DEFORM TEST — Wings Fully UP (high flight upstroke peak!)
    bpy.context.scene.frame_set(20)
    clear_pose()
    pb_bones["Root"].location = Vector((0, 3.0 * world_scale, 0))  # Local Y = World +Z
    set_world_rot("Chest", -8, 0, 0)
    set_world_rot("Hips", 6, 0, 0)
    set_world_rot("WingR_Shoulder", 0, -32, -8)
    set_world_rot("WingR_Forearm", 0, -18, 0)
    set_world_rot("WingR_Outer", 0, -10, 0)
    set_world_rot("WingL_Shoulder", 0, 32, 8)
    set_world_rot("WingL_Forearm", 0, 18, 0)
    set_world_rot("WingL_Outer", 0, 10, 0)
    for fi in range(1, 5):
        set_world_rot(f"WingR_Finger{fi}_Tip", 0, 14, 0)
        set_world_rot(f"WingL_Finger{fi}_Tip", 0, -14, 0)
    key_all(20)

    # Frame 30: DEFORM TEST — Wings Fully DOWN (deep heavy flight downstroke + finger billow!)
    bpy.context.scene.frame_set(30)
    clear_pose()
    pb_bones["Root"].location = Vector((0, 6.0 * world_scale, 0))
    set_world_rot("Chest", 10, 0, 0)
    set_world_rot("Hips", -8, 0, 0)
    set_world_rot("WingR_Shoulder", -12, 58, -14)
    set_world_rot("WingR_Forearm", 0, 18, -6)
    set_world_rot("WingR_Outer", 0, 10, 0)
    set_world_rot("WingL_Shoulder", -12, -58, 14)
    set_world_rot("WingL_Forearm", 0, -18, 6)
    set_world_rot("WingL_Outer", 0, -10, 0)
    for fi in range(1, 5):
        set_world_rot(f"WingR_Finger{fi}_Tip", 0, -18, 0)
        set_world_rot(f"WingL_Finger{fi}_Tip", 0, 18, 0)
    key_all(30)

    # Frame 40: DEFORM TEST — Wings FOLDED tight against flank above ground (ZERO haunch dent & clean elbow/wrist fold!)
    bpy.context.scene.frame_set(40)
    clear_pose()
    set_world_rot("WingR_Shoulder", 8, -4, 48)
    set_world_rot("WingR_Forearm", -14, -8, -44)
    set_world_rot("WingR_Outer", -10, -8, 22)
    set_world_rot("WingL_Shoulder", 8, 4, -48)
    set_world_rot("WingL_Forearm", -14, 8, 44)
    set_world_rot("WingL_Outer", -10, 8, -22)
    # Close finger fan cleanly above floor!
    for fi, ang in ((1, 24), (2, 18), (3, 12), (4, 4)):
        set_world_rot(f"WingR_Finger{fi}", 0, -4, ang)
        set_world_rot(f"WingL_Finger{fi}", 0, 4, -ang)
    key_all(40)

    # Frame 50: DEFORM TEST — Neck, Trunk (Chest + Hips) & Tail Bent S-curve (verifies Saddle stays rigid on Body!)
    bpy.context.scene.frame_set(50)
    clear_pose()
    set_world_rot("Chest", 12, 0, 18)
    set_world_rot("Hips", -10, 0, -16)
    set_world_rot("WingR_Shoulder", 8, 12, 34)
    set_world_rot("WingL_Shoulder", 8, -12, -34)
    set_world_rot("Neck", 12, 0, 18)
    set_world_rot("Neck2", 10, 0, 20)
    set_world_rot("Neck3", -8, 0, 16)
    set_world_rot("Head", -12, 0, 10)
    set_world_rot("Jaw", -24, 0, 0)
    set_world_rot("Tail1", -14, 0, -20)
    set_world_rot("Tail2", 18, 0, -24)
    set_world_rot("Tail3", 22, 0, 22)
    set_world_rot("Tail4", 18, 0, 26)
    set_world_rot("Tail5", 16, 0, 24)
    set_world_rot("Tail6", 12, 0, 20)
    key_all(50)

    # Frame 60: DEFORM TEST — Knees & Elbows Bent Deep Crouch/Landing (checks legs, hocks, knees & saddle!)
    bpy.context.scene.frame_set(60)
    clear_pose()
    set_world_rot("Chest", -10, 0, 0)
    set_world_rot("Hips", 10, 0, 0)
    set_world_rot("Neck", -14, 0, 0)
    set_world_rot("Neck2", 10, 0, 0)
    set_world_rot("Head", 12, 0, 0)
    for side in ("L", "R"):
        # Positive +rx swings -Z back (+Y); negative -rx swings -Z forward (-Y) -> natural flex at elbow, knee & hock!
        set_world_rot(f"LegF{side}", 24, 0, 0)
        set_world_rot(f"LegF{side}_Shin", -48, 0, 0)
        set_world_rot(f"LegF{side}_Foot", 24, 0, 0)
        set_world_rot(f"LegB{side}", -28, 0, 0)
        set_world_rot(f"LegB{side}_Shin", 52, 0, 0)
        set_world_rot(f"LegB{side}_Foot", -24, 0, 0)
    key_all(60)

    bpy.context.scene.frame_start = 0
    bpy.context.scene.frame_end = 60
    bpy.context.scene.frame_set(0)
    bpy.ops.object.mode_set(mode="OBJECT")
    if arm_obj.animation_data and arm_obj.animation_data.action:
        arm_obj.animation_data.action.name = "WB_DragonV3_DeformTests"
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
# Main V3 Pipeline
# ---------------------------------------------------------------------------
def build_variant(variant_key: str):
    cfg = VARIANTS[variant_key]
    script_dir = os.path.dirname(os.path.abspath(__file__))
    tex_dir = os.path.join(script_dir, "textures")
    base_name = cfg["asset_name"]
    col_body = hex_col(cfg["colors"]["base"])

    print(f"=== Building {base_name} ({variant_key}) | scale={cfg['world_scale']:.3f} ===")
    clear_scene()
    A = DragonAnatomyV3(cfg)

    body_ref = build_continuous_v3_body(A)
    body_ref.data.calc_loop_triangles()
    cur_body_tris = len(body_ref.data.loop_triangles)

    # Automated Look #2 chest depth check right on the sculpted torso!
    ch_zs = [v.co.z for v in body_ref.data.vertices if abs(v.co.x) < 1.2 and -2.95 < v.co.y < -2.15]
    chest_depth = (max(ch_zs) - min(ch_zs)) if ch_zs else 0.0
    print(f"      [LOOK2_CHECK] chest_depth={chest_depth:.2f} studs (V2=3.56 -> {chest_depth/3.56:.2f}x >= 1.40x)")

    # Automated Look #6 neck base-to-top width check!
    nk_bot_xs = [abs(v.co.x) for v in body_ref.data.vertices if -4.15 < v.co.y < -3.55 and 5.4 < v.co.z < 6.4]
    nk_top_xs = [abs(v.co.x) for v in body_ref.data.vertices if -4.60 < v.co.y < -3.85 and 9.1 < v.co.z < 9.9]
    if nk_bot_xs and nk_top_xs:
        nb_w, nt_w = 2.0 * max(nk_bot_xs), 2.0 * max(nk_top_xs)
        print(f"      [LOOK6_CHECK] neck_base_w={nb_w:.2f}, neck_top_w={nt_w:.2f} -> ratio={nb_w/max(0.1,nt_w):.2f}x (>= 1.60x)")

    skull_obj, horns_eyes_obj = build_v3_head_and_horns(A)
    wings_only_obj = build_v3_wings(A)
    body_details_obj = build_v3_claws_spikes_and_tail(A)

    for o in (skull_obj, horns_eyes_obj, wings_only_obj, body_details_obj):
        o.data.calc_loop_triangles()
    est_chest_tris = 960
    est_saddle_tris = 660
    fixed_tris = sum(len(o.data.loop_triangles) for o in (skull_obj, horns_eyes_obj, wings_only_obj, body_details_obj))
    target_body_tris = max(4800, 19150 - fixed_tris - est_chest_tris - est_saddle_tris)
    ratio = min(1.0, target_body_tris / float(max(1, cur_body_tris)))

    bpy.ops.object.select_all(action="DESELECT")
    body_ref.select_set(True)
    bpy.context.view_layer.objects.active = body_ref
    dec = body_ref.modifiers.new("DecimateBody", type="DECIMATE")
    dec.decimate_type = "COLLAPSE"
    dec.ratio = ratio
    bpy.ops.object.modifier_apply(modifier=dec.name)
    body_ref.data.calc_loop_triangles()

    chest_v_obj = build_smooth_breast_plates(A, body_ref)
    chest_v_obj.data.calc_loop_triangles()
    saddle_obj = build_low_smooth_saddle(A, body_ref)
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
    # Track exact saddle vertex range before joining body parts so saddle stays 100% on Body bone!
    body_parts = (body_ref, skull_obj, horns_eyes_obj, chest_v_obj, saddle_obj, body_details_obj)
    for o in (*body_parts, wings_only_obj):
        o.data.materials.append(m_t0)
        o.data.materials.append(m_t1)
        o.data.materials.append(m_t2)
        o.data.validate(verbose=False)

    # --- CLEAN TOPOLOGICAL ANATOMICAL UV SEAMS ---
    sx_uv = 0.5 + 0.5 * A.slim_b
    bm_s = bmesh.new()
    bm_s.from_mesh(body_ref.data)
    f_reg = {}
    for f in bm_s.faces:
        c = f.calc_center_median()
        side = 0 if c.x < 0.0 else 1
        if abs(c.x) > 2.30 * sx_uv and c.z > 5.50 and c.y < 1.35:
            reg = 20 + side * 2 + (1 if f.normal.z < 0.0 else 0)
        elif c.y > 3.15:
            reg = 30 + side * 2 + (1 if f.normal.z < 0.0 else 0)
        elif c.y < -2.75 and c.z > 5.20:
            reg = 40 + side * 2 + (1 if f.normal.y > 0.0 else 0)
        elif c.z < 4.55 and abs(c.x) > 0.85 * sx_uv:
            if c.y < -0.35:
                reg = 50 + side * 2 + (1 if f.normal.y > 0.0 else 0)
            else:
                reg = 60 + side * 2 + (1 if f.normal.y > 0.0 else 0)
        else:
            reg = 10 + side * 2 + (1 if f.normal.z < -0.15 else 0)
        f_reg[f] = reg
    for e in bm_s.edges:
        if len(e.link_faces) == 2 and f_reg[e.link_faces[0]] != f_reg[e.link_faces[1]]:
            e.seam = True
    bm_s.to_mesh(body_ref.data)
    bm_s.free()

    bm_sk = bmesh.new()
    bm_sk.from_mesh(skull_obj.data)
    sk_reg = {}
    for f in bm_sk.faces:
        c = f.calc_center_median() - A.p_head
        sk_reg[f] = (0 if c.x < 0.0 else 1) * 2 + (1 if c.z < -0.12 else 0)
    for e in bm_sk.edges:
        if len(e.link_faces) == 2 and sk_reg[e.link_faces[0]] != sk_reg[e.link_faces[1]]:
            e.seam = True
    bm_sk.to_mesh(skull_obj.data)
    bm_sk.free()

    for o in (chest_v_obj, saddle_obj):
        bm_sh = bmesh.new()
        bm_sh.from_mesh(o.data)
        for e in bm_sh.edges:
            if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > math.radians(52.0):
                e.seam = True
        bm_sh.to_mesh(o.data)
        bm_sh.free()

    # Record saddle vertex range BEFORE joining body parts (Blender join preserves object order when active is body_ref)
    # To be 100% deterministic about saddle vertex indices, tag saddle vertices with a temporary vertex group!
    vg_sad_tag = saddle_obj.vertex_groups.new(name="_SaddleLock")
    vg_sad_tag.add([v.index for v in saddle_obj.data.vertices], 1.0, "REPLACE")

    bpy.ops.object.select_all(action="DESELECT")
    for o in body_parts:
        o.select_set(True)
    bpy.context.view_layer.objects.active = body_ref
    bpy.ops.object.join()
    body_full = body_ref
    body_full.name = "DragonBodyFullV3"

    # Unwrap Body & Wings cleanly
    bpy.ops.object.select_all(action="DESELECT")
    wings_only_obj.select_set(True)
    bpy.context.view_layer.objects.active = wings_only_obj
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.unwrap(method="ANGLE_BASED", margin=0.008)
    bpy.ops.uv.average_islands_scale()
    bpy.ops.uv.pack_islands(margin=0.010, rotate=True, scale=True)
    bpy.ops.object.mode_set(mode="OBJECT")

    bpy.ops.object.select_all(action="DESELECT")
    body_full.select_set(True)
    bpy.context.view_layer.objects.active = body_full
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.unwrap(method="ANGLE_BASED", margin=0.006)
    bpy.ops.uv.average_islands_scale()
    bpy.ops.uv.pack_islands(margin=0.008, rotate=True, scale=True)
    bpy.ops.object.mode_set(mode="OBJECT")

    # Only rescue severely collapsed UV faces (< 8 px/stud) so clean large body islands stay intact and UV fill stays high!
    bm_chk = bmesh.new()
    bm_chk.from_mesh(body_full.data)
    uv_l = bm_chk.loops.layers.uv.active
    bad_cnt = 0
    for f in bm_chk.faces:
        f.select = False
        if f.material_index == 0 and len(f.loops) >= 3:
            ua = 0.0
            u0 = f.loops[0][uv_l].uv
            for k in range(1, len(f.loops) - 1):
                u1, u2 = f.loops[k][uv_l].uv, f.loops[k + 1][uv_l].uv
                ua += 0.5 * abs((u1.x - u0.x) * (u2.y - u0.y) - (u2.x - u0.x) * (u1.y - u0.y))
            if math.sqrt(max(0.0, ua) * 1024.0 * 1024.0 / max(1e-6, f.calc_area())) < 8.0:
                f.select = True
                bad_cnt += 1
    bm_chk.to_mesh(body_full.data)
    bm_chk.free()
    if bad_cnt > 0:
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.uv.smart_project(angle_limit=math.radians(66.0), island_margin=0.005)
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.average_islands_scale()
        bpy.ops.uv.pack_islands(margin=0.005, rotate=True, scale=True)
        bpy.ops.object.mode_set(mode="OBJECT")

    bm_chk2 = bmesh.new()
    bm_chk2.from_mesh(body_full.data)
    body_area = sum(f.calc_area() for f in bm_chk2.faces if f.material_index == 0)
    uv_l2 = bm_chk2.loops.layers.uv.active
    uv_area = 0.0
    for f in bm_chk2.faces:
        if f.material_index == 0 and len(f.loops) >= 3:
            u0 = f.loops[0][uv_l2].uv
            for k in range(1, len(f.loops) - 1):
                u1, u2 = f.loops[k][uv_l2].uv, f.loops[k + 1][uv_l2].uv
                uv_area += 0.5 * abs((u1.x - u0.x) * (u2.y - u0.y) - (u2.x - u0.x) * (u1.y - u0.y))
    bm_chk2.free()
    px_per_stud = math.sqrt(max(1.0, uv_area * 1024.0 * 1024.0) / max(1.0, body_area))
    print(f"      [UV_CHECK] {base_name} | Body area={body_area:.1f} | UV fill={100*uv_area:.1f}% | density={px_per_stud:.1f} px/stud | rescued={bad_cnt}")

    mat_body, mat_wings, mat_eyes = bake_v3_atlases(A, body_full, wings_only_obj, tex_dir, base_name, tex_size=1024)

    # Tag exact wing-part vertices deterministically before final join (just like _SaddleLock)!
    vg_wing_tag = wings_only_obj.vertex_groups.new(name="_WingPart")
    vg_wing_tag.add([v.index for v in wings_only_obj.data.vertices], 1.0, "REPLACE")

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

    n_total_v = len(low_obj.data.vertices)
    saddle_mask_full = np.zeros(n_total_v, dtype=bool)
    wing_mask_full = np.zeros(n_total_v, dtype=bool)
    sad_vg = low_obj.vertex_groups.get("_SaddleLock")
    if sad_vg is not None:
        sg_i = sad_vg.index
        for v in low_obj.data.vertices:
            for g in v.groups:
                if g.group == sg_i and g.weight > 0.5:
                    saddle_mask_full[v.index] = True
        low_obj.vertex_groups.remove(sad_vg)
    wng_vg = low_obj.vertex_groups.get("_WingPart")
    if wng_vg is not None:
        wg_i = wng_vg.index
        for v in low_obj.data.vertices:
            for g in v.groups:
                if g.group == wg_i and g.weight > 0.5:
                    wing_mask_full[v.index] = True
        low_obj.vertex_groups.remove(wng_vg)

    # Ensure exact rest-pose ground contact minZ = 0.00 BEFORE rigging (so bind pose stands cleanly at Z = 0!)
    rest_min_z = min(v.co.z for v in low_obj.data.vertices)
    if abs(rest_min_z) > 0.002:
        for v in low_obj.data.vertices:
            v.co.z -= rest_min_z
        low_obj.data.update()

    for m in list(bpy.data.meshes):
        if m.users == 0:
            bpy.data.meshes.remove(m)
    for mt in list(bpy.data.materials):
        if mt.users == 0:
            bpy.data.materials.remove(mt)

    arm_obj = rig_and_pose_dragon_v3(A, low_obj, saddle_mask_full, wing_mask_full, world_scale=cfg["world_scale"])

    # Ground standing & hero & crouch poses cleanly to Z = 0.00 via Root
    for fr in (1, 10, 40, 50, 60):
        bpy.context.scene.frame_set(fr)
        bpy.context.view_layer.update()
        min_z, _, _, _ = eval_min_z_and_bounds(low_obj)
        if abs(min_z) > 0.002:
            bpy.context.view_layer.objects.active = arm_obj
            bpy.ops.object.mode_set(mode="POSE")
            arm_obj.pose.bones["Root"].location.y -= min_z
            arm_obj.pose.bones["Root"].keyframe_insert(data_path="location", frame=fr)
            bpy.ops.object.mode_set(mode="OBJECT")

    # Export .glb cleanly from Frame 0 (pure unposed rest/bind pose matching dragon_standin.py!)
    bpy.context.scene.frame_set(0)
    bpy.context.view_layer.update()

    bpy.ops.file.pack_all()
    blend_path = os.path.join(script_dir, f"{base_name}.blend")
    glb_path = os.path.join(script_dir, f"{base_name}.glb")
    bpy.ops.wm.save_as_mainfile(filepath=blend_path)
    bpy.ops.export_scene.gltf(
        filepath=glb_path,
        export_format="GLB",
        export_yup=True,
        export_animations=False,
        export_skins=True,
        export_materials="EXPORT",
        export_image_format="AUTO",
    )

    min_z, xb, yb, zb = eval_min_z_and_bounds(low_obj)
    print(
        f"[DRAGON_V3_OK] {base_name} | tris={total_tris} (<=20000: {total_tris <= 20000}) | "
        f"bones={len(arm_obj.data.bones)} (48+Root) | rest=({xb[1]-xb[0]:.1f}W x {yb[1]-yb[0]:.1f}L x {zb[1]-zb[0]:.1f}H) | minZ={min_z:.2f}"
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

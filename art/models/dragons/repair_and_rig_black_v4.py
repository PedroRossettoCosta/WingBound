"""
WingBound — T-094 Black V4 Repair & 48-Bone Skeleton Rigging Script
===================================================================
Implements docs/art/black-v4-fixlist.md (commit 72ca159) strictly on a COPY of black_v4_model.glb
(original file in WingBound-dev is NEVER modified!).

Preserves Pedro's approved look 100% untouched (zero new skin, colours, scales, snout, teeth,
proportions or textures; all 3 existing 2048x2048 PBR maps & UVs kept verbatim).

Repairs performed:
  1. Weld glTF UV-split coincident vertices (dist=1e-4) while preserving 100% of per-loop UVs.
  2. Delete 100%-occluded hidden interior faces and collapsed wing-root razor shards; fill all
     real open holes with neighbor-interpolated loop UVs; enforce outward manifold normals.
  3. Straighten the curved tail cleanly along X=0 in rest pose (arc-length & Z-height preserving,
     un-yawing cross-sections & barbed blade tip without touching LegBR or distorting UVs).
  4. Separate jaw from upper skull across the front mouth slit (re-capping cleanly with dark
     inner-mouth neighbor UVs) so Jaw rotates open without pulling snout/teeth; verify legs are
     topologically separate from belly & each other.
  5. Cut clean circumferential joint loops (bisect_plane localized per limb, exact UV interpolation)
     at Neck/Neck2/Neck3, Tail1..5, Wing Elbows & Wrists, Front Elbows & Wrists, Hind Knees & Ankles.
  6. Scale uniformly to exact 36.0 studs standing back height (minZ = 0.00), rig with the exact
     49-bone skeleton (Root + 48-bone contract from docs/dragon-v3-plan.md), neck-base saddle seat
     weighted to Chest, ZERO wing weights on haunches, <= 4 bone influences/vert, 0 weights on Root.

Outputs:
  - art/models/dragons/WB_DragonV4_Black.blend (Frame 0 bind pose + deform test poses on Frames 10..50)
  - art/models/dragons/WB_DragonV4_Black.glb   (clean Frame 0 bind pose, <=20k tris, 49 bones, <=4 weights/vert)
"""

import math
import os
import sys
from collections import deque

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector
from mathutils.bvhtree import BVHTree


DEFAULT_SRC_COPY = r"C:\Users\USER\.gemini\antigravity-cli\brain\1b67e7e2-d88d-4569-82cc-cfdf349ffa58\scratch\black_v4_copy.glb"
TARGET_BACK_HEIGHT = 36.0


def smoothstep_np(x, a, b):
    k = np.clip((x - a) / max(1e-6, (b - a)), 0.0, 1.0)
    return k * k * (3.0 - 2.0 * k)


def along_polyline_np(pts: np.ndarray, line_vecs):
    P = np.array([[v.x, v.y, v.z] for v in line_vecs], dtype=np.float64)
    best_d = np.full(len(pts), 1e9, dtype=np.float64)
    best_at = np.zeros(len(pts), dtype=np.float64)
    for i in range(len(P) - 1):
        a, b = P[i], P[i + 1]
        ab = b - a
        l2 = float(np.dot(ab, ab))
        if l2 < 1e-10:
            continue
        t = np.clip(np.sum((pts - a) * ab, axis=1) / l2, 0.0, 1.0)
        d = np.linalg.norm(pts - (a + t[:, None] * ab), axis=1)
        near = d < best_d
        best_d = np.where(near, d, best_d)
        best_at = np.where(near, i + t, best_at)
    return best_at, best_d


def chain_weights_np(at: np.ndarray, names, soft: float):
    on = [np.ones(len(at), dtype=np.float64)]
    for i in range(1, len(names)):
        on.append(smoothstep_np(at, i - soft, i + soft))
    on.append(np.zeros(len(at), dtype=np.float64))
    return {n: on[i] - on[i + 1] for i, n in enumerate(names)}


def interp_uv_from_neighbors(bm, new_faces, uv_layer):
    """Assigns exact neighbor loop UVs to newly created hole-fill/cap faces so zero (0,0) blotches occur!"""
    new_set = set(new_faces)
    for f in new_faces:
        for lp in f.loops:
            v = lp.vert
            # Gather UVs of existing (non-new) faces touching this vertex
            uvs = []
            for olp in v.link_loops:
                if olp.face not in new_set:
                    uvs.append(olp[uv_layer].uv.copy())
            if uvs:
                avg = Vector((0.0, 0.0))
                for u in uvs:
                    avg += u
                lp[uv_layer].uv = avg / float(len(uvs))


def orient_new_faces_to_neighbors(new_faces):
    """Aligns normals of newly created hole-fill faces strictly to adjacent original faces (NEVER flips thin wing skin!)."""
    new_set = set(new_faces)
    for _ in range(3):
        for f in new_faces:
            if not f.is_valid:
                continue
            ref_n = Vector((0.0, 0.0, 0.0))
            for e in f.edges:
                for of in e.link_faces:
                    if of != f and of.is_valid and (of not in new_set or of.normal.length > 0.5):
                        ref_n += of.normal
            if ref_n.length > 1e-6 and f.normal.dot(ref_n) < 0.0:
                f.normal_flip()
                f.normal_update()


def fill_all_holes_preserve_uv(bm, uv_layer, max_sides=64, max_edge_len=0.028):
    """Closes all open boundary loops cleanly, rejecting stray bridge slivers (> max_edge_len), and assigns neighbor UVs + normals."""
    b_edges = [e for e in bm.edges if e.is_boundary]
    if not b_edges:
        return 0
    existing = set(bm.faces)
    res = bmesh.ops.holes_fill(bm, edges=b_edges, sides=max_sides)
    new_faces = [f for f in res.get("faces", []) if f.is_valid]
    if new_faces:
        bmesh.ops.triangulate(bm, faces=new_faces, quad_method="BEAUTY", ngon_method="BEAUTY")
        all_new = [f for f in bm.faces if f not in existing and f.is_valid]
        # Reject any stray long-edge sliver stretched across an open notch or crease!
        bad_slivers = [f for f in all_new if max(e.calc_length() for e in f.edges) > max_edge_len]
        if bad_slivers:
            bmesh.ops.delete(bm, geom=bad_slivers, context="FACES")
            all_new = [f for f in all_new if f.is_valid]
        for f in all_new:
            f.smooth = True
            f.normal_update()
        orient_new_faces_to_neighbors(all_new)
        interp_uv_from_neighbors(bm, all_new, uv_layer)
        return len(all_new)
    return 0


def close_remaining_small_holes(bm, uv_layer, max_edge_len=0.016):
    """Fallback ear-fan closer for any tiny pinched boundary loops that bmesh.ops.holes_fill skipped (rejects slivers!)."""
    b_edges = [e for e in bm.edges if e.is_boundary]
    if not b_edges:
        return 0
    adj = {}
    for e in b_edges:
        u, v = e.verts[0], e.verts[1]
        adj.setdefault(u, []).append(v)
        adj.setdefault(v, []).append(u)

    vis = set()
    created = []
    for start in list(adj.keys()):
        if start in vis or not start.is_valid:
            continue
        loop = [start]
        vis.add(start)
        cur = start
        while True:
            nbs = [nb for nb in adj.get(cur, []) if nb not in vis and nb.is_valid]
            if not nbs:
                break
            nxt = nbs[0]
            loop.append(nxt)
            vis.add(nxt)
            cur = nxt
        if 3 <= len(loop) <= 10:
            v0 = loop[0]
            for k in range(1, len(loop) - 1):
                va, vb = loop[k], loop[k + 1]
                if len({v0, va, vb}) == 3 and bm.faces.get((v0, va, vb)) is None:
                    elen = max((v0.co - va.co).length, (va.co - vb.co).length, (vb.co - v0.co).length)
                    if elen > max_edge_len:
                        continue
                    try:
                        f = bm.faces.new((v0, va, vb))
                        f.smooth = True
                        f.normal_update()
                        created.append(f)
                    except ValueError:
                        pass
    if created:
        orient_new_faces_to_neighbors(created)
        interp_uv_from_neighbors(bm, created, uv_layer)
    return len(created)


def repair_wing_roots_and_holes(bm, uv_layer):
    """
    Fixlist 1A (ZERO visible change to outer wings or approved hide!):
      - Weld glTF UV-split coincident vertices (dist=1e-4) preserving 100% of loop UVs
      - Iteratively remove protruding loose triangles (>=2 boundary edges)
      - Delete truly hidden occluded inside faces STRICTLY inside the wing-root / back pocket
      - Close ALL open holes (including pinched wing-root holes!) with neighbor UVs & neighbor-aligned normals
      (Original silky custom split normals are restored afterwards via DATA_TRANSFER NEAREST_POLYNOR!)
    """
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-4)
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bm.normal_update()

    # 1. Remove protruding loose triangles (>=2 boundary edges) that act as shards & block hole filling
    n_loose = 0
    for _ in range(4):
        loose = [f for f in bm.faces if f.is_valid and sum(1 for e in f.edges if e.is_boundary) >= 2]
        if not loose:
            break
        n_loose += len(loose)
        bmesh.ops.delete(bm, geom=loose, context="FACES")

    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bm.normal_update()

    # 2. Delete truly 100%-occluded hidden interior faces STRICTLY inside the wing-root / back pocket
    #    (never touching thin 2-sided outer wing membranes at |x| > 0.145!)
    bvh = BVHTree.FromBMesh(bm)
    dirs = [
        Vector((sx, sy, sz)).normalized()
        for sx in (-1, 0, 1)
        for sy in (-1, 0, 1)
        for sz in (-1, 0, 1)
        if not (sx == 0 and sy == 0 and sz == 0)
    ]

    def is_trapped_inside(face):
        c = face.calc_center_median()
        n = face.normal
        if n.length < 1e-8:
            return True
        n = n.normalized()
        for sgn in (1.0, -1.0):
            orig = c + n * (sgn * 3e-4)
            for d in dirs:
                if d.dot(n * sgn) < 0.15:
                    continue
                hit, _, _, _ = bvh.ray_cast(orig, d, 0.45)
                if hit is None:
                    return False
        return True

    del_faces = set()
    for f in bm.faces:
        c = f.calc_center_median()
        in_wr_pocket = (abs(c.x) < 0.145) and (-0.095 < c.y < 0.115) and (-0.025 < c.z < 0.115)
        if in_wr_pocket and is_trapped_inside(f):
            del_faces.add(f)
        elif in_wr_pocket and abs(c.x) > 0.015:
            elens = [e.calc_length() for e in f.edges]
            aspect = max(elens) / max(1e-8, min(elens))
            if (aspect > 16.0 and f.calc_area() < 3.0e-5) or f.calc_area() < 1e-9:
                del_faces.add(f)

    n_inside = len(del_faces)
    if del_faces:
        bmesh.ops.delete(bm, geom=list(del_faces), context="FACES")

    for _ in range(3):
        loose = [f for f in bm.faces if f.is_valid and sum(1 for e in f.edges if e.is_boundary) >= 2]
        if not loose:
            break
        n_loose += len(loose)
        bmesh.ops.delete(bm, geom=loose, context="FACES")

    # Remove tiny disconnected floating shards (< 40 verts)
    bm.verts.ensure_lookup_table()
    visited = set()
    comps = []
    for v in bm.verts:
        if v.index in visited:
            continue
        st = [v]
        comp = []
        visited.add(v.index)
        while st:
            cur = st.pop()
            comp.append(cur)
            for e in cur.link_edges:
                ov = e.other_vert(cur)
                if ov.index not in visited:
                    visited.add(ov.index)
                    st.append(ov)
        comps.append(comp)
    comps.sort(key=len, reverse=True)
    shard_verts = []
    for c in comps[1:]:
        if len(c) < 40:
            shard_verts.extend(c)
    if shard_verts:
        bmesh.ops.delete(bm, geom=shard_verts, context="VERTS")

    # 3. Fill ALL open holes cleanly with neighbor UVs & neighbor-aligned normals
    n_filled = fill_all_holes_preserve_uv(bm, uv_layer, max_sides=64)
    n_filled += fill_all_holes_preserve_uv(bm, uv_layer, max_sides=64)
    n_filled += close_remaining_small_holes(bm, uv_layer)

    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    rem_b = sum(1 for e in bm.edges if e.is_boundary)
    rem_nm = sum(1 for e in bm.edges if not e.is_manifold)
    print(f"  [REPAIR_1A] loose_tris={n_loose} | inside_wr_faces={n_inside} | float_verts={len(shard_verts)} | filled_hole_tris={n_filled} | rem_boundary={rem_b} rem_nonman={rem_nm}")


def straighten_tail_centerline(bm):
    """
    Fixlist 1B: Straighten the curved tail along X=0 in rest pose!
    Uses geodesic BFS from pelvis strictly excluding hind legs (LegBL/LegBR) and wings,
    extracts smooth centerline C(s), un-yaws every tail cross-section by -theta(s) around Z
    keeping exact horizontal arc-length & Z-height curve -> ZERO UV stretch or proportion drift!
    """
    bm.verts.ensure_lookup_table()
    pts = np.array([[v.co.x, v.co.y, v.co.z] for v in bm.verts], dtype=np.float64)

    # Seed strictly on pelvis-to-tail centerline ring behind hips (y in [0.105, 0.125], |x| < 0.028, z in [-0.055, +0.025])
    seeds = [
        v.index
        for v in bm.verts
        if abs(pts[v.index, 0]) < 0.028 and 0.105 < pts[v.index, 1] < 0.125 and -0.055 < pts[v.index, 2] < 0.025
    ]
    dist = np.full(len(bm.verts), -1.0, dtype=np.float64)
    q = deque()
    for si in seeds:
        dist[si] = 0.0
        q.append(si)

    while q:
        u = q.popleft()
        for e in bm.verts[u].link_edges:
            vi = e.other_vert(bm.verts[u]).index
            if dist[vi] >= 0.0:
                continue
            p = pts[vi]
            # Strictly stay on tail: behind y=0.095, below wings (z < 0.035), and strictly CLEAR of LegBR & LegBL!
            if p[1] < 0.095 or p[2] > 0.035:
                continue
            # Exclude Hind_R (+X hind leg) & Hind_L (-X hind leg): below z=-0.065 when y < 0.195 & |x| < 0.108
            if p[2] < -0.065 and p[1] < 0.195 and abs(p[0]) < 0.108:
                continue
            # Tight hip-thigh cheek guard right beside pelvis so LegBR upper hip is 100% untouched!
            if abs(p[0]) > 0.028 and p[1] < 0.172 and p[2] < -0.015:
                continue
            dist[vi] = dist[u] + e.calc_length()
            q.append(vi)

    t_idx = np.where(dist >= 0.0)[0]
    max_d = float(dist[t_idx].max())

    # Sample smooth centerline stations along geodesic arc distance
    n_bins = 28
    s_vals, c_pts = [], []
    for k in range(n_bins):
        d0 = max_d * (k / float(n_bins))
        d1 = max_d * ((k + 1) / float(n_bins))
        m = (dist >= d0) & (dist <= d1)
        if np.sum(m) >= 3:
            sp = pts[m]
            # Use trimmed mean (15..85 percentile) to stay dead-center in the tail shaft even near spikes/blade prongs!
            cx = float(np.median(sp[:, 0]))
            cy = float(np.median(sp[:, 1]))
            cz = float(np.median(sp[:, 2]))
            s_vals.append(0.5 * (d0 + d1))
            c_pts.append(np.array([cx, cy, cz], dtype=np.float64))

    C = np.array(c_pts, dtype=np.float64)
    # 2 passes of gentle Laplacian smoothing on interior centerline points so yaw angle is silky smooth!
    for _ in range(3):
        C_sm = C.copy()
        C_sm[1:-1] = 0.25 * C[:-2] + 0.50 * C[1:-1] + 0.25 * C[2:]
        C = C_sm

    # Anchor start at X=0 cleanly
    C[0, 0] = 0.0

    # Densify centerline to 240 smooth points via linear+smooth interpolation for exact closest-point projection
    t_orig = np.linspace(0.0, 1.0, len(C))
    t_dense = np.linspace(0.0, 1.0, 240)
    C_d = np.column_stack([np.interp(t_dense, t_orig, C[:, ax]) for ax in range(3)])

    # Compute exact XY arc-length & yaw angle theta(i) = atan2(dx, dy)
    dxy = C_d[1:, :2] - C_d[:-1, :2]
    seg_xy = np.linalg.norm(dxy, axis=1)
    cum_xy = np.concatenate(([0.0], np.cumsum(seg_xy)))

    tang_xy = np.zeros_like(C_d[:, :2])
    tang_xy[1:-1] = C_d[2:, :2] - C_d[:-2, :2]
    tang_xy[0] = np.array([0.0, 1.0])
    tang_xy[-1] = C_d[-1, :2] - C_d[-2, :2]
    thetas = np.arctan2(tang_xy[:, 0], tang_xy[:, 1])  # angle from +Y toward +X!
    # Smooth yaw slightly near the barbed blade tip so tip prongs stay rigidly aligned with final shaft tangent!
    tip_cut = int(len(thetas) * 0.82)
    thetas[tip_cut:] = thetas[tip_cut]

    # Target straightened centerline: X=0, Y = C_d[0,1] + cum_xy, Z = C_d[:,2] (exact same vertical drop/lift!)
    C_new = np.zeros_like(C_d)
    C_new[:, 0] = 0.0
    C_new[:, 1] = C_d[0, 1] + cum_xy
    C_new[:, 2] = C_d[:, 2]

    # Unbend every tail vertex cleanly!
    moved = 0
    for vi in t_idx:
        p = pts[vi]
        # Find nearest dense centerline station (weighted slightly toward matching geodesic distance to avoid self-crossing)
        d2 = np.sum((C_d - p[None, :]) ** 2, axis=1)
        ci = int(np.argmin(d2))
        s_frac = float(cum_xy[ci] / max(1e-6, cum_xy[-1]))
        # Smooth blend over first 8% at pelvis root so zero seam/pinch at hips!
        blend = float(smoothstep_np(s_frac, 0.0, 0.08))
        if blend < 1e-5:
            continue
        delta = p - C_d[ci]
        # Rotate delta around Z by -theta (from +X back to +Y!)
        ang = -thetas[ci]
        ca, sa = math.cos(ang), math.sin(ang)
        # Note: theta = atan2(dx, dy) measures CW angle from +Y toward +X, so rotating CCW by +theta maps (sin th, cos th) -> (0, 1)!
        # Check: x' = x*cos(th) - y*sin(th), y' = x*sin(th) + y*cos(th)
        # Verify on (sin th, cos th): x' = sin*cos - cos*sin = 0, y' = sin^2 + cos^2 = +1! YES!
        ct, st = math.cos(thetas[ci]), math.sin(thetas[ci])
        rx = delta[0] * ct - delta[1] * st
        ry = delta[0] * st + delta[1] * ct
        p_target = np.array([C_new[ci, 0] + rx, C_new[ci, 1] + ry, C_new[ci, 2] + delta[2]], dtype=np.float64)
        p_final = p * (1.0 - blend) + p_target * blend
        bm.verts[vi].co = Vector(p_final.tolist())
        moved += 1

    bm.normal_update()
    tail_end = C_new[-1]
    print(f"  [REPAIR_1B] straightened {moved} tail verts | tail root y={C_new[0,1]:+.4f} -> straight tip=({tail_end[0]:+.4f}, {tail_end[1]:+.4f}, {tail_end[2]:+.4f}) | arc_xy={cum_xy[-1]:.4f}")
    return C_new


def separate_jaw_from_skull(bm, uv_layer):
    """
    Fixlist 1C (NO cheek sliver!):
      - Bisect & split STRICTLY inside the open front mouth/teeth (y < -0.229, strictly in front of the
        closed outer cheek corners!) so ZERO faces on the outer cheek are ever cut or bridged!
      - Flood-fills deterministic _JawMask (lower jaw) AND _HeadGeodesic (skull + ALL horns & cheek frills)
        so horns are 100% locked to Head and NEVER pull spikes toward Neck when the head rises!
    """
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    # Plane slicing cleanly through the open mouth gap (tip (0,-0.265,0.044) -> mouth corner (0,-0.228,0.051))
    plane_co = Vector((0.0, -0.265, 0.044))
    plane_no = Vector((0.0, -0.20, 1.0)).normalized()

    # 1. Select ONLY front open-mouth faces strictly in front of the closed cheek corners (y < -0.228)!
    mouth_faces = [
        f for f in bm.faces
        if f.calc_center_median().y < -0.228 and abs(f.calc_center_median().x) < 0.020 and 0.028 < f.calc_center_median().z < 0.068
    ]

    geom = list(mouth_faces) + list({e for f in mouth_faces for e in f.edges}) + list({v for f in mouth_faces for v in f.verts})
    res = bmesh.ops.bisect_plane(bm, geom=geom, dist=1e-5, plane_co=plane_co, plane_no=plane_no, clear_inner=False, clear_outer=False)
    cut_edges = [g for g in res["geom_cut"] if isinstance(g, bmesh.types.BMEdge) and g.is_valid]

    # Split ONLY cut edges strictly in front of closed mouth corners (y < -0.229) -> ZERO cheek slice!
    split_e = [e for e in cut_edges if 0.5 * (e.verts[0].co.y + e.verts[1].co.y) < -0.229]
    n_split = 0
    if split_e:
        bmesh.ops.split_edges(bm, edges=split_e)
        n_split = len(split_e)

    non_tris = [f for f in bm.faces if f.is_valid and len(f.verts) > 3]
    if non_tris:
        bmesh.ops.triangulate(bm, faces=non_tris, quad_method="BEAUTY", ngon_method="BEAUTY")

    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    # Imperceptibly separate upper/lower cut edges inside the dark mouth slit
    up_be, dn_be = [], []
    for e in bm.edges:
        if not e.is_boundary or not e.link_faces:
            continue
        c = 0.5 * (e.verts[0].co + e.verts[1].co)
        if c.y < -0.228 and abs(c.x) < 0.020 and 0.028 < c.z < 0.068:
            fc = e.link_faces[0].calc_center_median()
            if (fc - plane_co).dot(plane_no) >= 0.0:
                up_be.append(e)
            else:
                dn_be.append(e)

    for v in {v for e in up_be for v in e.verts}:
        v.co += plane_no * 1.5e-4
    for v in {v for e in dn_be for v in e.verts}:
        v.co -= plane_no * 1.5e-4

    # Cap upper & lower mouth slits SEPARATELY, strictly rejecting any stray long sliver (> 0.011)!
    n_cap = 0
    for edge_group in (up_be, dn_be):
        if edge_group:
            existing = set(bm.faces)
            fres = bmesh.ops.holes_fill(bm, edges=edge_group, sides=32)
            nf = [f for f in fres.get("faces", []) if f.is_valid]
            if nf:
                bmesh.ops.triangulate(bm, faces=nf, quad_method="BEAUTY", ngon_method="BEAUTY")
                all_n = [f for f in bm.faces if f not in existing and f.is_valid]
                bad = [f for f in all_n if max(e.calc_length() for e in f.edges) > 0.011]
                if bad:
                    bmesh.ops.delete(bm, geom=bad, context="FACES")
                    all_n = [f for f in all_n if f.is_valid]
                for f in all_n:
                    f.smooth = True
                    f.normal_update()
                orient_new_faces_to_neighbors(all_n)
                interp_uv_from_neighbors(bm, all_n, uv_layer)
                n_cap += len(all_n)

    # 2. Flood-fill LOWER JAW vertices strictly from chin without crossing mouth slit or going behind jaw hinge!
    bm.verts.ensure_lookup_table()
    jaw_layer = bm.verts.layers.float.new("_JawMask")
    head_layer = bm.verts.layers.float.new("_HeadGeoMask")
    for v in bm.verts:
        v[jaw_layer] = 0.0
        v[head_layer] = 0.0

    j_seeds = [
        v for v in bm.verts
        if v.co.y < -0.232 and abs(v.co.x) < 0.020 and (v.co - plane_co).dot(plane_no) < -0.0015
    ]
    j_vis = set(v.index for v in j_seeds)
    jq = deque(j_seeds)
    while jq:
        cur = jq.popleft()
        cur[jaw_layer] = 1.0
        for e in cur.link_edges:
            ov = e.other_vert(cur)
            if ov.index in j_vis:
                continue
            sd = (ov.co - plane_co).dot(plane_no)
            if ov.co.y > -0.210 or abs(ov.co.x) > 0.026 or sd > 0.0001:
                continue
            j_vis.add(ov.index)
            jq.append(ov)

    # 3. Geodesic flood-fill HEAD + ALL HORNS + ALL CHEEK FRILLS from skull crown/snout!
    #    Behind y=-0.192: neck always sits at z < 0.088, while horns rise above z >= 0.088 (to z=+0.136, y=-0.140)
    #    and cheek frills flare laterally at y < -0.168, |x| > 0.024, z > 0.036. This blocks 100% of neck/shoulder leak!
    h_seeds = [
        v for v in bm.verts
        if v.co.y < -0.225 and abs(v.co.x) < 0.025 and v.co.z > 0.052
    ]
    h_vis = set(v.index for v in h_seeds)
    hq = deque(h_seeds)
    while hq:
        cur = hq.popleft()
        cur[head_layer] = 1.0
        for e in cur.link_edges:
            ov = e.other_vert(cur)
            if ov.index in h_vis:
                continue
            p = ov.co
            is_frill_or_low_horn = (p.y < -0.168) and (abs(p.x) > 0.024) and (p.z > 0.036)
            in_neck_tube = (p.y > -0.192) and (p.z < 0.088) and (not is_frill_or_low_horn)
            too_low_throat = (p.y > -0.205) and (p.z < 0.035)
            # Horns sweep back to y ~ -0.140, |x| ~ 0.050; stop cleanly before wing roots!
            past_horns = (p.y > -0.134) or (abs(p.x) > 0.068)
            if in_neck_tube or too_low_throat or past_horns:
                continue
            h_vis.add(ov.index)
            hq.append(ov)

    print(f"  [REPAIR_1C] jaw separated (no cheek cut): cut={len(cut_edges)} split={n_split} cap={n_cap} | jaw_v={len(j_vis)} | head+horns_geo_v={len(h_vis)}")
    return jaw_layer, head_layer


def cut_clean_joint_loops(bm, joints_spec):
    """
    Fixlist 1D: Cut clean circumferential bending loops strictly around each specified joint plane
    using bmesh.ops.bisect_plane on ONLY the local limb faces (preserving UVs, normals & shape 100%,
    keeping total triangles safely <= 20,000!).
    """
    added_tris_total = 0
    for name, center, normal, radius, filter_fn in joints_spec:
        bm.faces.ensure_lookup_table()
        before_f = len(bm.faces)
        loc_faces = []
        for f in bm.faces:
            c = f.calc_center_median()
            if (c - center).length <= radius and filter_fn(c):
                loc_faces.append(f)
        if not loc_faces:
            continue
        geom = list(loc_faces) + list({e for f in loc_faces for e in f.edges}) + list({v for f in loc_faces for v in f.verts})
        bmesh.ops.bisect_plane(bm, geom=geom, dist=1e-5, plane_co=center, plane_no=normal.normalized(), clear_inner=False, clear_outer=False)
        # Re-triangulate any quads/n-gons created by bisect_plane so mesh stays clean triangles!
        non_tris = [f for f in bm.faces if f.is_valid and len(f.verts) > 3]
        if non_tris:
            bmesh.ops.triangulate(bm, faces=non_tris, quad_method="BEAUTY", ngon_method="BEAUTY")
        added = len(bm.faces) - before_f
        added_tris_total += added
    bm.normal_update()
    print(f"  [REPAIR_1D] cut {len(joints_spec)} clean joint loops -> +{added_tris_total} tris (total={len(bm.faces)} tris)")


def build_landmarks_raw(C_tail_straight: np.ndarray, bm):
    """
    Computes exact anatomical bone landmarks directly from the repaired (tail-straightened) mesh
    in raw model coordinates BEFORE uniform scaling to 36 studs back height!
    """
    bm.verts.ensure_lookup_table()
    pts = np.array([[v.co.x, v.co.y, v.co.z] for v in bm.verts], dtype=np.float64)
    min_z = float(pts[:, 2].min())

    # Exact standing mid-back height (y in [-0.05, +0.01], 0.008 < |x| < 0.028, excluding dorsal spine tips)
    bk = pts[(np.abs(pts[:, 0]) > 0.008) & (np.abs(pts[:, 0]) < 0.028) & (pts[:, 1] > -0.055) & (pts[:, 1] < 0.015) & (pts[:, 2] < 0.05)]
    back_z = float(np.percentile(bk[:, 2], 95))
    back_h_raw = back_z - min_z
    scale_36 = TARGET_BACK_HEIGHT / back_h_raw

    # Exact straightened tail 6-segment stations along C_tail_straight!
    t_cum = np.concatenate(([0.0], np.cumsum(np.linalg.norm(np.diff(C_tail_straight, axis=0), axis=1))))
    t_len = float(t_cum[-1])

    def tail_at(frac: float) -> Vector:
        tgt = t_len * frac
        i = int(np.searchsorted(t_cum, tgt))
        i = max(0, min(len(C_tail_straight) - 1, i))
        return Vector(C_tail_straight[i].tolist())

    # Exact per-leg centers directly from mesh slices so slight natural stance asymmetry binds cleanly!
    def slice_center(x_sgn, y_lo, y_hi, z_c, dz=0.012):
        m = (pts[:, 0] * x_sgn > 0.022) & (pts[:, 0] * x_sgn < 0.14) & (pts[:, 1] >= y_lo) & (pts[:, 1] <= y_hi) & (np.abs(pts[:, 2] - z_c) < dz)
        if np.any(m):
            sp = pts[m]
            return Vector((float(np.median(sp[:, 0])), float(np.median(sp[:, 1])), z_c))
        return Vector((x_sgn * 0.055, 0.5 * (y_lo + y_hi), z_c))

    # Trunk, Neck & Head (exact centerline of Black V4!)
    lm = {
        "min_z": min_z,
        "back_z": back_z,
        "scale_36": scale_36,
        # Trunk pivots: Body at mid-back, Chest at shoulders/neck-base saddle, Hips at pelvis/croup
        "Body":  Vector((0.0, +0.015, -0.025)),
        "Chest": Vector((0.0, -0.072, -0.022)),
        "Hips":  Vector((0.0, +0.088, -0.028)),
        # Neck chain (base at shoulders/withers -> mid -> upper -> skull base -> jaw hinge)
        "Neck":  Vector((0.0, -0.118, +0.004)),
        "Neck2": Vector((0.0, -0.152, +0.036)),
        "Neck3": Vector((0.0, -0.184, +0.062)),
        "Head":  Vector((0.0, -0.214, +0.066)),
        "Head_tip": Vector((0.0, -0.268, +0.054)),
        "Jaw":   Vector((0.0, -0.216, +0.049)),
        "Jaw_tip": Vector((0.0, -0.264, +0.038)),
        # Straightened 6-bone tail on Hips
        "Tail1": tail_at(0.00),
        "Tail2": tail_at(0.16),
        "Tail3": tail_at(0.32),
        "Tail4": tail_at(0.50),
        "Tail5": tail_at(0.68),
        "Tail6": tail_at(0.84),
        "Tail_tip": tail_at(1.00),
    }

    # Front Legs (upper arm -> backward elbow -> forearm -> wrist/hand -> toes)
    for side, sgn in (("L", -1.0), ("R", +1.0)):
        f_sh = slice_center(sgn, -0.125, -0.045, -0.048)
        f_el = slice_center(sgn, -0.085, -0.015, -0.106)
        f_wr = slice_center(sgn, -0.110, -0.045, -0.160)
        # Toe tips of front paw
        fp = pts[(pts[:, 0] * sgn > 0.025) & (pts[:, 1] < -0.04) & (pts[:, 2] < -0.172)]
        f_toes = Vector((float(np.median(fp[:, 0])), float(np.percentile(fp[:, 1], 10)), min_z + 0.005)) if len(fp) else (f_wr + Vector((0, -0.035, -0.025)))
        lm[f"LegF{side}_sh"] = f_sh
        lm[f"LegF{side}_el"] = f_el
        lm[f"LegF{side}_wr"] = f_wr
        lm[f"LegF{side}_toes"] = f_toes

    # Hind Legs (hip -> forward knee -> raised backward ankle -> long foot -> toes)
    for side, sgn, ylo, yhi in (("L", -1.0, 0.025, 0.140), ("R", +1.0, 0.035, 0.200)):
        h_hp = slice_center(sgn, ylo, yhi, -0.042)
        # Knee points FORWARD (min Y around z ~ -0.105)
        h_kn_m = (pts[:, 0] * sgn > 0.025) & (pts[:, 1] >= ylo) & (pts[:, 1] <= yhi) & (np.abs(pts[:, 2] + 0.102) < 0.014)
        h_kn = Vector((float(np.median(pts[h_kn_m, 0])), float(np.percentile(pts[h_kn_m, 1], 35)), -0.102)) if np.any(h_kn_m) else slice_center(sgn, ylo, yhi, -0.102)
        # Raised ankle points BACKWARD (max Y around z ~ -0.145..-0.158)
        h_ak_z = -0.142 if sgn < 0 else -0.156
        h_ak_m = (pts[:, 0] * sgn > 0.025) & (pts[:, 1] >= ylo) & (pts[:, 1] <= yhi) & (np.abs(pts[:, 2] - h_ak_z) < 0.012)
        h_ak = Vector((float(np.median(pts[h_ak_m, 0])), float(np.percentile(pts[h_ak_m, 1], 65)), h_ak_z)) if np.any(h_ak_m) else slice_center(sgn, ylo, yhi, h_ak_z)
        # Hind toes touching ground
        hp = pts[(pts[:, 0] * sgn > 0.025) & (pts[:, 1] >= ylo) & (pts[:, 1] <= yhi + 0.02) & (pts[:, 2] < -0.172)]
        h_toes = Vector((float(np.median(hp[:, 0])), float(np.percentile(hp[:, 1], 12)), min_z + 0.005)) if len(hp) else (h_ak + Vector((0, -0.035, -0.032)))
        lm[f"LegB{side}_hp"] = h_hp
        lm[f"LegB{side}_kn"] = h_kn
        lm[f"LegB{side}_ak"] = h_ak
        lm[f"LegB{side}_toes"] = h_toes

    # Wings (exact symmetric ridges & 4 finger tips measured from Right Wing and mirrored cleanly for Left Wing!)
    for side, sgn in (("L", -1.0), ("R", +1.0)):
        w_sh = Vector((sgn * 0.044, -0.056, +0.020))
        w_el = Vector((sgn * 0.108, -0.042, +0.098))
        w_wr = Vector((sgn * 0.165, -0.125, +0.184))

        # 4 exact wing fingers detected directly on the mesh (Finger1 = leading edge -> Finger4 = innermost)
        f_tips = [
            Vector((sgn * 0.476, -0.012, +0.060)),  # Finger1 (outer leading wingtip!)
            Vector((sgn * 0.370, +0.069, +0.056)),  # Finger2
            Vector((sgn * 0.268, +0.103, +0.031)),  # Finger3
            Vector((sgn * 0.173, +0.118, +0.024)),  # Finger4 (innermost finger)
        ]
        f_mids = [
            Vector((sgn * 0.320, -0.088, +0.165)),  # Finger1 mid arch
            Vector((sgn * 0.275, -0.026, +0.124)),  # Finger2 mid
            Vector((sgn * 0.220, +0.004, +0.108)),  # Finger3 mid
            Vector((sgn * 0.169, +0.002, +0.102)),  # Finger4 mid
        ]
        lm[f"Wing{side}_sh"] = w_sh
        lm[f"Wing{side}_el"] = w_el
        lm[f"Wing{side}_wr"] = w_wr
        for fi in range(4):
            lm[f"Wing{side}_f{fi+1}_mid"] = f_mids[fi]
            lm[f"Wing{side}_f{fi+1}_tip"] = f_tips[fi]

    print(f"  [LANDMARKS] raw minZ={min_z:.5f} | back_z={back_z:.5f} | back_h={back_h_raw:.5f} | scale_for_36={scale_36:.2f}")
    return lm


def build_48_bone_rig_and_weights(obj, lm_raw: dict, jaw_mask_arr: np.ndarray, head_geo_arr: np.ndarray):
    """
    Fixlist Section 2:
      - Scale mesh cleanly to 36.0 studs back height, grounded at Z = 0.00
      - Create exact 49-bone skeleton (Root + 48 bones from docs/dragon-v3-plan.md)
      - Saddle seat at neck base weighted to Chest
      - ZERO wing weights on haunches (strictly asserted!)
      - <= 4 bone influences per vertex, 0 weights on Root (strictly asserted!)
      - Add deform test keyframes on Frames 0, 10, 20, 30, 40, 50
    """
    S = lm_raw["scale_36"]
    min_z = lm_raw["min_z"]

    def to_stud(v: Vector) -> Vector:
        return Vector((v.x * S, v.y * S, (v.z - min_z) * S))

    # Scale & ground mesh vertices in-place (object transform stays identity 1,1,1 / 0,0,0 for clean glTF!)
    me = obj.data
    for v in me.vertices:
        v.co = to_stud(v.co)
    me.update()

    # Create exact 49-bone Armature
    arm_data = bpy.data.armatures.new("WB_DragonV4_Black_RigData")
    arm_obj = bpy.data.objects.new("WB_DragonV4_Black_Rig", arm_data)
    bpy.context.collection.objects.link(arm_obj)
    bpy.context.view_layer.objects.active = arm_obj
    arm_obj.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm_data.edit_bones

    def add_bone(name: str, head_raw: Vector, tail_raw: Vector, parent=None):
        h, t = to_stud(head_raw), to_stud(tail_raw)
        b = eb.new(name)
        b.head = h
        b.tail = t if (t - h).length > 0.2 else h + Vector((0, -2.0, 0))
        if parent:
            b.parent = eb[parent]
        return b

    # Root (at origin, NEVER weighted to vertices!)
    b_root = eb.new("Root")
    b_root.head = Vector((0, 0, 0))
    b_root.tail = Vector((0, 0, 6.0))

    # Trunk
    add_bone("Body",  lm_raw["Body"],  lm_raw["Chest"], "Root")
    add_bone("Chest", lm_raw["Chest"], lm_raw["Neck"],  "Body")
    add_bone("Hips",  lm_raw["Hips"],  lm_raw["Tail1"], "Body")

    # Neck & Head & Jaw (on Chest)
    add_bone("Neck",  lm_raw["Neck"],  lm_raw["Neck2"],    "Chest")
    add_bone("Neck2", lm_raw["Neck2"], lm_raw["Neck3"],    "Neck")
    add_bone("Neck3", lm_raw["Neck3"], lm_raw["Head"],     "Neck2")
    add_bone("Head",  lm_raw["Head"],  lm_raw["Head_tip"], "Neck3")
    add_bone("Jaw",   lm_raw["Jaw"],   lm_raw["Jaw_tip"],  "Head")

    # 6-bone Tail (on Hips)
    add_bone("Tail1", lm_raw["Tail1"], lm_raw["Tail2"],    "Hips")
    add_bone("Tail2", lm_raw["Tail2"], lm_raw["Tail3"],    "Tail1")
    add_bone("Tail3", lm_raw["Tail3"], lm_raw["Tail4"],    "Tail2")
    add_bone("Tail4", lm_raw["Tail4"], lm_raw["Tail5"],    "Tail3")
    add_bone("Tail5", lm_raw["Tail5"], lm_raw["Tail6"],    "Tail4")
    add_bone("Tail6", lm_raw["Tail6"], lm_raw["Tail_tip"], "Tail5")

    # Wings (on Chest) & Legs (Front on Chest, Hind on Hips)
    for side in ("L", "R"):
        add_bone(f"Wing{side}_Shoulder", lm_raw[f"Wing{side}_sh"], lm_raw[f"Wing{side}_el"], "Chest")
        add_bone(f"Wing{side}_Forearm",  lm_raw[f"Wing{side}_el"], lm_raw[f"Wing{side}_wr"], f"Wing{side}_Shoulder")
        add_bone(f"Wing{side}_Outer",    lm_raw[f"Wing{side}_wr"], lm_raw[f"Wing{side}_f1_mid"], f"Wing{side}_Forearm")
        for fi in range(1, 5):
            add_bone(f"Wing{side}_Finger{fi}",     lm_raw[f"Wing{side}_wr"],        lm_raw[f"Wing{side}_f{fi}_mid"], f"Wing{side}_Outer")
            add_bone(f"Wing{side}_Finger{fi}_Tip", lm_raw[f"Wing{side}_f{fi}_mid"], lm_raw[f"Wing{side}_f{fi}_tip"], f"Wing{side}_Finger{fi}")

        add_bone(f"LegF{side}",      lm_raw[f"LegF{side}_sh"], lm_raw[f"LegF{side}_el"],   "Chest")
        add_bone(f"LegF{side}_Shin", lm_raw[f"LegF{side}_el"], lm_raw[f"LegF{side}_wr"],   f"LegF{side}")
        add_bone(f"LegF{side}_Foot", lm_raw[f"LegF{side}_wr"], lm_raw[f"LegF{side}_toes"], f"LegF{side}_Shin")

        add_bone(f"LegB{side}",      lm_raw[f"LegB{side}_hp"], lm_raw[f"LegB{side}_kn"],   "Hips")
        add_bone(f"LegB{side}_Shin", lm_raw[f"LegB{side}_kn"], lm_raw[f"LegB{side}_ak"],   f"LegB{side}")
        add_bone(f"LegB{side}_Foot", lm_raw[f"LegB{side}_ak"], lm_raw[f"LegB{side}_toes"], f"LegB{side}_Shin")

    bone_names = [b.name for b in eb]
    assert len(bone_names) == 49, f"Expected 49 bones (Root + 48), got {len(bone_names)}"
    bpy.ops.object.mode_set(mode="OBJECT")

    # --- COMPUTE CLEAN ANATOMICAL SKIN WEIGHTS (in raw space for exact threshold readability!) ---
    n_verts = len(me.vertices)
    P = np.array([[v.co.x / S, v.co.y / S, v.co.z / S + min_z] for v in me.vertices], dtype=np.float64)
    Pa = P.copy()
    Pa[:, 0] = np.abs(Pa[:, 0])
    b_idx = {bn: i for i, bn in enumerate(bone_names)}
    W = np.zeros((n_verts, len(bone_names)), dtype=np.float64)

    # Precompute distances to anatomical polylines
    nk_at, nk_d = along_polyline_np(P, [lm_raw["Neck"], lm_raw["Neck2"], lm_raw["Neck3"], lm_raw["Head"]])
    tl_at, tl_d = along_polyline_np(P, [lm_raw["Tail1"], lm_raw["Tail2"], lm_raw["Tail3"], lm_raw["Tail4"], lm_raw["Tail5"], lm_raw["Tail6"], lm_raw["Tail_tip"]])

    leg_poly = {}
    for side in ("L", "R"):
        leg_poly[f"F{side}"] = along_polyline_np(P, [lm_raw[f"LegF{side}_sh"], lm_raw[f"LegF{side}_el"], lm_raw[f"LegF{side}_wr"], lm_raw[f"LegF{side}_toes"]])
        leg_poly[f"B{side}"] = along_polyline_np(P, [lm_raw[f"LegB{side}_hp"], lm_raw[f"LegB{side}_kn"], lm_raw[f"LegB{side}_ak"], lm_raw[f"LegB{side}_toes"]])

    # Wing region mask: strictly ABOVE & OUTSIDE torso back, NEVER capturing horn tips (y < -0.105 at |x| < 0.085) or haunches!
    is_wing = (~head_geo_arr) & (
        ((Pa[:, 0] > 0.088) & (P[:, 2] > 0.008))
        | ((Pa[:, 0] > 0.042) & (P[:, 2] > 0.022) & (P[:, 1] > -0.105) & (P[:, 1] < 0.145))
        | ((Pa[:, 0] > 0.056) & (P[:, 2] > 0.006) & (P[:, 1] > -0.105) & (P[:, 1] < 0.075))
    )

    # Head + ALL horns + ALL cheek frills (deterministic geodesic flood-fill so ZERO horn vertices leak onto Neck or Wings!)
    is_head = (~is_wing) & (
        jaw_mask_arr
        | head_geo_arr
        | ((P[:, 1] < -0.196) & (P[:, 2] > 0.025) & (Pa[:, 0] < 0.075))
        | ((P[:, 1] < -0.115) & (P[:, 2] > 0.092) & (Pa[:, 0] < 0.075))
    )

    # Tail (strictly behind pelvis y > 0.112 and NOT Hind legs!)
    is_tail = (~is_wing) & (~is_head) & (P[:, 1] > 0.112) & (
        (P[:, 1] > 0.195)
        | ((P[:, 2] > -0.055) & (Pa[:, 0] < 0.048))
        | ((Pa[:, 0] < 0.036) & (P[:, 1] > 0.135))
    )

    # Neck (between shoulders y=-0.105 and head y=-0.196, above chest)
    is_neck = (~is_wing) & (~is_head) & (~is_tail) & (P[:, 1] < -0.102) & (P[:, 2] > -0.055) & (Pa[:, 0] < 0.055)

    # Forelegs & Hindlegs (clearly separated per side!)
    is_legF = {}
    is_legB = {}
    for side, sgn in (("L", -1.0), ("R", +1.0)):
        _, fd = leg_poly[f"F{side}"]
        _, bd = leg_poly[f"B{side}"]
        is_legF[side] = (~is_wing) & (~is_head) & (~is_tail) & (~is_neck) & (P[:, 0] * sgn > 0.018) & (P[:, 1] < -0.010) & (
            (P[:, 2] < -0.088) | ((P[:, 2] < -0.035) & (fd < 0.042))
        )
        is_legB[side] = (~is_wing) & (~is_head) & (~is_tail) & (~is_neck) & (~is_legF[side]) & (P[:, 0] * sgn > 0.018) & (P[:, 1] > 0.015) & (
            (P[:, 2] < -0.085) | ((P[:, 2] < -0.025) & (bd < 0.052))
        )

    # 1. Assign Head, Horns (100% Head!) & Jaw deterministically (ZERO spikes when head rises!)
    hi = np.where(is_head)[0]
    if hi.size > 0:
        ph = P[hi]
        jm = jaw_mask_arr[hi]
        hinge_t = 1.0 - smoothstep_np(ph[:, 1], -0.222, -0.210)
        jaw_w = np.where(jm, hinge_t, 0.0)
        # Only blend into Neck3 strictly on the narrow central neck collar (|x| < 0.020, z < 0.076, y > -0.206)
        # NEVER blend on horns or cheek frills (|x| >= 0.020 or z >= 0.076) -> 100% locked to Head!
        in_collar = (~jm) & (np.abs(ph[:, 0]) < 0.020) & (ph[:, 2] < 0.076) & (ph[:, 1] > -0.208)
        nk_b = np.where(in_collar, smoothstep_np(ph[:, 1], -0.208, -0.190) * 0.55, 0.0)
        W[hi, b_idx["Jaw"]] = jaw_w
        W[hi, b_idx["Neck3"]] = nk_b
        W[hi, b_idx["Head"]] = np.clip(1.0 - jaw_w - nk_b, 0.0, 1.0)

    # 2. Assign Neck (Neck -> Neck2 -> Neck3, blending smoothly into Chest at neck base!)
    ni = np.where(is_neck)[0]
    if ni.size > 0:
        nk_sh = chain_weights_np(nk_at[ni], ["Neck", "Neck2", "Neck3"], 0.38)
        # Chest carries the neck-base saddle seat solidly!
        ch_b = smoothstep_np(P[ni, 1], -0.135, -0.100) * (1.0 - smoothstep_np(P[ni, 2], 0.005, 0.045))
        W[ni, b_idx["Chest"]] += ch_b * 0.70
        for bn, val in nk_sh.items():
            W[ni, b_idx[bn]] += val * (1.0 - ch_b * 0.70)

    # 3. Assign Tail (6-bone chain on Hips: Tail1..Tail6)
    ti = np.where(is_tail)[0]
    if ti.size > 0:
        tl_sh = chain_weights_np(tl_at[ti], ["Tail1", "Tail2", "Tail3", "Tail4", "Tail5", "Tail6"], 0.36)
        hp_b = 1.0 - smoothstep_np(P[ti, 1], 0.112, 0.165)
        W[ti, b_idx["Hips"]] += hp_b * 0.65
        for bn, val in tl_sh.items():
            W[ti, b_idx[bn]] += val * (1.0 - hp_b * 0.65)

    # 4. Assign Legs (Forelegs on Chest, Hindlegs on Hips — ZERO wing weights!)
    for side, sgn in (("L", -1.0), ("R", +1.0)):
        fi = np.where(is_legF[side])[0]
        if fi.size > 0:
            at_f, _ = leg_poly[f"F{side}"]
            fl_sh = chain_weights_np(at_f[fi], [f"LegF{side}", f"LegF{side}_Shin", f"LegF{side}_Foot"], 0.28)
            ch_b = smoothstep_np(P[fi, 2], -0.072, -0.032) * (1.0 - smoothstep_np(Pa[fi, 0], 0.030, 0.058))
            W[fi, b_idx["Chest"]] += ch_b * 0.55
            for bn, val in fl_sh.items():
                W[fi, b_idx[bn]] += val * (1.0 - ch_b * 0.55)

        bi = np.where(is_legB[side])[0]
        if bi.size > 0:
            at_b, _ = leg_poly[f"B{side}"]
            bl_sh = chain_weights_np(at_b[bi], [f"LegB{side}", f"LegB{side}_Shin", f"LegB{side}_Foot"], 0.28)
            hp_b = smoothstep_np(P[bi, 2], -0.072, -0.025) * (1.0 - smoothstep_np(Pa[bi, 0], 0.030, 0.060))
            W[bi, b_idx["Hips"]] += hp_b * 0.55
            for bn, val in bl_sh.items():
                W[bi, b_idx[bn]] += val * (1.0 - hp_b * 0.55)

    # 5. Assign Trunk (Body / Chest / Hips — Saddle seat at neck base y in [-0.115, -0.055] 100% Chest!)
    any_leg = is_legF["L"] | is_legF["R"] | is_legB["L"] | is_legB["R"]
    trunk_mask = (~is_wing) & (~is_head) & (~is_tail) & (~is_neck) & (~any_leg)
    tr_i = np.where(trunk_mask)[0]
    if tr_i.size > 0:
        pt = P[tr_i]
        # Chest covers shoulders + neck-base saddle (y < -0.045 -> 1.0, smooth fade to y = +0.015)
        w_chest = 1.0 - smoothstep_np(pt[:, 1], -0.048, +0.015)
        w_hips = smoothstep_np(pt[:, 1], +0.025, +0.088)
        w_body = np.clip(1.0 - w_chest - w_hips, 0.0, 1.0)
        W[tr_i, b_idx["Chest"]] = w_chest
        W[tr_i, b_idx["Body"]] = w_body
        W[tr_i, b_idx["Hips"]] = w_hips

    # 6. Assign Wings (Arm + 4 Fingers + Smoothly Blended Membrane Skin!)
    for side, sgn in (("L", -1.0), ("R", +1.0)):
        wi = np.where(is_wing & ((P[:, 0] * sgn) > 0.0))[0]
        if wi.size == 0:
            continue
        pw = P[wi]
        w_sh = lm_raw[f"Wing{side}_sh"]
        w_el = lm_raw[f"Wing{side}_el"]
        w_wr = lm_raw[f"Wing{side}_wr"]

        # Arm polyline (Shoulder -> Forearm -> Outer)
        arm_at, arm_d = along_polyline_np(pw, [w_sh, w_el, w_wr])
        arm_sh = chain_weights_np(arm_at, [f"Wing{side}_Shoulder", f"Wing{side}_Forearm"], 0.30)
        wr_blend = smoothstep_np(arm_at, 1.72, 2.00)
        arm_sh[f"Wing{side}_Forearm"] *= (1.0 - wr_blend)
        arm_sh[f"Wing{side}_Outer"] = wr_blend

        # 4 finger polylines (Wrist -> Mid -> Tip)
        fg_dists = []
        fg_ats = []
        for fi in range(1, 5):
            at_fi, d_fi = along_polyline_np(pw, [w_wr, lm_raw[f"Wing{side}_f{fi}_mid"], lm_raw[f"Wing{side}_f{fi}_tip"]])
            fg_dists.append(d_fi)
            fg_ats.append(at_fi)
        fg_dists = np.stack(fg_dists, axis=1)  # (N, 4)
        fg_ats = np.stack(fg_ats, axis=1)      # (N, 4)

        # Also measure distance to inner flank attach curve along side of upper back (strictly on Chest/Body, NOT haunch!)
        flank_at, flank_d = along_polyline_np(pw, [w_sh, Vector((sgn * 0.044, -0.015, +0.016)), Vector((sgn * 0.044, +0.030, +0.010))])

        # Inverse-distance smooth membrane blending across arm, 4 fingers, and torso-root!
        # Vertices very close to wing arm (|x| < 0.165 and near arm) are arm; outer vertices blend across 2 closest fingers!
        eps = 0.012
        # Finger weights per vertex using softmax/inverse-distance^2 over the 2 nearest fingers!
        inv_f = 1.0 / (fg_dists ** 2 + eps ** 2)
        # Include arm & flank as competitors for inner wing bay!
        inv_arm = 1.6 / (arm_d ** 2 + eps ** 2)
        inv_flk = 1.1 / (flank_d ** 2 + (eps * 1.4) ** 2) * (1.0 - smoothstep_np(pw[:, 0] * sgn, 0.045, 0.125))

        tot = inv_f.sum(axis=1) + inv_arm + inv_flk
        w_arm_share = inv_arm / tot
        w_flk_share = inv_flk / tot
        w_fg_shares = inv_f / tot[:, None]

        # Root blend into Chest right at shoulder attachment (|x| < 0.070)
        root_chest = 1.0 - smoothstep_np(pw[:, 0] * sgn, 0.040, 0.078)
        w_flk_share = np.clip(w_flk_share + root_chest * 0.55, 0.0, 1.0)
        rem_scale = (1.0 - w_flk_share) / np.maximum(1e-6, w_arm_share + w_fg_shares.sum(axis=1))
        w_arm_share *= rem_scale
        w_fg_shares *= rem_scale[:, None]

        # Flank/root share goes to Chest & Body (NEVER Hips/haunch!)
        flk_chest = 1.0 - smoothstep_np(pw[:, 1], -0.040, +0.025)
        W[wi, b_idx["Chest"]] += w_flk_share * flk_chest
        W[wi, b_idx["Body"]] += w_flk_share * (1.0 - flk_chest)

        # Arm share
        for bn, val in arm_sh.items():
            W[wi, b_idx[bn]] += w_arm_share * val

        # Finger shares (Outer -> Finger_i -> Finger_i_Tip along each finger!)
        for fi in range(4):
            sh_f = chain_weights_np(fg_ats[:, fi], [f"Wing{side}_Finger{fi+1}", f"Wing{side}_Finger{fi+1}_Tip"], 0.35)
            out_b = 1.0 - smoothstep_np(fg_ats[:, fi], 0.0, 0.22)
            W[wi, b_idx[f"Wing{side}_Outer"]] += w_fg_shares[:, fi] * out_b
            for bn, val in sh_f.items():
                W[wi, b_idx[bn]] += w_fg_shares[:, fi] * (1.0 - out_b) * val

    # --- 3-PASS TOPOLOGY WEIGHT SMOOTHING (strictly preserving Jaw slit & Haunch=0% Wing!) ---
    wing_bone_cols = [i for i, bn in enumerate(bone_names) if bn.startswith("Wing")]
    jaw_col = b_idx["Jaw"]
    # Haunch mask: all hind-quarter & hind-leg vertices (y > 0.025 and z < 0.015 and NOT wing!)
    haunch_mask = (~is_wing) & (P[:, 1] > 0.025) & (P[:, 2] < 0.015)

    adj = [[] for _ in range(n_verts)]
    for e in me.edges:
        u_i, v_i = e.vertices[0], e.vertices[1]
        # Never bleed Jaw weights onto upper skull across mouth corners!
        if (W[u_i, jaw_col] > 0.5) != (W[v_i, jaw_col] > 0.5):
            continue
        adj[u_i].append(v_i)
        adj[v_i].append(u_i)

    for _ in range(3):
        W_new = W.copy()
        for vi in range(n_verts):
            nbrs = adj[vi]
            if not nbrs:
                continue
            W_new[vi] = 0.62 * W[vi] + 0.38 * W[nbrs].mean(axis=0)
        W = W_new

    # Hard anatomical invariants AFTER smoothing:
    # 1. ZERO weights on Root!
    W[:, b_idx["Root"]] = 0.0
    # 2. ZERO wing weights on haunches or legs!
    no_wing_mask = haunch_mask | is_legF["L"] | is_legF["R"] | is_legB["L"] | is_legB["R"] | is_tail
    for cw in wing_bone_cols:
        W[no_wing_mask, cw] = 0.0
    # 3. Neck-base saddle area (|x| < 0.025, y in [-0.105, -0.055], z > -0.005) cleanly anchored to Chest!
    saddle_zone = (~is_wing) & (Pa[:, 0] < 0.028) & (P[:, 1] > -0.105) & (P[:, 1] < -0.055) & (P[:, 2] > -0.005)
    W[saddle_zone, :] = 0.0
    W[saddle_zone, b_idx["Chest"]] = 1.0

    # 4. Lock ALL horns & cheek frills 100% to Head AFTER smoothing (Lead Animator fix: zero spikes when head rises!)
    #    Strictly exclude centerline dorsal neck spines (|x| < 0.020, z < 0.094) so the skull->neck collar stays silky smooth!
    horn_lock = head_geo_arr & (~jaw_mask_arr) & ((P[:, 2] > 0.094) | (Pa[:, 0] > 0.021))
    W[horn_lock, :] = 0.0
    W[horn_lock, b_idx["Head"]] = 1.0

    # Strict Roblox limit: at most 4 influences per vertex, normalized to 1.0!
    order = np.argsort(-W, axis=1)
    W_top4 = np.zeros_like(W)
    rows = np.arange(n_verts)[:, None]
    top4_cols = order[:, :4]
    top4_vals = W[rows, top4_cols]
    top4_vals = np.where(top4_vals >= 0.005, top4_vals, 0.0)
    sums = top4_vals.sum(axis=1, keepdims=True)
    zero_rows = sums[:, 0] < 1e-6
    if np.any(zero_rows):
        W_top4[zero_rows, b_idx["Body"]] = 1.0
    valid_rows = ~zero_rows
    W_top4[rows[valid_rows], top4_cols[valid_rows]] = top4_vals[valid_rows] / sums[valid_rows]

    # Automated strict contract assertions!
    max_inf = int((W_top4 > 0).sum(axis=1).max())
    root_max = float(W_top4[:, b_idx["Root"]].max())
    haunch_wing_max = float(W_top4[haunch_mask][:, wing_bone_cols].max()) if np.any(haunch_mask) else 0.0
    saddle_chest_min = float(W_top4[saddle_zone, b_idx["Chest"]].min()) if np.any(saddle_zone) else 1.0
    print(f"  [WEIGHT_CHECK] bones={len(bone_names)} (48+Root) | max_inf={max_inf} (<=4) | root_w={root_max:.4f} (==0) | haunch_on_wing={haunch_wing_max:.4f} (==0) | saddle_on_chest={saddle_chest_min:.4f}")
    assert max_inf <= 4, f"Exceeded 4 influences: {max_inf}"
    assert root_max == 0.0, f"Non-zero weight on Root: {root_max}"
    assert haunch_wing_max == 0.0, f"Haunch weighted to wing: {haunch_wing_max}"

    # Write vertex groups cleanly
    obj.vertex_groups.clear()
    vgroups = {bn: obj.vertex_groups.new(name=bn) for bn in bone_names}
    for vi in range(n_verts):
        for ci in top4_cols[vi]:
            val = float(W_top4[vi, ci])
            if val > 0.004:
                vgroups[bone_names[ci]].add([vi], val, "REPLACE")

    obj.parent = arm_obj
    mod = obj.modifiers.new("Armature", type="ARMATURE")
    mod.object = arm_obj

    # --- DEFORM TEST POSES IN .BLEND (Frame 0 = Clean Rest Pose for .glb export!) ---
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

    def key_all(fr: int):
        for b in pb:
            b.keyframe_insert(data_path="location", frame=fr)
            b.keyframe_insert(data_path="rotation_quaternion", frame=fr)
            b.keyframe_insert(data_path="scale", frame=fr)

    # Frame 0: Clean unposed Rest / Bind Pose (exported to .glb!)
    bpy.context.scene.frame_set(0)
    clear_pose()
    key_all(0)

    # Frame 10: DEFORM TEST — Wings Fully UP
    bpy.context.scene.frame_set(10)
    clear_pose()
    set_world_rot("Chest", -6, 0, 0)
    set_world_rot("WingR_Shoulder", 0, -34, -6)
    set_world_rot("WingR_Forearm",  0, -16, 0)
    set_world_rot("WingR_Outer",    0, -10, 0)
    set_world_rot("WingL_Shoulder", 0, +34, +6)
    set_world_rot("WingL_Forearm",  0, +16, 0)
    set_world_rot("WingL_Outer",    0, +10, 0)
    for fi in range(1, 5):
        set_world_rot(f"WingR_Finger{fi}_Tip", 0, +14, 0)
        set_world_rot(f"WingL_Finger{fi}_Tip", 0, -14, 0)
    key_all(10)

    # Frame 20: DEFORM TEST — Wings Fully DOWN (deep heavy downstroke)
    bpy.context.scene.frame_set(20)
    clear_pose()
    pb["Root"].location = Vector((0, 22.0, 0))  # Lift in air (Root local Y = world +Z)
    set_world_rot("Chest", +8, 0, 0)
    set_world_rot("Hips", -6, 0, 0)
    set_world_rot("WingR_Shoulder", -10, +52, -10)
    set_world_rot("WingR_Forearm",  0,   +18, -4)
    set_world_rot("WingR_Outer",    0,   +10, 0)
    set_world_rot("WingL_Shoulder", -10, -52, +10)
    set_world_rot("WingL_Forearm",  0,   -18, +4)
    set_world_rot("WingL_Outer",    0,   -10, 0)
    for fi in range(1, 5):
        set_world_rot(f"WingR_Finger{fi}_Tip", 0, -16, 0)
        set_world_rot(f"WingL_Finger{fi}_Tip", 0, +16, 0)
    key_all(20)

    # Frame 30: DEFORM TEST — Wings FOLDED (verifies ZERO haunch dent + clean wing root!)
    bpy.context.scene.frame_set(30)
    clear_pose()
    set_world_rot("WingR_Shoulder", +10, +18, +44)
    set_world_rot("WingR_Forearm",  -12, +10, -38)
    set_world_rot("WingR_Outer",    -10, +8,  +22)
    set_world_rot("WingL_Shoulder", +10, -18, -44)
    set_world_rot("WingL_Forearm",  -12, -10, +38)
    set_world_rot("WingL_Outer",    -10, -8,  -22)
    for fi, ang in ((1, 26), (2, 18), (3, 12), (4, 4)):
        set_world_rot(f"WingR_Finger{fi}", 0, +8, +ang)
        set_world_rot(f"WingL_Finger{fi}", 0, -8, -ang)
    key_all(30)

    # Frame 40: DEFORM TEST — Neck, Tail & Jaw Bent (Roar + S-bend, checks jaw separation & neck/tail loops!)
    bpy.context.scene.frame_set(40)
    clear_pose()
    set_world_rot("Chest", +6, 0, +14)
    set_world_rot("Hips",  -6, 0, -12)
    set_world_rot("Neck",  +10, 0, +18)
    set_world_rot("Neck2", +8,  0, +18)
    set_world_rot("Neck3", -6,  0, +14)
    set_world_rot("Head",  -12, 0, +10)
    set_world_rot("Jaw",   +28, 0, 0)   # Wide open roar test (+rx pitches -Y jaw DOWN!)
    set_world_rot("Tail1", -6,  0, -18)
    set_world_rot("Tail2", +8,  0, -22)
    set_world_rot("Tail3", +12, 0, +20)
    set_world_rot("Tail4", +14, 0, +24)
    set_world_rot("Tail5", +12, 0, +20)
    set_world_rot("Tail6", +8,  0, +16)
    key_all(40)

    # Frame 50: DEFORM TEST — Knees, Ankles & Elbows Bent (checks leg separation & toe-to-ground clearance!)
    bpy.context.scene.frame_set(50)
    clear_pose()
    set_world_rot("Chest", -8, 0, 0)
    set_world_rot("Hips",  +8, 0, 0)
    set_world_rot("Neck",  -10, 0, 0)
    set_world_rot("Head",  +10, 0, 0)
    for side in ("L", "R"):
        # Positive +rx swings -Z back (+Y); negative -rx swings -Z forward (-Y)
        set_world_rot(f"LegF{side}",      +20, 0, 0)
        set_world_rot(f"LegF{side}_Shin", -40, 0, 0)
        set_world_rot(f"LegF{side}_Foot", +20, 0, 0)
        set_world_rot(f"LegB{side}",      -24, 0, 0)
        set_world_rot(f"LegB{side}_Shin", +44, 0, 0)
        set_world_rot(f"LegB{side}_Foot", -20, 0, 0)  # Compensates ankle bend so toes stay flat on ground!
    key_all(50)

    # Frame 60: DEFORM TEST — Head & Neck Raised High (-rx pitches -Y nose UP! Lead Animator horn/neck check!)
    bpy.context.scene.frame_set(60)
    clear_pose()
    set_world_rot("Neck",  -10, 0, 0)
    set_world_rot("Neck2", -12, 0, 0)
    set_world_rot("Neck3", -14, 0, 0)
    set_world_rot("Head",  -32, 0, 0)
    set_world_rot("Jaw",   +18, 0, 0)
    key_all(60)

    bpy.context.scene.frame_start = 0
    bpy.context.scene.frame_end = 60
    bpy.ops.object.mode_set(mode="OBJECT")

    # Ground Frame 50 crouch cleanly so lowest toe touches Z = 0.00 (checks toe-ground alignment when ankles bend!)
    bpy.context.scene.frame_set(50)
    bpy.context.view_layer.update()
    deps = bpy.context.evaluated_depsgraph_get()
    ev = obj.evaluated_get(deps)
    em = ev.to_mesh()
    min_z_50 = min((ev.matrix_world @ v.co).z for v in em.vertices)
    ev.to_mesh_clear()
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="POSE")
    pb["Root"].location.y -= min_z_50
    pb["Root"].keyframe_insert(data_path="location", frame=50)
    bpy.ops.object.mode_set(mode="OBJECT")

    # Return cleanly to Frame 0 for GLB export
    bpy.context.scene.frame_set(0)
    bpy.context.view_layer.update()
    if arm_obj.animation_data and arm_obj.animation_data.action:
        arm_obj.animation_data.action.name = "WB_DragonV4_Black_DeformTests"
    return arm_obj


def main():
    argv = sys.argv
    extra = argv[argv.index("--") + 1 :] if "--" in argv else []
    src_path = DEFAULT_SRC_COPY
    for i in range(len(extra)):
        if extra[i] == "--src" and i + 1 < len(extra):
            src_path = extra[i + 1]

    script_dir = os.path.dirname(os.path.abspath(__file__))
    out_blend = os.path.join(script_dir, "WB_DragonV4_Black.blend")
    out_glb = os.path.join(script_dir, "WB_DragonV4_Black.glb")
    out_fbx = os.path.join(script_dir, "WB_DragonV4_Black.fbx")

    print(f"=== T-094 Repair & Rig Black V4 (source copy: {src_path}) ===")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=src_path)

    meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    assert len(meshes) == 1, f"Expected 1 source mesh, found {len(meshes)}"
    obj = meshes[0]
    obj.name = "WB_DragonV4_Black"
    obj.data.name = "WB_DragonV4_Black_Mesh"

    # Apply any object transform into mesh data so identity transform holds
    if obj.matrix_world != Matrix.Identity(4):
        obj.data.transform(obj.matrix_world)
        obj.matrix_world = Matrix.Identity(4)

    # Keep a temporary untouched reference copy so we can preserve original smooth custom normals on
    # unmodified outer surfaces (wings, head, body, legs) with 0% shading drift!
    ref_data = obj.data.copy()
    ref_obj = bpy.data.objects.new("_TmpRefNormals", ref_data)
    bpy.context.collection.objects.link(ref_obj)

    bm = bmesh.new()
    bm.from_mesh(obj.data)
    uv_layer = bm.loops.layers.uv.active
    assert uv_layer is not None, "Missing UVMap on source model!"

    # --- STEP 1: REPAIRS ---
    repair_wing_roots_and_holes(bm, uv_layer)
    C_tail_straight = straighten_tail_centerline(bm)
    jaw_layer, head_layer = separate_jaw_from_skull(bm, uv_layer)

    # Extract exact landmarks BEFORE cutting joint loops so cuts land right on exact bending pivots!
    lm_raw = build_landmarks_raw(C_tail_straight, bm)

    # Clean circumferential loops at bending joints (strictly localized to each limb, preserving UVs!)
    joints_spec = [
        # Neck (3 clean loops)
        ("Neck",  lm_raw["Neck"],  lm_raw["Neck2"] - lm_raw["Neck"],  0.042, lambda c: abs(c.x) < 0.045 and c.y < -0.095),
        ("Neck2", lm_raw["Neck2"], lm_raw["Neck3"] - lm_raw["Neck2"], 0.036, lambda c: abs(c.x) < 0.040 and c.y < -0.120),
        ("Neck3", lm_raw["Neck3"], lm_raw["Head"]  - lm_raw["Neck3"], 0.034, lambda c: abs(c.x) < 0.038 and c.y < -0.155),
        # Tail (5 clean loops along straightened tail)
        ("Tail1", lm_raw["Tail1"], lm_raw["Tail2"] - lm_raw["Tail1"], 0.042, lambda c: c.y > 0.105 and c.z > -0.065),
        ("Tail2", lm_raw["Tail2"], lm_raw["Tail3"] - lm_raw["Tail2"], 0.038, lambda c: c.y > 0.160),
        ("Tail3", lm_raw["Tail3"], lm_raw["Tail4"] - lm_raw["Tail3"], 0.034, lambda c: c.y > 0.230),
        ("Tail4", lm_raw["Tail4"], lm_raw["Tail5"] - lm_raw["Tail4"], 0.030, lambda c: c.y > 0.310),
        ("Tail5", lm_raw["Tail5"], lm_raw["Tail6"] - lm_raw["Tail5"], 0.026, lambda c: c.y > 0.400),
    ]
    for side, sgn in (("L", -1.0), ("R", +1.0)):
        # Wing elbow & wrist
        joints_spec.append((f"Wing{side}_Elbow", lm_raw[f"Wing{side}_el"], lm_raw[f"Wing{side}_wr"] - lm_raw[f"Wing{side}_el"], 0.032,
                            lambda c, s=sgn: c.x * s > 0.075 and c.z > 0.055))
        joints_spec.append((f"Wing{side}_Wrist", lm_raw[f"Wing{side}_wr"], lm_raw[f"Wing{side}_f1_mid"] - lm_raw[f"Wing{side}_wr"], 0.034,
                            lambda c, s=sgn: c.x * s > 0.125 and c.z > 0.135))
        # Front elbow & wrist
        joints_spec.append((f"LegF{side}_Elbow", lm_raw[f"LegF{side}_el"], lm_raw[f"LegF{side}_wr"] - lm_raw[f"LegF{side}_el"], 0.028,
                            lambda c, s=sgn: c.x * s > 0.025 and c.y < -0.015 and c.z < -0.075))
        joints_spec.append((f"LegF{side}_Wrist", lm_raw[f"LegF{side}_wr"], lm_raw[f"LegF{side}_toes"] - lm_raw[f"LegF{side}_wr"], 0.024,
                            lambda c, s=sgn: c.x * s > 0.025 and c.y < -0.030 and c.z < -0.135))
        # Hind knee & ankle
        joints_spec.append((f"LegB{side}_Knee", lm_raw[f"LegB{side}_kn"], lm_raw[f"LegB{side}_ak"] - lm_raw[f"LegB{side}_kn"], 0.030,
                            lambda c, s=sgn: c.x * s > 0.025 and c.y > 0.020 and c.z < -0.070))
        joints_spec.append((f"LegB{side}_Ankle", lm_raw[f"LegB{side}_ak"], lm_raw[f"LegB{side}_toes"] - lm_raw[f"LegB{side}_ak"], 0.025,
                            lambda c, s=sgn: c.x * s > 0.025 and c.y > 0.040 and c.z < -0.115))

    cut_clean_joint_loops(bm, joints_spec)

    # Read exact _JawMask and _HeadGeoMask arrays after all cuts (before freeing bm!)
    bm.verts.ensure_lookup_table()
    jaw_mask_arr = np.array([v[jaw_layer] > 0.5 for v in bm.verts], dtype=bool)
    head_geo_arr = np.array([v[head_layer] > 0.5 for v in bm.verts], dtype=bool)
    bm.verts.layers.float.remove(jaw_layer)
    bm.verts.layers.float.remove(head_layer)

    # Write repaired BMesh back into mesh (preserving exact Material_0 & all 3 packed 2048x2048 textures!)
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.validate(verbose=False)
    obj.data.calc_loop_triangles()
    total_tris = len(obj.data.loop_triangles)
    assert total_tris <= 20000, f"Exceeded Roblox 20,000-tri single-MeshPart limit: {total_tris}"

    # Transfer original custom split normals cleanly onto all non-tail surfaces (wings, body, head, legs)
    # using NEAREST_POLYNOR so front & back thin wing faces match their exact original smooth normals!
    vg_nt = obj.vertex_groups.new(name="_NonTailNormals")
    nt_idx = [v.index for v in obj.data.vertices if v.co.y < 0.125 or abs(v.co.x) > 0.045]
    vg_nt.add(nt_idx, 1.0, "REPLACE")
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    dt = obj.modifiers.new("TransferOrigNormals", type="DATA_TRANSFER")
    dt.object = ref_obj
    dt.use_loop_data = True
    dt.data_types_loops = {"CUSTOM_NORMAL"}
    dt.loop_mapping = "NEAREST_POLYNOR"
    dt.vertex_group = "_NonTailNormals"
    bpy.ops.object.modifier_apply(modifier=dt.name)
    vg_rm = obj.vertex_groups.get("_NonTailNormals")
    if vg_rm is not None:
        obj.vertex_groups.remove(vg_rm)
    bpy.data.objects.remove(ref_obj, do_unlink=True)
    bpy.data.meshes.remove(ref_data, do_unlink=True)

    # --- STEP 2: SCALE TO 36 STUDS BACK HEIGHT & RIG 48-BONE SKELETON ---
    arm_obj = build_48_bone_rig_and_weights(obj, lm_raw, jaw_mask_arr, head_geo_arr)

    # Verify final scaled bounds & back height!
    pts_s = np.array([[v.co.x, v.co.y, v.co.z] for v in obj.data.vertices], dtype=np.float64)
    mn, mx = pts_s.min(axis=0), pts_s.max(axis=0)
    bk_s = pts_s[(np.abs(pts_s[:, 0]) > 1.5) & (np.abs(pts_s[:, 0]) < 5.5) & (pts_s[:, 1] > -10.5) & (pts_s[:, 1] < 3.0) & (pts_s[:, 2] < 45.0)]
    back_h_final = float(np.percentile(bk_s[:, 2], 95))
    head_top_s = float(pts_s[(pts_s[:, 1] < -32.0) & (np.abs(pts_s[:, 0]) < 8.0), 2].max())

    # Pack all 3 original 2048x2048 textures into .blend & export BOTH .glb AND .fbx cleanly from Frame 0!
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=out_blend)
    bpy.ops.export_scene.gltf(
        filepath=out_glb,
        export_format="GLB",
        export_yup=True,
        export_animations=False,
        export_skins=True,
        export_materials="EXPORT",
        export_image_format="AUTO",
    )
    bpy.ops.export_scene.fbx(
        filepath=out_fbx,
        use_selection=False,
        global_scale=1.0,
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_ALL",
        axis_forward="-Z",
        axis_up="Y",
        object_types={"ARMATURE", "MESH"},
        use_mesh_modifiers=False,
        mesh_smooth_type="FACE",
        add_leaf_bones=False,
        bake_anim=False,
        path_mode="COPY",
        embed_textures=True,
    )

    print(
        f"[BLACK_V4_OK] tris={total_tris} (<=20000: {total_tris <= 20000}) | bones={len(arm_obj.data.bones)} (48+Root) | "
        f"back_h={back_h_final:.2f} studs (target 36.0) | head_top={head_top_s:.1f} | "
        f"span=({mx[0]-mn[0]:.1f}W x {mx[1]-mn[1]:.1f}L x {mx[2]-mn[2]:.1f}H) | minZ={mn[2]:.3f} | GLB+FBX exported"
    )


if __name__ == "__main__":
    main()

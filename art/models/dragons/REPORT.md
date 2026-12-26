# Dragon Models Report (3D Artist)

## T-022: Red Dragon v2, Realistic & Epic — **Status: DONE**

- **Status:** `DONE` (stopped after Red as instructed; awaiting Art Director comparison & PASS before adapting the other five)
- **Branch:** `agent/artist-3d`
- **Reference studied:** `art/concepts/dragon_03_red_epic.png`
- **Tools used:** Blender 5.3.0 **headless CLI only** (did NOT touch Pedro's open Blender window; zero ForgeGUI, zero downloads, zero paid tools)
- **v1 preservation:** All `WB_Dragon_*` v1 files remain untouched.

### Final Asset Specs (`WB_DragonV2_Medium_Red`)
- **Files:**
  - `art/models/dragons/WB_DragonV2_Medium_Red.blend` (packed textures + rigged low-poly game mesh)
  - `art/models/dragons/WB_DragonV2_Medium_Red.glb` (glTF 2.0 binary, Y-up, clean export with 0 validation warnings, embedded PBR textures + Armature + 3 poses)
  - `art/models/dragons/build_red_v2.py` & `art/models/dragons/render_v2_compare.py`
  - `art/models/dragons/ASSET_CREDITS.md`
- **Triangle count:** **18,798 triangles** (`12,968` voxel-fused decimated organic body + `5,830` crisp silhouette features: 3 pairs of flame horns, 4-finger huge scalloped wings, claws, spurs, dorsal spikes, barbed tail tip, eyes) — under the **20,000** cap.
- **Standing dimensions:** `35.8W × 25.5L × 15.8H` studs (wingspan ~2× body length, grounded paws).
- **Baked textures (3 × 1024×1024 PNG, Cycles CPU 2-pass unified atlas, packed into `.blend` & embedded in `.glb`):**
  - `art/models/dragons/textures/WB_DragonV2_Medium_Red_albedo.png` (`1024×1024`, sRGB — Cycles AO crevices, BVH-snapped overlapping scale shadows, dark-to-orange flame horns, obsidian claws, velvety mahogany wing membranes)
  - `art/models/dragons/textures/WB_DragonV2_Medium_Red_normal.png` (`1024×1024`, Non-Color tangent-space — overlapping chevron chest/throat/shoulder/forearm/thigh/tail scales, horn ridges, membrane ripples)
  - `art/models/dragons/textures/WB_DragonV2_Medium_Red_roughness.png` (`1024×1024`, Non-Color — glossy obsidian claws/eyes/horns, satin scale armor, matte wing membranes)
- **Armature & bones (exact contract names):** `Root`, `Body`, `Neck`, `Head`, `Jaw`, `Tail1`, `Tail2`, `Tail3`, `WingL_Shoulder`, `WingL_Outer`, `WingR_Shoulder`, `WingR_Outer`, `LegFL`, `LegFR`, `LegBL`, `LegBR` with 3-pass edge-smoothed organic weights (closed joints) and 3 keyed poses:
  - Frame 1 = `Standing` (symmetrical heroic stance)
  - Frame 10 = `ConceptHero` (matching `dragon_03_red_epic.png` angle & stance)
  - Frame 20 = `Flying` (full soaring wingspan, tucked limbs, streaming tail)
- **Renders delivered (`art/models/dragons/renders/`):**
  - Side-by-side comparison progression across **4 rounds**:
    - `WB_DragonV2_Red_round1_compare.png` (commit `f03e7e6`)
    - `WB_DragonV2_Red_round2_compare.png` (commit `2f9174a`)
    - `WB_DragonV2_Red_round3_compare.png` (commit `1a36ca1`)
    - `WB_DragonV2_Red_round4_compare.png` (final master pass!)
  - Turnaround & phone-readability renders:
    - `WB_DragonV2_Medium_Red_front.png` (`1024×768`)
    - `WB_DragonV2_Medium_Red_side.png` (`1024×768`)
    - `WB_DragonV2_Medium_Red_flying.png` (`1024×768`)
    - `WB_DragonV2_Medium_Red_silhouette.png` (`128×96`, solid black 100px readability check)

### Iterative Side-by-Side Comparison Log (4 Rounds)
1. **Round 1 (`f03e7e6`):** Continuous voxel-remeshed organic muscular body (`101k` HP -> `18.8k` LP) + initial overlapping scales + single-pass Cycles bake.
   - *Biggest gaps spotted:* Camera azimuth mirrored (dragon faced right instead of left); `join()` before slot assignment wiped horn/claw/membrane material indices so everything baked brick-red; overall value too pale/salmon; horns too thin & vertical; wings too low & narrow; tail curled downward (`-X` sign error).
2. **Round 2 (`2f9174a`):** Flipped concept camera to `+44°` (facing left), calibrated deeper crimson-oxblood linear RGB + painted `ScaleRim` crevices, built thicker muscular legs/deeper lion chest/slimmer waist, raised towering lofty wing wrist (`Z=12.85`) and ~2× body wingspan, built 3 pairs of thicker S-curved horns, flipped tail curl to `+X` upward.
   - *Biggest gaps spotted:* Selected-to-Active `cage_extrusion=0.55` shot through thin double-sided wing membranes leaving grey/black missed-ray patches on undersides and missed thin horns/claws; non-snapped scale plates partially clipped body surface; far wing (`WingL`) folded behind neck instead of framing upper-left; Finger 4 dropped in front of the tail curl; glTF mesh validation warning.
3. **Round 3 (`1a36ca1`):** Switched to **two-pass unified Cycles bake** (Pass 1 S2A for solid `Body_High+Scales` -> `Body_Low`; Pass 2 direct bake for `Features_Low` onto the same 1024px UV atlas), added **BVHTree surface snapping** for every overlapping throat/chest/shoulder/forearm/thigh/shin/tail scale plate, lifted Finger 3/4 to open an unobstructed window for the tail, posed far wing outward-left, added mesh validation (0 glTF warnings).
   - *Biggest gaps spotted:* `ensure_placeholder_slots` called `materials.clear()` on `feat_low`, resetting Pass 2 face slots to 0 (horns/claws stayed red, eyes unlit); thin wing-shell AO caused a few dark diamond self-occlusion patches on wing undersides; vertical horn segments twisted slightly at tangent-up singularity; camera framing slightly wide.
4. **Round 4 (final commit):** Fixed in-place material slot assignment (preserving all 5 slots cleanly -> **true dark-charcoal-to-glowing-orange flame horns, glossy obsidian claws/spurs/tail barbs, blazing molten-orange eyes**), closed all 4 thin wing-membrane rim edges for watertight outward normals & removed thin-shell AO self-intersection (eliminating dark wing patches), fixed horn `up_hint=(0,1,0)` (silky twist-free S-curves), refined Frame 10 far-wing arch, tail visibility, and `+50°` framing.

### What Still Differs From `art/concepts/dragon_03_red_epic.png`
1. **Tail curl tightness on Frame 10:** The concept's tail loops nearly 220° into a tight scorpion-like C-hook pointing back toward the haunches; our Frame 10 pose sweeps into a slightly more open upward curve to preserve smooth skinning across the 3 contract tail bones (`Tail1..3`) without mesh pinching.
2. **Far wing (`WingL`) silhouette height on Frame 10:** Our far wing arches slightly taller and straighter up-left than the concept's lower curved down-arc behind the head, which also zooms the auto-framed camera slightly further back than the concept's tighter crop.
3. **Painted ink linework vs baked 1024px UV texel density:** The concept has hand-painted dark ink outlines around every lateral shoulder plate and fine facial scales; our 1024×1024 smart-projected atlas shares texels across a 35.8-stud wingspan + full body, so chest/throat/tail plates read crisply while lateral shoulder/arm seams show a few minor dark cage-graze flecks up close and smaller snout scales are subtler.
4. **Saddle lip prominence & wingtip membrane smoothness:** The sculpted smooth concave saddle behind the neck sits cleanly between the wing shoulders, though its front pommel/cantle lip is slightly subtler than the concept's raised ridge; a few grazing-light facets remain visible near the far wingtip scallop seam.
5. **Eye pupil detail:** Eyes are clean emissive molten-orange spheres recessed under the furrowed brow rather than painted dark slit irises (minimal difference at gameplay camera distance).

### What Was Tested vs Not Tested
- **Tested:**
  - Headless Blender 5.3.0 build, Voxel Remesh (`121k` HP), BVH scale snapping, Decimate (`18,798` tris `<= 20,000`), Smart UV unwrap, 2-pass `1024×1024` Cycles CPU baking (`albedo`, `normal`, `roughness`), Armature binding (`16` exact contract bones), packed `.blend` save, and clean `.glb` export (0 validation warnings, 2 primitives: baked PBR body + emissive eyes).
  - Visual side-by-side inspection of all 4 rounds + final `front`, `side`, `flying`, and `128×96` silhouette EEVEE renders.
- **Not tested:**
  - Not imported into Roblox Studio (no Studio turn; awaiting Art Director PASS first).
  - Not animated or playtested with `DragonService` / `FlightController` / `DragonRig.luau` or checked on Roblox phone Device Simulator.
  - Only **Red** was built in v2; the other five dragons wait for Art Director PASS.

---

## Earlier Night Summary (T-011 & T-012 v1)
- **T-011 (WorldService + ConfigWorld + `src/Server/World/`):** Built (`a9e3db8`), Engineer review fixes (`22c6ba3`), passed review and merged by Producer.
- **T-012 (v1 chunky dragons, 6 variants):** Built (`0ba71b4`), kept intact in `art/models/dragons/WB_Dragon_*`.

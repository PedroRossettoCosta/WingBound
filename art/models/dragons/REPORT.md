# Dragon Models Report (3D Artist)

## T-094 Black V4 (Repair + 48-Bone Skeleton, 36 Studs Back): FIXES COMMITTED

- **Status:** `FIXES COMMITTED` (blocking horn-to-neck weight fix + cheek/wing-root sliver removal applied strictly on local scratch copy of `C:/Users/USER/Documents/Roblox Games/WingBound-dev/dragon-models/black/black_v4_model.glb`; original untouched; verified live in-game by Producer).
- **Script:** `art/models/dragons/repair_and_rig_black_v4.py` & `art/models/dragons/render_black_v4_checks.py` (Blender 5.3.0 headless CLI only, no ForgeGUI, no Studio).
- **Outputs (`art/models/dragons/`):**
  - `WB_DragonV4_Black.blend` (Frame 0 bind pose + deform test poses on Frames `10, 20, 30, 40, 50, 60`)
  - `WB_DragonV4_Black.glb` (`17,461` tris `<= 20,000`, single MeshPart, `49` bones = `Root` + exact 48-bone contract, `max_inf = 4`, all 3 original `2048×2048` PBR textures preserved, `8,810,576 B`)
  - `WB_DragonV4_Black.fbx` (`17,461` tris, exact `49` bones with `add_leaf_bones=False`, `minZ = 0.00`, `maxZ = 71.43`, embedded `2048×2048` Albedo + Normal maps, `7,448,572 B`; glTF-packed Metallic/Roughness channel stays complete in `.glb`)
- **Scale & Bounds:**
  - Standing mid-back height: **`35.93` studs** (target **`36.0`** studs; feet grounded cleanly at `minZ = 0.00`).
  - Head top: `56.8` studs; Full bounds: `180.6W × 160.1L × 71.4H` studs (verified visually beside a `5.2`-stud Roblox player stand-in + `36`-stud ruler in `WB_DragonV4_Black_scale_player.png`).
- **Blocking Fix Pass (post-`b8155f0`, Lead Animator + Art Director):**
  1. **Horn-to-neck spikes eliminated (Lead Animator):** Added geodesic `_HeadGeoMask` flood-fill from skull crown stopping cleanly at the neck collar (`y > -0.192, z < 0.088` excluding lateral cheek frills), prevented `is_wing` from capturing back-swept horn tips (`y < -0.105`), and locked all horns & cheek frills 100% to `Head` post-smoothing. Verified on Frame 60 (`Neck -10°, Neck2 -12°, Neck3 -14°, Head -32°, Jaw +18°`): max edge stretch dropped from `56.97×` (`26.76` studs) to `3.09×` (`1.67` studs smooth throat skin) with zero spikes in `WB_DragonV4_Black_head_horn_fix.png`.
  2. **Cheek & wing-root slivers eliminated (Art Director):** Restricted jaw bisect/split strictly in front of closed outer mouth corners (`y < -0.229`, `159` split edges) with a `max_edge_len = 0.011` cap guard, plus sliver guards on hole fills (`0.028` / `0.016`). Head BEFORE vs AFTER is pixel-identical on the cheek (`WB_DragonV4_Black_before_after_details.png`) while Jaw opens cleanly `+28°` (`WB_DragonV4_Black_deform_sheet.png`).
- **Repairs Completed (`docs/art/black-v4-fixlist.md`, commit `72ca159`):**
  1. **Wing roots & holes:** Welded glTF UV-split coincident vertices (`dist = 1e-4`), removed `21` loose triangles and `48` occluded inside wing-root faces, filled open holes (`+124` tris with sliver guard, neighbor UVs & neighbor-aligned normals, `rem_boundary = 20` tiny unbridged notch edges kept open intentionally so zero slivers form), and restored exact original smooth custom split normals (`DATA_TRANSFER` `NEAREST_POLYNOR`).
  2. **Straightened tail:** Unbent all `1,028` geodesic tail vertices cleanly along `X = 0` (`y: +0.1169 -> +0.5717`, preserving horizontal arc length, vertical curve, dorsal spines, and barbed 5-prong tip without altering UVs or touching `LegBR`).
  3. **Separable jaw & leg separation:** Split front mouth slit (`159` edges, `166` cap tris, `461` lower-jaw verts) so `Jaw` rotates `+28°` open cleanly; verified `0` edges bridge legs to belly or across `X = 0`.
  4. **Clean joint loops:** Cut `20` localized circumferential bisect loops at Neck (`Neck..Neck3`), Tail (`Tail1..Tail5`), Wing Elbows & Wrists, Front Elbows & Wrists, and Hind Knees & Ankles (`+1,378` tris, total `17,461 <= 20,000`).
- **Skeleton & Skinning Verification:**
  - Exact **49 bones** (`Root` + all 48 contract names from `docs/dragon-v3-plan.md`), verified by round-trip re-import on both `.glb` and `.fbx`.
  - Neck-base saddle zone weighted `100%` to `Chest` (`saddle_on_chest = 1.0000`).
  - `haunch_on_wing = 0.0000` (zero wing weights on haunches or legs); `root_w = 0.0000`; `max_inf = 4` (`<= 4`).
- **Review Pictures (`art/models/dragons/renders/`):**
  - Before/After side-by-side: `WB_DragonV4_Black_before_after_front.png`, `WB_DragonV4_Black_before_after_side.png`, `WB_DragonV4_Black_before_after_top.png`, `WB_DragonV4_Black_before_after_details.png` (Head, Wing Root, Legs)
  - Dedicated Head Cheek & Head-Raised Horn Fix Check: `WB_DragonV4_Black_head_horn_fix.png`
  - Scale check beside `5.2`-stud player: `WB_DragonV4_Black_scale_player.png`
  - 6-panel Deform Test Sheet: `WB_DragonV4_Black_deform_sheet.png`
- **Honest Notes & Not Tested:**
  - **Minor honest notes:** (1) Right behind `LegBR`'s upper hip in `before_after_top.png`, a small triangular silhouette transition ridge remains where the tail unbent off the croup. (2) `.fbx` embeds 2 of the 3 `2048×2048` PBR maps (Albedo + Normal); `.glb` preserves all 3 `2048×2048` maps.
  - **Not tested directly by 3D Artist:** Studio import / live Roblox runtime (Producer confirmed the 12:56 export is good and in the game).

---

## T-083 Red V3 (48-bone skeleton + 10 look-sheet upgrades): READY FOR REVIEW

- **Status:** `READY FOR REVIEW` (Red V3 built from scratch via `art/models/dragons/build_dragon_v3.py`, 4 iterative visual rounds rendered & inspected via `art/models/dragons/render_v3_checks.py`; V1 and V2 dragon files left 100% untouched; ready for Art Director review before building the remaining five V3 dragons).
- **Branch:** `agent/artist-3d` (rebased/fast-forwarded on `origin/feat/demo2`; separate prior T-078 follow-up commit `04f8d4c` already pushed).
- **Tools & guardrails:** Blender 5.3.0 **headless CLI only** (`--background --factory-startup`; Pedro's open Blender window untouched; zero ForgeGUI, zero downloads, zero paid tools, zero Studio).
- **Verified Roblox current 3D importer limits (`create.roblox.com`):**
  - Max triangles per MeshPart: **20,000** -> `WB_DragonV3_Medium_Red.glb` has **19,158** tris (`<= 20,000`).
  - Max bone influences per vertex: **4** -> strictly capped & renormalized (`max_inf = 4`).
  - Texture resolution: up to `4096×4096` supported -> **6 × `1024×1024` PNG** baked PBR maps (mobile-first budget: Body `albedo`/`normal`/`roughness` + Wings `albedo`/`normal`/`roughness`).

### Rig & Skeleton Contract (`docs/dragon-v3-plan.md` + Lead Animator Pivots)
- **Bones:** Exact **49 bones** (`Root` + exact **48-bone contract**: `Body`, `Chest`, `Hips`, `Neck..Neck3`, `Head`, `Jaw`, `Tail1..Tail6`, `Wing{L,R}_Shoulder/Forearm/Outer/Finger1..4/Finger1..4_Tip`, `LegF{L,R}/_Shin/_Foot`, `LegB{L,R}/_Shin/_Foot`).
- **Lead Animator exact rest pivots (Blender = game studs / `0.6264`, matching `dragon_standin.py`):**
  - `Body`: `(0.00, 2.35, 5.05)` -> game `(0.00, 3.16, 1.47)`
  - `Chest`: `(0.00, -0.48, 5.43)` -> game `(0.00, 3.40, -0.30)`
  - `Hips`: `(0.00, 1.12, 5.27)` -> game `(0.00, 3.30, 0.70)`
  - Elbows & knees slightly bent at rest; feet grounded cleanly at `minZ = 0.00`; `.glb` exported from clean unposed Frame 0 (`export_animations = False`).
- **Hard skinning invariants verified programmatically & visually:**
  - `haunch_on_wing = 0.0000` (ZERO haunch vertices weighted to ANY wing bone; verified in Folded Haunch Close-Up).
  - `saddle_err = 0.0000` (Saddle 100% weighted to `Body`; verified unstretched in S-Bend & Deep Crouch).
  - Inner wing membrane top edge (`bi = 3`) follows the muscular wing arm (`wrist -> elbow -> root`) and stays welded cleanly across all flight & fold poses (no floating membrane triangles or elbow clipping).

### All 10 Art Director Look-Sheet Checks (`docs/art/dragon-v3-look.md`, commit `c2c9f45`)
1. **Wing arm:** `upper_wing_arm = 1.79` (**`1.10×`** front lower-leg width `1.63`, `>= 1.0×`), `mid_forearm = 1.56` (**`0.96×`**, `>= 0.7×`), clear elbow bend, flat wrist knuckle (NO round ball), ONE hooked dark thumb claw, 4 tapering fingers ending in sharp dark claws.
2. **Chest & shoulders:** Deep forward-projecting keel chest (**`5.29` studs = `1.49×` V2's `3.56`**, `>= 1.40×`, without shifting feet `minZ = 0.00` or saddle height) + muscular deltoid/pectoral shoulder mass flowing seamlessly into wing root.
3. **Wing membrane:** Under Standard view transform & V2 studio lighting (`az=54°, el=5°`):
   - **Mid-wing rendered RGB:** **`(83.3, 34.9, 30.2)`** (target `~(85, 33, 28) ±15` -> within `2.2`!).
   - **Inner-wing near arm:** **`(90.3, 40.9, 35.1)`** (clearly lighter translucent warm glow).
   - **Trailing edge:** **`(78.3, 36.2, 30.8)`** (darker crimson rim), branching veins & curved tension creases visible at full size, deep pointed scallops (`sag = 0.27`, `>= 0.20`) ending in dark claws.
4. **Face:** Heavy frowning overhanging brow crest shading a slanted fiery amber-orange eye with dark vertical slit pupil (reads clearly in quarter-size preview), shorter deeper snout with nostril bumps, strong jaw, 4 curved cheek/jaw spikes per side + chin spike.
5. **Horns:** Two thick smooth-shaded ridged S-curved flame horn pairs (upper back-and-up, lower out-and-forward at tip), dark charcoal base -> fiery orange-red tips; **front spread = `5.25` (`1.73×` head width `3.03`, `>= 1.6×`)**, **upper base diameter = `0.88` (`0.37×` head height `2.36`, `>= 0.25×`)**.
6. **Neck & breast plates:** Tapered forward-swept S-curve neck (**base `5.58` / top `1.81` = `3.09×`**, `>= 1.6×`), **12** broad overlapping warmer lighter crimson-terracotta breast plates (`>= 10`, `>= 0.6×` width) from throat to belly, smooth curved side profile (NO sawtooth outline).
7. **Scales & saddle:** 3 distinct raised scale sizes — BIG curved armor plates on shoulders & hips (`0.94×1.14`, clearly readable at quarter size), MIDDLE diamond shields on flanks/neck/tail (`0.56×0.70`), SMALL fine scales on face & lower legs (`0.34×0.42`); low smooth saddle with NO sharp peak, 100% on `Body`.
8. **Two-tone colours:**
   - **Flank rendered RGB:** **`(49.7, 22.9, 22.6)`** (target `~(55, 15, 13) ±15`, darker back/flanks/leg-backs).
   - **Chest plates rendered RGB:** **`(122.9, 47.5, 42.0)`** on the brightest front keel highlight (`~105–112` across the central breast column vs target `~(105, 45, 39) ±15`), near-black claws, dark horn bases.
9. **Tail:** Thick root (**`2.97 / 3.41 = 0.87×`** hind thigh depth, `>= 0.50×`), 18 chunky beveled dorsal armor back plates shrinking smoothly toward tip, overlapping warmer ventral belly plates along tail underside, sleek 5-prong barbed flame-blade tip (**`2.78 / 0.79 = 3.53×`** pre-blade tail width, `>= 2.0×`).
10. **Legs & feet:** Stockier muscular legs showing clear thigh, knee, and hock in side view, slightly bent elbows & knees at rest, curved fin spike on every elbow and hock, broad splayed toes (`1.28–1.40`), shorter thick near-black claws (`0.66`, `<= 0.52×` toe length, `<= 0.6×`).

### Deliverables & Review Pictures (`art/models/dragons/`)
- **Assets:** `WB_DragonV3_Medium_Red.blend` (bind pose on Frame 0 + deform test poses on Frames `1, 10, 20, 30, 40, 50, 60`), `WB_DragonV3_Medium_Red.glb` (`19,158` tris, `49` bones, `40.0W × 27.6L × 15.7H`, `minZ = 0.00`), and 6 × `1024×1024` PBR PNGs in `textures/`.
- **Renders (`art/models/dragons/renders/`):**
  - `WB_DragonV3_Medium_Red_hero.png` & `WB_DragonV3_Medium_Red_compare.png` (side-by-side next to `art/concepts/dragon_03_red_epic.png`)
  - `WB_DragonV3_Medium_Red_side.png` & `WB_DragonV3_Medium_Red_front.png`
  - `WB_DragonV3_Medium_Red_closeups.png` (2×2 sheet: Head 3/4, Chest+Shoulder+Wing Arm, Wing Skin+Veins, Quarter-Size Readability Preview)
  - `WB_DragonV3_Medium_Red_deform_sheet.png` (3×2 sheet: Fr20 Wings Up, Fr30 Wings Down, Fr40 Wings Folded, Fr40 Folded Haunch/Arm Close-Up, Fr50 Neck/Trunk/Tail S-Bend + Rigid Saddle, Fr60 Deep Crouch Knees/Elbows)

### Honest Visual Notes & What Was NOT Tested
- **Honest observations of remaining minor flaws:**
  1. **Lower keel breastplate turn-under:** At close-up zoom (`_closeups.png` top-right & `_front.png`), the lowest chest plate (#8–#9) turning underneath the convex sternum still shows a small tight dark crease/seam at the bottom curve.
  2. **Shoulder big-plate transition & UV density:** Body UV fill is `42.6%` (`27.2 px/stud`, `0` failed unwrap islands) — crisp at game & hero distances, slightly softer at extreme close-up, and a faint transition border is visible where the big curved shoulder plates meet the middle flank scales.
  3. **Hero framing vs concept:** Because V3's wide arched wings fill the 16:9 width, the dragon's standing body in `_compare.png` renders slightly smaller in vertical pixel height than the concept art on the left.
  4. **Flank G/B floor:** Lit flank sampled `(49.7, 22.9, 22.6)` (`G/B` ~8–9 points warmer/greyer than `15, 13` from studio fill & Fresnel reflection, still within `±15`), and the brightest front keel highlight on the chest reached `R = 122.9` (`+17.9` above `105` right on the specular apex, `~105–112` over the rest of the breast column).
- **Not tested:**
  - **Not imported into Roblox Studio** (no Studio turn).
  - **Not tested in-engine** under live Roblox lighting/skyboxes, with T-084 `DragonFlight`/`DragonGround` runtime animations, rider saddle fit, or on a phone screen.

---

## Review 3 & 4 final fixes (Navy, Black, Brown): DONE

- **Status:** `DONE` (applied all four non-blocking fixes from `docs/T-030-review-3.md` and `docs/T-030-review-4.md` in `art/models/dragons/build_dragon_v2.py` and re-exported **Navy, Black, and Brown** under the exact same filenames, keeping 17 bones, scale, pivot `minZ = 0.00`, and `<= 20,000` tris; **Red, Green, and White 100% untouched**).
- **Exact changes & visual checks (`r4_fix` compare, side, silhouette, and refreshed `WB_DragonV2_s7_silhouettes_6.png`):**
  1. **Navy horns:** Base diameter `0.6` (`r_start = 0.30`) tapering evenly (`power = 1.0`) to `0.08` (`r_end = 0.04`), raised to `20°` up, length `4.2` (`19,246` tris, `17` bones, `24.9W × 19.4L × 14.5H`, `minZ = -0.00`, `34.5 px/stud`). Checked by eye: reads as two solid blade horns even at small thumbnail scale.
  2. **Navy & Black saddle:** Seat `#4A2E22`, lip `#5E3D2D` (`Black`: `19,246` tris, `17` bones, `41.5W × 26.1L × 24.9H`, `minZ = 0.00`, `31.8 px/stud`). Checked by eye: renders rich dark brown leather (no terracotta orange) and stays cleanly readable against both dark navy and obsidian scales.
  3. **Brown ram horn:** Raised 2nd point `z: 0.34 -> 0.70` and 3rd point `z: -0.18 -> 0.20` (`19,244` tris, `17` bones, `27.9W × 18.2L × 16.4H`, `minZ = -0.00`, `31.4 px/stud`, `82.1%` muzzle depth). Checked by eye: the ram curl arches cleanly `>0.4` stud above the skull in `WB_DragonV2_Medium_Brown_side.png` and `WB_DragonV2_s7_silhouettes_6.png`, still ending behind the jaw hinge.
  4. **Brown wing `f2` tip:** Raised from `(6.8, 12.2)` to `(7.0, 13.2)` with `f2_mid` automatically shifted by half (`+0.10 Y, +0.50 Z`). Checked by eye: forms a broad flat top edge from `f1` to `f2` in side view and the 6-dragon silhouette sheet.
- **Not tested:** Studio import, live Roblox lighting/skyboxes, runtime animation, and rider seat fit.

---

## S7 dragons (Navy, White, Black): DONE

- **Status:** `DONE` (Demo 2 Swarm task S7: built Dark Navy Blue, White with Blue Eyes, and Black v2 dragons from `art/concepts/dragon_04_dark_navy_blue_epic.png`, `dragon_05_white_blue_eyes_epic.png`, `dragon_06_black_epic.png`, and the Art Director specs in `docs/T-030-review-1.md` + `docs/T-030-review-2.md`; committed and pushed in small steps on `agent/artist-3d`; Red, Green, and Brown files and all 17 bone names left 100% untouched).
- **Branch:** `agent/artist-3d` (merged with `origin/feat/demo2` at `406d4fe`; pushed only `agent/artist-3d`, never `main`).
- **Tools & guardrails:** Blender 5.3.0 **headless CLI only** (Pedro's open Blender window untouched; zero ForgeGUI, zero Studio, zero downloads, zero paid tools; all Red, Green, Brown, and v1 `WB_Dragon_*` assets verified untouched via `git diff 406d4fe`).

### S7 Asset & Technical Verification Summary
| Asset | Working Name | Size Tier | Triangles (`<=20,000`) | Bones (17-bone contract) | Standing Bounds (studs) | `minZ` | Body UV Density | Baked Maps (`1024×1024`) | glTF |
| --- | --- | --- | ---: | ---: | --- | ---: | ---: | --- | --- |
| `WB_DragonV2_Small_DarkNavyBlue` | Stormwing v2 | Small (`0.90x`) | **19,246** | 17 | `24.9W × 19.4L × 14.5H` | `-0.00` | **34.7 px/stud** (`53.5%`, `98` low-px) | 5 PNGs (Body `alb/nrm/rgh`, Wings `alb/rgh`) | 3 prims, 0 warn |
| `WB_DragonV2_Large_WhiteBlueEyes` | Frostspire v2 | Large (`1.30x`) | **19,243** | 17 | `41.7W × 23.2L × 27.2H` | `0.00` | **32.7 px/stud** (`53.6%`, `55` low-px) | 5 PNGs (Body `alb/nrm/rgh`, Wings `alb/rgh`) | 3 prims, 0 warn |
| `WB_DragonV2_Large_Black` | Nightwarden v2 | Large (`1.35x`) | **19,246** | 17 | `41.5W × 26.1L × 24.9H` | `0.00` | **31.8 px/stud** (`54.6%`, `34` low-px) | 5 PNGs (Body `alb/nrm/rgh`, Wings `alb/rgh`) | 3 prims, 0 warn |

*(Approved Red `19,246`, Green `19,246`, and Brown `19,244` remain completely untouched from `06bb65b`.)*

### What Was Checked By Eye (Renders in `art/models/dragons/renders/`)
1. **Dark Navy Blue (`s7_r2` compare, side, silhouette, front wings, front breast):**
   - Sleekest build (`slim_body 0.85`, `slim_limbs 0.88`, head `0.6` forward), straight `4.2`-stud steel needle horns at `5°` up + flared cheek fins, long low horizontal blade wings (`span 1.12, height 0.68, sag 0.25`) with crisp deep bays and spotless front/back matte slate-navy leather, deep navy scales `#273A58`/`#4A6998`, pale silver-ice chest V-column & tail underside stripe, electric cyan eyes `#38E4FF`, warm brown leather saddle `#643E2D`/`#7B4F3B` (`>60%` lighter contrast, matching concept).
   - **Polish applied in `r2`:** Reworked initial paddle-like `spined_vertical_fin` into a swept curved vertical rudder sail (`2.0` tall) with 4 curved fin-ray spines matching `dragon_04_dark_navy_blue_epic.png`, and widened cheek-fin flare.
   - **Honest differences:** Concept horns angle steeper (`~35°`), whereas we kept the Art Director's `5°`-up straight needle spec so Navy's horn silhouette separates unmistakably from all five other dragons; in strict side silhouette, the upper tip of the tail rudder fin sits right near the lower inner wing margin (cleanly distinct in `side.png` and `compare.png`).
2. **White with Blue Eyes (`s7_r2` compare, side, silhouette, front wings, front breast):**
   - Towering regal build (`1.30x`, neck/head `+1.2` higher), tall vertical cathedral-sail wings (`span 1.05, height 1.20, sag 0.22`, `27.2H`), dorsal frost crystals (`0.9` tall, strictly clear of saddle), luminous pearl-white scales (`#D2E0EC`/`#EBF3FA`) with cool frost-blue shadow crevices (`cool_white_ao` floor `0.48`, zero muddy grey) and clearly blue frost-leather wing membranes (`#8EC0E3`) for sky readability, sapphire blue eyes `#1274FF`, warm brown leather saddle `#643E2D`/`#7B4F3B` (`>70%` darker contrast, matching concept).
   - **Polish applied in `r2`:** Widened the `3.8`-stud ivory-to-glacier-blue antler crown into a regal lyre splay with two clearly separated curved tines (`1.4` and `1.0`), thickened the `2.2`-stud `40°` crystal-fork tail prongs and dropped standing `Tail1` to `-16°` so the fork clears the lower wing edge completely in both `side.png` and `silhouette.png`, and deepened cool frost crevices slightly for brow crispness.
   - **Honest differences:** Under direct overhead front key light (`front_wings.png`), the crown of the snout still catches a bright highlight (`~#F4F8FC`); the hip crease shadow is faintly visible in `side.png` (same continuous-body topology as Red/Green/Brown).
3. **Black (`s7_r2` compare, side, silhouette, front wings, front breast):**
   - Largest heavy apex war-dragon (`1.35x`, `slim_body 1.18`, `slim_limbs 1.15`, head `-1.2` lower, boxy heavy skull `[HEAD_CHECK] = 80.0%` muzzle depth + jaw/chin spikes), wide curved bull horns (`2.2` out sideways then forward & up, base `1.2`) + brow spikes (`0.8`), back spikes (`0.7`, clear of saddle), ragged deep-bay wings (`sag 0.30`) with curved `1.6`-stud wrist war-claws and spotless front/back smoky charcoal-umber membranes (`#523D37`), lifted obsidian charcoal scales (`#2A2C34`/`#505462` — crisp individual scale bevels, never unreadable black mush), muted slate-plum chest V-column (`#594E5F`), glowing amber eyes `#FF9E14`, warm brown leather saddle (`#643E2D`/`#7B4F3B`, `>100%` lighter contrast, matching concept and Review 2's `>=30%` rule; noted that Review 1's `#3A2A24` would have blended into Black's charcoal body).
   - **Polish applied in `r2`:** Fixed a hollow air gap spotted in `r1` between the `twin_bone_flange` lobes and the tail spine so the weathered organic bone flanges (`1.8 × 1.2 × 0.35`, non-metallic `#7B695A`) fuse solidly into the tail spine, dropped standing `Tail1` to `-22°` so the tail tip clears Black's deep trailing wingtip cleanly in `side.png` and `silhouette.png`, thickened bull-horn mid-shafts, and deepened obsidian tone slightly.
   - **Honest differences:** In the 3/4 Hero angle (`compare.png`), the tail tip still peeks partly behind the right wing's trailing edge (100% clear in `side.png` and `silhouette.png`); brow spikes sit close to the heavy bull-horn bases and read subtly; Black's Body UV density is `31.8 px/stud` (`0.2` below `32` due to Black's largest `567.1` sq-stud torso area, with only `34` low-px faces); faint hip fold line in `side.png`.
4. **Full 6-Dragon Same-Scale Silhouette Sheet (`WB_DragonV2_s7_silhouettes_6.png`, `2176×1248`, `720×620` per dragon, 3×2 grid `Green | Navy | Brown` / `Red | White | Black`):**
   - Verified at exact shared orthographic scale (`ortho_w = 36.68`) and shared `z = 0` ground baseline: Small (`Green`, `Navy`) < Medium (`Brown`, `Red`) < Large (`White`, `Black`) scale progression reads immediately at a glance, every dragon has deep scalloped wing bays (`>=15%`), and any two of the six dragons separate unmistakably by wing + horn + neck outline alone even without their unique tail tips.

### What Was NOT Tested
- **Not imported into Roblox Studio** (no Studio turn / Demo 2 rule: do not touch Studio).
- **Not tested in-engine** under Roblox lighting/skyboxes (including White's visibility against live Roblox daytime skybox), runtime `Motor6D`/`SkinnedMesh` animation playback on the 17 bones, rider saddle seat alignment, or mobile/phone normal-map fallback in Roblox.

---

## PAUSE CHECKPOINT (2026-12-26 08:58)

- **Where I stopped:** Finished all four steps of `T-030 brown 2: READY FOR REVIEW` (`06bb65b` on `agent/artist-3d`, synced with `origin`). No background commands running; stopped cleanly before starting the final three dragons.
- **Completed & pushed (`v2` realistic dragons, `<= 20,000` tris, `17` bones, `5 × 1024×1024` baked maps each):**
  - `WB_DragonV2_Medium_Red` (`19,246` tris, `33.6 px/stud`) — PASSED & rebuilt with all Review 2 shared changes.
  - `WB_DragonV2_Small_Green` (`19,246` tris, `34.4 px/stud`) — PASSED & rebuilt with all Review 2 shared changes (including swallow-point wing `f1 = (4.2, 14.6)`).
  - `WB_DragonV2_Medium_Brown` (`19,244` tris, `31.4 px/stud`, `82.1%` boxy muzzle depth, jaw/chin spikes, backward ram horn, dark saddle `#3A2A24`/`#54403A`, broad squared fan wing, spotless front-wing UVs) — **READY FOR REVIEW** (`t030b2_r2` compare, side, front breast, front wings, breast close-up, and `2176×620` 720px-per-dragon same-scale 3-silhouette sheet).
- **What is left for T-030 (when resumed):**
  1. Wait for Art Director review/PASS on `T-030 brown 2` (`docs/T-030-review-2.md` follow-up) and fix anything requested.
  2. Build the remaining three dragons in `art/models/dragons/build_dragon_v2.py` using `art/concepts/dragon_04_dark_navy_blue_epic.png`, `dragon_05_white_blue_eyes_epic.png`, `dragon_06_black_epic.png` and the outline tables in `docs/T-030-review-1.md` + `docs/T-030-review-2.md`:
     - **Dark Navy Blue** (`WB_DragonV2_Small_DarkNavyBlue`, Small `0.90x`, `slim_body 0.85`, head `0.6` forward, long low blade wing `sag 0.25`, 2 straight needle horns `4.2` + cheek fins, single spined vertical tail fin `2.0` tall per Review 2).
     - **White with Blue Eyes** (`WB_DragonV2_Large_WhiteBlueEyes`, Large `1.30x`, neck/head `1.2` higher, tall sail wing `sag 0.22`, antler crown horns `3.8` + dorsal crystals, crystal-forked tail tip).
     - **Black** (`WB_DragonV2_Large_Black`, Large `1.35x`, `slim_body 1.18`, `limbs 1.15`, head `1.2` lower, ragged deep-bay wing `sag 0.30` + wrist claws `1.6`, heavy bull horns + brow/back spikes, twin bone-flange tail tip).
  3. Render compare & side views for all three, a full 6-dragon same-scale silhouette sheet (`>= 700 px`/dragon), update `ASSET_CREDITS.md` and `REPORT.md`, and submit for final T-030 Art Director review.
  4. Studio import & animation testing (only when Producer grants Studio turn).

---

## T-030 brown 2: READY FOR REVIEW

- **Status:** `READY FOR REVIEW` (Step 1: shared script changes 1–4 from `docs/T-030-review-2.md` in `art/models/dragons/build_dragon_v2.py`; Step 2: rebuilt Brown, Red, and Green; Step 3: rendered compare & side for all three, Brown front breast, front wings, breast close-up, and a large `2176×620` (`720 px`/dragon) same-scale 3-silhouette sheet; Step 4: report updated; stopped here awaiting Art Director review — Navy, White, and Black NOT started)
- **Branch:** `agent/artist-3d`
- **Tools & guardrails:** Blender 5.3.0 **headless CLI only** (Pedro's open Blender window untouched; zero ForgeGUI, zero Studio, zero downloads, zero paid tools, no `maestri ask`; all v1 `WB_Dragon_*` files untouched).

### Status of T-030 Review 2 Changes (`t030b2_r2`)
1. **Wing outlines (explicit side-view `(y, z)` finger tips & `>=15%` bay scallops) — `fixed`:**
   - Replaced height/chord tip scaling with explicit final `(y, z)` tip positions in `DragonAnatomyV2` (each mid point moved by half its tip's delta; wrist, elbow, and span unchanged):
     - **Red (kept):** `(1.45, 13.85)`, `(5.20, 10.10)`, `(6.45, 8.20)`, `(6.15, 7.45)`, `sag = 0.18` (slanted triangle).
     - **Green (f1 swallow point):** `f1 = (4.20, 14.60)`, `f2..f4` preserved (`chord 0.90`), `sag = 0.25`.
     - **Brown (broad squared fan):** `(0.50, 13.40)`, `(6.80, 12.20)`, `(7.80, 9.20)`, `(7.20, 7.20)`, `sag = 0.22`.
   - Verified in the large `2176×620` (`720 px` per dragon) same-scale silhouette sheet (`WB_DragonV2_t030_silhouettes_3.png`): every bay between two claws dips cleanly `>= 15%` of claw-to-claw distance, and the three wing outlines alone read unmistakably apart.
2. **Brown head (boxy muzzle, jaw/chin spikes, backward ram horn) — `fixed`:**
   - Muzzle (`y <= -1.18` on upper & jaw rings): `rx × 1.25`, `rz × 1.35`; brow rings `rz × 1.30`; nostrils shifted `+0.14` up (with nostril no-scale clear zone moved `+0.14` to match). Automated `[HEAD_CHECK]` verified muzzle depth at `y = -1.76` is **`82.1%`** of eye depth (`1.62 / 1.98`, passing `>= 72%`).
   - Added 3 jaw spikes per side (base radius `0.16`, pointing `(±0.3, 0.7, -0.65)`, lengths `0.85`, `0.65`, `0.45`) plus chin spike at `(0, -1.90, -0.50)` length `0.45`, and extended `is_head` skinning cleanly down to `A.p_head.z - 1.65`.
   - Replaced ram horn curve with exact 5-point path ending at `(±1.20, 0.70, -1.15)` behind the jaw hinge (deleted the forward tusk point) and set `horn_tip` to `#6E5440`. Verified in `WB_DragonV2_Medium_Brown_side.png`: zero horn reaches forward of the jaw hinge.
3. **Chest column (real overlap, shaded plates, no painted teeth — all dragons) — `fixed`:**
   - Set real shingled overlap (`proud_bot = 0.22`, `proud_mid = 0.11`, `proud_top = 0.01`, plus centre keel `+0.08` at `u = 0` tapering to `0` by `|u| = 0.30`; gently scaled `0.58 -> 1.00` over the top 4 narrow throat plates `u_ch < 0.40` so the throat profile stays sleek in side view while keeping exact `0.22 + 0.08` across the breast).
   - Shaded each plate per vertex row from `72%` brightness at top -> `88%` mid -> `100%` bottom; removed the painted groove line completely, keeping groove colour on the recessed 3D lip/underside faces only.
   - Updated Brown chest colour to `#9C7650`. Verified in `WB_DragonV2_Medium_Brown_t030b2_r2_front_breast.png` and all 3 compare renders: each plate casts a clean real shadow onto the next with zero sawtooth, and Red's chest plates read clearly again.
4. **Brown saddle & front-wing texture fault — `fixed`:**
   - Updated Brown saddle to `#3A2A24` seat / `#54403A` lip (`>45%` darker than Brown's `#6E4229` body; clearly legible in both compare and side renders).
   - **Root cause found & fixed for the dark-blue/tan square wing fault in `front_breast.png`:** `render_silhouette()` in `render_v2_compare.py` had called `m.data.materials.clear()`, which reset every polygon's `material_index` to `0` (`Mat_DragonV2_Body`), causing the wings on subsequent renders (`front_breast`, `front_wings`) to shade with the body texture/roughness/normal map! Fixed `render_silhouette()` to swap material slots **in place** (preserving all `material_index` assignments). In addition, replaced `smart_project` on `wings_only_obj` in `build_dragon_v2.py` with clean perimeter seams + `ANGLE_BASED` unwrap so wing membranes bake as 4 flat, spotless fan islands with zero edge-on ribbons.
   - Verified both wings directly from the front in `WB_DragonV2_Medium_Brown_t030b2_r2_front_wings.png` and `WB_DragonV2_Medium_Brown_t030b2_r2_front_breast.png`: 100% clean matte bronze-tan leather with zero texture glitches.

### Asset & Render Summary (`t030b2_r2`)
| Asset | Working Name | Triangles (`<=20,000`) | Bones | Standing Bounds (studs) | `minZ` | Body UV Density | Baked Maps (`1024×1024`) | glTF |
| --- | --- | ---: | ---: | --- | ---: | ---: | --- | --- |
| `WB_DragonV2_Medium_Red` | Ember Crest v2 | **19,246** | 17 | `31.4W × 18.8L × 17.6H` | `0.00` | **33.6 px/stud** (`54.8%`) | 5 PNGs (Body `alb/nrm/rgh`, Wings `alb/rgh`) | 3 prims, 0 warn |
| `WB_DragonV2_Small_Green` | Verdant Glider v2 | **19,246** | 17 | `23.7W × 15.3L × 14.6H` | `0.00` | **34.4 px/stud** (`54.3%`) | 5 PNGs (Body `alb/nrm/rgh`, Wings `alb/rgh`) | 3 prims, 0 warn |
| `WB_DragonV2_Medium_Brown` | Canyon Ridgeback v2 | **19,244** | 17 | `27.9W × 18.2L × 16.4H` | `0.00` | **31.4 px/stud** (`51.8%`) | 5 PNGs (Body `alb/nrm/rgh`, Wings `alb/rgh`) | 3 prims, 0 warn |

- **Renders for review (`art/models/dragons/renders/`):**
  - **Brown:** `WB_DragonV2_Medium_Brown_t030b2_r2_compare.png` (`_hero.png`), `WB_DragonV2_Medium_Brown_side.png`, `WB_DragonV2_Medium_Brown_t030b2_r2_front_breast.png`, `WB_DragonV2_Medium_Brown_t030b2_r2_front_wings.png`, `WB_DragonV2_Medium_Brown_t030b2_r2_closeup_breast.png`
  - **Red:** `WB_DragonV2_Medium_Red_t030b2_r2_compare.png` (`_hero.png`), `WB_DragonV2_Medium_Red_side.png`
  - **Green:** `WB_DragonV2_Small_Green_t030b2_r2_compare.png` (`_hero.png`), `WB_DragonV2_Small_Green_side.png`
  - **Large same-scale 3-silhouette sheet (`2176×620`, `720 px` per dragon, `Red | Green | Brown`):** `WB_DragonV2_t030_silhouettes_3.png`

### Honest Notes & Items Not Finished
1. **Brown Body UV density (`31.4 px/stud`):** Still `0.6 px/stud` below `32` due to Brown's larger `548.9` sq-stud body area (`0` failed unwrap islands, only `59` low-px faces); scales read cleanly in the 768px close-ups.
2. **Side-view chest edge:** With the real `0.22` overlap + `+0.08` keel, the lower V-tips of the overlapping breast plates create visible stepped shingles along the lower chest edge in strict side silhouette (`WB_DragonV2_t030_silhouettes_3.png` & side views), softened on the upper throat via the gentle throat taper.
3. **Not finished (stopped for review):** **Dark Navy Blue, White, and Black** have NOT been started; waiting for Art Director review on Brown first. Not imported into Roblox Studio.

---

## T-030 brown: READY FOR REVIEW

- **Status:** `READY FOR REVIEW` (Step 1: shared script `art/models/dragons/build_dragon_v2.py` updated with all 5 items from `docs/T-030-review-1.md`; Step 2: Brown built from `art/concepts/dragon_02_brown_epic.png`; Step 3: Red and Green rebuilt with the shared script and verified against their approved look; Step 4: compare & side renders for all three, same-scale 3-silhouette sheet, and Brown breast close-up + front breast view; stopped here awaiting Art Director review before building Navy, White, and Black)
- **Branch:** `agent/artist-3d`
- **Tools & guardrails:** Blender 5.3.0 **headless CLI only** (Pedro's open Blender window untouched; zero ForgeGUI, zero Studio, zero downloads, zero paid tools, no `maestri ask`; all v1 `WB_Dragon_*` files untouched).

### Shared Script Changes (`docs/T-030-review-1.md` Items 1–5)
1. **Melted scales on breast and shoulder (`compute_whole_body_scale_maps`) — `fixed` (with minor honest close-up note):**
   - Replaced raw texel radial distance `r` with nominal radii interpolated along each independent polyline: breast/chest `2.2` plateau (extended smoothly forward to `y = -5.4` so front breast never clamps), shoulder/thigh `1.3 -> 0.65` lower leg, neck `0.9 -> 0.7`, wing arm `0.5`.
   - Zero `u`/`v` averaging between projections; each projection (`TORSO`, `NECK`, `LEGS`, `DORSAL`, `WING ARMS`) layers cleanly via whole-scale cell masks (`cell_mask_fn`) so transitions land on rounded-V scale edges.
   - **Honest close-up observation (`WB_DragonV2_Medium_Brown_t030b_r3_closeup_breast.png` & `_front_breast.png`):** Breast, chest, shoulder, flank, neck, and hind-thigh scales are crisp closed rounded Vs with no melted drips and no groove longer than ~1.5 scales. Up close, one slightly broader/irregular transitional scale is visible right where the front breast grid meets the large `0.80×1.00` shoulder plates, and a subtle vertical column-boundary seam (`|uc| = 2.85`) is faintly visible on the lower inner-front foreleg.
2. **Chest column (`build_sunk_chest_v_column`) — `fixed`:**
   - Wrapped width widened to **`1.0`** at jaw -> **`2.9`** at breast -> **`1.6`** between forelegs (scaled smoothly by `0.5 + 0.5 * slim_body`, `n_cols = 10`, smooth-shaded fronts with outer bevels tucked `-0.045` inside body to eliminate sawtooth edges).
   - Edge groove line thinned from `0.10` to **`0.06` stud** strictly on the **middle 80%** of each plate (`au <= 0.80`).
   - Verified in `WB_DragonV2_Medium_Brown_t030b_r3_front_breast.png`: covers ~`50%` of front breast width (inside `45%–55%`) with clean grooves and no black dashes.
3. **Saddle (`build_sculpted_smooth_saddle`) — `fixed`:**
   - Replaced fixed `z_seat = 6.72` with per-station downward BVH raycasts onto the final decimated body: seat = `hit + 0.30`, front & rear lips = `hit + 0.90`, lateral skirts snapped `0.08` stud proud of the flank.
   - Exact colors applied: leather `#643E2D` / lip `#7B4F3B` on Green & Brown; red `#5A1A1A` / lip `#7E2826` on Red.
   - Verified in side and hero views across all three dragons: seat and both lips show clearly. (Honest note: the front pommel peak still reads slightly more pointed in strict side view than the rounder pommel in `dragon_02_brown_epic.png`.)
4. **Per-variant outlines (`DragonAnatomyV2`, horns, wings, tail) — `fixed`:**
   - **Red (`1.00 / 1.00 / 1.00 / 0.18`):** Preserved approved soaring wings, 3-pair flame horns, and barbed spearhead.
   - **Green (`0.95 / 1.00 / 0.90 / 0.25`, `f1_tip +1.2` swallow point):** Deeply scalloped aerodynamic wings with pronounced swallow-tip finger 1, swept ridged tan-ivory horns, diamond-spade tail fin; kept its approved emerald/cream look.
   - **Brown (`0.90 / 0.82 / 1.20 / 0.10`, `slim_body = 1.12`, `slim_limbs = 1.08`, neck & head `0.9` lower):** Broad blunt compact wings, bulky earth-tank torso, thick coiled **ram horns** (base diameter `1.1`, curving back, down behind the cheek, and forward beside the jaw), and chunky faceted **rock-club tail tip** (`1.8` across, dipped cleanly into open air inside the tail curl).
   - Verified in same-scale 3-silhouette sheet (`WB_DragonV2_t030_silhouettes_3.png`): Red, Green, and Brown read clearly apart in scale, wing arch/scallop, neck posture, and horn silhouette even without the tail tips.
5. **Hip crease (`build_continuous_organic_body`) — `fixed`:**
   - Removed the extra T-022 Review 3 Item 5 filler ellipsoids (kept Review 3 Item 1 thigh filler) and applied a localized `SMOOTH` modifier (`factor = 0.8`, `20` passes) strictly to vertices within `1.0` stud of `h_hp + (sgn*0.15, 0.45, 0.40)` after voxel remesh.
   - Verified in side renders of Red, Green, and Brown: the hip crease is smooth across all three dragons (including Red).

### Asset & Render Summary (`t030b_r3`)
| Asset | Working Name | Triangles (`<=20,000`) | Bones | Standing Bounds (studs) | `minZ` | Body UV Density | Baked Maps (`1024×1024`) | glTF |
| --- | --- | ---: | ---: | --- | ---: | ---: | --- | --- |
| `WB_DragonV2_Medium_Red` | Ember Crest v2 | **19,446** | 17 | `31.4W × 18.8L × 17.6H` | `0.00` | **33.5 px/stud** (`54.3%`) | 5 PNGs (Body `alb/nrm/rgh`, Wings `alb/rgh`) | 3 prims, 0 warn |
| `WB_DragonV2_Small_Green` | Verdant Glider v2 | **19,444** | 17 | `26.0W × 15.2L × 14.2H` | `0.00` | **34.4 px/stud** (`53.8%`) | 5 PNGs (Body `alb/nrm/rgh`, Wings `alb/rgh`) | 3 prims, 0 warn |
| `WB_DragonV2_Medium_Brown` | Canyon Ridgeback v2 | **19,446** | 17 | `27.1W × 18.2L × 14.9H` | `0.00` | **31.4 px/stud** (`51.2%`) | 5 PNGs (Body `alb/nrm/rgh`, Wings `alb/rgh`) | 3 prims, 0 warn |

- **Renders for review (`art/models/dragons/renders/`):**
  - **Red:** `WB_DragonV2_Medium_Red_t030b_r3_compare.png` (`_hero.png`), `WB_DragonV2_Medium_Red_side.png`
  - **Green:** `WB_DragonV2_Small_Green_t030b_r3_compare.png` (`_hero.png`), `WB_DragonV2_Small_Green_side.png`
  - **Brown:** `WB_DragonV2_Medium_Brown_t030b_r3_compare.png` (`_hero.png`), `WB_DragonV2_Medium_Brown_side.png`, `WB_DragonV2_Medium_Brown_t030b_r3_closeup_breast.png`, `WB_DragonV2_Medium_Brown_t030b_r3_front_breast.png`
  - **Same-scale 3-silhouette sheet (`Red | Green | Brown`, shared orthographic scale & floor baseline):** `WB_DragonV2_t030_silhouettes_3.png` (individual `WB_DragonV2_*_silhouette.png` also refreshed)

### Honest Remaining Differences & Items Not Finished
1. **Brown Body UV density (`31.4 px/stud`):** Slightly (`0.6 px/stud`) below the `32 px/stud` target because Brown's wider `slim_body = 1.12` torso, `2.9` chest column, and `1.8` rock club increase total body area (`546.3` vs Red's `506.0` sq studs). Scales still read sharply in the 768px breast close-up; noted honestly.
2. **Brown vs `art/concepts/dragon_02_brown_epic.png`:** Followed Review 1 Item 4's explicit silhouette override (lower `-0.9` neck/head, compact blunt `0.90/0.82/1.20/0.10` wings, and full downward/forward `1.1`-base ram curls beside the jaw) so Brown separates unmistakably from Red and Green at 100 px, whereas the 1st-pass concept art had Red-like upward horns and taller wings (per `art/concepts/INDEX.md`).
3. **Not finished (intentionally stopped for review):** **Dark Navy Blue, White, and Black** have NOT been built yet; waiting for Art Director review on Brown and the shared script before starting the final three. Not imported into Roblox Studio or animated in-game.

---

## T-030 green: READY FOR REVIEW

- **Status:** `READY FOR REVIEW` (Step 1 shared build script with Review 3 items 3, 4, and 5 + Red rebuild; Step 2 Green built from `art/concepts/dragon_01_green_epic.png`; stopped after Red + Green awaiting Art Director review before building Brown, Dark Navy Blue, White, or Black; committed & pushed to `origin/agent/artist-3d`, never `main`)
- **Branch:** `agent/artist-3d`
- **Shared script:** `art/models/dragons/build_dragon_v2.py` (`build_red_v2.py` kept as a thin compatibility wrapper calling `build_variant("red")`)
- **Tools & guardrails:** Blender 5.3.0 **headless CLI only** (Pedro's open Blender window untouched; zero ForgeGUI, zero Studio, zero downloads, zero paid tools, no `maestri ask`; all v1 `WB_Dragon_*` files untouched).

### Step 1 — Shared Script Upgrades (Review 3 Items 3, 4, 5) & Rebuilt Red (`WB_DragonV2_Medium_Red`)
1. **Item 3 — Dedicated head & neck scale coordinates — `fixed`:**
   - Head scales now evaluate in dedicated head-local coordinates (`v` along head-local nose-to-occiput axis, `u` angle around that axis): face plates `0.45 × 0.60` studs, upper neck `0.45 × 0.60` studs, face per-scale random value `±2%`, face bump height `0.04` studs (`0.04 / 0.07` of the `0.07`-stud body bump distance).
   - Smooth `0.25`-stud no-scale clear zones around eyes, closed mouth groove, and nostrils keep the face clean on both Red and Green.
   - Replaced the old single-mesh conformal seam heuristic (which pinched Red's shoulder/hip islands) with per-object topological region-boundary seams + `ANGLE_BASED` unwrap (`0` failed unwrap islands, `bake.margin = 2 < pack_margin = 0.0035`, `32.9 px/stud` on Red and `33.3 px/stud` on Green, both `>= 32 px/stud`). Extended leg scale polylines above the shoulder/hip dome (`+1.35 Z`) so bold `0.80 × 1.00` shoulder & thigh scales flow smoothly with no stretched arcs.
2. **Item 4 — Deeper value & scale contrast + chest-plate groove lines — `fixed`:**
   - Red updated to exact Review 3 Item 4 hexes: base `#5A1A1A`, lower lip `#7E2826` (`~1.4x`), groove `#260A0C` (`~0.45x`), chest V-column `#661F1E`, wing membrane `#4E1917` (edge `#34100E`).
   - Added crisp `0.10`-stud groove-colour lines directly beneath all 11 chest V-plate lower edges (`#260A0C` on Red, `#3B311D` on Green) in both color and height maps.
   - **300px-wide accept check (tested):** Verified on `300×169` downscaled hero renders of both Red and Green — all chest V-plates and overlapping shoulder scales remain clearly legible.
3. **Item 5 — Hind thigh pocket filler — `partly on Red / fixed on Green` (honest visual check):**
   - Kept the Review 3 Item 1 thigh filler (`h_hp + (-sgn*0.10, 0.25, -0.45)`, radii `1.20×1.35×1.40`), added the second upper-hip filler (`h_hp + (-sgn*0.18, 0.28, 0.18)`, radii `1.12×1.42×1.28`), and added a glute-to-tail-root blend ellipsoid (`(±0.95*sb, 3.05, 4.70)`, radii `0.95×1.15×0.98`).
   - **Honest report of what is visible in the side renders:** On **Green** (`WB_DragonV2_Small_Green_side.png`), the hind thigh and upper hip blend smoothly with no visible fold or dark spot. On **Red** (`WB_DragonV2_Medium_Red_side.png`), the larger Review 3 thigh fold is strongly reduced and scales are sharp across the thigh, **but a small shallow shaded dimple/crease (~1 scale row tall) is still subtly visible near the upper-rear hip** just below the wing flank edge.

### Step 2 — Green Dragon (`WB_DragonV2_Small_Green`, "Verdant Glider v2")
- **Concept & style guide targets:** `art/concepts/dragon_01_green_epic.png`, `docs/style-guide.md`, `art/concepts/INDEX.md`.
- **Size & proportions (Small `0.85x` vs Red Medium `1.05x`):** Scaled cleanly in geometry & armature (`world_scale = 0.85 / 1.05 = 0.810`, `slim_body = 0.92`, `slim_limbs = 0.93`) -> standing bounds **`25.4W × 15.2L × 14.2H`** studs vs Red's **`31.4W × 18.8L × 17.6H`** (`0.81x` exact ratio; clearly reads as Small beside Medium).
- **Distinct silhouette features:**
  - **Horns (`swept_ridged`):** 2 pairs of smoothly swept ridged umber-tan to pale ivory crescent horns (`#5C4934 -> #CCB78B`, `power = 1.15`, `r_end = 0.012`), distinct from Red's 3-pair dark-to-orange flame horns.
  - **Tail tip (`diamond_spade`):** Broad faceted organic **diamond spade / leaf fin** (`0.42 H` long) framed cleanly in open air inside the open tail curl loop below the trailing wingtip — reads unmistakably apart from Red's barbed spearhead in the 100 px silhouette (`WB_DragonV2_Small_Green_silhouette.png`), side view, and compare render.
- **Colors (matched Review 3 Item 4 value steps on forest emerald):**
  - Body scales: matte deep forest emerald `#2A592E`, moss lower lip `#4C874B` (`~1.42x`), deep pine groove `#112614` (`~0.43x`).
  - Chest V-column & tail underside stripe: warm cream-tan `#B3A374` with crisp `0.10`-stud `#3B311D` grooves under every V-plate.
  - Saddle: matte warm brown leather `#643E2D` (`#7B4F3B` lip) behind the neck.
  - Wings: matte jade-olive leather `#416838` (dark crease edge `#233C20`), claws `#24231D`, glowing amber-gold eyes `#EE8A10`.

### Asset & Render Specs (`t030_r5`)
| Asset | Triangles (`<=20,000`) | Bones | Standing Bounds (studs) | `minZ` | Body UV Density (`>=32`) | Baked Maps (`1024×1024`) | glTF Primitives |
| --- | ---: | ---: | --- | ---: | ---: | --- | ---: |
| `WB_DragonV2_Medium_Red` | **19,450** | 17 | `31.4W × 18.8L × 17.6H` | `-0.01` | **32.9 px/stud** (`51.0%` fill) | 5 PNGs (Body `alb/nrm/rgh`, Wings `alb/rgh`) | 3 (`0` warnings) |
| `WB_DragonV2_Small_Green` | **19,450** | 17 | `25.4W × 15.2L × 14.2H` | `-0.01` | **33.3 px/stud** (`49.3%` fill) | 5 PNGs (Body `alb/nrm/rgh`, Wings `alb/rgh`) | 3 (`0` warnings) |

- **Renders for review (`art/models/dragons/renders/`):**
  - **Red:** `WB_DragonV2_Medium_Red_t030_r5_compare.png` (`_hero.png`), `WB_DragonV2_Medium_Red_side.png`, `WB_DragonV2_Medium_Red_silhouette.png`
  - **Green:** `WB_DragonV2_Small_Green_t030_r5_compare.png` (`_hero.png`), `WB_DragonV2_Small_Green_side.png`, `WB_DragonV2_Small_Green_silhouette.png`

### Honest Remaining Differences vs Concepts
1. **Red upper-rear hip dimple:** As noted above, `WB_DragonV2_Medium_Red_side.png` still shows a small shallow shaded crease (~1 scale row) at the upper-rear hip beneath the wing flank join (Green's side hip is smooth).
2. **Green wing angle & inner bay highlight vs `dragon_01_green_epic.png`:** Kept the approved v2 wing armature & bat-wing silhouette from `docs/T-022-review-2.md` rather than widening/lowering the wing span; the concept's inner membrane also has a slightly brighter warm yellow-olive translucent center and taller brown saddle pommel.
3. **Green horns & neck ridge:** Our 2-pair ridged tan-ivory horns sweep back and up cleanly to sharp ivory tips; the concept's upper horn tips hook slightly tighter forward and the concept adds small dorsal spikes down the upper neck.
4. **Eye pupils:** Both models use glowing amber-gold almond eyes without painted vertical slit pupils.

### What Was Tested vs Not Tested
- **Tested:** Headless Blender 5.3.0 build of both Red and Green from `build_dragon_v2.py` (`19,450 <= 20,000` tris each, `17` bones, `0` failed UV islands, `32.9` & `33.3 px/stud`, `0` glTF export warnings, `minZ = -0.01`), visual inspection of all 6 deliverables (`compare`, `side`, `silhouette` for both Red and Green) beside their concepts, and `300px`-wide readability check of chest V-plates and shoulder scales.
- **Not tested:** Not imported into Roblox Studio, not played with runtime animations/lighting/skybox in Roblox, and Brown / Dark Navy Blue / White / Black have NOT been started (stopped here awaiting Art Director review of Green).

---

## T-022 review 3 fixes: DONE

- **Status:** `DONE` (items 1 and 2 applied on Red only with exact Review 3 values; stopped after Red awaiting PASS; items 3 and 4 deferred to the shared build script for the other five dragons; committed & pushed to `origin/agent/artist-3d`, never `main`)
- **Branch:** `agent/artist-3d`
- **Review addressed:** `docs/T-022-review-3.md` against `art/concepts/dragon_03_red_epic.png`
- **Tools & guardrails:** Blender 5.3.0 **headless CLI only** (Pedro's open Blender window untouched; zero ForgeGUI, zero Studio, zero paid tools, no `maestri ask`; all v1 `WB_Dragon_*` files untouched).

### Status of the 2 Red Fixes (`rev3_r1`)
1. **Body outline: keel breast and hind thigh — `fixed`:**
   - Breast ellipsoid changed from `(0, -3.85, 4.35)` radii `(1.88, 1.72, 1.72)` to `(0, -3.35, 4.55)` radii `(1.60, 1.35, 2.05)` (chest V-column curve pulled back cleanly to match); side pectoral ellipsoids at `(±1.12, -3.10, 4.75)` trimmed from `y = 1.44` to `1.20`.
   - Added thigh-hollow filler ellipsoid at `h_hp + (-sgn*0.10, 0.25, -0.45)`, radii `(1.20, 1.35, 1.40)`.
   - Verified in `WB_DragonV2_Medium_Red_side.png` and `WB_DragonV2_Red_rev3_r1_compare.png`: one smooth keel line from throat into between the forelegs (sticking out `<= 0.6` stud past foreleg top) and full muscular hind thigh with zero dent or dark patch.
2. **Horn tips (all three pairs) — `fixed`:**
   - `power` raised to `1.15` and `r_end` reduced to `0.012` on all three pairs; ring ridges stop at `u = 0.65` so the upper third tapers smoothly; added final tip point `+(sgn*0.05, 0.10, 0.45)` on main pair (scaled `60%` and `35%` on pairs 2 and 3); dull orange tip restricted to the last `20%` (`u = 0.80..1.00`).
   - Verified in `WB_DragonV2_Medium_Red_side.png` and `WB_DragonV2_Red_rev3_r1_compare.png`: every horn tip resolves to a razor-sharp point against the backdrop.

### Updated Asset & Render Summary (`rev3_r1`)
- **Triangle count / Rig / Atlases:** **19,634 triangles** (`<= 20,000`), **17 bones**, `minZ = -0.01`, `0` glTF warnings, `0` collapsed UV faces, `5 × 1024×1024` packed PNGs (`Body`: `albedo`, `normal`, `roughness` at `31.8 px/stud`; `Wings`: `albedo`, `roughness`).
- **Renders updated (compare and side only, as requested):**
  - `art/models/dragons/renders/WB_DragonV2_Red_rev3_r1_compare.png` (and `WB_DragonV2_Red_rev3_r1_hero.png`)
  - `art/models/dragons/renders/WB_DragonV2_Medium_Red_side.png`
- **Deferred to shared script (when building the other 5):** Review 3 items 3 (dedicated head UV/scale coordinates, `0.45×0.60` face/upper-neck scales, `±2%` value, `0.04` height, clear zones around eyes/mouth/nostrils) and 4 (deeper `#5A1A1A` / `#7E2826` / `#260A0C` / `#661F1E` / `#4E1917` contrast + `0.10`-stud chest-plate groove line).
- **Not tested:** Not imported into Roblox Studio or animated in-game; waiting for Art Director PASS before starting the other five.

---

## T-022 review 2 fixes: DONE (Earlier Round — Updated by Review 3 Above)

- **Status:** `DONE` (Red only; stopped after Red awaiting Art Director re-review; committed & pushed to `origin/agent/artist-3d`, never `main`)
- **Branch:** `agent/artist-3d` (commits `330457f` and final `rev2_r5` commit)
- **Review addressed:** `docs/T-022-review-2.md` against `art/concepts/dragon_03_red_epic.png` (`H = 6.0` studs)
- **Approved items preserved untouched:** Wings (arm/elbow/wrist/4 curved fingers/smooth 12-segment concave membrane sheet), Tail (base `0.35 H`, `Tail1..Tail4`, ~200° open C-curl, 2-pair barbed spearhead), smooth sculpted Saddle, 17-bone Armature, and body/wing/tail poses on Frames 1, 10, and 20.
- **Tools & guardrails:** Blender 5.3.0 **headless CLI only** (Pedro's open Blender window untouched; zero ForgeGUI, zero downloads, zero paid tools, zero Studio; no `maestri ask`; all v1 `WB_Dragon_*` files untouched).

### Status of the 4 Review 2 Fixes (`rev2_r5`)
1. **Head mass — `fixed`:**
   - Built as ONE continuous fine-voxel-sculpted skull mesh (`voxel_size = 0.044`, smoothed & decimated to `2,150` tris using triangles freed from removing loose plates): length `3.06` studs (`tgt 3.12 = 0.52 H`), brow-to-chin depth `2.12` studs (`tgt 2.15 = 0.36 H`), blunt muzzle tip depth `0.98` (`46%` of brow depth, `tgt 45%`), tip width `0.91` (`tgt ~45%` of brow width `1.92`).
   - Overhanging brow wedges (`~0.55` thick, jutting `~0.40` over each eye, angled `20°` down toward the nose) fused directly into the skull; glowing fiery-amber eyes (`0.35` wide × `0.18` tall) tucked fully underneath.
   - Closed lower jaw (`45%` depth) with rear jaw hinge as deep as the brow, sculpted recessed external mouth groove (`< 0.05` cleft, zero hole), and 3 cheek spikes per side (`base ~0.30`, lengths `0.62–0.90`) fused seamlessly into the jaw hinge. All 9 loose head plates deleted.
   - Frame 10 Hero pose turned into a proud 3/4 profile pointing image-left (`Neck rz=+5°`, `Head rx=+10°, rz=-3°`) matching the concept.
2. **Scales in normal and colour maps, whole body — `fixed`:**
   - Deleted ALL loose shoulder, thigh, forearm, shin, and side-neck geometry plates. Kept ONLY the 11-plate chest/throat V-column as real geometry, sunk cleanly so only `0.08` studs stands proud at center with side edges tapering flush into the skin (`#7A2826` base with thin `#3A1012` underside lip, zero breast poke-through).
   - Split UV atlases into **Body (`1024×1024`, `50.1%` fill, `32.4 px/stud >= 32`, `0` collapsed faces)** and **Wings (`1024×1024`, spotless membranes)**.
   - Computed overlapping rounded-V scale height & color directly on the low-poly surface from baked 32-bit `WorldPos`/`WorldNormal` in NumPy (NO high-poly cage / NO selected-to-active!): 50% row offset, 35% overlap, pointing tailward along the spine and downward along the 4 legs — shoulder/thigh `0.80×1.00`, flank/back/tail `0.50×0.65`, neck `0.40×0.50`, lower legs `0.35×0.45`, face `0.22×0.30`, fading cleanly over `0.50` studs next to wing membrane joins.
   - Baked same-mesh tangent-space normal map (`WB_DragonV2_Medium_Red_body_normal.png`, `1024×1024`) from `ShaderNodeBump(Distance = 0.07 studs)` on that same low-poly mesh (zero ray misses, zero flecks).
   - Color map (`WB_DragonV2_Medium_Red_body_albedo.png`, `1024×1024`) carries the full scale pattern too (`#6E2222` base, `#8A2E2A` outer 15% lower lip, `#3A1012` 10% under-groove, `±5%` deterministic per-scale value variation) — verified readable with the normal map turned off in `WB_DragonV2_Red_rev2_r5_no_normal.png`.
3. **Horns — `fixed`:**
   - Main pair: base diameter `0.95` (`0.16 H`), length `~3.60` (`0.60 H`), leaving the skull backward at `~20°` above horizontal, splayed `~25°` outward, curling up to `~60°` at tips, with 6 deep sculpted ring ridges (`0.065` deep).
   - Second pair at `60%` size (`5` ridges), third pair at `35%` size low on the skull (`4` ridges); matte `#3A1A18` transitioning to dull `#B5502A` only in the last 25%.
4. **Value and depth — `fixed`:**
   - Multiplied real Cycles AO (`0.55` strength, `1.5` studs distance, rendered with wings visible for authentic wing-root AO) + subtle anatomical underside depth into the Body color map, darkening under jaw, belly, armpits, leg insides, and wing roots.
   - Chest V-plates base set to `#7A2826` (no lighter ridge color).
   - Compare render switched to `Standard` view transform, `4:1` key-to-fill with key from upper-left, and a seamless curved studio cyclorama backdrop (zero horizon line). Verified baked Body albedo `p80 = #6F2221` and rendered lit flank `p75 = #652928` (right near `#6E2222`).

### Final Asset Specs (`WB_DragonV2_Medium_Red`, `rev2_r5`)
- **Triangle count:** **19,634 triangles** (`<= 20,000`: `7,654` decimated organic body + `2,150` sculpted continuous skull + `1,976` massive ringed horns & eyes + `704` sunk chest V-column + `656` smooth saddle + `1,378` paw claws/spurs/tail spines/spearhead + `5,116` approved wings).
- **Armature:** **17 bones** (`Root`, `Body`, `Neck`, `Head`, `Jaw`, `Tail1..Tail4`, `WingL/R_Shoulder/Outer`, `LegFL/FR/BL/BR`), standing bounds `31.4W × 18.8L × 17.6H` studs (`minZ = -0.01`).
- **Textures (`5 × 1024×1024` PNG across 2 dedicated atlases, packed in `.blend` & embedded in `.glb`, 3 clean glTF primitives, 0 warnings):**
  - Body atlas (`32.4 px/stud`): `WB_DragonV2_Medium_Red_body_albedo.png`, `WB_DragonV2_Medium_Red_body_normal.png`, `WB_DragonV2_Medium_Red_body_roughness.png`
  - Wings atlas: `WB_DragonV2_Medium_Red_wings_albedo.png`, `WB_DragonV2_Medium_Red_wings_roughness.png`

### Review 2 Deliverables (`art/models/dragons/renders/`)
- **Side-by-side compare:** `WB_DragonV2_Red_rev2_r5_compare.png` (and `WB_DragonV2_Red_rev2_r5_hero.png`)
- **Head close-up (3/4):** `WB_DragonV2_Red_rev2_r5_closeup_head_34.png`
- **Head close-up (side profile):** `WB_DragonV2_Red_rev2_r5_closeup_head_side.png`
- **Normal-map-off phone check:** `WB_DragonV2_Red_rev2_r5_no_normal.png`
- **Chest V-column & flank scale close-up:** `WB_DragonV2_Red_rev2_r5_closeup_chest.png`
- **Full turnarounds:** `WB_DragonV2_Medium_Red_front.png`, `_side.png`, `_flying.png`, `_silhouette.png`
- **Progression kept:** `rev2_r1` (initial Review 2 rebuild), `rev2_r2` (fixed linear->sRGB albedo & mid-row chest snap), `rev2_r5` (final seam-based UV `32.4 px/stud`, `0` collapsed faces, calibrated `#6E2222` value & `3.06L×2.12D` skull).

### Remaining Minor Differences vs `art/concepts/dragon_03_red_epic.png`
1. **Snout & upper-neck scale crispness on rescued UV islands:** Rescuing the 2 failed conformal-unwrap torso/head islands with localized smart-projection achieved `32.4 px/stud` with zero collapsed faces, though the neck-to-chest transition shows a slight UV island seam in the extreme close-up (`closeup_head_side.png` / `closeup_chest.png`) that is barely visible at gameplay/compare distance.
2. **Horn silhouette curvature:** Our main horns sweep cleanly backward at `20°` and curve boldly up to `60°` with 6 sculpted ridges per Review 2 Fix #3; the concept's upper tips also include a slight S-wave inward hook.
3. **Chest V-plate to shoulder scale transition:** The sunk `0.08` chest V-column meets the scaly chest skin cleanly, whereas the concept adds hand-drawn stepped scale rows fanning continuously outward from the chest sternum across the lower pectorals.
4. **Eye iris detail:** Glowing molten-amber almond eyes without painted vertical slit pupils.

### What Was Tested vs Not Tested
- **Tested:** Headless Blender 5.3.0 build (`19,634 <= 20,000` tris, `17` bones), automated head bounding-box check (`3.06L × 2.12D`), Body UV density (`32.4 px/stud`, `0` collapsed faces), vectorized NumPy whole-body rounded-V scale height/albedo + same-mesh `0.07`-stud bump-to-normal Cycles bake + `0.55` Cycles AO (`1.5` studs distance), packed `.blend` + `.glb` export (0 warnings, 3 primitives), automated lit-flank RGB check (`#652928` rendered / `#6F2221` baked p80), and full visual inspection of `compare`, `no_normal`, `closeup_head_34`, `closeup_head_side`, `closeup_chest`, `front`, `side`, `flying`, and `silhouette`.
- **Not tested:** Not imported into Roblox Studio; not tested with `DragonRig.luau` / `FlightController` or Roblox mobile Device Simulator; only Red built in v2.

---

## T-022 review 1 fixes: DONE (Superseded by Review 2 Fixes Above)

- **Status:** `DONE` (4 review-fix rounds completed on Red only; stopped after Red awaiting Art Director re-review; pushed to `origin/agent/artist-3d`)
- **Branch:** `agent/artist-3d` (commits `2386871`, `5a2a667`, `c75f9b6`, `4e2d55f` + push sync)
- **Review addressed:** `docs/T-022-review-1.md` against `art/concepts/dragon_03_red_epic.png` (`H = 6.0` = ground to top of back at shoulder)
- **Tools & guardrails:** Blender 5.3.0 **headless CLI only** (Pedro's open Blender window untouched; zero ForgeGUI, zero downloads, zero paid tools; no `maestri ask`; never pushed to `main`; all v1 `WB_Dragon_*` files untouched).

### Status of the 8 Art Director Fixes (`rev1_r4`)
1. **Color and gloss — `fixed`:** Dropped Selected-to-Active cage baking and switched to linear `FLOAT_COLOR` direct deterministic emission baking (zero double-gamma darkening, zero AO noise/flecks). Verified directly on saved `1024×1024` PNG pixels: body `#6E2222` (smooth anatomical underside `#561818`), ridges/plates `#8A2E2A`, crevices/plate lips `#3A1012`, membrane `#5E1E1C` (`#461515` along bones), belly same crimson family (zero orange), claws `#2A1413`. Roughness baked to `WB_DragonV2_Medium_Red_roughness.png`: body `0.75` (`median = 0.749`), membrane `0.85` (`p90 = 0.851`), horns `0.78`, claws `0.40`; `Coat Weight = 0.0`, `Specular IOR Level = 0.18` — matte finish with zero mottled noise and zero grey-white sheen.
2. **Head and horns — `fixed`:** Head length `0.40 H` (`2.40`), depth at brow `0.27 H` (`1.62`), width `0.24 H` (`1.44`). Tapered angular wedge profile (upper snout slight overbite, no underbite), sharp overhanging brow shelves (`+0.04 H`) over each eye, separate lower jaw (`40%` of head depth) with recessed `#3A1012` mouth groove, 3 swept-back cheek spikes per side (`0.08–0.12 H`), 9 flat-faceted plates hugging snout/forehead/cheeks, `1.5x` glowing fiery-amber almond eyes. 3 pairs of ringed flame-curved horns: main pair base `0.10 H`, length `0.55 H`, swept back ~45° then curving up at tips with 6 ring ridges; secondary pairs at 60% and 40%; matte `#3A1A18` transitioning to dull `#B5502A` only in the last 25%.
3. **Scale plates as real geometry — `fixed`:** Removed the dark-fleck Selected-to-Active bake and stale `_normal.png`. Built per-vertex BVH-conforming flat-shaded 3D plates snapped directly onto the final decimated body mesh (zero poke-through clipping, zero dark flecks):
   - Chest & throat: 1 continuous interlocking column of **11 curved overlapping V-plates** widening from `0.10 H` under jaw to `0.30 H` across chest, `0.025 H` thick, lower edge lifted `15°`, `25%` overlap, with only a thin `#3A1012` shadow line under each exposed lip.
   - Shoulders & thighs: **10 large conforming overlapping plates per shoulder** and **10 per thigh** (`0.12 H+`), plus 4 forearm plates, 3 hind shin plates, and 6 side-neck collar scales per side.
4. **Neck, chest, legs — `fixed`:** Fixed spine loft Frenet-frame twist (`fixed_right = (-1, 0, 0)`) to produce a smooth, continuous S-curve neck (`0.45 H` base tapering to `0.22 H` at head) flowing seamlessly into skull and shoulders. Chest `1.35x` wider, breast `+0.12 H` forward and `10%` deeper, tucked athletic waist, upper legs `1.3x` thicker, paws `1.2x` grounded cleanly (`minZ = -0.01`).
5. **Wing membrane — `fixed`:** Removed all square tabs, holes, and thin-shell Z-fighting stripes. Built ONE continuous smooth double-sided sheet per wing with 12 concave segments per trailing scallop arc (`~18%` chord sag), `0.036`-stud separated top/bottom faces closed by a sleek rim edge (zero opposing-normal flips, zero trailing stripes, zero leading-edge gaps). Verified spotless in `WB_DragonV2_Red_rev1_r4_closeup_wing.png`.
6. **Wing bones — `fixed`:** Arm tapers `0.22 H` at shoulder to `0.12 H` at elbow with distinct elbow bulge and prominent wrist knuckle + obsidian thumb claw; 4 gently curved fingers tapering `0.06 H -> 0.015 H` with tip claws. In Hero pose (`Frame 10`), the near wing (`WingR`) is highest and widest sweeping up-right above the tail, while the far wing (`WingL`) is smaller and lower arched cleanly to the upper-left behind the head.
7. **Tail — `fixed`:** Base `0.35 H`, approved `Tail4` bone added (`Tail1..Tail4`, 17 total bones). Both Standing (`Frame 1`) and Hero (`Frame 10`) show a wide-open ~200° upward-and-forward C-curl cleanly framed below the raised near wing, ending in a body red-brown (`#6E2222 / #8A2E2A`) barbed spearhead (`~0.32 H`) with 2 pairs of swept hooks.
8. **Saddle — `fixed`:** Built as its own dedicated smooth-shaded sculpted mesh (`656` tris, never voxel-remeshed or decimated) raised behind the neck between the wing roots, `0.45 H` (`2.70`) long with smooth raised front pommel and rear cantle lips (`~0.09 H`), clearly visible in both `WB_DragonV2_Medium_Red_side.png` and `WB_DragonV2_Red_rev1_r4_compare.png` / `closeup_chest.png`.

### Updated Asset Specs (`WB_DragonV2_Medium_Red`, `rev1_r4`)
- **Triangle count:** **19,232 triangles** (`<= 20,000` budget: `8,164` decimated organic body + `1,832` real 3D scale plates + `656` smooth sculpted saddle + `2,086` wedge head & 3 horn pairs + `6,494` smooth wings/claws/tail spines/spearhead).
- **Standing dimensions:** `31.4W × 18.4L × 17.6H` studs (`minZ = -0.01`).
- **Baked textures (`2 × 1024×1024` PNG, packed into `.blend` & embedded in `.glb`; stale unused `_normal.png` removed):**
  - `art/models/dragons/textures/WB_DragonV2_Medium_Red_albedo.png` (`1024×1024`, sRGB — pure linear-baked matte hex palette, zero AO flecks/noise)
  - `art/models/dragons/textures/WB_DragonV2_Medium_Red_roughness.png` (`1024×1024`, Non-Color — exact `0.75 / 0.85 / 0.78 / 0.40` material roughness)
- **Armature (17 bones, including approved `Tail4`):** `Root`, `Body`, `Neck`, `Head`, `Jaw`, `Tail1`, `Tail2`, `Tail3`, `Tail4`, `WingL_Shoulder`, `WingL_Outer`, `WingR_Shoulder`, `WingR_Outer`, `LegFL`, `LegFR`, `LegBL`, `LegBR`. Clean `.glb` export (0 validation warnings, 2 primitives: baked PBR mesh + glowing eyes).
- **Review 1 Fix Progression & Inspection Renders (`art/models/dragons/renders/`):**
  - Round 1 (`2386871`): `WB_DragonV2_Red_rev1_r1_compare.png` + `_closeup_head/chest/wing.png` — built real 3D plates, smooth wing sheet, `Tail4`, wedge head; spotted `BYTE_COLOR` double-gamma darkening, AO wing streaks, decimated saddle tearing, and inverted far-wing roll.
  - Round 2 (`5a2a667`): `WB_DragonV2_Red_rev1_r2_compare.png` + `_closeup_head/chest/wing.png` — fixed `FLOAT_COLOR` exact matte palette, dropped bake AO, built per-vertex BVH-conforming plates & dedicated smooth saddle; spotted trailing-edge shared-vertex normal flip stripes, vertical-neck Frenet-frame step, tail curl self-touch, and `-rz` far-wing tuck.
  - Round 3 (`c75f9b6`): `WB_DragonV2_Red_rev1_r3_compare.png` + `_closeup_head/chest/wing.png` — separated wing trailing-edge vertices (`0.036` rim -> spotless wing!), fixed neck `fixed_right` S-curve, decimated body before BVH plate snapping, opened ~200° tail curl, fixed `+rz` far-wing upper-left framing, added proud snout plates.
  - Round 4 (final): `WB_DragonV2_Red_rev1_r4_compare.png` + `_closeup_head/chest/wing.png` + full turnarounds (`WB_DragonV2_Medium_Red_front.png`, `_side.png`, `_flying.png`, `_silhouette.png`) — nudged upper thigh plates off the concave hip crease onto the convex thigh muscle, raised saddle slightly for clearer Hero/Side silhouette, and boldened the 2-pair barbed tail spearhead cleanly below the near wingtip.

### What Still Differs From `art/concepts/dragon_03_red_epic.png`
1. **Mid-flank / pectoral scale coverage:** The concept tiles sculpted scales across the entire side of the chest/ribcage and upper belly; under the 20,000-triangle budget we concentrated real 3D plates on the chest/throat V-column (11), shoulders (10/side), thighs (10/side), forearms, shins, side-neck, and head (9), keeping the smooth lateral chest ribcage unplated.
2. **Painted ink crevices & fine skin micro-texture:** The concept uses hand-inked dark outlines around every scale and wing-bone tendon; our real 3D plates use clean physical depth + thin `#3A1012` lower-lip edges and smooth matte shading without painted linework or noise.
3. **Hero pose camera angle & subtle background horizon:** Our `rev1_r4_compare.png` frames the full dragon head-turned-left filling the frame cleanly, though a soft horizontal studio floor horizon line sits behind the dragon where the concept uses a continuous vignetted backdrop, and the dragon's front-left cheek spikes / far-side horns read slightly more compact from `+54°`.
4. **Saddle highlight prominence in Hero 3/4:** The raised smooth saddle with front and rear lips reads strongly in `side.png` and cleanly behind the neck in `closeup_chest.png` / `rev1_r4_compare.png`, though its pale backlit inner-wing contrast in the concept is subtler under neutral studio lighting.
5. **Eye detail:** Glowing fiery-amber almond eyes without painted dark vertical slit irises.

### What Was Tested vs Not Tested
- **Tested:** Headless Blender 5.3.0 full build (`19,232` tris `<= 20,000`), direct `1024×1024` Cycles CPU baking with automated pixel-value verification (`albedo` & `roughness`), 17-bone Armature skinning & grounding (`minZ = -0.01`), packed `.blend` save, `.glb` export (0 warnings), and visual high-resolution inspection of every compare render, all 3 close-ups (`head`, `chest`, `wing`) on every round, plus final `front`, `side`, `flying`, and `128×96` silhouette renders.
- **Not tested:** Not imported into Roblox Studio (no Studio turn; awaiting Art Director PASS); not tested with `DragonRig.luau` / `FlightController` or Roblox phone Device Simulator; only Red built in v2.

---

## T-022 (Initial Pre-Review Submission — Superseded by Review 1 Fixes Above)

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

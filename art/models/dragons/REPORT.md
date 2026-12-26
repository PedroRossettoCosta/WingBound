# T-012 Report: Dragon Models in Blender (3D Artist)

- **Branch:** `agent/artist-3d`
- **Owned directory:** `art/models/dragons/`
- **Reference docs followed:** `docs/QUEUE.md` (T-012), `docs/slice-contract.md`, `docs/style-guide.md`, `art/concepts/palettes.json`
- **T-011 status (earlier this night):** built (`a9e3db8`), Engineer review fixes applied (`22c6ba3`), passed review and merged by Producer.

## Summary of What Was Built (T-012)

Created 3 distinct chunky, kid-friendly dragon body archetypes (`Small`, `Medium`, `Large`) and exported all **6 vertical-slice dragon variants** (matching `docs/style-guide.md` and `art/concepts/palettes.json` exactly — no Gray) in Blender 5.3 headless.

Every model is saved as `.blend`, exported as `.glb` (glTF 2.0 binary, Y-up, animations preserved), and rendered to PNG in `art/models/dragons/renders/` (`front`, `side`, `flying`, 100px phone-readability `silhouette`, plus a 6-dragon side-by-side scale lineup `WB_Dragons_SizeLineup.png`). Not imported into Roblox Studio.

| Variant File Base | Working Name | Body / Scale | Triangles (<10k) | Standing BBox (studs W×L×H) | Horns & Tail Tip |
| --- | --- | --- | ---: | --- | --- |
| `WB_Dragon_Small_Green` | Verdant Glider | Small (`0.85x`) | 6,748 | `14.1 × 23.6 × 12.9` | Swept ridged horns / diamond spade tail |
| `WB_Dragon_Small_DarkNavyBlue` | Stormwing | Small (`0.90x`) | 6,876 | `14.9 × 25.1 × 13.6` | Twin needle horns + cheek fins / dual vertical rudder fins |
| `WB_Dragon_Medium_Brown` | Canyon Ridgeback | Medium (`1.00x`) | 6,956 | `15.7 × 25.8 × 14.1` | Heavy curled ram horns / blunt rock club |
| `WB_Dragon_Medium_Red` | Ember Crest | Medium (`1.05x`) | 6,792 | `16.5 × 27.5 × 14.8` | Flame-curved upward horns + jagged neck crest / barbed arrow tip |
| `WB_Dragon_Large_WhiteBlueEyes` | Frostspire | Large (`1.30x`) | 7,168 | `21.4 × 32.9 × 18.5` | Crystal antler crown / crystal fork tail (glacier-blue membranes & horn accents for sky contrast) |
| `WB_Dragon_Large_Black` | Nightwarden | Large (`1.35x`) | 7,212 | `22.2 × 33.5 × 19.2` | Heavy curved bull horns + brow spikes / blunt twin bone flange |

## Style-Guide Compliance Checklist
- **Poly budget:** 6,748–7,212 triangles each (right inside the 6,000–8,000 target, well under the 10,000 cap).
- **Modular hierarchy & pivots:** Separate articulated meshes parented to world-aligned joint pivots (`Root`, `Body`, `Neck`, `Head`, `Jaw`, `Tail1..3`, `TailTip`, `Horns`, `WingL/R_Shoulder`, `WingL/R_Outer`, `LegFL/FR/BL/BR`) with swappable `Horns_Mesh`, `Neck_Crest_Ridge`, and `TailTip_Mesh`.
- **Single color slot per mesh:** Every mesh uses exactly one flat-color Principled BSDF material (`Mat_Scales`, `Mat_Ridge`, `Mat_Belly`, `Mat_Membrane`, `Mat_Horns`, `Mat_Eyes`) with zero textures or procedural bump noise, so Luau code can recolor parts directly.
- **Clear rider saddle spot:** Dorsal spikes stop ahead of the withers and resume behind the rump; the upper back between shoulders is smooth and slightly concave for the rider seat.
- **Chunky proportions:** Rounded larger head & expressive glowing eyes, 8 chunky armored belly plates (6 torso + 2 throat), 3 chunky wing spars + double-sided cambered scalloped membranes, >= 0.5 stud body thickness on horns/spars/claws/crests.
- **Two keyed poses:** Frame 1 = grounded Standing stance (`minZ = 0.00`, wings vaulted cleanly behind shoulders); Frame 20 = airborne Flying pose (full soaring wingspan, forelegs & hindlegs tucked aerodynamically back, neck extended forward, roaring open jaw).
- **Sky & Woods readability:** `WhiteBlueEyes` uses crisp snow-ice scales (below pure white) with glacier-blue membranes and horn/crystal accents so it pops clearly against sunny blue sky (`renders/WB_Dragon_Large_WhiteBlueEyes_flying.png`); `DarkNavyBlue` uses bright belly/eyes with no wing glow; `Black` uses charcoal-slate scales (no pure black) and a blunt twin bone flange tail (no metal axe blade).
- **Credits & licence:** Recorded in `art/models/dragons/ASSET_CREDITS.md` (100% original procedural models, zero third-party assets).

## Defaults Chosen (Reversible)
1. **Ran variants and render batch locally in headless Blender instead of invoking `maestri ask "3D Intern"`:** Per Producer's overnight instruction not to run `maestri ask` while Pedro sleeps (permission prompts block autonomous execution). All variant building (`build_dragons.py -- --variants all`) and rendering (`render_dragon.py`, `render_lineup.py`) are scripted cleanly and repeatable.
2. **Scale unit mapping (`1 Blender unit = 1 Roblox stud`):** Matched `art/models/WB_StraightSword.blend` convention. Standing heights range from `12.9` studs (Small `0.85x`) to `19.2` studs (Large `1.35x`) relative to a `~5.5`-stud R15 rider; trivial to rescale on import or in `build_dragons.py`.
3. **White dragon sky-contrast accent shift:** Nudged `WhiteBlueEyes` `scales`, `ridge`, `membrane`, and `horns` slightly cooler/deeper glacier-blue than raw `palettes.json` (`#C2E2F2` -> `#68A8E0` membrane, `#DCE2E8` -> `#8ABAE4` horns) per `docs/style-guide.md`'s explicit override ("pale scales vanish against sky -> crystal fork tail, blue membranes and horn accents"). One-block dictionary edit in `build_dragons.py` to revert.
4. **Pivot-based hierarchy instead of bone-skinning deformation:** Per `docs/style-guide.md` ("Wings, jaw, neck, tail and legs as separate pieces with sensible pivots", "One mesh per color slot ... so code can recolor them"). Smooth overlapping ball-socket caps hide joint seams cleanly during movement.

## Verification — What Was Tested vs Not Tested
- **Tested:**
  - All 6 `.blend` and `.glb` builds completed cleanly in Blender 5.3 headless with zero errors; triangle counts verified (`6,748`–`7,212`), `minZ = 0.00` grounded check passed on all 6 models, and glTF export confirmed `Primitives created: 1` per mesh piece.
  - All 25 renders generated via Blender 5.3 EEVEE (`6 × (front, side, flying, 128×96 silhouette)` + `WB_Dragons_SizeLineup.png`).
  - Visually inspected renders across all 6 variants (`front`, `side`, `flying`, `silhouette`, and `WB_Dragons_SizeLineup.png`) via image viewer to verify silhouette differentiation, clear saddle seat, grounded paws, flying wing/leg poses, sky contrast on White, and size progression across Small / Medium / Large.
- **Not tested:**
  - Not imported into Roblox Studio (explicitly forbidden in T-012 spec).
  - Not tested with `DragonRig.luau` / `FlightController.luau` animation scripts or Roblox phone Device Simulator yet.
  - In-game lighting/material appearance inside Roblox Studio (EEVEE studio preview only).

## Files Added
- `art/models/dragons/build_dragons.py` — procedural Blender 5.3 dragon generator for all 6 variants
- `art/models/dragons/render_dragon.py` — headless studio renderer (`front`, `side`, `flying`, `silhouette`)
- `art/models/dragons/render_lineup.py` — 6-dragon side-by-side true-scale lineup renderer
- `art/models/dragons/ASSET_CREDITS.md` — asset source & licence ledger
- `art/models/dragons/REPORT.md` — this completion report
- `art/models/dragons/WB_Dragon_*.blend` & `.glb` (6 pairs: `Small_Green`, `Small_DarkNavyBlue`, `Medium_Brown`, `Medium_Red`, `Large_WhiteBlueEyes`, `Large_Black`)
- `art/models/dragons/renders/*.png` (25 PNGs: 4 views per dragon + `WB_Dragons_SizeLineup.png`)

## Open Points for Pedro / Producer
1. Sign off on `docs/style-guide.md` dragon proportions, White glacier-blue sky-contrast membranes/antlers, and Black blunt twin bone flange tail (review `renders/WB_Dragons_SizeLineup.png` and individual `front`/`side`/`flying` PNGs).
2. Confirm final original species names (currently using placeholders from `palettes.json`).
3. Once approved, coordinate Studio 3D import / Motor6D rigging handoff with Animator (`T-010`).

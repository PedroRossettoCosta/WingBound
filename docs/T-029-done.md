# T-029 Done: World look, second half

Branch: `agent/artist-3d-intern`  
Code only (no Studio, no ForgeGUI, no downloads). Ready for the Producer to run in Studio.

## Commits (one per item)
1. `27fa2a2` — Item 6: `src/Server/World/BridgeBuilder.luau`
   - Under every deck with `min(size.X, size.Z) >= 4`: added keel (skipped for `Spine`, which already had one) and two 2×2 angled braces at 45°.
   - On `Causeway` platforms: seeded 1.2-stud edge posts every 8 studs with ~28% broken gaps and shorter broken posts, plus 1–2 small rubble wedges tucked at the outer edges (never in the path).
   - Shrunk checkpoint neon pad from `7.5` to `3` studs.
2. `3c20507` — Item 8: `src/Server/World/CollegeBuilder.luau`
   - Replaced stacked tower roof blocks with 4-sided pyramid roofs made from `CornerWedgePart`s (height 12, `RoofShingles`).
   - Added 4 exterior stone buttresses with sloped wedge caps and 2 stacked warm window slits (`0.6 × 3`, RGB `255, 180, 90`) on each of the 4 tower faces.
   - Added merlons (`2.5 × 3 × 5`) every 6 studs along all 7 curtain wall segments, plus exterior buttresses every 20 studs facing outward away from `TrainingYard`.
3. `fe2010c` — Item 9: `src/Server/World/WoodsBuilder.luau`
   - Added 40 mossy boulders (2 parts each: rock + moss cap), strictly outside trails, entrance, and clearing radii.
   - Added 3 fallen logs (2 parts each: horizontal wood cylinder + moss strip) off all trails and clearings.
   - Added a ring of taller rim pines (scale `1.65`–`1.9`) along the north, south, east cliffs and west ridge flanks (keeping the Ridge Pass gap and clearing radii clear).
4. `0261977` — Item 10: `src/Server/World/OutpostBuilder.luau`
   - Added sharpened dark-timber palisade posts with wedge tips along courtyard side walls, south wings, keep side walls, and keep back wall (flanking `KeepCrestTower`).
   - Added 4-sided `RoofShingles` pyramid roofs to `OutpostTower_W` and `OutpostTower_E` (raising their beacons to sit at the apex) and a 2-wedge gable roof on `KeepCrestTower`.
   - Added 2 rising smoke columns behind the keep (`smoke_main.dds`, Size `8 → 20`, Rate `2`) and ember particles on the 4 boss corner braziers.

## Part count added per item
Calculated from `ConfigWorld.luau` constants and builder loops (not yet executed in Studio):

| Item | Area / File | Parts Added | Notes |
| --- | --- | ---: | --- |
| Item 6 | Bridge (`BridgeBuilder.luau`) | ~164 | 108 under-deck keels/braces (36 decks × 3) + ~43 expected of 60 max seeded causeway posts + 13 edge rubble wedges; checkpoint pad resize +0 |
| Item 8 | College (`CollegeBuilder.luau`) | +150 | 72 towers net (4 × (+2 roof + 8 buttress/cap + 8 slits)) + 62 merlons + 16 exterior wall buttresses |
| Item 9 | Woods (`WoodsBuilder.luau`) | ≤392 | 80 mossy boulders (40 × 2) + 6 fallen logs (3 × 2) + up to 306 rim pines (34 rim slots × 9 parts, skipping any clearing overlap) |
| Item 10 | Outpost (`OutpostBuilder.luau`) | +152 | 140 palisade posts/tips (70 × 2) + 10 roof parts (8 tower + 2 keep gable) + 2 smoke vents; boss embers +0 |
| **Total added** | | **~858** | Max ~875 if every causeway post rolled intact |

- **Baseline before T-029:** 1,278 parts
- **Projected total after T-029:** ~2,136 parts (budget: **3,000**)

## Safety checks
- All new decor parts set `CanCollide = false`, `CanQuery = false`, `CanTouch = false`, `CastShadow = false` (except rim pine trunks, which reuse `WorldParts.pineTree` at the valley rim off all paths).
- No changes made to markers, walkable tops, jump gaps, `TrainingYard`, courtyard floor, or boss dais floor.
- Did not touch `ConfigWorld.luau`, `WorldTerrain.luau`, `WorldParts.luau`, `WorldLighting.luau`, or `WorldService.luau`.

## Not tested
- Not run in Studio (no Studio access per task instructions). Please run in Studio to confirm exact live part count, `KeepCrestRoof` wedge alignment, `CornerWedgePart` roof seams, and smoke/ember visuals.

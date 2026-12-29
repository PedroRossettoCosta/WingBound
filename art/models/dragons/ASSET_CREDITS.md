# WingBound Dragon Assets — Source & Licence Ledger (T-012, T-022, T-030, S7, T-083 & T-094)

All assets in `art/models/dragons/` are either original procedural models created in Blender 5.3 headless or repaired/rigged derivatives of Pedro's approved local WingBound source models.

## v4 Giant Dragons — Repaired & 48-Bone Rigged (T-094)
| Asset Base Name | Standing Back Height | Triangles (<=20k) | Skeleton & Skinning | Textures | Source | Author | Licence |
| --- | ---: | ---: | --- | --- | --- | --- | --- |
| `WB_DragonV4_Black` (`.blend`, `.glb`, `.fbx`) | `35.93` studs (`36` target, `180.6W×160.1L×71.4H`) | 17,514 | 49 bones (`Root` + exact 48-bone contract), `<=4` weights/vert, `0.0000` haunch-on-wing, neck-base saddle on `Chest` | 3 × `2048×2048` PBR preserved from approved source (`.glb`: all 3; `.fbx`: Albedo + Normal embedded) | Repaired & rigged from local copy of Pedro's approved `WingBound-dev/dragon-models/black/black_v4_model.glb` via `repair_and_rig_black_v4.py` (original untouched) | Pedro (base model) / 3D Artist (repair & 48-bone rig) | Project-proprietary (WingBound) |

## v3 Realistic 48-Bone Rigged Dragons (T-083 Red First)
| Asset Base Name | Working Name | Body / Scale | Triangles (<=20k) | Skeleton & Skinning | Baked Textures (<=1024px) | Source | Author | Licence |
| --- | --- | --- | ---: | --- | --- | --- | --- | --- |
| `WB_DragonV3_Medium_Red` | Ember Crest v3 | Medium (`1.00x` ref, `40.0W×27.6L×15.7H`, `minZ=0.00`) | 19,158 | 49 bones (`Root` + exact 48-bone contract), `<=4` weights/vert, `0.0000` haunch-on-wing, `100%` Body saddle | 6 × 1024×1024 PNG (Body: `albedo`, `normal`, `roughness` @ `27.2 px/stud`; Wings: `albedo`, `normal`, `roughness`) | Procedural (`build_dragon_v3.py` + 3-size NumPy scale/vein synthesis & Cycles tangent-normal/AO bake) | 3D Artist | Original / Project-proprietary (WingBound) |

## v2 Realistic & Epic (T-022, T-030 & S7 Shared Script)
| Asset Base Name | Working Name | Body / Scale | Triangles (<=20k) | Baked Textures (<=1024px) | Source | Author | Licence |
| --- | --- | --- | ---: | --- | --- | --- | --- |
| `WB_DragonV2_Medium_Red` | Ember Crest v2 | Medium (`1.05x` ref, `31.4W×18.8L×17.6H`) | 19,246 | 5 × 1024×1024 PNG (Body: `albedo`, `normal`, `roughness` @ `33.6 px/stud`; Wings: `albedo`, `roughness`) | Procedural (`build_dragon_v2.py` + nominal-radius low-poly NumPy scale synthesis & same-mesh Cycles bump-normal/AO bake) | 3D Artist | Original / Project-proprietary (WingBound) |
| `WB_DragonV2_Small_Green` | Verdant Glider v2 | Small (`0.85x` = `0.81x` Red, `23.7W×15.3L×14.6H`) | 19,246 | 5 × 1024×1024 PNG (Body: `albedo`, `normal`, `roughness` @ `34.4 px/stud`; Wings: `albedo`, `roughness`) | Procedural (`build_dragon_v2.py` + nominal-radius low-poly NumPy scale synthesis & same-mesh Cycles bump-normal/AO bake) | 3D Artist | Original / Project-proprietary (WingBound) |
| `WB_DragonV2_Medium_Brown` | Canyon Ridgeback v2 | Medium (`1.00x` = `0.952x` Red, `27.9W×18.2L×16.4H`) | 19,244 | 5 × 1024×1024 PNG (Body: `albedo`, `normal`, `roughness` @ `31.4 px/stud`; Wings: `albedo`, `roughness`) | Procedural (`build_dragon_v2.py` + nominal-radius low-poly NumPy scale synthesis & same-mesh Cycles bump-normal/AO bake) | 3D Artist | Original / Project-proprietary (WingBound) |
| `WB_DragonV2_Small_DarkNavyBlue` | Stormwing v2 | Small (`0.90x` = `0.857x` Red, `24.9W×19.4L×14.5H`) | 19,246 | 5 × 1024×1024 PNG (Body: `albedo`, `normal`, `roughness` @ `34.7 px/stud`; Wings: `albedo`, `roughness`) | Procedural (`build_dragon_v2.py` + nominal-radius low-poly NumPy scale synthesis & same-mesh Cycles bump-normal/AO bake) | 3D Artist | Original / Project-proprietary (WingBound) |
| `WB_DragonV2_Large_WhiteBlueEyes` | Frostspire v2 | Large (`1.30x` = `1.238x` Red, `41.7W×23.2L×27.2H`) | 19,243 | 5 × 1024×1024 PNG (Body: `albedo`, `normal`, `roughness` @ `32.7 px/stud`; Wings: `albedo`, `roughness`) | Procedural (`build_dragon_v2.py` + nominal-radius low-poly NumPy scale synthesis & same-mesh Cycles bump-normal/AO bake) | 3D Artist | Original / Project-proprietary (WingBound) |
| `WB_DragonV2_Large_Black` | Nightwarden v2 | Large (`1.35x` = `1.286x` Red, `41.5W×26.1L×24.9H`) | 19,246 | 5 × 1024×1024 PNG (Body: `albedo`, `normal`, `roughness` @ `31.8 px/stud`; Wings: `albedo`, `roughness`) | Procedural (`build_dragon_v2.py` + nominal-radius low-poly NumPy scale synthesis & same-mesh Cycles bump-normal/AO bake) | 3D Artist | Original / Project-proprietary (WingBound) |

## v1 Chunky Stylized (T-012, kept untouched)
| Asset Base Name | Working Name (placeholder) | Body / Scale | Triangles (<10k) | Source | Author | Licence |
| --- | --- | --- | ---: | --- | --- | --- |
| `WB_Dragon_Small_Green` | Verdant Glider | Small (`0.85x`) | 6,748 | Procedural (`build_dragons.py`) | 3D Artist | Original / Project-proprietary (WingBound) |
| `WB_Dragon_Small_DarkNavyBlue` | Stormwing | Small (`0.90x`) | 6,876 | Procedural (`build_dragons.py`) | 3D Artist | Original / Project-proprietary (WingBound) |
| `WB_Dragon_Medium_Brown` | Canyon Ridgeback | Medium (`1.00x`) | 6,956 | Procedural (`build_dragons.py`) | 3D Artist | Original / Project-proprietary (WingBound) |
| `WB_Dragon_Medium_Red` | Ember Crest | Medium (`1.05x`) | 6,792 | Procedural (`build_dragons.py`) | 3D Artist | Original / Project-proprietary (WingBound) |
| `WB_Dragon_Large_WhiteBlueEyes` | Frostspire | Large (`1.30x`) | 7,168 | Procedural (`build_dragons.py`) | 3D Artist | Original / Project-proprietary (WingBound) |
| `WB_Dragon_Large_Black` | Nightwarden | Large (`1.35x`) | 7,212 | Procedural (`build_dragons.py`) | 3D Artist | Original / Project-proprietary (WingBound) |

## Notes
- Not imported into Roblox Studio (pending Art Director / Pedro review).

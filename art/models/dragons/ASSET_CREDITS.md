# WingBound Dragon Assets — Source & Licence Ledger (T-012)

All assets in `art/models/dragons/` are **100% original procedural 3D models** created in Blender 5.3 via `build_dragons.py` from scratch, with zero external models, textures, downloads, or third-party assets.

| Asset Base Name | Working Name (placeholder) | Body / Scale | Triangles | Source | Author | Licence |
| --- | --- | --- | --- | --- | --- | --- |
| `WB_Dragon_Small_Green` | Verdant Glider | Small (`0.85x`) | 6,748 | Procedural (`build_dragons.py`) | 3D Artist | Original / Project-proprietary (WingBound) |
| `WB_Dragon_Small_DarkNavyBlue` | Stormwing | Small (`0.90x`) | 6,876 | Procedural (`build_dragons.py`) | 3D Artist | Original / Project-proprietary (WingBound) |
| `WB_Dragon_Medium_Brown` | Canyon Ridgeback | Medium (`1.00x`) | 6,956 | Procedural (`build_dragons.py`) | 3D Artist | Original / Project-proprietary (WingBound) |
| `WB_Dragon_Medium_Red` | Ember Crest | Medium (`1.05x`) | 6,792 | Procedural (`build_dragons.py`) | 3D Artist | Original / Project-proprietary (WingBound) |
| `WB_Dragon_Large_WhiteBlueEyes` | Frostspire | Large (`1.30x`) | 7,168 | Procedural (`build_dragons.py`) | 3D Artist | Original / Project-proprietary (WingBound) |
| `WB_Dragon_Large_Black` | Nightwarden | Large (`1.35x`) | 7,212 | Procedural (`build_dragons.py`) | 3D Artist | Original / Project-proprietary (WingBound) |

## Notes
- Color palettes follow `art/concepts/palettes.json` with `docs/style-guide.md` sky/woods readability overrides (White uses icy blue membranes and horn accents; DarkNavyBlue has bright underbelly/eyes with no wing glow; Black uses blunt twin bone flange tail in horn color).
- Each `.blend` and `.glb` uses flat Principled BSDF materials (no bitmap textures) with one mesh per color slot (`Mat_Scales`, `Mat_Ridge`, `Mat_Belly`, `Mat_Membrane`, `Mat_Horns`, `Mat_Eyes`) so Luau code can recolor parts directly.
- Not imported into Roblox Studio (pending Pedro's review of renders and style guide sign-off).

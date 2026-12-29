# Research

Findings on the reference games (Dueling Grounds, Demon Hunter, The Strongest Battlegrounds, Deepwoken, VV: Ultimatum).
Add an entry before designing or building a system. Learn from them, never copy names, assets, art, animations or UI.
Mark anything you could not confirm as "unconfirmed". Never invent a number or a source.

## Entry format

```
### <System>: <Game>  (YYYY-MM-DD, <agent>)
- Source: <link, with timestamp for video>
- What they do:
- Numbers: <timings, windows, costs; measured or quoted; or "unknown">
- What we take for WingBound:
```

## Findings

### Flight and dodge keys: Demon Hunter and two other Roblox games  (2026-12-26, Animator)
- Source: https://www.roblox.com/games/94217045453265, https://www.roblox.com/games/10449761463, https://spawnradar.com/games/4127666953/demon-hunter (reported by the Animator, not re-checked by the Producer)
- What they do: Q is the dodge or dash key.
- Numbers: unknown
- What we take for WingBound: Q stays the dash, so flight uses its own keys (M mount, E and G on PC). Flight controls in Deepwoken and VV: Ultimatum are unconfirmed.

### Teaching, trial and group fights: sources used for T-013  (2026-12-26, Developer)
Reported by the Developer, not re-checked by the Producer. The lessons taken were not written down, so treat these as links to read, not as findings.
- Parry guide: https://www.youtube.com/watch?v=RxNyxQyYiRw
- Starter events: https://www.youtube.com/watch?v=wKxO0JMJopY (9:37)
- Dash follows the move direction, The Strongest Battlegrounds: https://games.gg/roblox/guides/the-strongest-battlegrounds-blocking-guide-master-defense/
- One-player trial, Deepwoken: https://deepwoken.co/wiki/location/Trial_of_One
- Faction fights: https://www.roblox.com/games/125575930523029
- Defaults in our build: one successful defense against the sparring partner, 2 s hold to bond, 6 preset dragon names, raiders in two waves of 2.

### T-048 | Reading a movement challenge (2026-12-27)

- [Dueling Grounds](https://dueling-grounds.wiki/mechanics/parry/) separates startup and active defense. Show the approach before a press counts.
- [Demon Hunter controls](https://www.youtube.com/watch?v=KuXbNhMGs24) list dash and shift lock separately. Pause both during the guided walk.
- [The Strongest Battlegrounds](https://www.roblox.com/games/10449761463/The-Strongest-Battlegrounds) supports phone, computer and console. Use movement direction for lean and the normal jump button for timing.
- [Deepwoken Trial of One guide](https://www.youtube.com/watch?v=nrEvt8wrRec) covers an individual trial. Start with a solo balance lesson.
- [VV Ultimatum](https://allthings.how/vv-ultimatum-on-roblox-factions-combat-and-leveling-explained/) combines timing with limited onboarding. Have Orla teach green and the second press explicitly.

No comparable balance timings verified. The 0.72 s green window is a WingBound playtest value.

### Dragon flight: how birds take off, turn and land  (2026-12-28, Rook)
- Source: https://pmc.ncbi.nlm.nih.gov/articles/PMC6877630 (perching birds), https://www.animationmentor.com/blog/tutorial-how-to-animate-birds-in-flight/, https://souhad.itch.io/dragon-flight/devlog/121703/making-flight-fun
- What they do: birds of prey brake with a quick pitch-up and wide wings at the end of a glide. The body rises as the wings push down. Flying animals do not turn like airplanes.
- Numbers: unknown
- What we take for WingBound: the wild dragon spirals in, folds its wings in the dive, then flares with the chest up and legs reaching (T-051, `LandingPath`, `ConfigDragon.Landing`). The Roblox reference games were not checked for this.

### Balancing on a beam: how people really do it  (2026-12-28, Lead Animator)
- Source: https://pmc.ncbi.nlm.nih.gov/articles/PMC5758518, https://www.frontiersin.org/articles/10.3389/fnhum.2018.00008/text
- What they do: trunk rotation does most of the correcting. Arm movements are large and never the same twice. Close to falling, the free leg swings out to the side.
- Numbers: unknown
- What we take for WingBound: every correction travels hips, chest, arms; no two steps alike; the free leg flies out in a near-fall (T-076, `ParapetPoses`). No breakdown of a parapet walk in the reference games was found.

### T-094 Giant Dragon Roblox Limits: MeshPart, Skinning, SurfaceAppearance & Mobile LOD  (2026-12-29, 3D Artist)
- Source: Roblox Creator Documentation (`create.roblox.com` — 3D Modeling Specifications, Rigging & Skinning, SurfaceAppearance / PBR Materials, MeshPart RenderFidelity, EditableMesh API). Note: verified via web search of `create.roblox.com`; not yet verified inside live Roblox Studio on a phone.
- What Roblox allows & caps:
  - **Triangles per MeshPart:** Max **20,000 triangles** (~65,535 vertices) per individual imported `MeshPart`; higher counts are auto-decimated by Studio on import.
  - **Meshes per Model:** Multi-mesh `.glb`/`.fbx` imports support up to **200 meshes** in one asset hierarchy via the 3D Importer, so a giant dragon CAN be split into separate `MeshPart`s (e.g., head, neck, trunk, tail, wings, legs) sharing one skeleton if a single mesh ever exceeds 20,000 tris. For Black V4 (`15,542` tris), 1 single `MeshPart` stays safely under 20,000 tris with zero visible part seams.
  - **Max MeshPart size in studs:** **2,048 × 2,048 × 2,048 studs** per `MeshPart`. Even our largest giant dragon (back `36`–`52` studs, wingspan up to `200`–`290` studs) sits well below `2,048` studs and does NOT require splitting for size alone.
  - **Bones & vertex influences:** Max **256 bones** per skinned mesh (our exact 48-bone + `Root` = `49` bones is well under the cap); max **4 bone influences per vertex** (strictly enforced & renormalized; no vertex weights on `Root`). Bones deform visuals only and do not reshape collision geometry.
  - **Texture size & mobile VRAM:** Standalone images support up to **4096×4096**, while `SurfaceAppearance` PBR maps (`ColorMap`, OpenGL `Y+` `NormalMap`, `RoughnessMap`, `MetalnessMap`) are supported up to **2048×2048** (`1024×1024` recommended for mobile VRAM safety; Roblox's dynamic texture streaming automatically downscales mipmaps on low-VRAM phones). Black V4 ships with its approved `2048×2048` maps untouched.
  - **Tiling / repeating UVs with `SurfaceAppearance`:** `SurfaceAppearance` has **NO** built-in `StudsPerTile` property, **but UV coordinates scaled outside `[0, 1]` in Blender DO tile/repeat** seamlessly across a `MeshPart`! However, `SurfaceAppearance` only uses ONE UV channel (so a single `SurfaceAppearance` cannot combine a tiled detail map with a separate `[0, 1]` macro color map without either (a) splitting body zones into sub-meshes with separate `SurfaceAppearance` tints via `SurfaceAppearance.Color`, (b) baking a 2K/4K macro map + separate tiled detail meshes, or (c) using `MaterialVariant` on non-skinned parts; vertex colors do not cleanly blend under full PBR `SurfaceAppearance`). Exact multi-layer blending behavior on skinned `MeshPart`s on phones is unconfirmed in Studio.
  - **LOD & `EditableMesh` on phones:** `MeshPart.RenderFidelity = Automatic` automatically drops geometry LOD at ~250 and ~500 studs (`Precise` disables LOD at higher mobile GPU cost); swapping a ~100k multi-mesh near rig for a single ~15k far model beyond ~150 studs is a clean script-driven LOD option when needed. `EditableMesh` is intended for runtime procedural geometry edits and hits mobile memory/batching caps rapidly when combined with multiple `SurfaceAppearance` instances, so it is **not** recommended over standard rigged `MeshPart`s + distance LOD swap for giant dragons.
- What we take for WingBound: Black V4 (`15,542` tris, `36` studs back height, ~`165` stud wingspan, `49` bones, `<=4` influences/vert, existing `2048×2048` PBR maps) fits cleanly inside a **single skinned `MeshPart`** well under every Roblox limit (`20,000` tris, `2,048` studs, `256` bones) with zero part-boundary seams. Future ultra-detailed giants (>20k tris) can split into modular skinned `MeshPart`s sharing the same 48-bone rig + a single-mesh far LOD beyond 150 studs.

# WingBound style guide: DRAFT, needs Pedro's sign-off

For the world (code) and the dragons (Blender). Updated 2026-12-26 (T-027): Pedro wants it **realistic and epic**, with the dragon picture `art/concepts/dragon_03_red_epic.png` as the standard ("thats how i like it"). Numbers are starting defaults, not measured on a phone.

**Look:** grounded, weighty fantasy that kids can still read on a phone: matte natural materials, deep but not black shadows, warm low sun against cool haze, big silhouettes. No gore. Other concepts set layout and emblems only.

## Shapes
- Big forms first, then one layer of detail (plates, ledges, battlements). Nothing thinner than 0.5 stud.
- Break every large flat face: no bare box longer than about 40 studs in view.
- Friendly characters rounded; threats (raiders) angular and red. Original emblems only (chevron, wing, diamond).

## Colors
- Emblem hues from `art/concepts/palettes.json`; stone, wood and sky from the brief below. The chosen picture wins over the palette file for the red dragon.
- Meaning: college = grey stone + **blue** banners; outpost = sandstone + **red** banners (enemy); gold = goal or marker.
- No pure black or pure white areas. No plain grey dragon (reserved).
- On screen, red flash = unparryable and white flash = parry it: never use flashing red or white as decoration.

## Lighting
- One late golden afternoon everywhere (values in brief item 1). Shaded sides stay readable.
- Neon only on small things (eyes, runes, flame cores). At most about 8 real PointLights in view, no light shadows.

## Phone readability
- A silhouette must be recognisable at about 100 studs, checked as a solid black render about 100 px wide.
- Path and goal are lighter or warmer than what surrounds them. Keep fight floors flat and clear of clutter.
- Color is never the only difference: horns and tail tip differ per dragon.

## Dragons (match the chosen picture)
- Semi-realistic and muscular: big wedge head with brow, separate jaw and cheek spikes; thick S neck; deep, wide chest; heavy legs; wings about twice body length with tapered bones and smooth scalloped edges; C-curled tail; raised saddle behind the neck.
- Overlapping scale plates as real geometry on throat, chest, shoulders, thighs and tail.
- Matte: roughness 0.75 body, 0.85 membrane, 0.4 claws. Red: body `#6E2222`, ridges `#8A2E2A`, crevices `#3A1012`, membrane `#5E1E1C`, horns `#3A1A18` with dull `#B5502A` tips. No glossy plastic, no bright scarlet.
- Under **20,000 triangles** each; baked 1024 px albedo, normal and roughness. Rig bone names follow the slice contract.
- The other five follow only after red passes, from their T-026 references.

| Body | Colors | Scale | Horns / tail tip |
| --- | --- | --- | --- |
| Small | Green, DarkNavyBlue | 0.85 / 0.90 | swept ridged / diamond spade; needle + cheek fins / two vertical fins |
| Medium | Brown, Red | 1.0 / 1.05 | ram curl / rock club; flame curve + crest / barbed spearhead |
| Large | White, Black | 1.3 / 1.35 | antler crown / crystal fork; heavy bull / twin bone flange |

## World rules
- Under **3,000 parts** (903 at the last QA count; the brief adds about 900, estimated). All anchored.
- Since 2026-12-27 (Pedro asked for realistic textures and detailed models): own materials `WB_*` (MaterialVariants) and ForgeGUI models in `ServerStorage.WorldModels` are used, saved in `WingBound_BASE.rbxl`. Keep models light (pine 1,500 triangles, boulder 900).
- Decor: `CanCollide`, `CanQuery`, `CanTouch`, `CastShadow` off.
- Do not change markers, walkable tops, jump gaps, the TrainingYard or combat floors.

## World brief: ten changes, biggest gain first
Seen in QA shots (bridge start only): flat navy slabs for cliffs, a flat white mist floor, cube flames, plain red boards. Woods, yard and outpost were judged from code, not seen.

1. **Golden-hour lighting.** New preset `Epic` in `ConfigWorld.Lighting`, set active (old presets stay). ClockTime 16.3, Latitude 38, Brightness 3, Exposure 0.1, Ambient (70,74,88), OutdoorAmbient (128,134,150), ColorShift_Top (255,214,170), ColorShift_Bottom (0,0,0), ShadowSoftness 0.2, EnvironmentDiffuseScale 1, EnvironmentSpecularScale 1 (add both to `WorldLighting`). Atmosphere: Density 0.32, Offset 0.1, Color (199,182,170), Decay (92,108,140), Glare 0.35, Haze 1.8. Bloom 0.35 / 20 / 1.8. ColorCorrection: Contrast 0.12, Saturation 0.02, Tint (255,248,240). SunRays 0.06 / 0.6.
2. **Sky.** `Clouds` under `Workspace.Terrain`: Cover 0.62, Density 0.35, Color (255,236,214). `Sky.SunAngularSize` 16.
3. **Rock cliffs** (all areas). Replace canyon walls, woods rim, mesa sides and sky crags with Terrain: per old slab, one `FillBlock` core of Rock plus 6 to 10 `FillBall` (radius 10 to 22, seeded) on the face, Slate patches, Grass cap 4 studs. `SetMaterialColor`: Rock (104,94,86), Slate (84,80,84), Grass (84,100,52), Ground (112,88,62). Keep rock 8 studs clear of paths; clear only the slice regions before refilling.
4. **Chasm depth** (bridge). Lower mist plane (120,136,160), opaque; upper plane transparency 0.75. About 30 drifting emitters (`rbxasset://textures/particles/smoke_main.dds`): Size 30, Transparency 0.85, Rate 0.3, Lifetime 12, Speed 2.
5. **Stone palette.** StoneDark (82,76,72), StoneMid (122,112,100), StoneLight (158,146,128), LimestoneCap (184,166,136). Walls `Brick`, floors `Cobblestone` or `Pavement`, trims `Limestone`, roofs `RoofShingles` (58,62,74). Vary each block's brightness by up to 6% (seeded).
6. **Bridge structure.** Under every deck 4 studs or wider: two angled braces (2x2, 45 deg) and a keel. On causeways: 1.2-stud posts every 8 studs with broken gaps, a few rubble wedges at edges, never in the path. Checkpoint neon pad 7.5 -> 3 studs.
7. **Real fire** (all braziers). Neon core 1.8 -> 0.6 studs. Flame emitter `rbxasset://textures/particles/fire_main.dds`: Size 1.6 -> 0, Lifetime 0.6, Rate 12, Speed 3, color (255,190,90) -> (220,80,30), LightEmission 0.8. Light color (255,158,72), Brightness 2.2. Lamps and pads use the same warm color.
8. **College silhouette** (yard, gate). Towers: pyramid roofs from wedges (height 12), 4 buttresses each, warm window slits 0.6x3 (255,180,90). Walls: merlons 2.5x3x5 every 6 studs, buttresses every 20. College banners blue (41,92,158) with gold (227,182,75) trim and a forked bottom made of 2 wedges, 4x9.
9. **Woods.** Pine = trunk (Wood, (72,52,38)) + 2 four-sided pyramid tiers from `CornerWedgePart`, widths 12 and 8 x scale, greens (44,70,42) / (58,84,46), scale 0.9 to 1.9. Add 40 mossy boulders off trails, 3 fallen logs, and a ring of taller pines at the rim. Floor (70,86,46) with `Ground` patches, path (118,94,68). Clearing centers stay empty.
10. **Outpost as an enemy fort.** Weathered sandstone (160,136,104) with dark timber (78,54,38). Sharpened palisade posts on walls (wedge tips), tower roofs, red (181,46,42) torn banners, 2 smoke columns behind the keep (smoke texture, Size 8 -> 20, Rate 2), ember particles at boss braziers. Courtyard and dais floors stay flat and empty.

**Check after building:** FPS on a phone preset and a real phone (target 30+), white and red attack flashes still obvious in the new light, path readable at every checkpoint.

## Concept sheets: do not copy these
- The first six dragon sheets are cartoon style: replaced by the chosen picture and T-026. White needs a distinct tail tip; Black must not have a metal axe tail.
- Woods picture: too dark and dense for phones. Bridge picture: too wide and railed for the obby. Outpost picture: too many small props.

## Open for Pedro
Sign off the guide; species names (placeholders in `art/concepts/INDEX.md`).

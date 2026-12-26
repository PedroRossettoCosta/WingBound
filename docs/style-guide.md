# WingBound style guide: DRAFT, needs Pedro's sign-off

For T-011 (world, built by code) and T-012 (dragons, Blender). Written 2026-12-26 from `art/concepts/`. Every number is a starting default, not yet measured on a phone.

**Look:** chunky, bright, friendly fantasy for kids on phones. The concepts set mood, shape and color. They do **not** set detail level: no drawn scales, ink outlines, wing veins or painted light.

## Shapes
- Big simple forms, flat or lightly faceted. Nothing thinner than 0.5 stud (dragons: horns, spars, claws included).
- Belly: 5 to 8 large plates. Wings: 3 spars, one flat membrane (double-sided), a few big scallops.
- Characters and dragons: rounded, large head and eyes. Threats (raiders): angular, red. No gore.
- Weathering, props and banners: few and large. Original emblems only (chevron, wing, diamond).

## Colors
- Source: `art/concepts/palettes.json`. Do not invent new hues.
- Meaning: college = grey stone + **blue** banners; outpost = sandstone + **red** banners (enemy); gold = goal or marker.
- No pure black or pure white areas. No plain grey dragon (reserved).
- On screen, red flash = unparryable and white flash = parry it: never use flashing red or white as decoration.

## Lighting
- One sunny day everywhere (ClockTime about 14), soft shadows, bright ambient so the shaded side stays readable. Light haze for depth.
- Woods: a bit dimmer and greener, never dark. No volumetric god rays.
- Neon material only on small things: eyes, runes, lantern and brazier flames. At most about 8 real PointLights in view, no light shadows.

## Phone readability
- A silhouette must be recognisable at about 100 studs, checked as a solid black render about 100 px wide.
- Path and goal are lighter or warmer than what surrounds them. Keep fight floors flat and clear of clutter.
- Color is never the only difference: horns and tail tip differ per dragon.

## Dragons (T-012)
- 3 bodies, under **10,000 triangles** each including its horns, tail and wings (aim 6,000 to 8,000).

| Body | Colors | Scale | Horns / tail tip |
| --- | --- | --- | --- |
| Small | Green, DarkNavyBlue | 0.85 / 0.90 | swept ridged / diamond spade; needle + cheek fins / two vertical fins |
| Medium | Brown, Red | 1.0 / 1.05 | ram curl / rock club; flame curve + crest / arrow barb |
| Large | White, Black | 1.3 / 1.35 | antler crown / crystal fork; heavy bull / twin bone flange |

- Variants = same body with swappable horn, crest and tail-tip meshes.
- One mesh per color slot (scales, ridge, belly, membrane, horns, eyes), flat colors, no textures, so code can recolor them.
- Leave a clear saddle spot behind the neck: no spikes where the rider sits. Wings, jaw, neck, tail and legs as separate pieces with sensible pivots.

## World (T-011)
- Under **3,000 parts** total, all anchored (rough split: bridge 400, yard 400, woods 900, outpost 900, scenery 400).
- Built-in materials only: SmoothPlastic, Slate, Cobblestone, WoodPlanks, Grass, Rock, Fabric.
- Small decor: `CanCollide`, `CanQuery` and `CastShadow` off.
- Trees: trunk + 2 or 3 cones, 4 parts at most. No individual ferns or grass parts.
- Bridge: narrow, open edges so a fall is possible; rails only as posts at the 3 checkpoint arches.
- Landmarks seen from the air: college tower with blue banner, outpost tower with red banner, 4 braziers on the landing pad.

## Where the concepts break this guide
Use the palette and silhouette, not these details.

| Image | Problem | Do instead |
| --- | --- | --- |
| All 6 dragons | Hundreds of drawn scales, outlines, veins, thin claws and spines; no saddle spot | Rules above |
| All 6 dragons | Similar pose and proportions, so the 3 sizes do not read | Follow the body table |
| `dragon_05_white_blue_eyes` | No distinct tail tip; pale scales vanish against sky and can read as grey | Crystal fork tail, blue membranes and horn accents |
| `dragon_06_black` | Tail ends in a metal axe blade: reads as a man-made weapon | Blunt twin bone flange in horn color |
| `dragon_04_dark_navy_blue` | Dark body may sink into the Woods; glowing wing cracks | Bright belly and eyes; no wing glow |
| `place_02_bonding_woods` | Dark, cinematic, god rays, dense foliage (too costly); perched dragon is a greyish color in no variant | Brighter, sparse trees; use one of the 6 dragons |
| `place_03_bridge_and_yard` | Wide fully railed bridge (no fall risk); very dense fortress and backdrop | Narrow open bridge; simple walls, few towers |
| `place_01_outpost` | Mild: too many stones, crates and fences for the budget | Large blocks, a few props |

`dragon_01_green`, `dragon_02_brown` and `dragon_03_red` break nothing beyond the two "all 6" rows (green: check it stands out on grass).

## Open for Pedro
Sign off the guide; the white and black tail changes; species names (placeholders in `art/concepts/INDEX.md`).

# T-078 Look of the small parapet

Replaces the T-055 look. Plan and contract: `docs/parapet-steps-plan.md`. Mood: **the last thin rib of a fallen bridge, high over golden mist.** Scary, old, beautiful from a close low camera. The walking line is always the clearest thing on screen.

Sizes are in studs as width (X) x height (Y) x length along the path (Z). Colours are `ConfigWorld.Palette` names. Starting values, not tried in Studio.

## Layout (gatehouse stays; everything moves towards it)
| Stand (`topCenter`) | Z | Y | Size |
| --- | --- | --- | --- |
| `GatehousePlaza` | 99 | 32 | unchanged (south edge Z 108) |
| `Checkpoint3` | 142 | 34 | 9 x 6 x 8 |
| `Checkpoint2` | 180 | 35 | 9 x 6 x 8 |
| `Checkpoint1` | 218 | 33 | 9 x 6 x 8 |
| `StartTerrace` | 262 | 32 | unchanged 22 x 6 x 20 (north edge Z 252) |

This gives four stretches of 30. Move with it: `START_MARKER_POS` to Z 266, `StartBackWall` to Z 271.2, `StartEntryArch` to Z 253, start braziers to Z 256, `CORRIDOR_MAX_Z` to 296. Gaps: 6 long, on stretches 2, 3 and 4, starting 59% along. Bend at most 1.5.

## The beam
| Piece | Size | Colour, material | Notes |
| --- | --- | --- | --- |
| Deck stone (`Deck`) | 1.2 x 1.4 x 2.0 to 2.6 | `StoneMid`, Slate | Single stones with 0.08 joints. **All tops exactly on the path line**: no tilt, no height steps, so feet plant cleanly. Yaw ±2 degrees, lower faces may differ by 0.4. Only part that collides. |
| Worn path, on each stone | 0.55 x 0.05 x (stone length - 0.2) | `StoneLight`, Slate | Flush on top: the line people walked for centuries. This is the readability line. Tag it `ParapetDeck` too, so it gets wet. |
| Broken edge chips (24) | wedges 0.25 to 0.45 x 0.4 to 0.9 x 0.6 to 1.4 | `StoneDark`, Rock | On the sides, top 0.15 to 0.5 **below** the walking top. Uneven, more on stretches 3 and 4. |
| Moss (12) | 0.1 x 0.5 to 1.0 x 1 to 2 | `ForestMoss`, Grass | On side faces only, never on top. |
| Arch under each stretch | 2 wedges at each end, 1.0 x 5 x 8, and 1 keystone 1.0 x 1.2 x 2 | `StoneDark`, Cobblestone | A thin open arch, no middle pier: air under the feet. Never wider than the deck. No arch under a gap. |

Stretch 1 is the calmest: fewer chips, whole stones. Each later stretch looks more ruined; the walking top stays the same.

## Gaps (3)
- Two gold lips: 1.2 x 0.15 x 0.4, `CheckpointGlow`, Neon, flush on the break.
- Each side: 1 wedge 1.2 x 2 x 1.5 biting downwards; 3 tilted shards 0.5 x 1.2 x 0.8 hanging 2 to 5 below, `StoneDark`, Rock (3 per gap, shared between sides).
- One lamp per gap, on a broken column 6 to the side, its flame 0.5 above deck height: it lights the edge without blocking the camera.

## Checkpoint stands (about 9 x 8)
- Slab `StoneMid` Cobblestone with the existing glowing pad and support pier. Replace the wide arch: it does not fit.
- Two broken pillars at the back corners, 1.2 x 4 to 7 x 1.2, uneven heights, `StoneDark`, one with a `LimestoneCap` top.
- One small brazier (`FlameGold`) and one torn `BannerBlue` banner, both at the corners. Leave the middle 5 wide clear, front to back.

## Drop, mist and light
- Keep `MIST_Y`, `FALL_Y` and the golden `Epic` preset. The low sun ahead-left already rims the beam.
- Depth comes from scale: 12 dark ruin stumps (3 to 6 wide, `CliffSlate`, Slate) 8 to 30 to the sides, tops at Y 12 to 22, at different heights, poking out of the mist. No collision.
- Put two or three of the existing fog banks between Z 110 and 250. Fog stays under Y 28 so the beam stands clear against it.
- Contrast: dark sides and arches, pale mist below, light worn line on top.

## Camera-safe space
The new camera is close, low and not straight behind. Along every stretch, **nothing above deck height within 8 studs of either side** (lamps sit below it, except the 0.5 flame tip at 6). Check `SpineSpire` banners and cliffs against this.

## Wet, rain, wind
Unchanged: `ParapetController` and `ConfigParapet` own them. Just keep the `ParapetDeck` tag on deck stones and worn path. Remove the old T-048 wall code (piers, `Course`, brackets).

## Budget (phone)
| What | Parts |
| --- | --- |
| Deck stones (about 51) | 51 |
| Worn path | 51 |
| Edge chips | 24 |
| Arches | 20 |
| Gap ends (3 gaps x 7) | 21 |
| Checkpoint and start dressing | 40 |
| Gap lamps (3 x 4) | 12 |
| Ruin stumps | 12 |
| Moss | 12 |
| **Total** | **243 (limit 250)** |

At most 6 PointLights (3 gap lamps, 3 braziers), no shadows from lights. `CastShadow` only on deck stones. All but `Deck`: `CanCollide`, `CanQuery`, `CanTouch` false. Cliffs, mist and fog are not counted.

# T-055 Look of the parapet (for T-048)

The idea: an old, narrow stone wall on broken arches, high over the mist. **The walking line must always be the clearest thing on screen.** Colours are `ConfigWorld.Palette` names. These are starting values, not tried in Studio.

## Stone

| Piece | Size (studs) | Colour, material | Notes |
| --- | --- | --- | --- |
| Deck stone (walk on it) | 2.4 wide, 1.6 thick, about 10 long | `StoneMid`, Slate | Overlap 0.3 along the path so curves show no cracks. Top surface smooth and continuous, no curbs, posts or rubble on it. Only part that collides. |
| Under-course | 1.8 x 1.0, under the deck | `StoneDark`, Cobblestone | Only next to piers and gaps (the "worn wall" look). |
| Arch pier | 3 x 3, down to `MIST_Y - 12` | `StoneDark`, Cobblestone | One every 36 to 44 studs. |
| Arch curve | 2 wedges from each pier up to the deck, about 8 long, 7 deep | `StoneDark`, Cobblestone | Never wider than the deck. |

Keep the deck darker than the pale mist below: do **not** use `LimestoneCap` or `StoneLight` for the deck.

## Broken gaps (3)
- Gap about 8 studs (the leap is scripted, so tune by eye).
- Both ends ragged: 2 wedges biting down and 3 small tilted blocks hanging 2 to 6 studs below the break, `StoneDark`, Rock. Nothing above deck height.
- A gold lip on each edge so the gap reads from far away: 2.4 x 0.2 x 0.6, `CheckpointGlow`, Neon.
- No arch under a gap: open mist.

## Lamps (about 10)
- Start of each parapet, one before each gap, one halfway. Beside the wall, 2.5 studs out, never over the path.
- Post 0.4 x 4 x 0.4 `IronDark` Metal, held by the arch pier; a 0.9 cube `FlameGold` Neon on top. 3 parts with a small `IronDark` cap.
- At most 8 PointLights (range 16, brightness 1.2), no shadows, no Fire particles.
- Keep the existing pier braziers and banners as the big landmarks.

## Wet stone (rain)
Client only, on the deck stones: tween over 1.5 s to **Color x 0.6, Reflectance 0.18** (keep Slate). Dry back over 6 s. No puddle parts.

## Rain
- One flat invisible part (40 x 1 x 40) 18 studs above the camera, following it, one ParticleEmitter: built-in texture `rbxasset://textures/particles/sparkles_main.dds`, colour 200,215,235, Transparency 0.45, Size 0.18, `Squash` 3 (stretched), `Orientation = VelocityParallel`, Speed 55 down, Lifetime 0.5, Rate 220.
- Screen: tween a client ColorCorrection to Saturation -0.15, TintColor 220,228,240. Sky and fog stay.
- During a gust the rain leans with it (Acceleration sideways, about 40).

## Wind streaks
- Screen lines, not world particles: 12 thin white frames, 2 px high, 18 to 35% of screen width, crossing **from the gust's side** in 0.35 to 0.5 s.
- Only in the top and bottom thirds (y < 0.33 or > 0.67), so the character, path and balance meter stay clear.
- Warning (1 s): 4 lines, Transparency 0.55. Push: all 12, Transparency 0.35. Fade out in 0.2 s.
- The arrow and word come from `BalanceGauge` (T-054): use `BannerGold` with a dark stroke.

## Budget (at most 250 parts)
| What | Parts |
| --- | --- |
| Deck stones (about 860 studs) | 90 |
| Arch piers and curves (22 piers) | 66 |
| Gap ends and gold lips (3 gaps) | 36 |
| Lamps (10) | 30 |
| Under-course | 20 |
| **Total** | **242** |

`CastShadow` only on deck stones. Everything except the deck: `CanCollide`, `CanQuery`, `CanTouch` false. The chasm cliffs, mist and fog stay as they are and are not counted.

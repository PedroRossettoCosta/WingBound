# Demo 2 look (S6)

All values are untested starting points: not seen in Studio. Judge them on a phone-sized window.

## 1. Combat effects

Most of these keys already exist in `Config.Impact`; change the number. "code" = needs a small change in `FXController` or `AnimController`.

| Effect | Key | Now | New | New on heavy / finisher |
| --- | --- | --- | --- | --- |
| Hit stop (s) | `LightStop` / `HeavyStop` | 0.05 / 0.09 | keep | keep |
| Damage flash (s) | `Flash` | 0.10 | keep | 0.12 (code) |
| Damage flash colour | `COLORS.Hit` | 255,60,60 | **230,25,40** | same |
| Damage flash fill transparency | code | 0.12 | 0.25 | 0.10 |
| Trail life (s) | `TrailLifetime` | 0.095 | 0.08 | 0.11 |
| Trail width (of blade span) | `TrailWidth` | 0.15 | **0.10** | 0.18 |
| Trail taper | code, `WidthScale` | w to 0 | keypoints (0, w), (0.5, 0.45w), (1, 0) | same |
| Trail opacity | `TrailOpacity` | 0.54 | 0.60 | 0.75 |
| Trail colour, light | code | white to 170,200,255 | 255,255,255 to 190,215,255; LightEmission 0.6, LightInfluence 0 | 255,240,200 to 255,170,60 |
| Sparks, count | `Sparks` / `HeavySparks` | 7 / 14 | 8 | 18 |
| Sparks, speed | `SparkSpeed` / `HeavySparkSpeed` | 8-15 / 14-23 | 10-18 | 16-28 |
| Sparks, size | code | 0.38 to 0 | 0.35 to 0 | 0.55 to 0 |
| Sparks, spread / life | code | 30 deg / 0.09-0.23 | 22 deg / 0.08-0.20 | same |
| Flash of light | `LightRange`, `Brightness`, `LightTime` | 7, 2.4, 0.08 | 7, 2.0, 0.08 | 10, 3.5, 0.08 |
| Speed lines (heavy and finisher only, as now) | `LineSpeed`; size in code | 19; 0.032 thick, 1.6/i long | 24; 0.05 thick, lengths 2.4, 1.6, 1.0 | - |
| Dust at feet | `DustCount`; size in code | 6; 0.42 to 1.5 | none | 10; 0.6 to 2.2, life 0.30-0.50 |
| Camera kick along the cut (studs) | `LightKick` / `HeavyKick` | 0.13 / 0.28 | 0.15 | 0.40 |
| Camera kick time (s) | `KickTime` | 0.14 | keep | keep |
| Flinch roll (deg) | `FlinchRoll` | 13 | 16 | - |
| Push on finisher / heavy | `PushDistance`, `PushTime` | 3.6, 0.20 | keep | keep |

Parry: 14 gold sparks (255,225,70), light 3.5. Block: 6 blue sparks (120,170,255), light 1.5.

`ReducedMotion = true` keeps: hit stop, flash, trail, sparks. It drops: camera kick, speed lines, light flash (already so in code).

### White, orange and red must not be confused
Today unparryable is 255,91,16 and damage is 255,60,60: close. Separate them by shape as well as colour (code).

| Meaning | On whom | Look | Timing |
| --- | --- | --- | --- |
| Parry it | attacker | white **outline** + faint fill (0.65) | holds through the windup, off at contact (no fade) |
| Dodge it | attacker | **orange 255,150,0** outline + faint fill (0.75) | same |
| Damage taken | victim | solid **red fill, no outline** | 0.10 to 0.12 s, fades |

## 2. Light look "Bright" (next to today's golden afternoon)

Add as `ConfigWorld.Lighting.Presets.Bright`, same keys as `Epic`; `Epic` stays unchanged. Based on Capi #73, softened: #73's contrast 0.5 and saturation 0.5 are already in `CapiHighContrast` and risk crushing the parry, dodge and damage colours.

| Key | Golden (`Epic`, today) | **Bright** |
| --- | --- | --- |
| ClockTime / GeographicLatitude | 16.3 / 38 | 14.2 / 38 |
| Brightness / ExposureCompensation | 3 / 0.1 | 3.4 / 0 |
| Ambient | 70,74,88 | 124,145,170 |
| OutdoorAmbient | 128,134,150 | 160,175,220 |
| ColorShift_Top / Bottom | 255,214,170 / 0,0,0 | 255,242,222 / 90,100,120 |
| ShadowSoftness | 0.2 | 0.6 |
| Atmosphere Density / Offset | 0.32 / 0.1 | 0.24 / 0.15 |
| Atmosphere Color / Decay | 199,182,170 / 92,108,140 | 190,210,240 / 126,148,188 |
| Atmosphere Glare / Haze | 0.35 / 1.8 | 0.15 / 1.0 |
| Bloom Intensity / Size / Threshold | 0.35 / 20 / 1.8 | 0.6 / 24 / 2.0 |
| Contrast / Saturation | 0.12 / 0.02 | 0.2 / 0.22 |
| TintColor | 255,248,240 | 250,246,255 |
| SunRays Intensity / Spread | 0.06 / 0.6 | 0.06 / 0.65 |
| EnvironmentScale / SunAngularSize | 1 / 16 | 1 / 12 |
| CloudCover / CloudDensity / CloudColor | 0.62 / 0.35 / 255,236,214 | 0.5 / 0.3 / 255,255,255 |

- Keep `LightingStyle = Realistic` and the sky that is in the place (no new skybox).
- To compare in one fight, a key that swaps the two presets would help (Developer), like P for sword sets.
- Seen in the recording (golden): the training yard sits in a flat blue shadow. `Bright` should lift it; check that white telegraphs still read on the pale bridge and yard stone.

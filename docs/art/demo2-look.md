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

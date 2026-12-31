# T-099 Look upgrade (for the Developer)

From Pedro's 15 frames (technique only; frames stay out of git). Golden light stays the main mood. Values are starting points, **nothing tested in Studio**. Docs read 2026-12-30: [SurfaceAppearance](https://create.roblox.com/docs/art/modeling/surface-appearance), [Terrain](https://create.roblox.com/docs/reference/engine/classes/Terrain), [post effects](https://create.roblox.com/docs/environment/post-processing-effects), [lighting](https://create.roblox.com/docs/environment/lighting). They list **no** motion blur, ambient occlusion, subsurface scattering or mirror reflections. "Low" = one Config switch, on by default on touch.

Sorted by visible gain per cost. **1 to 5 are the FIRST FIVE.**

| # (ref) | What Roblox has | We do, start values | Where | Phone cost / Low |
| --- | --- | --- | --- | --- |
| **1 Dragon skin** (14, 15) | SurfaceAppearance roughness, metalness, normal maps; `Color` tints the colour map | **Black reads as brown metal:** re-export maps with metalness 0 and roughness never below 0.75 (claws, eyes lower); `Color` (205,218,255). Shape and colour stay. Check the normal map is imported. Set `Color` in the place or model; scripts may not be able to (docs disagree). | dragon skin | none / same |
| **2 Golden sunset + fire glow** (4, 1) | Atmosphere, Bloom, SunRays, Clouds | On `Epic`: Atmosphere Density 0.36, Haze 2.3, Color (250,205,165), Decay (130,105,165) for orange into purple; OutdoorAmbient (150,148,172) so shadows go cool; Bloom 0.55 / 24 / 1.5; SunRays 0.14. Fire: Neon core, `LightEmission` 1. 8 small birds circling far off. | all | very low / no SunRays, no birds |
| **3 Valley depth** (13, 12) | Atmosphere only (no volumetric fog); Terrain or meshes (no displacement) | Two rings of jagged ridges at 900 and 1600 studs, 120 to 260 high, uneven peaks, no collision, far ring paler. 3 or 4 soft fog banks low in the valley. | valley, citadel, bridge | low / one ridge ring |
| **4 Speed** (8) | No motion blur | Camera FOV 70 to 84 with speed (ease 0.4 s), 10 thin screen-edge lines above 80% speed, slight shake in dives. ReducedMotion keeps FOV change at half, no shake. | flight | very low / no lines |
| **5 Sun through wings** (9) | No scattering. SurfaceAppearance emissive: mask, `EmissiveStrength`, `EmissiveTint` | Paint an emissive mask on membrane only (brighter between veins, off on bones): tint (255,120,50), strength 0.35; Black (170,120,255) at 0.2. If scripts can change strength, raise to 0.6 when the camera looks toward the sun through the wing. | dragon skin | low / strength 0 |
| 6 Water (3) | `Terrain.WaterReflectance` 0 to 1, colour, transparency, waves. A true mirror of cliffs or dragon is not documented | Reflectance 1, Transparency 0.15, WaveSize 0.05, WaveSpeed 6, WaterColor (28,72,88). | valley | low / waves 0 |
| 7 Grass (2) | `Terrain.Decoration`, `GrassLength` 0.1 to 1 | Decoration on, GrassLength 0.45 on Grass terrain; keep the landing field and trial ground short enough to read danger marks (check in Studio). | valley | medium to high / Decoration off |
| 8 Cliffs (5) | Terrain voxels, MeshParts | Break flat cliff faces into ledges and columns at three sizes; our own shapes. | valley, bridge | medium / fewer ledges |
| 9 Cracks, moss, rust (6) | MaterialVariant in MaterialService | Our own textures (Blender, no downloads): mossy stone, cracked stone, rusty iron. Moss patches on north faces. | citadel, bridge | low to medium / built-in materials |
| 10 Dark creases (11) | No AO setting | Bake AO into dragon colour maps (soft, 30%); world: darker stone strip at wall feet and under ledges. | dragon, citadel | none / same |
| 11 Ground shadow (10) | Realistic lighting shadows, `ShadowSoftness` | `LightingStyle = Realistic`, softness 0.35, dragon `CastShadow` on. If the shadow drops out in flight, a soft disc under the dragon by raycast, width = 0.6 x wing span. | flight, field | low / disc only |
| 12 Wet rock (14) | Per-part material and `Reflectance`; terrain cannot be wet in spots | Rocks by water and rain: colour x 0.6, Reflectance 0.15 (as the parapet rain does); dry stone 0. | valley, bridge | very low / same |
| 13 Depth of field (7) | DepthOfFieldEffect (per player on Camera) | Only in scenes (landing, roar, bonding): focus on the dragon, FarIntensity 0.25, InFocusRadius 40, NearIntensity 0. Never in play: danger must stay sharp. Verify names in the class reference. | scenes | medium / off |

**Black, if still brown after #1:** lower `EnvironmentSpecularScale` 1 to 0.6 (it mirrors the warm sky) before touching the sun colour.

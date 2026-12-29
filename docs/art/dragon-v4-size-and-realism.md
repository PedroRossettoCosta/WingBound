# T-094 New dragons: sizes and realism rules

Replaces the look of `dragon-v3-look.md`. The 48-bone skeleton and the motion stay. Pedro's photos come later and guide mood, build and skin (never a copied film or game design).

## Sizes

![sizes](dragon-sizes.png)

Studs in game. Calculated from the V2 Black build bounds x `size` x `ModelScale` 0.58 and read off its side render; **not measured in Studio**, so treat as ±10%. Player: 5.2.

| Dragon | `size` | Back (saddle) | Head (skull) | Wing top (raised) | Nose to tail |
| --- | --- | --- | --- | --- | --- |
| today's Black | 1.24 | 6 | 8.5 | 18 | 19 |
| Brown | 1.7 | 8.5 | 12 | 25 | 26 |
| Green | 1.9 | 9.5 | 13 | 27 | 29 |
| Navy | 2.1 | 10.5 | 14 | 30 | 32 |
| Red | 2.4 | 12 | 17 | 35 | 36 |
| White | 2.75 | 14 | 19 | 40 | 42 |
| Black | 3.2 | 16 | 22 | 46 | 49 |

I raised the small ones from the first proposal (Brown 1.5 to 1.7, Green 1.7 to 1.9, Navy 1.9 to 2.1, Red 2.2 to 2.4, White 2.6 to 2.75): 1.5 is only 21% taller than today's Black, too little to notice. Black stays 3.2.

## What makes a dragon look like a toy, and the rule instead

| Toy | Rule for the new models |
| --- | --- |
| Big head, big bright eyes | Head (without horns) at most 1/7 of nose-to-tail. Eye width at most 1/10 of head length, set deep under a brow, no flat glowing dot. |
| Short neck, stubby legs, fat body | Neck at least as long as the trunk, tail at least neck plus trunk. Belly clear of the ground by at least 1/3 of back height, legs with visible knees, hocks and knuckled toes. |
| Small wings stuck on | Full span at least 1.6 x nose-to-tail, growing out of a deep chest and shoulder muscle. |
| Tubes, balls at joints, rounded tips | Muscle and bone shape everywhere: tapering limbs, tendons, bony brow, hip and shoulder; sharp horn and claw tips. |
| Scales that grow with the body, one repeated pattern | Scale size is in studs, not in percent: about 0.3 (face) to 1.5 studs (back armour) on every dragon, so big dragons have many more. Three sizes, following the anatomy. |
| Smooth glossy plastic | Rough, matte hide with normal map: folds at joints, creases, scratches, scars, chipped horns. Roughness differs between belly, plates, claws. |
| One clean saturated colour, outlines | Muted earth tones, at least three values: dark back, paler belly, mottling and grime at feet and mouth; horns bone-to-dark. No pure hues, no outlines. |
| Thick flat rubber wings | Membrane reads paper-thin, sagging between fingers, with veins, lighter where light passes, ragged small notches; arm bones thick, finger bones thin. |
| Perfect symmetry | Small asymmetry: a broken horn tip, one torn wing edge, uneven spikes. |

Kids first still holds: fierce and grand, no gore or open wounds.

**Watch:** at these sizes one 1024 texture will look blurred and stretched. The 3D Artist must propose how to keep detail (tiling scale texture or more mesh parts) within current Roblox limits before building.

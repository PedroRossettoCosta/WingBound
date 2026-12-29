# T-094 New dragons: sizes and realism rules

Replaces the look of `dragon-v3-look.md`. The 48-bone skeleton and the motion stay. **Pedro's six photos are the reference for all six dragons** (they replace the old concept pictures). They guide mood, build and skin, never a copied design.

## Sizes (Pedro, 2026-12-29: replaces every earlier number)

![sizes](dragon-sizes.png)

Back height standing, against a player of 5.2 studs. The other columns follow today's proportions (±10%); the build sheets' own proportions win.

| Dragon | Times player | Back | Head top | Nose to tail `L` | Wing span | Front foot | Main claw | Eye |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Brown | 5x | 26 | 36 | 80 | 130 | 8 | 2.5 | 1.2 |
| Green | 6x | 31 | 42 | 95 | 170 | 8 | 2.5 | 1.0 |
| Navy | 7x | 36 | 49 | 110 | 200 | 9 | 3 | 1.2 |
| Red | 8x | 42 | 57 | 125 | 240 | 12 | 4 | 1.5 |
| White | 9x | 47 | 64 | 145 | 290 | 12 | 4 | 1.4 |
| Black | 10x | 52 | 71 | 160 | 290 | 13 | 4.5 | 1.7 |

A player's head reaches about the top of the big dragons' foot and claws.

## Detail for giants

Two distances decide everything: **5 studs** (a player beside a foot or in the saddle) and **300 studs** (the dragon across the field or in the sky).

### From 5 studs
- **Skin in three layers:** big scales as real shape (below), small scales and creases in a normal map, fine grain that repeats. No smooth bare patch larger than the player.
- **Texture:** one stretched 1024 map is not enough (roughly 5 pixels per stud). Use a repeating scale texture every 4 to 8 studs plus broad colour (darker back, pale belly, mud) on a second layer or by vertex colour. Aim 64 pixels per stud or better on feet, neck, shoulders, head. **The 3D Artist must verify how Roblox allows this before building.**
- **Scales (studs):** face 0.5 to 1; feet and shins 0.6 to 1.2; neck and flanks 1 to 2; back armour 2.5 to 4; belly bands 2 to 3 high. Overlapping, with a shadow edge.
- **Claws:** separate solid shapes, curved, growth rings, chipped tips, dirt at the root; knuckle wrinkles and a pad under each toe.
- **Eyes:** a real eyeball with its own small texture (iris rings, slit pupil, one highlight), upper and lower lid, wet against matte skin. Never a flat neon dot.
- **Saddle:** sized to the player, not the dragon: seat about 3 x 2, leather with stitching, buckles, straps round the base of the neck, stirrups. Leave a gap in the crest of about 6 x 8. **Moving the seat to neck or shoulders changes today's "weighted to `Body`" rule: Lead Animator and Developer must agree the bone first** (suggest `Chest`).

### From 300 studs (a phone shows about 1 pixel per stud)
- Shape features at least 5 studs thick or long: horns (base 3 or more), crest spines, tail end (at least `L`/15), claws as a dark foot edge. Fewer, bigger spines beat many small ones.
- Colour in three large blocks (back, belly, wing skin); scale detail disappears, so it must not carry the look.
- Wing finger bones at least 1.5 thick at the tips, or they vanish and the wing reads as a sheet.
- Silhouette test from the Green, Brown, White sheet at 50 px high.

### Cost (proposal, to be verified)
Split the body into several meshes (head, neck, trunk, tail, legs, wings) so each stays inside the triangle limit; about 100k triangles near, a far model of about 15k beyond 150 studs, one dragon near at a time.

## Legs (all six, Pedro: show the knees)

Every leg is a clear zig-zag, never a soft post.

| Hind leg | Rule at rest |
| --- | --- |
| Thigh | Thick muscle from the hip (hip at about 0.85 of back height), running forward and down. |
| Knee | Points **forward**, clearly bent (about 100 to 120 degrees), outside the belly line. Kneecap bulge and skin folds. |
| Shin | Runs back and down, thinner, tendon visible. |
| Ankle | **Raised**, points backward, 0.25 to 0.3 of back height above the ground (7 to 16 studs: over a player's head). Bony heel. |
| Long foot | Slopes down and forward from the ankle, about 0.7 of thigh length. |
| Toes | Only the toes and their pads touch the ground; 4 spread toes with knuckles, plus claws. |

| Front leg | Rule at rest |
| --- | --- |
| Shoulder to elbow | Down and back; elbow points **backward**, clearly bent (about 120 to 140 degrees), with a spur or skin fold. |
| Forearm | Down and slightly forward. |
| Wrist | A visible bend low down (about 0.12 of back height), then a short hand with spread, knuckled toes. |

Bones: thigh `LegB_`, shin `_Shin`, long foot `_Foot`; front the same as upper arm, forearm, hand. **There is no toe bone**, so toes must not bend through the ground when the ankle moves: Lead Animator to check.

**Check:** side view, wings hidden, one near leg in front: all six hind parts can be pointed at, in 1 second.

## What makes a dragon look like a toy, and the rule instead

| Toy | Rule for the new models |
| --- | --- |
| Big head, big bright eyes | Head (without horns) at most 1/7 of nose-to-tail. Eye width at most 1/10 of head length, set deep under a brow, no flat glowing dot. |
| Short neck, stubby legs, fat body | Neck at least as long as the trunk, tail at least neck plus trunk. Belly clear of the ground by at least 1/3 of back height, legs with visible knees, hocks and knuckled toes. |
| Small wings stuck on | Full span at least 1.6 x nose-to-tail, growing out of a deep chest and shoulder muscle. |
| Tubes, balls at joints, rounded tips | Muscle and bone shape everywhere: tapering limbs, tendons, bony brow, hip and shoulder; sharp horn and claw tips. |
| Scales that grow with the body, one repeated pattern | Scale size is in studs, not in percent: see "Detail for giants", so big dragons have many more. Three sizes, following the anatomy. |
| Smooth glossy plastic | Rough, matte hide with normal map: folds at joints, creases, scratches, scars, chipped horns. Roughness differs between belly, plates, claws. |
| One clean saturated colour, outlines | Muted earth tones, at least three values: dark back, paler belly, mottling and grime at feet and mouth; horns bone-to-dark. No pure hues, no outlines. |
| Thick flat rubber wings | Membrane reads paper-thin, sagging between fingers, with veins, lighter where light passes, ragged small notches; arm bones thick, finger bones thin. |
| Perfect symmetry | Small asymmetry: a broken horn tip, one torn wing edge, uneven spikes. |

Kids first still holds: fierce and grand, no gore or open wounds.


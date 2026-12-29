# T-082 Dragon V3 look

Compared: `art/concepts/dragon_03_red_epic.png` with the current Red (`WB_DragonV2_Medium_Red_t030b2_r2_hero.png` and `_side.png`). Keep standing size, feet, saddle place and old joint positions (plan rules).

**How to check:** render V3 Red from the same camera as the current hero render, put it next to the concept at the same body height, plus one side view. Measurements below are ratios in that picture. Colours are pixel averages of the render (lighting included), sampled by eye positions, so ±15 is fine.

## Red: ten differences, most visible first

| # | Now | Wanted | Check |
| --- | --- | --- | --- |
| 1 | Wing arm is a thin, even, straight tube with a ball at the wrist. | Muscled arm: thick at the shoulder, visible elbow bend, tapering forearm, a flat knuckle at the wrist with one hooked thumb claw. Fingers taper to the claws. | Mid-forearm width at least 0.7 of the front lower-leg width; upper arm at least 1.0. No round ball. |
| 2 | Small chest and shoulders: wings look stuck on. | Deep keel chest and a big shoulder muscle that the wing grows out of, flowing into the back. | Side view: chest depth (back to breastbone) at least 1.4 x the current one without moving the feet; no gap or seam at the wing root. |
| 3 | Membrane is one dark flat maroon. | Warm red skin, lighter near the arm and thin parts, darker at the trailing edge, faint veins and creases. Scallops deeper, ending in clear points. | Mid-panel about 85,33,28 (now 39 to 56 red); inner panel near the arm clearly lighter; each scallop at least 0.2 of the finger spacing deep; veins visible at full size. |
| 4 | Face is a flat box with a small dot eye. | Heavy brow ridge over an angled amber eye, shorter deeper snout with nostril bumps, strong jaw, small cheek and chin spikes. | In the hero view the brow shades the eye; the eye reads at quarter size; at least 3 spikes each side on cheek and jaw. |
| 5 | Horns are thin, straight, bunched backwards. | Two thick S-curved pairs: the upper sweeps up and back, the lower out and forward at the tip; dark base fading to orange tip; ridged. | Front view: horns spread at least 1.6 x head width. Base thickness at least 0.25 of head height. Orange tips visible. |
| 6 | Neck is a tube with a jagged strip in front. | Thick at the base, thinner at the head, with broad overlapping breast plates from throat to belly, slightly lighter and warmer. | Neck base at least 1.6 x the width under the head; at least 10 plates, each at least 0.6 of the neck width; no saw-tooth outline. |
| 7 | Same small diamond pattern everywhere. | Raised scale plates in three sizes: big on shoulders and hips, middle on flanks and neck, small on face and legs. Saddle a smooth, low seat. | Big plates read as separate shapes at quarter size; saddle has no sharp peak. |
| 8 | One red all over. | Darker back, flanks and leg backs; warmer lighter chest and throat; near-black claws; dark horn bases. | Chest about 105,45,39, flank about 55,15,13: a clear two-tone at thumbnail size. |
| 9 | Tail is thin with small thorns and a weak tip. | Thick at the root, a row of back plates that shrink toward the end, belly plates, and a broad barbed blade tip with 3 to 5 prongs. | Root at least as thick as the hind thigh is deep x 0.5; tip blade at least 2 x the tail width just before it. |
| 10 | Legs are soft tubes, feet end in long thin claws. | Stockier legs with a clear thigh, knee and hock, small fin spikes at elbow and hock, broad toes, shorter thick claws. | Side view shows both joints on the hind leg; claw length no more than 0.6 of toe length; a fin spike on each elbow and hock. |

**Also for the skeleton (deform test pictures):** wing fully up, fully down and folded; neck, trunk, tail and knees bent. No tears, no see-through skin, no collapsed elbow or wrist, saddle does not stretch.

## The other five (after Red passes)
All inherit Red's fixes 1, 2, 3, 6, 7, 9 and 10 from the shared script. Their own shapes and colours:

| Dragon | Must show (see its `*_epic.png`) |
| --- | --- |
| Green | Tan ridged horns (two pairs, gently curved), sand-tan breast and tail belly plates, green membrane lighter in the middle, leaf-shaped tail fin, brown smooth saddle. |
| Brown | Thick ram horns curling out and forward, chin beard spikes, heaviest plates, stone-like knobbed club tail tip, warm brown membrane. |
| Dark navy blue | Long pale silver straight horns, ice-blue eyes, pale blue-grey breast plates, frill fins at the jaw, forked fin tail, slate-blue membrane. |
| White, blue eyes | Branched antler horns (cream to blue tips), bright blue eyes, pale blue membrane, blue claw tips, forked blade tail. Plates must still separate: shade the joints blue-grey. |
| Black | Largest curled horns, amber eyes, purple-grey breast plates, brown-violet membrane, extra wing-arm spikes, two-blade tail tip. |

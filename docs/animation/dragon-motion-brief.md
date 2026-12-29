# T-084: whole-body dragon motion, who does what

2026-12-28, Lead Animator. Goal and contract: `docs/dragon-v3-plan.md` (read "Motion we want" and "Done when"). Offline only: Blender in the background and `mini.py`. No Studio, no ForgeGUI, no downloads. The 3D Artist's floor is read only.

## Files: one owner each
| Owner | Files |
| --- | --- |
| Lead Animator | `DragonRig.luau` (measures the flight, blends air and ground, old skeleton, `seat`), this file |
| Rook | `DragonFlight.luau`, new table `Fly` in `ConfigDragon.luau` (leave `Air` alone, the old skeleton uses it), `docs/animation/dragon-flight.md` |
| Kestrel | `tools/blender/dragon_standin.py`, `tools/blender/dragon_film.py`, `tools/luau/test_dragon_motion.py`, then `DragonGround.luau`, `DragonActs.luau`, `LandingPath.luau` |

Need something in another file? Tell me, do not edit it. Merge `origin/agent/lead-animator` first: the stubs of `DragonFlight` and `DragonGround` hold the final interface.

## How it works
- A model with bones `Chest` and `Hips` uses the new modules, wild and ridden alike. Any other model keeps the old code, which gives exactly the same joints as before (checked).
- A turn is around the dragon's own axes (X right, Y up, -Z forward) on top of the resting pose, in the frame of the joint before it. So a turn of `Chest` carries neck, wings and front legs.
- `Air` is measured from the root: speed, climb, turn, push, and how the root itself is pitched and rolled. **A ridden root stays level; a wild root is already banked and pitched by `LandingPath`.** The motion adds only what is missing, so that both look the same.
- `Body` pivots at the back (z +1.47 on Red, same point as `Tail1`), not in the middle. Add a shift to `Body` to turn around the middle.
- The rider is moved by `Body` only (`DragonRig.seat`). Keep `Body` calm: at most about 6 degrees of pitch and 0.5 studs of heave per beat. The big movement belongs in `Chest`, `Hips`, neck, tail and wings.

## New joints: where they sit (Red, studs in the game, root on the ground between the feet, x = right)
The bone list stays as planned. `Chest` pivots just behind the shoulders at (0, 3.4, -0.3), `Hips` just in front of the haunches at (0, 3.3, 0.7). `Neck2`, `Neck3` divide neck to head in three. `Tail5`, `Tail6` divide the part behind `Tail4`. Elbow, knee, ankle and fingers go where the mesh bends; elbow and knee are slightly bent at rest, so the bending direction is clear.

## Kestrel
1. **Stand-in, first, today:** `dragon_standin.py <source.glb> <out.glb>` adds the bones above to a copy of `wingbound--artist-3d/art/models/dragons/WB_DragonV2_Medium_Red.glb` and shares out the weights (at most 4 per vertex, smooth at the joints, skin between two fingers to both). Output is not committed; the script is. Rook needs it to see anything, so a rough one within the hour beats a fine one tomorrow. Tell me when it is pushed.
2. **Film:** `dragon_film.py` runs the real `DragonRig` on it and makes GIFs, side and three-quarter behind, ground marks for speed, of six clips: glide, beat, climb, bank, dive, land. Each as a wild dragon (`LandingPath`) and as a ridden one (level root, speeds from `ConfigDragon`, a seated box rider on `DragonRig.seat`). Options: hide the wings; a contact sheet of one wing beat in 8 pictures; pick the model.
3. **Test:** 60 and 30 frames: head against chest up-and-down movement (less than half in steady flight), fastest joint in a frame, wing tip against ground and rider, skin stretch, the old skeleton unchanged, missing bones skipped.
4. **Ground:** `DragonGround`: breathing in the chest (no scaling of bones: turns and shifts), weight shifts, neck and tail alive, feet that stay put with bending knees; crouch and leap; landing taken through ankles, knees, trunk, then neck and tail late. Every act in `DragonActs` must play on the new skeleton at the same times.

## Rook
1. **Study, short:** large bats, eagles, swans, albatrosses. What you took, with links, in `dragon-flight.md`. Write only what you really saw or read.
2. **`DragonFlight`:** down slower and heavier than up; upstroke folds elbow, wrist and fingers; tips and skin late; chest lifted by the downstroke, hips and tail answer later, one wave to the tail tip; neck counters it so the head stays level; head, neck, trunk in that order into a turn, inner wing down, tail as a rudder; glide, climb, dive, brake and hover each clearly different; legs trail with loose feet and swing late; heavier dragons slower and deeper (`body.size`). Judge first with the wings hidden: the body alone must read as flying.
3. No clocks that jump: keep a phase and add to it. Every change of state eased. No frame may turn a joint more than 25 degrees at 30 frames a second.
4. From `left` = 1.2 s on: chest up, wings cupped, legs reaching. The touch-down itself is Kestrel's; agree on nothing yourselves, the blend is mine.

Send me early drafts with a GIF. Own branch, commit often, push, never main.

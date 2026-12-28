# Demo 3: how the Lead Animator judges T-050 and T-051

Read from the base commit on `feat/demo2`, 2026-12-27. The numbers come from copies of the formulas run offline. Nothing here was seen in Studio.
A verdict is **pass**, **fix** (at most 3 corrections) or **redo**. Send branch, commit, stills from the game camera and one close-up.

## T-050 Sword in the hand (Kestrel)

### Verdict on `b3bfe67`: pass, with one follow-up
Judged from Kestrel's stills, the code and my own offline checks. Not run in Roblox, not seen in Studio.

- The handle goes through the fist and the guard sits on its front in idle, block, run and all four styles. The old pictures show it leaving the underside.
- The wrists read as fists at the hits. The new roll adds no jump: the wrist's biggest turn per frame is about the same as in the recordings (85 degrees in `Wild`, before and after), and idle, walk and run loop without a gap.
- Fades from idle into `Wild` swing the blade off its path as much as before (10 degrees on average, 8 with the base commit).
- Draw and sheathe look continuous in the stills. The grip refits when the hand is resized (code read only).

**Follow-up, before phones are tested:** `closeFist` runs the first time each clip is used, all in one frame. The first draw needs six clips, about 890 frames of animation and 725,000 inner steps, which may freeze a phone for a moment. Measure it, then prepare the clips during loading, a few frames at a time.

**Kestrel's four questions**
- Wild heavy touches the head box by 0.03 studs for 4 frames: accepted, too shallow to see.
- `Current` cuts the head in 19 frames instead of 8 in the lights: accepted only while it is an old comparison style. Fix or retire it before players can pick it.
- Block with the left hand off the handle: accepted for now, the pose is unchanged. A block pose with both hands is a separate task.
- More pommel behind small hands: accepted.

**Look for in Studio:** the fist from the game camera, an NPC, a small and a large avatar, the draw, and the first swing after joining.

### First look at the base commit
**The maths holds.** The clips slant the blade 25.0 degrees through the hand. `straighten` turns the hand by exactly that and undoes it in the grip, so the blade keeps its direction and leaves the fist straight ahead. `GUARD_GAP` puts the middle of the guard 0.05 studs in front of the fist.
This assumes the wrist joints have no rotation of their own.

**Check these**
1. The sword now sits further back: about 0.26 studs along the blade and 0.11 to the side for a hand 1 stud deep (assumes 0.15 studs from wrist to hand centre). Tips reach that much less.
2. `tools/mocap/play_sword_set.py` still uses the raw grip from the clip. Its tip, reach and blade-in-body numbers no longer match the game until it copies `straighten` and the new hand position.
3. `HandC0` is worked out once, when the sword is given. If the hand is resized after that, the guard no longer touches the fist. Test small and large avatars, and a respawn with the sword.
4. The placeholder sword still uses `RightGripAttachment`, not the new position. It only matters if `WB_StraightSword` is missing.

**Pass when**
- The handle goes through the middle of the fist and the guard touches its front, from the front, side and behind, in idle, walk, block and all four styles.
- The wrist does not look broken: the hand's new 25 degree turn reads as a natural fist, also at the end of big swings.
- No visible jump of the sword at draw, sheathe, or between idle, attack and block.
- The blade stays out of the body and limbs with the corrected tool.
- Same result on NPCs and on small and large hands.

## T-051 Wild dragon in the air (Rook)

### T-069, verdict on `c581ecc`: pass
QA passed T-051 in Studio with two small things on the Black. Judged from the code, Rook's stills and my own offline runs. Not seen in Studio.

**Correction:** the preview left out the in-game sizes (Black 1.24, White 1.16, Red 1.08, Brown 0.85), so the ground numbers in the two verdicts below are too small for the big dragons. The Black's first wing beat really went 2.39 studs into the ground (Rook's number), not the 0.44 accepted below. The numbers here use the real sizes.

- **Cliff:** the Black stays 14 studs or more from the straight walls (14.1 in my run, 17.2 in Rook's, depending on the wing beat). The old circle gave 5.7 in Rook's check, and QA measured 1.0 in Studio, because real rock bulges.
- **Feet:** the Black's hind claws are 0.17 studs below ground after the touch-down and 0.24 in the take-off crouch, of which 0.08 is the model at rest.
- **Wings:** no wing tip below ground on Black, White, Red or Brown.
- **Head and dives:** still one smooth dip at touch-down. No normal dive over 180 deg/s (169 at worst, 192 dives).
- The new leg bend looks natural in the Black's Swipe, Sweep and Sleep.

**Accepted:** the Black's tail touches 0.44 studs deep for a moment in the leap, the White's 0.34. On dragons larger than 0.95 the first wing beat after the leap is shallower; all other beats are as Pedro liked them.

**Look for in Studio:** the Black at its clearing against the real cliff (around 13 to 15 s after take-off), its first wing beat, its feet at touch-down.

### Verdict on `5c4685e`: pass
Judged from the code, Rook's new stills of the Black and my own offline runs on the Black, Navy, Green and White, landing from other dive starts than Rook used. Not run in Roblox, not seen in Studio.

- **Head:** goes down with the body and rises once, on all four models.
- **Ground:** no wing tip below ground at any landing. The Black's tail sinks 0.34 studs in the push instead of 1.03.
- **Early dive:** starts at 1.5 s, no snap.
- Normal dives are unchanged: 132 deg/s in the middle case, 180.6 at worst, over 192 dives.

**Accepted:** the Black's right wing tip dips 0.44 studs on the first downstroke (keep the beat); hind claws sink up to 0.40 studs in the crouch; rare early dives turn at up to 262 deg/s.

**Look for in Studio:** the leap and the touch-down of the Black, its wing tips against the real trees at its landing spot, and picking a dragon and leaving at once.

### Verdict on `8a39c54`: fix, three small corrections
The flight itself is approved: do not rework the path, the dive or the wing beat. Judged from Rook's stills, the code, Rook's checker and my own offline runs, with extra stills of the Black. Not run in Roblox, not seen in Studio.

**What passes**
- It reads as crouch, leap, climbing turn, sail, dive, flare, touch-down. The leap goes forward and up at about 50 degrees and turns from the start.
- Rook's checker gives the same numbers here: over 192 dives the body's fastest turn is 132 deg/s in the middle case and 180.6 at worst (accepted). It touches down at 9 studs/s.
- Circle, dive and landing join without a jump when the dive starts 1.5 s or more after take-off.
- Wings fold in the dive and open in the flare; legs trail, then reach.
- The Black works too (`WB_DragonV2_Large_Black.glb` is in the repo). Its hind claws sink at most 0.36 studs in the squat, the other models less: accepted.

**Corrections**
1. **The head twitches at touch-down.** In the first 3 frames after the touch the neck whips up and back (870 to 950 deg/s, about 1.2 studs back and 0.9 up on the White) while the body drops, then it falls about 2 studs. The flight neck fades out while `Land` starts from the resting neck. Let the head carry on down with the body, then rise once. Aim: it never moves up in the first 0.15 s.
2. **Tail and wing tips go through the ground.** The Black's tail disappears into the ground in the push at 0.60 s. Just before the touch wing tips reach 2.6 studs below ground on the Navy and 1.4 on the Black. Lift the tail in the push, and keep the last downstroke above the ground.
3. **A dive in the first 1.5 s snaps.** If the player leaves or the quest resets right after picking, the dragon turns up to 176 degrees in one frame. Rare, but others can see it. Start that dive at 1.5 s at the earliest and keep playing `sky` until then.

**For the Producer's rescan:** the lowest margin over worst-case pines is 3.4 studs at the dragon's root. Wing tips hang lower and were not measured, so check them against the real trees, with the Black.

### First look at the base commit

**What is right.** It banks into the turn, neck and head lead, the tail trails along the old path, wings fold backwards. On the circle the speed runs from 23 to 48 studs/s, the height from 45 to 71 studs and the bank from 1 to 42 degrees, so the flat ring at one speed is gone.

**What still looks like the old problem, from the numbers**
1. **The take-off is still a lift.** It goes straight up for 0.5 s, with no crouch or leap, and is still climbing at 63 degrees after 1 s. The body can only pitch 38 degrees, so it slides upwards. Crouch first, leap forward and up, and turn from the first beat.
2. **The dive can whip round.** Over 96 dives (12 start times, 8 landing directions) the body's fastest turn was 337 degrees per second in the middle case and 680 at worst; 44 went over 360. The path always goes over the same point behind the landing, wherever the dragon comes from. Choose the approach side from where it is, or start the dive later on the circle. Aim for at most 180.
3. **The landing is a drop.** It stops at 8 studs, then falls in 0.42 s and hits at 38 studs/s. Fly the last part forward and down in the flare, with hard beats and the legs reaching before the touch-down.

**Pass when**
- From the player's view it reads as crouch, leap, climbing turn, sail, dive, flare, touch-down, without a caption.
- Body turn at most 180 degrees per second, no visible jump where circle, dive and landing join.
- Wings clearly pulled in during the dive and wide in the flare. Pedro's wing beat stays as it is.
- Legs trail in flight and reach before the touch-down. Feet end on the ground without sinking.
- It works for the smallest (Brown) and largest (Black) dragon, and the Producer's rescan finds no trees or cliffs.

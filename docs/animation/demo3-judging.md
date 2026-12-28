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

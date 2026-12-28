# T-076: the parapet, step by step

Written 2026-12-28 by the Lead Animator. Plan and contract: `docs/parapet-steps-plan.md`. No Studio, no ForgeGUI.

## Who does what
| Part | Who | Files |
| --- | --- | --- |
| The poses: walk, wobble, near-fall, edge, leap, landing | Lead Animator | `src/Shared/Modules/ParapetPoses.luau` |
| Offline test and contact sheets | Rook | `tools/luau/test_parapet.py` (new; `mini.py` only if it lacks a function) |
| Wiring in the game | Kestrel | parapet part of `AnimController.luau`, `Poses.balance` |

## Interface (all three build on this)
```lua
local walker = ParapetPoses.new(model)            -- nil if the R15 attachments are missing
local pose = walker:pose(attributes, rootCFrame, dt) -- { [joint name] = Transform }, all 15 joints
-- attributes = { Balance: number, ParapetStep: number, ParapetPose: string, ParapetPhase: number }
```
The module keeps its own state (planted feet in the world, springs). One walker per crossing: drop it when `Balance` goes nil. It reads the floor from `Humanoid.HipHeight + root.Size.Y / 2` and the line ahead from `ParapetPath.frame`. It never writes to the character.

## Rook: `tools/luau/test_parapet.py`
Runs the real module on the five bodies of `check_guard.py`, at 60 and 30 frames a second.
- **Made-up server:** the root starts each step midway between the feet. Set 0.2 s, Reach 0.4 s (root moves 15% of the 1.6 step), Hover as long as asked, Plant 0.4 s (the rest, eased). `Balance` is a curve per case. `ParapetStep` goes up as Set starts.
- **Cases:** six clean steps; a hover of 1.5 s with balance near 0.5; a near-fall to 0.95 each way, then recovery; edge (1.5 s), leap (1.25 s, 4 high, over a gap of 6), land (0.9 s), then two steps.
- **Sheets:** one PNG per case, about 12 moments, each from three-quarter front, side and behind, with the 1.2 wide stone drawn, and pose, phase and balance as the label. Shaded boxes in true size, feet with a visible toe. Large enough to judge a hand.
- **Numbers per case and body:** how far a planted foot moves (world, studs), lowest point of either foot against the stone, how far a planted foot's box sticks out over the 1.2 stone, legs overlapping (thigh, shin and foot boxes, left against right), legs at full stretch, fastest joint in one frame, root offset.

Send me the first working version early, even if it is rough: I need the pictures to work.

## Kestrel: the wiring
- Replace `BalanceGait`, `newGait`, `placeFoot`, `balanceWalk` and `Poses.balance` with a call to the module. Keep the blend in and out, no parapet pose with a sword, `FootLock.reset`, and trail off.
- The planted feet must be exact once blended in: the weight has to reach 1, not only come close.
- Missing or odd attributes (nil, not a number, unknown pose) must never error: hold Set.
- Check offline: entering from a run, leaving onto a stand, falling (attributes go nil in the middle of a step), respawn, drawing a sword, an R15 body without all attachments. No joint jump over 60 degrees in a frame.
- Keep the Animator's own output out of the result while fully on the parapet.

Both: merge `origin/feat/demo2` first (it has `ParapetStep.luau`, types only for now), own branch, push, send me the commit. Until `ParapetPoses` is on my branch, use a stand-in with the same interface.

## Result (2026-12-28)
Judged on contact sheets from the front, side, behind and the real `ParapetCamera`: steps, hover, near-falls both ways, leap, whole stretch.

- **Step length is never a fixed number.** `ParapetPoses` divides the leg of the stretch into whole strides with `ParapetPath.leg`, again at every step. Tested at 1.66 (stretch 1), 1.69 and 1.40 (10 steps before the gap), and 1.88 and 1.17 (9 before).
- **At a gap** the root stops 0.8 from the edge. That is less than half a stride, so the feet stand closer together there and on landing: no foot hangs over the gap.
- **Arms work against each other:** one low in front, one high behind, changing over with every step.
- A leg thrown out during Reach no longer snaps its knee (57 degrees in a frame, now 23).

Know when changing things:
- The hips run up to about 1 stud ahead of the root in normal steps, 1.5 in a near-fall on a large body. The camera follows the root.
- Feet of a large body (1.4) are wider than the 1.2 stone and stick out 0.17.
- Legs are 1 stud thick and pass close: shins overlap for a few frames (about 0.45 on a normal body).
- From the right shoulder her body hides the left foot while it searches.
- `python tools/luau/test_parapet.py` runs the real sizes. `WB_STRETCH=1..4` picks the stretch, `WB_BEFORE_GAP=10` tries another step count, `--case cross` walks a whole stretch.
- Not tested: Studio, a real avatar, network delay.

# T-065: sword pictures from QA round 1, and the new block

Judged 2026-12-28 on `feat/demo2` `cb455ac`, from QA's pictures (`docs/qa/t057/` on QA's floor), the code and `tools/mocap/check_grip.py`. Nothing run in Studio by me.

## Verdict on Kestrel's `7e6ac90`: pass
Judged from the stills, the code and Kestrel's two offline checks, which I reran in part (all five bodies in `check_guard.py`, the normal body in `test_guard.py`). Box figure only, nothing run in Roblox.

- Both fists on the handle in front of the chest (left fist within 0.002 studs), blade across the body with the tip above the left shoulder, hips low, right foot forward. It reads as heavy and is clearly not the idle from the game camera.
- The held guard keeps the blade out of the body and the legs uncrossed on all five bodies, standing and walking.
- Only client files changed. `PARRY_WINDOW`, `BLOCK_BLEND_SPEED`, the server and the attacks are untouched.

**Accepted:** the pommel passes through the right thigh or hip on the way in and out on some bodies, and touches the right leg while the small body walks in block; the blade touches the left upper arm for 2 frames after two swings; one fast wrist turn on the wide body after a posture break; one fast leg frame after some swings.

**Found, not part of the pose, for the Producer:** a block pressed during your own windup is ignored by the server and not remembered (`CombatService`, `DefendDown`). If you keep holding, the guard still goes up on your screen after the hit, but the server does not count you as blocking. It was so before T-065 too.

**Look for in Studio (real key or button):** block standing and walking, block to parry, a hit taken in block, posture break, a swing into block, an NPC guarding. Parry, stagger and hit clips could not be played offline.

## What the pictures show
| Pictures | Verdict |
| --- | --- |
| idle1-4, npc | **Grip passes.** The handle goes through the fist and the guard sits on its front, on the player and on the Sparring Partner. The camera is too close to judge the stance. |
| motion1, motion4 | Grip passes. **The carry looks like fencing:** one hand, blade level and pointing straight ahead. |
| motion2, motion3 | Grip passes. The blade is carried up beside the shoulder, which reads heavier. |
| stow | Passes: the sword lies along the back. |
| rack | Shows the style menu only, so there is no sword to judge. |
| block1-4 | **Do not show the block, so they cannot be judged.** See below. |

**Why block looked like idle.** QA triggered the block through the gameplay remotes. The server then sets `Defending`, but your own character raises its guard only from `InputController.isDefending`, which is set by the real key or button (`AnimController.luau`, `stepModel`). So the sword stayed in the idle. To retest: press the real block key or button, camera 8 to 10 studs away.

## The block still needs a new pose
The real one (`Poses.Block`, one pose shared by all four styles, players and NPCs):
- The hands sit up beside the right shoulder, too far for the left arm: the left fist ends 1.38 studs from the handle.
- The blade runs almost level at head height, not across the body.
- In Kestrel's T-050 stills it reads as a sword held up beside the head, without weight. Those stills leave out the legs, which come from the old `Block` clip.

## Brief for Kestrel
One heavy two-handed guard for all four styles and NPCs. Small differences per style are welcome only if they are free.

1. **Hands:** both fists on the handle in front of the chest, elbows bent and close.
2. **Blade:** diagonal across the body, from the hands low on the right to the tip above the left shoulder. The flat or the edge faces the attacker, not the point.
3. **Weight:** hips low, knees bent, chest leaning a little into the blow, shoulders over the hands. Feet apart and staggered, right foot forward as in the idle.

**Do not change:** `PARRY_WINDOW` 0.30, `BLOCK_BLEND_SPEED`, any other block, parry or server timing, the sword grip, or the four styles' attacks.

**Pass when**
- Left fist at most 0.1 studs from its place on the handle, for the normal, a small and a large avatar.
- Blade never inside head, torso or legs, also on the way from idle to block and back, and from the end of a swing into block.
- From the game camera behind the player, block and idle are different at a glance and part of the blade shows beside the body.
- No crossed legs, standing or walking in any direction while blocking. No sliding feet when standing.
- No arm flips or jumps into the block, out of it, or into the parry and the hit reaction.

**Send:** branch and commit, stills from the game camera, front and side (idle next to block), three frames of idle to block, block while walking, and the numbers for the points above.

## Question after the merge: blade in the chest while the guard goes up
The Producer's run of `test_guard.py` on `feat/demo2` showed the blade in the chest and left upper arm. **Not visible in the game, nothing to fix.** That floor has no `TCSword*` clips (licensed, git-ignored). Without `TCSwordRun` and `TCSwordCombo` the controller falls back to its old block, which was never changed, and the test showed that one (it also reports a 40 degree difference to the new guard).

With the clips, the same merged code (`952efa3`) has the blade clean on the way up in all four styles and all five test bodies. On the way down Duelist's blade brushes its own right upper arm for 2 to 5 frames: accepted. To run the test on a floor without the clips, set `WB_MOCAP` to a folder that has them.

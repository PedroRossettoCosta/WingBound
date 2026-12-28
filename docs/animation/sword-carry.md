# T-067: a heavier carry for idle and moving

Written 2026-12-28 by the Lead Animator, from the code and the run clip measured offline. Starts after T-065 passes. Due 04:30. Kestrel builds, the Lead Animator approves.

## What is wrong
All four styles share one idle (`applyIdleStance`) and one run (`TCSwordRun`). In the run the sword arm swings the blade between level (-2 degrees) and 57 degrees up with every stride, the left hand 3.6 to 4 studs away. So **every** style points straight ahead for part of each stride. QA's pictures of Tempest and Classic caught that moment, those of Duelist and Heavy Guard did not. The change therefore covers all four.

## The looks
A starting point: change a look if it does not work on the model, but keep the four easy to tell apart.

| Style | Idle and moving |
| --- | --- |
| Tempest | Blade resting on the right shoulder, elbow low, left hand free |
| Duelist | Blade low, trailing behind on the right, body a little side-on |
| Heavy Guard | Both hands on the handle, hands low, blade low across the front |
| Classic | One hand, arm hanging, tip low and to the side |

## Rules
- Weight in the legs: hips lower, knees bent. Right leg forward in the idle. No crossed legs.
- While moving the blade stays with the body and bounces a little with the steps. It does not swing with the arm.
- Keep the legs of the run, the walking feet (`FootLock`), all speeds, attack and block timing, and the grip.
- Same carry for the style on NPCs and on other players.
- In the idle, hold the feet flat as in the new block, and keep the pommel out of the thigh.

## Pass when
- No style points the blade level and straight ahead at any moment of idle, walk, jog or sprint, in any direction.
- The four styles are different at a glance from the game camera.
- Blade never in head, torso or legs, and never below the ground, on normal, small and large avatars. Resting on the shoulder means touching, not cutting in.
- Clean, with no flips or jumps: draw into the carry, carry into sheathe, first light and heavy from idle and from a run, last swing back to the carry, carry to block and back, switching styles.
- The sword does not cross the body or sweep through the head in the first swing's windup. Contact moments unchanged.

**Send:** commit, stills from the game camera and the side for every style (idle, four moments of a stride), three frames each of draw and first swing, and the numbers.

## Verdict on `a134923`: fix, two corrections
Judged from the code, Kestrel's stills and offline runs of the real `AnimController` on a stand-in figure. Not seen in Studio.

**The looks pass.** The four styles are easy to tell apart from the game camera, standing and jogging. In my rerun (normal, small, large; 240 moving cases) no style points level and ahead, and the blade is never in the head, torso or legs, or below ground. The old draw and sheathe hand flips (155 and 172 degrees in one frame) are gone.

**Fix (both new, not in the old code; normal body):**
1. **Heavy Guard, jogging straight left:** the right wrist jumps by up to 108 degrees in one frame, 8 frames over 60 degrees in 4 seconds. The old code had 9 at most. The other directions stay at 36 or less. `test_carry.py move` does not measure joint speed, so it could not show this.
2. **Duelist, starting to jog 0.40 to 0.55 s after a light's recovery ends:** the left shoulder jumps 86 to 170 degrees in one frame. The old code had 11 at most. Starting earlier or later is fine, and so are the other three styles.

**Pass when:** no arm joint over 60 degrees in a frame in either case, on normal, small and large, in all eight directions, walking, jogging and sprinting. Looks, timing and everything else stay as they are.

**Accepted, as in the old code:** Tempest's head contact in the heavy windup (4 frames), and Classic's blade through the head and chest at the end of a swing (10 and about 15 frames). Both come from the clips and are worth a task of their own later. Also as before: Tempest's tip 1.8 studs below ground for 2 frames when light 1 is started again right after light 1.

**Accepted, small:** the head for 1 frame on the way back from a light while jogging, the hips or thigh for 1 frame in draw and sheathe, the pommel on the upper arm and ribs, the tip up to 0.5 below ground on the small body, and 100 to 114 degrees for Duelist into block (it has to be fast).

**For Studio:** the cost on a phone of choosing the sword's way, with several fighters changing at once; Classic's end of a swing at real speed.

## Verdict on `2ee437e`: pass
Judged from the code and offline runs. Not seen in Studio. Kestrel did not redo the stills, and neither did I: the values of the four looks are unchanged.

- **Heavy Guard jogging left:** 108 degrees before, no arm joint over 60 in any direction now, on normal, small and large.
- **Duelist running off after a light or heavy:** 170 before, at most 42 in my runs on all three sizes. The other styles stay at 47 or less.
- **Moving, all styles and sizes, 288 cases:** never level and ahead, blade never in head, torso or legs, never below ground (closest 0.17 studs), no arm joint over 60 degrees in a frame.
- **Between holds, against `a134923`:** no new contact. Mostly calmer.

**Accepted:** Heavy Guard's first light turns the right wrist 96 degrees in one frame (86 before), and Duelist into block 90 to 104. Both are single frames of a fast start.

**For Studio:** Heavy Guard's first light from a stand, Heavy Guard jogging left, Duelist into block, draw and sheathe, and the cost on a phone with several fighters. Classic's shoulder jumps 120 degrees in one frame in the light chain when hit 5 starts; the old code does the same.

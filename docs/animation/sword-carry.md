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

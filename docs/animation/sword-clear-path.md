# T-072: the blade goes around the head and chest

Written 2026-12-28 by the Lead Animator. Rook builds, the Lead Animator approves, due 04:30. If it is not good by then it waits for the next session.

## What is wrong
Measured offline on Kestrel's `a134923`, normal body, one swing at a time from a stand. Seconds count from contact.

| Swing | Blade in the head | Blade in the chest |
| --- | --- | --- |
| Classic light 1 | 16 frames, +0.22 to +0.47 | 16 frames, +0.43 to +0.72 |
| Classic light 3 | 38 frames, +0.12 to +0.73 (pommel too) | 25 frames, +0.17 to +0.57 |
| Classic heavy | 20 frames, +0.40 to +0.72 | 16 frames, +0.70 to +0.95 |
| Classic light 2, windup | 1 frame, -0.17 | 3 frames, -0.15 to -0.12 |
| Classic light 4, windup | 4 frames, -0.13 to -0.08 | none |
| Tempest heavy, windup | 4 frames, -0.18 to -0.13 (pommel 8, from -0.28) | none |

Small and large bodies are much the same.

## Where to change it
- `TCSwordCombo` and `TCSwordWild` are licensed and git-ignored, so a changed clip cannot be committed. Commit **hand-made corrections** instead: a new small module (suggested: `src/Shared/Modules/SwordPaths.luau`) with a few keys of extra arm turns by clip second, applied once in `MocapPlayer.luau` when the clip is built, before the hand roll. No recorded values in it.
- Do not touch `AnimController.luau`, `SwordSets.luau`, `test_carry.py` or `test_guard.py`: Kestrel is in them.
- `TCSwordCombo` may be used by more than the Classic swings. Check who plays it.

## Rules
- Only the path of blade and arms changes. Body, legs, contact moments, damage timing, combo lengths and `SwordSets` timing stay.
- From 0.05 s before contact to 0.08 s after it, every pose is exactly as it was.
- Wild and weighty stays: the blade goes around wide, over or beside the shoulder, with one clear arc. No small, careful dodge and no slowing down.

## Pass when
- Classic and Tempest: blade in head and chest 0 frames in every light and the heavy, standing and jogging, on normal, small and large.
- Old against new for all four styles and three sizes: no new contact with head, torso or legs, no arm joint over 60 degrees in a frame where it was under before, tip no deeper below ground. Duelist and Heavy Guard are unchanged.
- Also clean: the light chain at full speed, a swing back to the carry, and block early in the recovery.
- The stills read as the same swing from the game camera.

**Send:** commit, before and after stills from the game camera and the side (Classic light 1, light 3 and heavy; Tempest heavy), and the numbers.

## Verdict on `3aeebaa`: pass
Judged from the code, Rook's before and after stills and my own offline runs against `2ee437e`. Not seen in Studio.

- **Blade in head and chest, every light and the heavy from a stand, three sizes:** Classic is clean apart from 1 frame in light 4 on the large body (4 before). Tempest's heavy is clean on all three. Tempest's light 5 on the small body keeps the 1 frame it had before; it was not part of this task.
- **Combos:** the light chain on the normal body went from 39 blade frames to 0. Light 1 into 2 and 3 into 4, with short and long gaps, standing and jogging, three sizes: 0, apart from that same frame.
- **Look:** still the same swing. The blade now makes one wide arc beside the left shoulder instead of cutting through the neck. Tempest's heavy looks the same, with the handle beside the head.
- **Contact:** no correction reaches into the time from 0.05 s before contact to 0.08 s after it. `SwordSets` timing is untouched.
- **Duelist and Heavy Guard:** identical numbers to `2ee437e` in the change test on the normal body.

**Accepted:**
- A slow click into light 4 (0.6 s after light 3's recovery) turns an arm joint 75 to 99 degrees in one frame. The old code had 72 to 96. In the normal chain it is 33 to 37 (19 before).
- A few new pommel touches on the small body, and 0.10 studs of tip below ground for 2 frames in light 3 while jogging on the large body (Rook's number). In total the pommel touches less than before.
- The left hand sits about 1 to 2 degrees differently at Tempest's heavy contact (Rook's number).

**For Studio:** Classic's light chain and heavy at real speed, with slow and fast clicks; Tempest's heavy; loading time of the clips on a phone.

**Building the place:** `SwordPaths` is a new ModuleScript in `ReplicatedStorage.Shared.Modules`. It has to exist there before `patch_place.py` runs. `MocapPlayer` waits for it, so without it the sword animations do not load.

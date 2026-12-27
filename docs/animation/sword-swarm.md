# Sword swarm: judging (S1)

For Animator (`Weight`), Kestrel (`Mocap`) and Rook (`Handmade`). Task and rules: `docs/demo2-swarm.md`.

## How this was made
- **Seen:** `2026-12-26_current_combo.mp4`, every frame from 0.0 to 4.0 s, as still frames. 30 fps, one camera (behind, high). A debug panel hides the space left of the character, so what the left arm and blade do there is partly unseen.
- **Measured:** the `TCSwordCombo` clip through the R15 skeleton, offline, without the game's foot locking. Yaw 0 = chest facing the enemy, + = turned left. The thrust is code, so it was judged from the video only.

**When each hit is on screen**

| Hit | 1 | 2 | 3 | 4 (chop) | 5 (thrust) |
| --- | --- | --- | --- | --- | --- |
| Video time | 1.7 to 2.15 s | 2.15 to 2.6 s | 2.6 to 3.1 s | 3.1 to 3.7 s | 1.3 to 1.65 s, again 3.85 to 4.0 s+ |

The recording opens in the middle of an earlier combo; its hits 2 to 4 are at 0.1, 0.55 and 0.95 s.

## What makes it look unreal, worst first

| # | Problem | Where to look | What to do instead |
| --- | --- | --- | --- |
| 1 | **The thrust does not read as a thrust.** The body stands almost upright, feet close together, back flat to the camera. The blade is hidden by the body. The free hand sticks out as a pale block. It looks like a pause at the end of the combo | 1.43 to 1.60 s | Full lunge: long step, front knee bent, back leg long, side-on body so the blade shows past the shoulder. Pull back low and visibly first. Leave through a real guard, not a stand-up |
| 2 | **The body over-spins and turns its back to the enemy.** After hit 2 we see the character's face: the chest is 115 degrees past the target, 128 after hit 1, 111 after hit 3. Then it has to unwind the whole way in a few frames | 0.30 to 0.43 s, 2.47 to 2.60 s | Stop the chest at about 60 to 75 degrees past the target. Eyes stay on the enemy the whole combo. Blade and arm carry on, the body brakes |
| 3 | **The feet do not carry the cut.** The clip's feet stay about 1 stud apart sideways and shuffle under the hips. On screen the legs come together and the front leg goes straight, so the upper body spins on a post | 0.67 to 0.83 s, 2.0 to 2.2 s | One clear step per cut, landing just before contact. Weight goes onto that bent front leg. Feet clearly apart in depth, never crossed |
| 4 | **No wind-up and no brake: every cut is a blur between two poses.** The blade crosses most of its arc in 2 to 3 video frames, then the body is nearly still for several | Blur 0.23 to 0.30 s, still 0.67 to 0.83 s and 2.87 to 3.1 s | A wind-up you can read, a fast cut, a follow-through that slows down gradually and becomes the next wind-up. Something always moves a little |
| 5 | **Hips and chest turn as one block.** Near contact they are within about 5 to 10 degrees of each other on hits 1 to 3, so no force travels up the body | 1.93 to 2.0 s, 2.67 to 2.8 s | Hips start first, 15 to 30 degrees ahead of the chest in the wind-up, then chest, arm, blade. The chest passes the hips after contact |
| 6 | **Hands fold up against the face and neck.** After hits 1 to 3 the sword arm is bent tight, the hands cover the face and the blade hangs down the back. The blade also passes through the body in about 7 to 13% of the frames of hits 2 to 4 | 0.33 to 0.50 s, 2.5 to 2.67 s, 0.87 s, 3.1 s | Hands stay away from the body, in front of the chest line or beside the shoulder. Blade frames inside the body: 0 |
| 7 | **Hits 1 and 3 are the same cut.** Same high arc from right to left, same end pose, so the combo looks like it has 3 moves | 1.93 to 2.1 s against 2.7 to 2.87 s | 5 different lines. For example: down from the right, back from the left, rising, overhead, thrust |
| 8 | **Almost no height change until the chop.** The hips move about 0.25 to 0.35 studs in hits 1 to 3, about 0.6 in the chop, and the chop is the hit that feels heaviest | Compare 2.7 s with 3.2 s | Rise in the wind-up, sink into the cut. Different heights per hit |

**Keep:** the overhead chop (3.1 to 3.4 s) is the best hit. The wind-up is clear, the back bends and the hips drop. Use it as the reference for weight.

**Not yours:** the wide flat white trail hides the blade during hits 1 to 3. That is the Developer's S5, item 4.

## Targets for all three sets
- Chest turn past the target: 75 degrees at most. Head within 30 degrees of the enemy.
- At contact: blade tip 5 to 6 studs ahead, less than 1 stud to the side, front foot already down. **The thrust may reach 7** (changed after Mocap round 2: the 5 to 6 limit made the arm fold).
- Guard: hips about 70 degrees side-on, torso about 50, right foot in front, not too low, sword arm fairly straight, left arm loose.
- Combo cancel shows the clip only up to 50% of recovery (0.16 s after contact). **The next wind-up must start from that frame**, not from the end of the recovery.
- Wind-up is only 0.25 s, so put most of the wind-up into the previous follow-through.
- Judge from the game camera, behind and above. Side-on alone hides problems 1 and 6.

## Score sheet
One copy per set. Score each line 0 to 5: 0 = as bad as the recording's worst moment, 3 = Pedro would accept it, 5 = he would show it to a friend. Points = score x weight, out of 100.

| Pedro's words | What I look at | Weight |
| --- | --- | --- |
| "Realistic, weighty, not gliding" | Steps carry the body, front foot down before contact, height changes, gradual brake | 5 |
| "The whole body moves" | Hips lead chest, arm, blade; legs take part; no block turning; no over-spin | 4 |
| "Swings really swing the sword" | Readable wind-up, wide arc away from the body, 5 different lines, tip 5 to 6 studs ahead at contact | 4 |
| "Smooth from one hit into the next" | The pose at 50% recovery is the next wind-up; no pop at fast or slow clicks | 3 |
| Combo "ends in a thrust", "no ugly pose after" | Lunge reads from the game camera; clean way back to guard | 2 |
| Stance: side-on, right leg forward, not too low, left arm loose | Guard before, between and after hits | 1 |
| Heavy | Own move, clearly heavier than any light hit | 1 |

**Fails whatever the score** (fix first, then score again):
- crossed or tangled legs, or a pose that looks "horrific/unrealistic"
- blade inside the body in any frame of a hit
- contact moved, or anything in `Config.Attacks` changed
- names or files that break the rules in `docs/demo2-swarm.md` (a licensed clip not git-ignored, for example)

**Measured beside the score:** blade frames in the body, foot slide while planted, biggest joint jump between hits (at 50% recovery), tip position at each contact, chest turn past the target.

**Order of judging:** game camera at real speed first, for the first impression. Then slow motion, side and behind. Then the numbers. The numbers can fail a set but cannot win it. Videos from Blender have no foot locking, lunge, trail or hit effects, so the final word is Pedro's, in Studio with P.

| Set | Points | Fails | Best part | Worst part |
| --- | --- | --- | --- | --- |
| `Weight` | waiting | | | |
| `Mocap` (round 1, `82e3a86`) | 64 | 1: blade through the left upper arm for one frame | The heavy; hips lead every hit | Feet slide when the lunge is skipped |
| `Mocap` (round 2, `375db87`) | 77 | none | The heavy; five clear cuts; feet hold the floor | The thrust arm is folded at contact |
| `Handmade` | waiting | | | |

**What to combine:** decided once all three are scored.

## Mocap, round 1 (Kestrel, `82e3a86`)
Checked: every 60 fps frame of the fast combo, side and game camera, and every second frame of the heavy from the side, as stills. Numbers from Kestrel's offline player plus my own limb check (box shapes, so approximate). Not seen at real speed or in Studio.

| Line | Score | Weight | Points | Why |
| --- | --- | --- | --- | --- |
| Weighty, not gliding | 3 | 5 | 15 | Real steps and sinking hips with the lunge. Without it, the left foot slides 6.8 studs over the combo and the right 2.3 |
| Whole body moves | 4 | 4 | 16 | Hips lead the chest by 15 to 30 degrees. The chest never passes 67 degrees |
| Swings really swing | 3 | 4 | 12 | 5 different lines. From the game camera the body hides the blade at contact on hits 1, 4 and 5 |
| Smooth between hits | 3 | 3 | 9 | Good joins, but a snap into hit 1 and still moments after hits 4 and 5 |
| Thrust | 2 | 2 | 4 | A real lunge from the side, a clean way back to guard, hard to read from behind |
| Stance | 3 | 1 | 3 | Good guard. The left arm sticks out almost flat during the whole combo |
| Heavy | 5 | 1 | 5 | Leap, long overhead, deep landing. The best move so far |
| **Total** | | | **64** | |

**Top 3 fixes**
1. **Feet at close range** (most fights are there). The clip steps as if the body travels, but the game shortens or skips the lunge near an enemy. Step length must follow the real travel, or the back foot stays pinned and only the front foot lifts and lands. Target: under 0.3 studs of slide per hit with `--no-lunge`.
2. **Move the still time into the wind-ups.** After hit 4 hips and chest do not move from 1.80 to 1.97 s, then the thrust coils in a rush. Let the body start the next wind-up there, inside the first 50% of recovery. Same idea after hits 1 and 3. Also soften the start of hit 1 (0.32 to 0.37 s): the elbow turns 96 degrees in one frame, and at 0.47 s the blade cuts through the left upper arm. Target: no joint over 45 degrees per frame.
3. **Make it read from behind.** Bring the left arm down and let it swing against the cut. In the thrust, carry the hand further right and a little higher, so blade and hand show beside the shoulder (tip still within 1 stud of centre).

**Small:** the tip reaches 6.9 studs on hit 1 and 7.1 on the thrust, past the 5 to 6 target. Look at it with a close enemy in Studio.

**Keep for the final mix:** the heavy, the hip lead and the 5 cut lines.

## Mocap, round 2 (Kestrel, `375db87`)
Checked: every 60 fps frame of the fast combo from the side and the game camera, as stills. The feet were scored on the Engineer's switch: round 2's clip played through `agent/engineer` `4e89887` offline, with the full lunge and with none, every third frame from the side. The heavy was only measured again, not looked at again. Not seen at real speed or in Studio.

| Line | Round 1 | Round 2 | Points | Why |
| --- | --- | --- | --- | --- |
| Weighty, not gliding | 3 | 4 | 20 | At most 0.24 studs of slide per foot over the whole combo, with or without the lunge. Legs never cross |
| Whole body moves | 4 | 4 | 16 | Unchanged, still good |
| Swings really swing | 3 | 4 | 16 | Hits 1 and 4 now show the blade from behind at contact. Hits 2 and 3 show it just after or just before |
| Smooth between hits | 3 | 4 | 12 | No still moments in the fast combo, softer start. Knees still snap 50 to 80 degrees in one frame at some steps |
| Thrust | 2 | 2 | 4 | Good step and level blade, but the arm does not extend |
| Stance | 3 | 4 | 4 | The left arm hangs and swings naturally |
| Heavy | 5 | 5 | 5 | Same move |
| **Total** | **64** | **77** | | |

**Claims checked:** blade never in the body, left arm or legs: true, also with the Engineer's feet. No dead hold: true for fast clicks. Tip 5.8 to 6.0: true without the lunge, up to 6.2 with it.

- **Thrust.** At contact the hand is 0.67 studs from the shoulder, the most folded moment of the whole thrust (a straight arm is about 1.8). It opens only afterwards, so it looks like a raised guard, from the side and from behind. My 5 to 6 stud target caused this; the thrust may now reach 7. Fix: shoulder to hand at least 1.5 at contact, blade within 5 degrees of level.
- **Thrust pointing up.** 12 degrees up without the lunge, about 1 degree with the full lunge, because the lunge leans the body. Fixing the arm should fix this too.
- **Hit 1 early and high.** Acceptable. Without the lunge the tip is at head height at contact and level with the chest 1 to 2 frames later. A contact one frame later in the clip would be better.

**Good enough for Pedro to judge: yes.** Fix the thrust arm first if it is quick. Otherwise show it now and tell Pedro that the thrust is still being worked on.

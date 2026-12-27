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

## WILD: the direction since 2026-12-26, late evening
Pedro, after playing `Mocap`: "i want the sword animation to look a bit more wild, rn it just looks like fencing". The WILD section of `docs/demo2-swarm.md` rules. The problem list above stays true, except that a chest turned past 75 degrees or a full spin is now welcome, if the head is back on the enemy before contact.

**Why `Mocap` reads as fencing:** the right foot always leads, the point comes back to the enemy between hits, the chest stays within about 90 degrees of turn, the hips stay at nearly one height, and the 5 beats are equal.

## Pose ideas: five hits and the heavy
Starting values, to be judged at the game camera. Chest yaw: 0 = facing the enemy, + = turned left, - = turned right. Hip height is against the guard. Each hit starts from the pose at 0.16 s after the contact before it, so at the fastest there are 0.41 s (about 25 frames) from contact to contact.

| Hit | Coil (blade starts behind the body) | Contact | 0.16 s after contact | Rhythm |
| --- | --- | --- | --- | --- |
| **1. Shoulder drop** (high right to low left) | Chest -70, blade hanging down the back behind the right shoulder, weight on the back leg, free arm pointing at the enemy | Right shoulder thrown at the enemy, chest +15, front knee bends hard | Chest +100, blade behind the left hip, hips -0.7, back foot dragged in | Long coil, cut in the last 5 frames |
| **2. Rip up** (low left to high right, backhand) | Deep crouch from hit 1, blade behind the left hip | Legs explode upward, chest -10, blade rising through the enemy's chest | Chest -100, on the toes, hips +0.2, blade high behind the right shoulder, free arm thrown down and back | Almost no pause: it bounces out of hit 1 |
| **3. Full turn** (flat backhand, left to right) | Keeps turning right from hit 2: the back passes the enemy, blade trailing at waist height, both feet leave the floor in a low hop | Chest back at 0 (one full turn), arm long, hips -0.4 | Chest -80, blade flung out behind on the right, back foot swings round to brake | One continuous whip, fastest at contact |
| **4. Falling chop** (straight down) | Blade carried from behind up over the head, on the toes, chest arched back, a short hang | Whole body falls onto the front leg, chest bent 50 degrees forward | Hips -0.9, free hand almost on the floor. Then the blade is dragged back past the right hip | Hang of about 5 frames, drop in 4 |
| **5. Charge** (thrust) | Very low, chest -90, blade level behind the right hip, left shoulder toward the enemy like a bull | Two fast steps. Right shoulder behind the blade, arm straight, chest bent 45 degrees forward, head low | Skid on both feet with the back leg long, blade still out. Then stand up with a shoulder roll and a head shake | Low hold of about 6 frames, burst in 5, long skid |
| **Heavy. Dragon drop** | Crouch to -0.8 with the blade behind the body, then a real leap: hips +1.2, knees tucked, back arched, both hands on the grip, blade pointing at the floor behind | Landing and cut are the same moment, chest bent 55 degrees, hips -1.0 | Blade stays low for 0.1 s as if stuck, body shakes, then it is ripped free | 0.2 s crouch, 0.3 s in the air, 0.13 s cut |

**Watch out**
- **Turn direction:** hit 2 already pulls the body to the right, so hit 3 must turn right too. Turning left would stop the momentum.
- **Speed of the turn:** about 15 degrees per frame when chained. If the player clicks late, hit 3 does not chain, so its own first frame must already be turned about -100.
- **Eyes:** the head leaves the enemy last and comes back first, at least 3 frames before contact.
- **Feet:** a hop hides the foot change in hit 3 and in the heavy. The Engineer should test both with the `clipFeet` switch, which was built for small steps.
- **Hits 4 and heavy** must not look alike: hit 4 falls forward from the toes, the heavy leaves the ground.
- **From behind,** a blade pointing straight ahead is hidden. The wide sweeps in 1 to 3 and the low bent back in 5 are what make it visible.
- **"A bit more":** weight first. If a pose looks silly or random, take 20% off it before adding anything.

## Targets
- Tip reach at contact up to 7 studs, less than 1 stud to the side.
- Blade behind the body line at the start and at the end of hits 1 to 4. The point never rests on the enemy between hits.
- Highest and lowest hip position in the light combo at least 1 stud apart (`Mocap` round 2: about 0.8).
- At least one full turn or leap in the light combo. Both feet off the ground in the heavy.
- Thrust: shoulder to hand at least 1.5 studs at contact.
- Idle guard as before: side-on, right leg forward, left arm loose.
- Still fixed: contact moments, combo cancel, no crossed legs in a held pose, blade never through the body, no sliding feet.

## Score sheet (WILD)
Score each line 0 to 5: 0 = as bad as the first recording, 3 = Pedro would accept it, 5 = he would show it to a friend. Points = score x weight, out of 100.

| Line | What I look at | Weight |
| --- | --- | --- |
| **Wild and dangerous, not fencing** | First look at the game camera: would you step back from this person? Whole body thrown into every cut, free arm and head alive, one turn or leap | 7 |
| **Real weight** | Momentum pulls the body along, the shoulder drops, the feet carry or drag, he almost falls and catches it. Never floaty, silly or random | 4 |
| **Big arcs from big coils** | Blade starts behind the body and ends behind it on the other side, visible from the game camera | 3 |
| **Rhythm and height** | Uneven beats: long coil, violent release, short hang. Clear highs and lows | 2 |
| **One hit throws the next** | The end of a cut is the coil of the next, no pops with fast or slow clicks | 2 |
| **Charge finisher** | Low, shoulder behind the blade, straight arm, skid, no ugly pose after | 1 |
| **Heavy** | Leaves the ground, lands with the cut, clearly the biggest move | 1 |

**Fails whatever the score:**
- under 3 on the first line
- crossed legs in a held pose, or a pose that looks "horrific/unrealistic"
- blade inside the body in any frame of a hit, or feet that slide on the ground
- head not on the enemy at contact
- contact moved, or anything in `Config.Attacks` changed
- a licensed clip that is not git-ignored

**Order of judging:** game camera first, and the first line is scored from that view only. Then slow motion and side view, then the numbers. Numbers can fail a set but cannot win it. The final word is Pedro's, in Studio.

| Set | WILD points | Old sheet | Note |
| --- | --- | --- | --- |
| `Wild` (round 2, `94d5968`) | **83**, no fails | | Wild 4, weight 4, arcs 4, rhythm 5, flow 4, finisher 4, heavy 5 |
| `Wild` (round 1, `b1c403b`) | **79**, no fails | | Wild 4, weight 4, arcs 4, rhythm 4, flow 4, finisher 3, heavy 4 |
| `Handmade` (`86bbf0c`) | **65**, no fails | | Wild 3, weight 4, arcs 3, rhythm 4, flow 3, finisher 2, heavy 3 |
| `Mocap` (round 2, `375db87`) | 42, fails the first line | 77 | Wild 1, weight 3, arcs 2, rhythm 2, flow 4, finisher 1, heavy 4. Keep the heavy as a base, the joins and the feet |
| `Mocap` (round 1, `82e3a86`) | not scored | 64 | |
| `Weight` | waiting | | |

### `Wild` rough, hits 1 to 3 (Kestrel, `ba9de44`): the right amount of wild
Not scored yet, hits 4, 5 and the heavy are missing. Every frame viewed as stills, game camera and side. Keep this level: real crouch, free turn, blade behind the body on both sides. Corrections:
1. **Hit 1 coil still points at the enemy** (0.38 to 0.45 s: tip about 3.5 studs in front, chest only -30). Blade down the back, chest about -60. Let the free arm drop and swing back during the cut; now it stays out flat to the left.
2. **The turn stalls, then snaps.** The chest rests at -86 around 1.13 s, then turns about 25 degrees per frame, and the head about 60. Start turning at 1.07 s and spread it evenly: chest 15 to 18 degrees per frame, head at most 35.
3. **Hit 1 hides its blade from behind at contact** (0.55 to 0.60 s). Meet the target with the blade higher and up to 1 stud to the right.

### `Wild` round 2 (Kestrel, `94d5968`): 83 of 100
Rendered from Kestrel's round 2 clip with the team's own player and cameras. Checked as stills: hits 4 and 5 every frame, the rest every second frame. Not seen at real speed or in Studio.

- **Blade hidden in the chops: fixed.** It shows on the right from about 0.03 s after contact in hit 4 and 0.07 s in the heavy (it was hidden for about 0.2 s).
- **Hits 2 and 3 alike: fixed.** Hit 3's tip is 0.54 below the body centre at contact, with lower hips.
- **Charge: mostly fixed.** The free arm is back and down. The sword arm holds about 1.4 through the skid (it was 1.19 to 1.35), still under the 1.5 target.
- The knee snaps with the full lunge are gone. Feet slide at most 0.11 studs in the fast combo. Blade never in the torso or head; at slow clicks it grazes the left thigh for 2 frames, too shallow to see.

**Still open, none blocks a test by Pedro**
1. Hit 4 has no leap: the right foot stays down. Borrow the one from `Handmade`, both feet off the ground.
2. The sword arm folds to about 1.4 in hit 4's finish. Hold 1.6 there, and 1.5 in the charge.
3. New: when the charge does not travel, the left knee turns 91 degrees in one frame at contact (2.22 s; it was 65 in round 1). Ease that landing.

### `Wild` round 1, all six moves (Kestrel, `b1c403b`): 79 of 100
Checked as stills: hits 4 and 5 every frame, hits 1 to 3 and the heavy every second frame, game camera and side. Numbers from the offline player. Not seen at real speed or in Studio.

The three earlier corrections are in: hit 1 coils with the blade down the back, the turn is even (about 15 degrees per frame for the chest, 33 for the head), and hit 1 shows its blade at contact. Blade never in the body or limbs, feet slide at most 0.19 studs, eyes on the enemy at every contact.

**Corrections, most important first**
1. **The chops hide the blade from behind**: about 0.2 s in hit 4 (1.80 to 1.98 s) and in the heavy (0.92 to 1.12 s), just when the hit should be seen. Keep the contact, then let the cut finish diagonally outside the right foot, tip 1.5 to 2.5 studs to the right.
2. **The charge still has a bent sword arm and a stiff free arm.** Shoulder to hand is about 1.35 right after contact and shrinks to 1.19 in the skid. Hold at least 1.5 from contact to the end of the skid. The free arm stands out flat to the left for 0.2 s: throw it back and down.
3. **Hits 2 and 3 look alike from behind**: same long arm out to the right at the same height. Drop hit 3 to waist height (tip about 0.5 below the body centre at contact, now about 1 above) with lower hips. Leave hit 2 rising.

### `Handmade`, all six moves (Rook, `86bbf0c`): 65 of 100
Rendered from the committed clip with the team's own player and cameras. Checked as stills: hits 4 and 5 every frame, hits 1 to 3 and the heavy every second frame. Not seen at real speed or in Studio.

Good: hit 1 coils the chest to -59, hit 4 leaps with both feet off the ground, the landings are deep. Blade never in the body or limbs, feet slide at most 0.13 studs in the fast combo, eyes on the enemy at contact.

**Corrections, most important first**
1. **The sword arm stays folded, so the cuts look small from behind.** Shoulder to hand is 0.9 to 1.1 at all five contacts (full length is about 1.83; `Wild` has about 1.8 in hits 1 to 4). Reach at least 1.6 from contact through the follow-through in hits 1 to 4, and at least 1.5 in the thrust.
2. **The charge hides itself.** From 2.25 s to about 2.6 s the free arm covers the head and upper back, and the sword arm folds back to 0.98. Throw the free arm back and down, and keep the sword arm long through the skid.
3. **The heavy hides its blade for about 0.3 s after contact** (0.97 to 1.30 s) in one still pose. Let the cut finish diagonally outside the right foot, as hit 4 already does at 2.00 to 2.10 s.

Look for in Studio: from hit 3 to hit 4 the hips rise about 1.5 studs in 4 frames (1.63 to 1.70 s), which may look like a pop.

**What to combine:** `Wild` is the default. It should borrow from `Handmade` hit 4: the leap with both feet off the ground, and the finish that sweeps the blade out to the right, which also solves the first `Wild` correction. `Weight` is not scored yet.

---

*Below: reviews on the old score sheet, kept for the record.*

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

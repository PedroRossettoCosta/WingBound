# Polish brief: walk, punches, sword swings (T-024, for T-023)

Pedro: "not change them but polish them to look cool and satisfying". Same clips, same `Config.Attacks` numbers, same server hit moments. We only change **which clip frame is shown when**, plus weight, feet and blends.

**How this was made:** by reading `AnimController`, `MocapPlayer`, `FootLock` and `Poses`, and by running the clip data through the R15 skeleton offline. Nothing was seen in motion. "Measured" = from clip data. "Judge" = a starting value to confirm by eye in Studio.

All code is in `src/Client/Controllers/AnimController.luau` unless said otherwise. Clip times are in clip seconds. `w` = windup, `r` = recovery.

## Do these in this order

| # | Change | Why it matters most | Effort |
| --- | --- | --- | --- |
| 1 | Time curves per attack (section 1) | Hits 2 and 3 of the sword connect after the blade has passed the target; punches snap between hits | Medium |
| 2 | Free the striking foot (section 2) | FootLock drags the kicking foot back | Small |
| 3 | Finisher thrust body (section 3) | The chest turns away from the thrust, losing about 0.7 studs of reach | Small |
| 4 | Impact hold, trail, fade-out (section 4) | Satisfaction on contact | Small |
| 5 | Walk, jog, sprint weight (section 5) | Hips are locked while the shoulders swing | Medium |

Capture before/after for each step and commit each step separately, so one can be reverted alone.

## 1. Time curves instead of a straight line

**Problem.** `stepMocap` and `stepFists` play each half of an attack at constant speed: no held wind-up, no snap, no hold on contact.

**Fix.** One table and one helper, used by both functions in place of the `local t = if elapsed < w ...` lines. Keep the existing hit-stop: it already freezes `elapsed`.

```lua
-- { fraction of the phase, clip time }, straight lines between points
type Curve = { { number } }
local function curveAt(curve: Curve, u: number): number
	for i = 2, #curve do
		local a, b = curve[i - 1], curve[i]
		if u <= b[1] then
			return a[2] + (b[2] - a[2]) * math.clamp((u - a[1]) / (b[1] - a[1]), 0, 1)
		end
	end
	return curve[#curve][2]
end
-- t = if elapsed < w then curveAt(c.wind, elapsed / w) else curveAt(c.rec, (elapsed - w) / r)
```

The last `wind` point and the first `rec` point must be equal: that is the contact frame.

### Punches (`Template` set)

| Move | wind | rec |
| --- | --- | --- |
| UnarmedJabR | {0, 0} {0.55, 0.22} {0.70, 0.27} {1, 0.40} | {0, 0.40} {0.15, 0.43} {0.5, 0.54} {1, 0.84} |
| UnarmedCrossL | {0, 0} {0.50, 0.20} {0.66, 0.27} {1, **0.47**} | {0, 0.47} {0.5, 0.535} {1, 0.84} |
| UnarmedKickR | {0, 0} {0.55, 0.20} {1, **0.37**} | {0, 0.37} {0.25, 0.47} {0.5, 0.73} {1, 0.89} |
| UnarmedCharged | {0, 0} {0.22, 0.30} {0.72, 0.85} {0.88, 1.00} {1, **1.13**} | {0, 1.13} {0.2, 1.20} {1, 1.83} |

- **Contact frames (bold = moved, measured).** The cross marker (0.40) shows the fist only 1.6 studs ahead and 2.5 to the side; at 0.47 it is 3.4 ahead and centred. The kick reaches 3.1 at 0.37, against 2.5 at 0.33. The charged punch reaches 3.5 at 1.13, against 2.8 at 1.10. The jab marker is already right.
- **Seamless chains (measured).** Frame 0 of the cross matches the jab at 0.54, and frame 0 of the kick matches the cross at 0.53, to within about 1 degree per joint. Today a combo cancel (50% of recovery) leaves both at 0.68, so the chest jumps 83 degrees (jab to cross) and 72 (cross to kick) during a 0.08 s fade. These curves are at the matching frame when the cancel comes. This also gives the hold on impact.
- **Kick to a new jab** has no matching frame: use a 0.14 s crossfade there only. Other punches keep `FIST_FADE_IN` 0.08.

### Sword (`TCSwordCombo`, by strike index)

| Strike | wind | rec |
| --- | --- | --- |
| 1 | {0, 0.47} {0.70, 0.64} {1, **0.77**} | {0, 0.77} {0.15, 0.80} {0.5, 1.07} {1, 1.25} |
| 2 | {0, start} {0.60, 1.40} {1, **1.58**} | {0, 1.58} {0.15, 1.61} {0.5, 1.97} {1, 2.15} |
| 3 | {0, start} {0.60, 2.33} {1, **2.52**} | {0, 2.52} {0.15, 2.55} {0.5, 2.90} {1, 3.30} |
| 4 | {0, 3.45} {0.60, 3.82} {1, **4.03**} | {0, 4.03} {0.15, 4.06} {0.5, 4.35} {1, 4.90} |

- **Contact frames (measured).** The strike markers sit at peak tip speed, not where the blade crosses the target:

| Strike | Tip at the marker now | Tip at the new frame |
| --- | --- | --- |
| 1 | 5.5 ahead, 3.9 left (0.80) | 5.7 ahead, centred (0.77) |
| 2 | **2.5 behind the body** (1.70) | about 5.8 ahead, near centre (1.58) |
| 3 | 1.8 ahead, 5.7 left (2.60) | about 5.9 ahead, near centre (2.52) |
| 4 | 5.2 ahead (4.00) | 6.3 ahead (4.03) |

- **`start` for strikes 2 and 3:** the clip time the previous swing had reached, when it was the strike just before; otherwise 1.25 and 2.15. Store the last sampled `t` in a new field each attack frame. Today a cancel jumps from 1.03 to 1.25 and from 1.93 to 2.15: up to 90 degrees at the left shoulder for hit 2, 156 for hit 3.
- When it continues like this, set the crossfade to 0.05. Keep `MOCAP_FADE_ATTACK` 0.12 for the first hit and for strike 4.
- `mocapPrevFinish` must be the last sampled `t`, so the linger continues from what is on screen.
- **Strike 1 skips the opening flourish** (0.20 to 0.47). At 2.4x it is a blur, half hidden by the crossfade. Judge: if Pedro misses it, set the first point back to {0, 0.20}.
- Leave the strike lists in the `Mocap` modules alone (generated). `TCSword*.luau` is git-ignored, so the curves belong in `AnimController`.
- NPC lights use the same curves over a 0.50 s windup, so the coil lasts longer. Check that the parry still reads.

## 2. Free the striking foot

**Problem.** `stepFists` runs `FootLock.step` on both feet, which overrides the clips' own footwork with a 0.21 to 0.30 s procedural step. In a horizontal-only offline copy of that function, 0.03 s after the hit the kicking ankle was 1.6 to 2.0 studs ahead where the clip wants 2.95. The jab's stepping foot was still behind the body (-0.2) where the clip wants 1.8 ahead. `progress.md` records 3.4 studs for the kick in a past playtest, so **measure this in Studio first**.

**Fix.**
- `FootLock.step(model, pose, dt, free: { [string]: boolean }?)`. A free side is skipped by the step chooser and by `solveLeg`, so it keeps the clip's joints. Each frame set its `planted` and `plantedRot` to the shown ankle, and clear `stepTo`, so it locks again without a jump.
- Free side: jab Right, cross Left, kick Right, charged Right. Free from the start of the attack to 50% of recovery. The other foot stays pinned and carries the weight.
- The hip sink also applies to a free leg: lift its ankle target by `sink`, or the foot dips into the floor.
- Sword swings: do not change yet. Measure foot slide on hits 2 and 3 first. Only if it looks dragged, free Right on strikes 1 and 3 and Left on 2 and 4 (the feet that travel in the clip).

## 3. Finisher thrust (`thrustPose`)

**Problems.**
- The twist signs work against the thrust. Positive yaw brings the right shoulder forward, so today the shoulder goes 1.17 studs forward in the coil and back to 0.69 at full extension (measured with the 70 degree stance).
- The lean is applied in the hips' space, and the hips face 70 degrees left, so much of it tips the body sideways.
- The hips do not move at all, and the pose is frozen from contact to 45% of recovery.

**Values.** Build the turn in character space, then convert:

```lua
local twist = math.rad(-20) * relax + math.rad(18) * ext
local lean = math.rad(12) * ext
local hips = out.Root.Rotation
out.Waist = hips:Inverse() * CFrame.Angles(-lean, twist, 0) * hips * base.Waist
```

- Shoulder becomes 0.83 forward in the coil and 1.41 at extension: **0.7 studs more reach at contact** than now.
- Counter-turn the neck by `-twist * 0.8`, so the eyes stay on the target.
- Hips drive it. After computing `hips`: `out.Root = CFrame.new(0, -0.10 * relax - 0.25 * ext, 0.12 * relax - 0.40 * ext) * out.Root` (-Z is forward). `FootLock.step` keeps the feet planted, so this becomes a real lunge. **Correction after review:** `FootLock.step` only pins the feet horizontally. Their height follows the Root, so the drop must be passed in and added back to the foot target height, or both feet go 0.25 studs into the floor. Judge: if a knee locks straight, reduce 0.40 to 0.30.
- Coil sooner: change both `w * 0.6` to `w * 0.55` and `w * 0.4` to `w * 0.45`. In the caller, the body blend `math.max(w * 0.8, 0.15)` becomes `w * 0.5`; today the body only arrives at 0.20 s, after the coil is over.
- Thrust ease `1 + u * u` becomes `1 + u * u * u`: later and sharper, still full at `w`.
- Replace the frozen hold with a drift: between `w` and `w + 0.45r`, push the Root a further 0.08 forward and add 2 degrees of lean, easing out. Fade both back over the return.

## 4. Impact, trail and fade-out

| What | Now | Change to |
| --- | --- | --- |
| `HITSTOP` | 0.06 for everything | 0.06 for lights and blocks; 0.09 for `PlayerHeavy`, `FistHeavy` and the last combo hit |
| Hit-stop feel | Dead freeze | Freeze the clip, but shake the attacker's Root sideways by 0.04 studs, 2 cycles, decaying to 0. Judge: skip if it looks like jitter on mobile |
| Trail start | 0.91 `w` | 0.70 `w`: the coil ends at 0.6 to 0.7 |
| Trail end | `w + 0.18r` | `w + 0.35r`: covers the follow-through |
| Fist fade-out | Pose frozen while it fades for 0.25 s | Keep sampling the clip past its end at 0.5x during the fade, as the sword linger does |

- The hit event reaches the attacker late by their ping, so today the freeze lands past the contact pose. The slow first part of each `rec` curve keeps the body near contact until it arrives. **Check with the network simulator at 80 to 100 ms.**
- `hitStop` moves `action.start`. Do not use longer stops than these: a cancel at 50% of recovery (0.16 s) would cut into them.
- Camera shake and sparks are in `FXController`, outside T-023. Leave them.

## 5. Walk, jog, sprint

**Feet speeds are fine.** Measured ground speed of the planted foot is about 13 to 15 in the jog (`speed = 12.8`) and 8 to 11 in the sword run (`MOCAP_RUN_SPEED` 10). Leave both.

**Problem (measured).** In the jog and sprint the hips never turn (0 degrees) while the chest swings 109 and 95 degrees before `torsoCalm`. That reads as legs under a separate torso.

**Hip swing** in `stepUnarmedLoco`, before the direction turn:

```lua
-- yaw > 0 = right hip forward, in step with the right leg
local yaw = amp * math.cos(2 * math.pi * phase - offset)  -- phase = clip time / clip.length
move.Root = CFrame.Angles(0, yaw, 0) * move.Root
move.Waist = CFrame.Angles(0, -yaw, 0) * move.Waist
```

| Clip | offset (rad, measured) | amp (judge) |
| --- | --- | --- |
| QWalk | -2.89 | 5 degrees |
| QJog | 2.42 | 7 degrees |
| QSprint | 2.55 | 8 degrees |

- Compute one yaw per clip and mix them with the same weights as the poses. The sword run already swings its hips 25 degrees: leave it.
- **Start, stop and turn weight:** take the change in *world* velocity, turn it into character space, then smooth it (`dt * 8`) and tip the Root toward it, up to 5 degrees at 60 studs/s^2. The body leans in on a start, sits back on a stop and leans into side changes. Same for the sword jog. Multiply by the movement layer's weight, so it is off in the air.
- **Sword sprint is frantic:** at 26 studs/s the rate hits its 2.4 cap, about 6.9 steps per second. While `mocapSprintW` is up, scale both hip rotations by 1.2 (the axis-angle method already used for `MOCAP_WALK_STRIDE`) and divide the playback speed by 1.2: about 6.2 steps per second. Judge: knees must not hyperextend.
- **Slow sword stepping (`FootLock.step`):** `STEP_HEIGHT` 0.22 to 0.28, and let the hips dip 0.05 in the first third of each step so the landing has weight. Judge.

## Found on the way: needs Pedro, do not change in T-023

**The sword heavy has no animation of its own.** The server sends combo 0 for heavies, which wraps to strike 2, so `PlayerHeavy`, `NpcHeavy` and the red `NpcSweep` all show the second light swing, only slower. The clip's strike 4 (a deep overhead chop: chest leans 55 degrees, hips drop 0.6) would suit the heavy. That changes a move, so it is a question. **Until he answers:** keep strike 2 with the strike 2 curve above. For `start`, use 1.25.

## Check in Studio

- [ ] `DebugAttack` = `PlayerLight|2|0.25` and `|3|0.25`: blade in front of the chest, not past it
- [ ] `DebugAttack` = `FistLight|2|0.29` and `|3|0.29`: fist and foot extended in front
- [ ] Slow-motion capture of fast clicks, all 3 punches and all 5 swings: no pop between hits
- [ ] Slow single clicks: each move returns to idle without a freeze
- [ ] Kick foot distance at the hit, with and without a target in front
- [ ] Edge roll (`updateEdgeRoll`) still leads with the edge at the new swing speeds
- [ ] Blade does not cut through the body on strike 1's new start and on the thrust
- [ ] Finisher: feet planted, no locked knee
- [ ] Jog in 8 directions in shift lock: hip swing does not fight the direction turn
- [ ] 80 to 100 ms simulated ping: hold still reads as contact
- [ ] `Config.Attacks` has no diff; console clean
- [ ] Phone view: the coil and contact read at small size

## Five captures for the review

Real attacks, not `DebugAttack` (it shows no lunge). Slow motion if possible, same angles before and after.

| # | Moment | Camera |
| --- | --- | --- |
| 1 | Sword, 5 fast clicks on a dummy, then slow single clicks. Stills at the contact of hits 2 and 3 | Side-on from the character's right, chest height, 12 studs |
| 2 | Finisher thrust, windup to return: once with a dummy at 4 studs, once with nobody (full lunge) | Side-on from the right, at knee height, floor line visible, 10 studs |
| 3 | Jab, cross, kick, jab, fast, standing and then moving. Still at the kick's contact and at its landing | Side-on from the right, hip height, whole body and floor visible, 10 studs |
| 4 | Unarmed: start, jog, a wide curve, sprint, hard stop. Then shift lock: jog straight while sweeping the camera | Behind and 45 degrees to one side, 14 studs; the shift lock part from the player's own camera |
| 5 | Sword: walk, sprint at 26, hard stop | Side-on, tracking the character, hip height, 14 studs |

Then replay capture 1 once from the normal phone camera with 80 to 100 ms simulated ping, to judge the impact hold.

## References

A quick search found no usable timing data for the five reference Roblox games, so the values come from our clips, not from them. Hit-stop: [a Capcom column](https://game.capcom.com/cfn/sfv/column/131545?lang=en) gives 8, 12 and 16 frames as an example for light, medium and heavy; ours stay shorter because combos cancel after 0.16 s. A [melee animation guide](https://mocaponline.com/blogs/mocap-news/sword-melee-animation-guide) suggests 2 to 4 slowed frames at contact, which is what the start of each `rec` curve does. Both were read as search summaries, not in full.

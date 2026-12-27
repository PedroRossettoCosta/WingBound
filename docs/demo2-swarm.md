# Demo 2 swarm (2026-12-26 evening)

Pedro, after playing the all-in-one test: "our animations are way better than the forge gui but im still not satisfied with our sword fighting one, can we swarm that so that we can have various agents making it better and more realistic, also look at the lighting and fighting details that make hits feel more impactful". The team is back on, for this file only. No ForgeGUI. No new downloads: if you need a file from the internet, send the Producer the link, license and size and carry on.

Base branch: `feat/demo2`. Work on your own branch, merge `origin/feat/demo2` first, push your branch, never `main`. Only the Producer drives Studio. Recording of today's sword combo (first 5 s = ours): `C:/Users/USER/Documents/GitHub/WingBound/art/mocap/captures/2026-12-26_current_combo.mp4`.

## What Pedro wants from the sword (his own words over time)
- Realistic, weighty, not gliding. The whole body moves: big hip and torso turns, legs included, height changes.
- Fighting stance side-on, right leg clearly forward (hips about 70 degrees, torso about 50), not crouched too low. Sword arm fairly straight and forward, left arm loose at the side.
- Swings really swing the sword. Smooth from one hit into the next: end pose is the next wind-up. 5-hit light combo that ends in a thrust. No ugly pose after the thrust.
- Dislikes: AI-looking or procedural poses that look "horrific/unrealistic", crossed or tangled legs.

## New direction, overrides everything above and the first score sheet: WILD (Pedro, 2026-12-26, late evening)
"i want the sword animation to look a bit more "wild" rn it just looks like fencing". He said this while playing "Mocap".

Think of a young dragon rider who throws the whole body into every cut, not a duelist scoring points. "A bit more": raw and dangerous, still real weight, never silly or random.
- **Big arcs from big coils.** The blade starts behind the shoulder or hip and ends behind the body on the other side. No small wrist cuts, no point aimed at the enemy between hits.
- **Momentum runs through.** Every cut pulls the body along: the shoulder drops, the back foot drags or swings round, the rider almost loses balance and turns that into the next cut.
- **At least one hit with a full turn or a leap** in the middle of the combo, and a heavy that leaves the ground. Clear highs and lows: deep crouch, then up and over.
- **Uneven rhythm** inside the fixed server times: long coil, violent release, short hang. Not five equal beats.
- **Loose, alive body:** free arm thrown out for balance, head and hair follow late, a shake or shoulder roll at the end.
- **The finisher stays a thrust, but not a fencing lunge:** charge in low, shoulder behind the blade, whole body behind it, skid to a stop.
- Allowed now: chest turning past 75 degrees, also a full spin, if the head whips back to the enemy before contact; tip reach up to 7 studs; two hands on the grip if the sword does not change place in the right hand.
- Still fixed: server timing and contact moments, combo cancel at 0.16 s after contact, right leg forward in the idle stance, no crossed legs in a held pose, blade never through the body, feet do not slide.

## How the slots work
`src/Shared/Modules/SwordSets.luau`: one entry per sword style (clip, timing curves, strike order, heavy strike, finisher). In Studio, P flips between them, so Pedro compares them in the same fight. A clip is a module in `src/Shared/Mocap` with the format `tools/mocap/retarget.py` writes (15 joint quaternions + Root offset per frame, fps, `grip`, `strikes`).
- Add your own set, with your own clip name. Do not edit `Current` or another set.
- Server timing (`Config.Attacks`), hit moments and parry windows do not change.
- Shared code in `AnimController` or `FootLock`: only if your style cannot work without it, switched by a field of your set, kept small, and named in your report.
- `TCSword*` clips are licensed and git-ignored. Clips derived from them must be git-ignored too: name them `TCSword<Something>` and give the file path.
- Self-check before you report: render a frame sheet and a slow-motion video of all 5 hits plus the heavy in headless Blender (`C:/Program Files/Blender Foundation/Blender 5.3/blender.exe -b`), from the side and from behind at the game camera. Look at them and fix what looks wrong, at least two rounds. Leave Pedro's open Blender window alone.
- Measure and report: blade frames inside the body (target 0), foot slide while planted, biggest joint jump between hits, blade tip distance in front at each contact (target about 5 to 6 studs, centred).

## Work
| Task | Who | What | Deliver |
| --- | --- | --- | --- |
| S1 judge | Lead Animator | Watch the recording frame by frame. List the 5 to 8 things that make it look unreal, worst first, with times. Write a one-page score sheet from Pedro's words. Send the list to the three animators early, then score their sets and say what to combine | `docs/animation/sword-swarm.md` |
| S2 "Weight" | Animator | Rework the current combo: real wind-up and follow-through, hips lead shoulders lead arm lead blade, weight shift onto the front foot, steps that carry the body, clear height change, overlap in the free arm and head. Keep its character | set `Weight` |
| S3 "Mocap" | Kestrel | Build a combo from other real motion capture we already own (`art/mocap`, `WingBoundAnims` Unreal project): best strikes cut, mirrored, joined at matching poses, side-on stance, thrust at the end, real overhead for the heavy | set `Mocap` |
| S4 "Handmade" | Rook | Key a new combo by hand on the R15 rig in headless Blender, from real longsword/katana cutting mechanics: guard, step, cut, follow-through into the next guard. Clear poses, arcs, spacing; not a procedural formula | set `Handmade` |
| S5 impact | Developer | Hits that feel heavy (list below), in `FXController`, `CombatFX` and Config | branch `agent/developer` |
| S6 look | Art Director | Exact values for combat effects and for a second light look, "Bright", from Capi #73, next to today's golden afternoon | `docs/art/demo2-look.md` |
| S7 dragons | 3D Artist | Navy, White and Black in v2 from their pictures, with the Art Director's notes | `.glb` + `.blend` |
| S8 review | Engineer | Reviews S2 to S5 as they arrive | PASS or findings |

## S5 impact list (Capi #80 "How to make a sword hit feel heavy" and #270 "Anime hit feel")
Pedro picked #80 himself: "bigger hit reaction (defender sent flying), red flash instead of white, screen shake + hit stop, then slash trails and sparks. The point of the reel: the flash and the freeze-frame matter as much as the swing animation itself." So do 1, 2 and 3 first and make them clearly visible.
For 2 we own real capture in `C:/Users/USER/Documents/GitHub/WingBound/art/mocap/motifect/json`: `stagger_backward`, `hit_react_body`, `hit_react_chest`, `hit_react_face`, `knocked_to_knees`, `knockdown_fall`, `get_up`. Convert with `tools/mocap/retarget.py --unarmed --in-place`. Finisher and heavy on a normal enemy: sent flying back, knocked down, gets up. The Captain only staggers. Players are never knocked down for longer than today's stun.
1. Hit stop on **both** fighters: about 3 frames (0.05 s) light, 0.09 heavy and finisher, release together. Attacker side exists in `AnimController.hitStop`.
2. Bigger reaction on the one who is hit: directional flinch by the side the blade comes from, a real stagger and short push back on the finisher and heavy. Knockback is decided by the server, small, never through walls or off the outpost cliff.
3. Red flash instead of white on damage, 0.08 to 0.12 s. White stays the parry telegraph and red also means unparryable today: keep the two readable, propose a fix if they clash.
4. Slash trail that is thin and tapered instead of the wide flat white ribbon in the recording. Speed lines only on the finisher and heavy.
5. Sparks in the direction of the cut, a short impact flash of light (PointLight, 0.08 s), dust at the feet on heavies. Kids first: no blood.
6. Camera: directional kick along the cut, small, not random shake. `shakeCamera` moves the camera sideways at random today. Respect a `ReducedMotion` setting in Config.
7. Hook points for sounds (no uploads yet).
Budget: phones first. Pool everything, no new instance per hit where avoidable.

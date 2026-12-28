# T-057 round 2 · desktop · cb455ac · WingBound_DEMO3.rbxl

## T-051 · pass on sampled routes with two clearance concerns

Clean desktop startup, 8 services and 14 controllers. No LandingPath or DragonRig errors. Approximately 60 fps. TestTrial → Heard → Pick, orbit ~20 s then approach from 14 studs south. Instant approached Black immediately. Every landing ran unskipped. No visible hitch. First observed remaining dive 4.56–4.57 s of 4.6 s. Camera held to +3.18–3.20 s, card +3.68 s. No sudden head rotation around contact.

| Dragon | Frames | Nearest tree | Nearest cliff | Max ms first 9 dive frames | Max head degrees/frame ±250 ms |
|---|---:|---|---|---:|---:|
|Brown|1506|Pine_49 11.714 L 23.417s (225.9 31.1 -59.8) to (237.4 28.6 -60.2)|33.296 L 17.552s (137.8 68.4 -85.9) to (111.1 48.5 -84.7)|17.2|2.37|
|Green|1497|Pine_65 21.767 L 23.501s (184.3 24.9 93.6) to (166.7 19.5 105.2)|27.757 L 11.484s (150.7 71.7 99.6) to (135.1 49.7 106.1)|18.2|1.89|
|Navy|1673|Pine_30 11.948 L 26.483s (306.1 19.0 -151.5) to (304.7 16.3 -163.0)|13.978 L 15.534s (320.6 64.6 -185.5) to (323.3 58.3 -197.7)|18.9|2.29|
|Red|1506|Pine_66 16.642 R 15.117s (370.2 49.6 128.1) to (374.7 33.6 128.6)|30.795 L 13.301s (326.1 66.3 173.2) to (331.2 59.1 202.7)|18.1|2.67|
|White|1500|Pine_16 27.682 R 14.068s (474.6 53.8 -65.3) to (499.6 42.0 -64.2)|24.554 L 14.101s (499.2 77.3 -68.2) to (516.4 60.2 -72.0)|18.0|2.56|
|Black|1494|Pine_17 15.260 L 23.434s (417.0 34.9 86.3) to (405.2 28.4 93.4)|1.001 L 15.169s (519.6 72.6 60.3) to (520.6 72.4 60.2)|17.7|2.28|
|Black2|1500|Pine_50 18.332 L 2.868s (446.0 39.9 96.8) to (455.4 33.2 111.0)|1.593 L 15.184s (519.1 72.7 59.3) to (520.7 72.7 59.8)|18.1|2.06|
|Instant|313|Pine_50 12.914 L 3.701s (455.9 39.3 99.5) to (455.9 35.0 111.6)|49.632 L 0.035s (468.0 12.9 59.6) to (516.6 3.8 55.6)|17.7|2.04|

Distances in studs. L/R are rig bone names, followed by seconds from SkyAt and world coordinates tip → surface. Tracked both maximum-span mesh vertices through live bone transforms each render frame through touchdown. Tested all 116 actual pine meshes using closest mesh points after bounds rejection, including non-queryable foliage. Terrain-only rays in 82 directions per tip per frame excluding hits below or at Y=1 to separate flat floor. Approximate surface distances, not a swept collision proof. Separate trunk proxies, other body parts and all possible orbit phases not exhaustively scanned.

- **Rook / Environment** Black near east cliff at 15.17 s. 1,250-ray refinement gave 1.000 stud. Repeat 1.59. No confirmed penetration. [Cliff view](cliff1.jpg).
- **Lead Animator** Feet settle, with brief sinking on Black. Weighted lowest rest vertices at +0.25 s measured both hind feet 0.45 studs below landing plane, ~0.17 below at +1 s. Front pair initially 0.49 above, within 0.08 by +0.25 s. Dust obscures exact contact. White front feet 0.82 above initially, 0.10 by +1 s. [Launch](rise0.jpg) · [Bank](rise2.jpg) · [Dive](dive1.jpg) · [Flare](dive5.jpg) · [Landing scene](dive6.jpg) · [Approach](touch1.jpg) · [Dust](touch3.jpg) · [Settled](touch4.jpg).
- Pick Black then TestOutpost at +0.24 s returned dragon home with zero offset, no owner, no warning. Solo Studio disconnect at +0.16 s left zero players, no owner/glow and LandAt set. Two QA probe errors from sampling before data existed, excluded from game errors. No place edits.

## Trial observations

[Picker](picker.jpg) shows Easy, Medium, Hard, Very hard. Brown **pass**. Three intentional misses gave two [Try again prompts](prac4.jpg), no practice heart loss, then scored play. [Blue Block](prac0.jpg) · [Miss](prac2.jpg). Late feedback arrived ~0.28 s after scheduled strike, no second delayed claw seen. Nine scored blocks, 5/5 chains, three hearts. BeginBond led to Fly with DragonId Brown. Cue and ring rectangles never intersected in 2,886 rendered frames. Scripted inputs, no hardware or child study.

White **pass** for stones. Replayed both 5/5 sequences at server times 1798433767.62 and 1798433794.87. Second included fire. No heart loss. Practice has no numeric progress so the driver read the first stone label before moving on. Correct Block and Dash advanced after one practice each. Stopped at scored attacks. No leftover White Block wording found in source or observed UI.

## T-060 and full crossing

**Pass** from spawn z960 without J or teleport. Four spans began 1.15 / 16.28 / 37.50 / 59.18 s. Gust counts 0/2/2/3. All four presses accepted, last span stopped 85.01 s at z104.43 then Yard / Talk to Instructor Bram. Scripted Humanoid movement and Move/Jump inputs. Wet on spans 3 and 4 at 41.67–47.67 and 71.77–77.82 s. On span 3 outside pushes, mean absolute balance 0.0485 dry (195 samples), 0.0561 wet (99). Same feedback controller, different path segments. WET marker and rain text visible, streaks hard to pick out.

**UI Designer, minor fail** at desktop 2229×586. Rain! Slippery stone touches the bottom of the quest panel. Message bounds x45–580 y21–58 intersect Step x16–228 y16–29. Still readable.

**Five falls pass** fresh Play, held full right on span 1 for five slips. All respawned at z960 with Cross the bridge 0/3. Meter hid within 0.02 s of each stop and returned on every entry. Attempts 1–6 returned factors 1/1/0.9/0.8/0.7/0.6 and windows 0.72/0.72/0.82/0.92/1/1 s. Span 1 has no jump so the wider window is telemetry only.

Black **pass**. Scales 7/7, fire 10/10, stones with fire 6/6 at server time 1798434091.94, chains 7/7. Three hearts left at BondReady. BeginBond changed QuestStep to Fly with DragonId Black. Of 38 Strike events 30 got Good including the two practice defenses. All eight canceled feints gave Fake! and no press. Example at 1798434118.19 Dash windup → 4119.02 Stop → 4119.03 Fake! → 4119.53 Block windup. No early, wrong or late results. Big cue and ring were both visible on 9 of 11,128 sampled frames, zero intersecting rectangles. Observed Blue Block / Orange Dash. Movement via Humanoid steering toward visible scales, numbered stones and safe floor, actions via timed gameplay remotes. No quest result attributes edited.

T-060 checkpoint reset confirmed. Span 2 returned to factor 1 and 0.72 s after recovering from five falls and completing span 1.

Focused Brown repeat **pass**. Missed once, then defended correctly on retry. Advanced directly to Real. All three missed-claw slashes appeared on the client ~16.5 ms before the advertised hit and reached 6 studs long at +50.5 ms. On the defended retry the same measurements were −17.3 and +51.2 ms. No late visual onset detected.

## Scope and handoff

Desktop only. Play stopped. No fixes. Unrun: phone and physical gamepad, live multiplayer replication, every approach direction, complete Green/Navy/Red trials and White bond, physical child reaction timing. Round 3 sword retakes require actual F input and an 8–10 stud camera. Round 1 remote-only screenshots do not prove a block pose.


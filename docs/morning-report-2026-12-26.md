# Morning report: 2026-12-26

Draft, kept current during the night. Everything is on branch `night/2026-12-26`. Nothing was merged to `main`.

## Built
- **Realistic world look (T-027, T-029)**, Producer from the Art Director's brief: rock cliffs instead of boxes, golden afternoon light, clouds, real fire, pointed pines, blue college banners, sandstone outpost. Before and after pictures in `docs/qa/world-look/`. Runs with a clean console, no rock on any path, clearing or fight floor checked. Engineer: pass on the world code. His small notes are fixed, not re-reviewed: fog stays below the bridge, and invisible walls keep players on foot in the woods (tested by pushing a player out at seven places). Not tested on a phone, and nobody has flown past the rock spires, which are now solid. The 3D Intern added bridge supports, tower roofs, battlements, boulders and palisades: 2,141 of 3,000 parts, builds in 77 ms, console clean. Engineer: pass, and his two small visual notes are fixed.
- **Security review (T-025)**, Security: no button message lets a player set damage, health or progress, but the server trusts where players say they are. Two serious findings, fixes queued for the Developer (T-028). `docs/security/2026-12-26-slice-review.md`.
- **Animation polish plan (T-024)**, Lead Animator: exact values for the Animator. Main find: sword hits 2 and 3 land after the blade has already passed the target. Not seen in motion. `docs/animation/polish-brief.md`.
- **Combat fixes (T-003)**, Developer: missed swings, letting go of block and the Captain's sweep no longer hold the lock. Reviewed, tested by the Developer in the dev place, QA retest open.
- **World (T-011)**, 3D Artist: bridge with 3 checkpoints, woods, cliff-top outpost. Reviewed. Rough shapes, not final art.
- **Dragon flight (T-010)**, Animator: 6 variants, up and down buttons, automatic climb, fire breath mounted and on foot. Reviewed. Animator's test: yard to outpost in 33 s holding forward.
- **Quests, bonding trial, raiders, Captain, replay (T-013)**, Developer: reviewed, tested offline only. The last trial timing change also passed the Engineer's review; QA's test is open.
- **Dragon models (T-012)**, 3D Artist: 6 variants in 3 sizes, about 7,000 triangles each, in `art/models/dragons` (start with `renders/WB_Dragons_SizeLineup.png`). Not in Roblox yet: the game still flies the simple built-in dragon.
- **Sync tool (T-009)**: loads a branch into `WingBound_dev.rbxl`.
- **Drafts to judge:** `art/audio` (10 sounds, nobody has listened to them), `art/concepts` (9 images), `docs/style-guide.md`, `docs/ui/slice-hud.md`.
- **Full playthrough (T-020)**, QA: the whole loop works from the bridge to replay, with helpers (teleports, enemies set to 25 HP). Combat fixes retested: pass. A run without helpers is still open. Report: `docs/qa/2026-12-26.md`.
- **New buttons, bars and panels**, Producer: ForgeGUI art, then made smaller and gathered around Jump (Pedro: "covering too much of the screen"). Seen on 667x375, 844x390, iPhone 16, iPad and PC. The six combat buttons were pressed on a simulated iPhone 16 and all reach the server. Engineer: pass, and his four small notes are fixed and re-checked. This also replaces the fix for Block being off the screen. Dragon buttons not pressed yet (T-021).
- **Smaller HUD (T-031)**, UI Designer: quest panel, bars, compass and minimap cover about 8% of a small phone screen, was about 18% (calculated, touch buttons not counted). Quest shown once. Engineer PASS. Seen on PC and a simulated iPhone 7, console clean. Not tested: a real fight, flight, live trial texts, tablets, a real phone. Pictures: `docs/qa/hud/`.
- **QA round T-021**: phone buttons, Block on two phone sizes, HUD in a fight, in flight and on a tablet all fine; 60 FPS on a simulated iPhone 13. The bridge without helpers took 62 s of moving, 1 fall. Bugs found and fixed: dragon stuck at the woods walls (the Producer's own mistake), dragon buttons frozen when switching from PC to phone; the Producer tried both fixes in Studio and they work. Also fixed and tried by the Producer: a press exactly at zero in the trial could fail; now 5 of 5 passed, up to 0.15 s late, on a PC without lag.
- **Security fixes (T-028)** and **kinder fights (T-034)**, Developer: reviewed and merged. The Producer played bridge, yard, trial and four deaths with them, all fine; the outpost fights with the new numbers are not played yet. To know: after the yard step players can no longer stagger or parry-lock a sparring partner, so practice there has no opening.
- **Animation polish (T-023)**, Animator: first pass done, no ForgeGUI credits spent. Pedro judges on the captures: sword hit 1 skips its opening flourish, and the thrust now turns the shoulder into the hit.
- **Dragons (T-026, T-030)**: all six realistic pictures are done (blue, white and black at 08:22). Blender: Red and Green approved by the Art Director, Brown needs a second round (plain head, horn like a tusk, straight wing edge). Dragon sizes differ between the style guide (Green smallest, Black 1.35) and the game (Brown smallest, Black 1.24); the game numbers stay until the new models go in.
- **Pacing check (T-032)**, Balance: simulated, not playtested, with guessed player skill. A first run takes about 4 to 5 minutes for a good player and 11 for a new kid; the target is 15 to 25, and numbers alone cannot fix that. Raiders and the trial look too hard for new kids. Found in the code: a player who dies at the outpost loses the sword and can only get one back at the college. The Director decided: weaker raider and Captain hits, raiders parry less, the Captain parries as before, more time in the trial, sword kept after a death, the yard first sends you to the sword and asks for 3 fresh Blocks. The Developer builds this after the security fixes (T-034). **Question for Pedro:** which of these should make the first run longer: yard lessons with a raider bout, a ring flight drill, a warm-up raider plus a second Captain phase? The Director suggests starting with the yard lessons, and aiming the 15 to 25 minutes at new kids. Details: `docs/T-032-decisions.md`, `docs/balance/T-032-pacing.md`.
- **Background sounds (T-033)**, Sound: 22 s loops for bridge, woods and outpost, plus two more parry sounds, in `art/audio/`. Lengths, sizes and loop seams measured fine; nobody has listened to them. Not in the game: that needs an upload, which waits for Pedro.
- **New dragons (T-022, T-030)**, 3D Artist: red and green are approved by the Art Director (Blender only). Look at `WB_DragonV2_Medium_Red_t030_r5_compare.png` and `WB_DragonV2_Small_Green_t030_r5_compare.png` in `art/models/dragons/renders/`, the concept picture on the left. Known leftovers: shoulder scales look melted, green's chest strip is too narrow, its saddle is half hidden, red has a small hip crease. These are being fixed in the shared script, together with different wings, necks, horns and tails so the outlines differ. Brown is next, then navy, white, black. Not in Roblox yet: that needs an upload, which waits for Pedro. New realistic pictures for green and brown are ready; blue, white and black wait for the picture limit to reset.

- **Story cards (T-038)**, UI Designer: nicer cards for naming, the trial and the restart. Engineer PASS, merged, not run yet and not in the test copy.
- **08:54: Pedro paused the team.** Next steps are in `progress.md`.

## Decided without Pedro
- Captain keeps his lost health when you die. To undo: reset his health in QuestService.
- Players cannot hit each other. To undo: the player check in CombatService `findTargets`.
- One defense against the sparring partner finishes the yard, bonding is a 2 s hold, two waves of 2 raiders. To undo: `ConfigQuest`.
- The outpost stays on a high cliff and dragons climb by themselves. To undo: `ConfigWorld`, `ConfigDragon`.
- The woods stay open outside the trial (the MVP doc says only during it).
- Working dragon names and color to size pairing come from the concepts.

## Agent limits
Pedro's rule: agents near their limit report, and their tasks wait for the reset.
- Developer, Animator and QA share the ChatGPT limit. It ran out at about 03:45 and resets at 07:23. QA had finished T-020, the Developer had pushed the Block fix, the Animator had finished flight. Waiting: T-021 (QA: buttons and trial timing, starts 07:27) and T-023 (Animator: polish of walking, punches and sword swings, starts 07:34), and T-028 (Developer: security fixes, starts 07:43).
- Concept Artist: the picture limit ran out after the green and brown dragons, it should reset around 08:08. Blue, white and black wait, restart planned for 08:13; written notes are ready.
- 06:41 check: the brown dragon task had not reached the 3D Artist, so about 50 minutes were lost; sent again at 06:42. HUD, pacing and sound tasks are done. Studio is free until QA starts at 07:27. The limits of the Claude and Gemini agents are not shown on their screens.
- 07:30: the ChatGPT limit has reset and QA started T-021. Before that, three scripts in the Studio test copy were one commit old: the trial timing fix (`7e498f2`) had never been put in. It is in now, all scripts match the night branch by fingerprint, and the game starts clean. QA played it: a press on the signal passes, no press restarts the year. Two bugs found: a press exactly at zero can fail when the number arrives late (goes into T-034), and the dragon buttons freeze if the game switches from PC to phone while running (T-035).
- 07:35: Animator started, first T-035, then the animation polish (T-023).
- 07:41 check: 3D Artist reached the Gemini limit after reading the brown dragon task; nothing was built yet, continues at 08:09 (reset 08:06). The Concept Artist restarts at 08:13. QA is on its last points. Animator: first animation polish done outside Studio, 0 ForgeGUI credits spent (it could not reach ForgeGUI, so the balance was not read).
- 07:54: QA, Developer and Animator have 6% of the ChatGPT limit left; everything they made is pushed. Done since 07:30: T-021 (QA), T-028 security fixes and T-034 kinder fights (Developer, both reviewed and merged), T-023 first animation pass (Animator, code reviewed, not merged until seen in motion). Waiting for the reset: before/after captures of the animations, QA of all new fixes, fast tapping (T-037).

## Blockers parked
- **GitHub LFS limit:** not from WingBound. None of the eight repos on this PC has any LFS file, so look at other repos on the account (GitHub, Settings, Billing). WingBound is 119 MB of normal git data.
- **Main place file:** `Lighting.LightingStyle` was set to Realistic in `WingBound_dev.rbxl`. Code cannot set it, so `WingBound.rbxl` needs the same setting.
- ForgeGUI: Pedro has the Creator plan (150k credits a month) and set a limit of 35k a week. About 25.2k used on 2026-12-26 (12 button/panel images, roughly 1.7k each, and 1 dragon picture, roughly 5k). New rule from Pedro: ForgeGUI only when he says so. One job is allowed, T-023, and the balance (134,842) must not go below 80,000.
- Capi's questions Q4 to Q7 wait on branch `ask/wingbound-q4-q7` of the bridge repo. The guard blocks pushes to `main`, so Pedro has to merge it.
- Saving (DataStore) not started: needs Pedro.
- Sounds need Pedro to listen, then upload them to Roblox.

## Questions (max 7, one line each)
1. Should the Captain heal when you die? Default if no answer: no.
2. Trial: tapping guard in a steady rhythm always passes it. Leave it? Default: leave it, because a fail restarts the whole year.
3. Dragon fire from the air beats raiders and the Captain with no risk. Allow it only on foot in those fights? Default: not changed yet; the Director recommends yes.
4. May the heavy sword attack get its own overhead chop? Today it is the second light swing, slowed down. Default: no change.
5. Is the style guide right for you? Default if no answer: the draft stays, except that dragons follow the realistic picture Pedro chose.

# Morning report: 2026-12-26

Draft, kept current during the night. Everything is on branch `night/2026-12-26`. Nothing was merged to `main`.

## Built
- **Combat fixes (T-003)**, Developer: missed swings, letting go of block and the Captain's sweep no longer hold the lock. Reviewed, tested by the Developer in the dev place, QA retest open.
- **World (T-011)**, 3D Artist: bridge with 3 checkpoints, woods, cliff-top outpost. Reviewed. Rough shapes, not final art.
- **Dragon flight (T-010)**, Animator: 6 variants, up and down buttons, automatic climb, fire breath mounted and on foot. Reviewed. Animator's test: yard to outpost in 33 s holding forward.
- **Quests, bonding trial, raiders, Captain, replay (T-013)**, Developer: reviewed, tested offline only. The last trial timing change also passed the Engineer's review; QA's test is open.
- **Dragon models (T-012)**, 3D Artist: 6 variants in 3 sizes, about 7,000 triangles each, in `art/models/dragons` (start with `renders/WB_Dragons_SizeLineup.png`). Not in Roblox yet: the game still flies the simple built-in dragon.
- **Sync tool (T-009)**: loads a branch into `WingBound_dev.rbxl`.
- **Drafts to judge:** `art/audio` (10 sounds, nobody has listened to them), `art/concepts` (9 images), `docs/style-guide.md`, `docs/ui/slice-hud.md`.
- **Full playthrough (T-020)**, QA: the whole loop works from the bridge to replay, with helpers (teleports, enemies set to 25 HP). Combat fixes retested: pass. A run without helpers is still open. Report: `docs/qa/2026-12-26.md`.
- **New buttons, bars and panels**, Producer: ForgeGUI art, then made smaller and gathered around Jump (Pedro: "covering too much of the screen"). Seen on 667x375, 844x390, iPhone 16, iPad and PC. The six combat buttons were pressed on a simulated iPhone 16 and all reach the server. Engineer: pass, and his four small notes are fixed and re-checked. This also replaces the fix for Block being off the screen. Dragon buttons not pressed yet (T-021).
- **Red dragon v2 (T-022)**, 3D Artist: in progress, made in Blender to match the picture Pedro chose. First version failed the Art Director's review (`docs/T-022-review-1.md`), fixes are being made. The other five wait for the red one.

## Decided without Pedro
- Captain keeps his lost health when you die. To undo: reset his health in QuestService.
- Players cannot hit each other. To undo: the player check in CombatService `findTargets`.
- One defense against the sparring partner finishes the yard, bonding is a 2 s hold, two waves of 2 raiders. To undo: `ConfigQuest`.
- The outpost stays on a high cliff and dragons climb by themselves. To undo: `ConfigWorld`, `ConfigDragon`.
- The woods stay open outside the trial (the MVP doc says only during it).
- Working dragon names and color to size pairing come from the concepts.

## Agent limits
Pedro's rule: agents near their limit report, and their tasks wait for the reset.
- Developer, Animator and QA share the ChatGPT limit. It ran out at about 03:45 and resets at 07:23. QA had finished T-020, the Developer had pushed the Block fix, the Animator had finished flight. Waiting: T-021 (QA: buttons and trial timing, starts 07:27) and T-023 (Animator: polish of walking, punches and sword swings, starts 07:34).

## Blockers parked
- ForgeGUI: Pedro has the Creator plan (150k credits a month) and set a limit of 35k a week. About 25.2k used on 2026-12-26 (12 button/panel images, roughly 1.7k each, and 1 dragon picture, roughly 5k). New rule from Pedro: ForgeGUI only when he says so. One job is allowed, T-023, and the balance (134,842) must not go below 80,000.
- Capi's questions Q4 to Q7 wait on branch `ask/wingbound-q4-q7` of the bridge repo. The guard blocks pushes to `main`, so Pedro has to merge it.
- Saving (DataStore) not started: needs Pedro.
- Sounds need Pedro to listen, then upload them to Roblox.

## Questions (max 7, one line each)
1. Should the Captain heal when you die? Default if no answer: no.
2. Is the style guide right for you? Default if no answer: the draft stays, except that dragons follow the realistic picture Pedro chose.

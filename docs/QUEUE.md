# Task queue

The Producer fills this from the Trello board (the backlog: https://trello.com/b/SXe9yBqj/wingbound). Vertical slice first: M1 to M5 cards.
Before a night run it holds at least 3x one night's capacity, highest value first. Only the Producer edits this file.
Neon's tasks go in `docs/queue/neon.md` (Antigravity, relayed by Pedro).

Status: `ready` -> `doing` -> `review` -> `done`, or `parked` (needs Pedro).

## Task format

```
### T-001: <title>  [M?]
- Status: ready
- Owner: Opus | Astra | Neon | Sol | Jules
- Trello: <card name or link>
- Owned directory: <the only paths this task may change>
- Spec: <what to build, with Config numbers and links to docs/RESEARCH.md>
- Acceptance criteria:
  - [ ] <something a playtest, screenshot or test can prove>
- Needs Studio: yes | no   (one Studio driver at a time)
- Fallback task: T-0xx     (switch to it after 15 min blocked)
- Log: <blockers, defaults chosen, result, commit>
```

## Queue

No other game work until Pedro says go. T-001 and T-002 check work that already exists (Pedro asked for this on 2026-12-26).

### T-001: Playtest the 2026-12-03 combat tuning  [M2]
- Status: ready (waiting for Pedro to open WingBound_dev.rbxl)
- Owner: QA
- Owned directory: none (check only, change nothing)
- Spec: commit 1f860ad on `feat/combat-tuning-1203`. Playtest it in `WingBound_dev.rbxl`, whose code must first match the branch.
- Acceptance criteria:
  - [ ] No console errors on server or client
  - [ ] Attack timings match `Config.Attacks`, and NPC attacks run at player speed
  - [ ] A combo with gaps under `PRESSURE_CHAIN` (0.6 s) keeps the lock, and it ends if the defender attacks, blocks or dashes in the gap
  - [ ] Dashing in that gap counts as an escape: the 10 s cooldown starts and a second one is refused on client and server
  - [ ] In combat lasts 33 s
  - [ ] Sword walk at 11.25 studs/s jogs in all directions without foot sliding or leg twisting (screenshots)
  - [ ] Captain's sweep with the escape on cooldown: can it still be avoided? (T-002 finding 2)
  - [ ] Hit an NPC once, step beyond 6 studs, keep swinging at air: does it stay locked? (T-002 finding 3)
  - [ ] Watch for leg flicker when strafing diagonally backwards, and check sideways sprint (T-002 suspicions)
- Note: T-002 expects the third criterion to fail for block-then-release. Report it, do not fix it here.
- Needs Studio: yes
- Fallback task: none
- Log: 2026-12-26 Producer: all 40 scripts open in Studio matched the files on disk before the commit. Not playtested.
  - 2026-12-26 QA **FAIL overall**. WingBound_dev.rbxl solo Play, stopped and verified Edit. All 36 tracked Luau files matched 1f860ad and Studio (LF-normalized rolling checksums). Studio also contained TCSwordCombo/Idle/Run/Walk absent from Git. Used temporary positioning and health resets, client inputs, Action requests, replicated attributes and CombatFX. Times below are client observations in separate trials. No Script Sync, save, publish or script edits.
  1. **PASS** Console showed 3 services and 6 controllers started. Final LogService histories showed zero MessageError entries on both sides. A separate MCP probe of an uninitialized controller copy errored outside gameplay (see 4).
  2. **PASS for sampled timings** Windup to Swing in seconds, measured vs Config. Sword light 0.250 vs 0.25 and heavy 0.632 vs 0.63. NPC light 0.250-0.267 and heavy 0.632-0.650 matched player speed within frame jitter. Sweep 0.668-0.685 vs 0.67. Fists 0.290/0.867 vs 0.29/0.86. Repeated sword light starts 0.584/0.583 apart vs 0.57 nominal. Individual recovery boundaries and every cancel window unverified.
  3. **FAIL** Sparring Partner light. Lock cleared at 6.580 s, Defending true 6.630, false 6.663, next windup re-locked at 6.697 before hit at 6.963. Reproduced twice. Holding through windup prevented re-lock. In another trial player attacked 49 ms after unlock and staggered partner. Dash cleared pressure. Idle gaps can briefly unlock before the next attack restores lock within 0.6 s.
  4. **PASS server, partial client** Captain light unlocked at 1.197 s. Gap Dash request at 1.199 produced Escape(10), Dash and pressure clear at 1.248-1.249. Replicated cooldown remaining 9.966 s. Second gap at 7.766 with 100 stamina produced no client LinearVelocity and direct retry no server Dash or Escape. Separate client module probe returned early during cooldown but lacked an initialized remote outside cooldown. Live Q binding refusal unverified.
  5. **PASS** InCombatUntil showed 32.97 s remaining on receipt. Client observed clearance 0.050 s after the replicated deadline after leaving combat.
  6. **PASS speed, partial visuals** Sword WalkSpeed 11.25 in eight directions, sampled velocity 11.25-11.27. Reviewed Studio captures JogW/A/S/D, JogWA/WD/SA/SD. No obvious twisted legs. Some frames caught other poses. Stills cannot exclude sliding throughout a stride. Captures reviewed in session only.
  7. **FAIL tested evasions** With pressure and 7.27 s of escape cooldown left, sprint input directly away at sweep windup increased separation from 2.91 to 8.81 studs by Swing. Hit. Sideways attempt with 6.97 s left went from 3.13 to 6.89 and also hit. No conclusion for other starting ranges or earlier movement.
  8. **FAIL** Dummy hit at 0.715 s. Moved from 5 to 16 studs away. Lock ended at 1.248 then returned at 1.482 on windup. Four light Swings without Hit kept it locked until 3.864 and Pressured until 4.447.
  9. **PASS sampled checks** No clear flicker in backward diagonal captures. With sword drawn, 1.2 s per diagonal at 11.25 showed peak left foot rotation per frame of 12.5/12.8 degrees. Left sprint reached 26 (JogALeftShift), peak 34.2 degrees and minimum sampled foot speed 7.39 studs/s. Possible sprint sliding warrants slow-motion review.

### T-002: Review the 2026-12-03 combat tuning diff  [M2]
- Status: done (2026-12-26)
- Owner: Opus
- Owned directory: none (review only)
- Spec: read the diff of commit 1f860ad. Look for logic errors and exploits in the pressure chain and escape, client/server mismatch in `Pressured`, and conflicts with `docs/design.md`. `MIN_WINDUP` was removed and `NpcLight` winds up in 0.25 s, but design.md still says windup >= 0.5 s: say which one should change.
- Acceptance criteria:
  - [ ] Findings with file and line, ranked by severity, or a clear "no problems found"
- Needs Studio: no
- Fallback task: none
- Log: 2026-12-26 Opus: read-only review, nothing playtested. No crash or remote-trust hole found. The server still decides everything.
  1. HIGH: NpcLight windup 0.25 s cannot be parried on reaction and breaks design.md (>= 0.5 s). Call: `Config.luau` NpcLight windup 0.25 -> 0.50, keep recovery 0.32. Needs Pedro's OK.
  2. HIGH: an unparryable sweep extends the pressure lock, so dashing it can need the escape on cooldown (`CombatService.startAttack`, `onAction`).
  3. HIGH: whiffed attacks keep the lock at any distance (`CombatService.startAttack` has no range or hit check).
  4. MEDIUM: attacking or blocking in the gap does not end the chain (`pressuredBy` is never cleared).
  5. MEDIUM: the 0.6 s tail applies even if the presser stopped, left or died, and the HUD never shows Pressured.
  6. LOW: client dashes locally before it sees the lock. No exploit.
  7. LOW: stale comments and design.md text (0.6 s chain missing, fists are slower than the sword).

### T-003: Fix the pressure and escape flaws  [M2]
- Status: ready, after T-001 (Pedro approved 2026-12-26)
- Owner: Developer, diff reviewed by Engineer
- Owned directory: `src/Server/`, `src/Client/`, `src/Shared/`
- Spec: T-002 findings 2 to 5. An unparryable attack does not extend the lock, and a dash during its windup is a normal dash. Renew the lock only if the target is within reach plus a margin, and not after a whiff. Clear `pressuredBy` when, after the lock ran out, the fighter attacks or raises guard. Require a living presser in reach for the tail, and show the pressured state on the HUD. Also finding 1, approved by Pedro: `NpcLight` windup 0.25 -> 0.50 in `Config`, keep recovery 0.32, and reword design.md to "NPC windup >= 0.5 s" (lend that line to the Developer for this task).
- Acceptance criteria:
  - [ ] Each of findings 2 to 5 no longer reproduces in a playtest, with no console errors
- Needs Studio: yes
- Fallback task: none
- Log:

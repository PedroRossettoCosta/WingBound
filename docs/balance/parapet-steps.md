# Parapet step numbers (T-080)

For the Developer (`ParapetStep.luau`, `ConfigParapet`). Plan: `docs/parapet-steps-plan.md` (commit c85af54).
Check: `python docs/balance/parapet_steps_sim.py`. These are **model results, not playtest results** (see the end).

## Values
| Name (suggested) | Value | Meaning |
| --- | --- | --- |
| `Set` / `Reach` / `Plant` | 0.20 / 0.45 / 0.35 s | step with no hover = 1.00 s |
| `Steps` | {19, 15, 15, 15} | 30 studs per stretch, 6 stud gap, 1.6 step. With a gap: 9 before it, 6 after |
| `TipMin` | {0.46, 0.48, 0.49, 0.51} | smallest tip of a step, per stretch |
| `TipMax` | {0.58, 0.60, 0.61, 0.63} | largest tip |
| `Lean` | {0.37, 0.27, 0.20, 0.39} | balance feeds itself at this rate per second |
| `TipFloor` | 0.46 | bonus and easing never make a tip smaller than this |
| `SameSideMax` | 3 | at most 3 tips in a row to the same side |
| `Safe` | 0.44 | the foot lands only while abs(balance) <= this |
| `Near` | 0.70 | near-fall (wobble, sound, pose) |
| `Fall` | 1.0 | fall |
| `Correction` | 1.0 (now 1.65) | full stick, per second |
| `Response` / `WetResponse` | 12 / 8 | unchanged |
| `Drift` | 0 (now 0.055) | the tips replace it |
| `Gusts` | {0, 1, 2, 2} | gusts per stretch, fixed count |
| `GustForce` | {0, 0.28, 0.34, 0.40} | per second |
| `Warning` / `GustTime` | 1.0 / 1.0 s | |
| `WetTip` | 1.08 | unchanged |
| `SlideChance` / `SlideKick` / `SlideTime` | 0.15 / 0.18 / 0.15 s | rain: the planted foot slides |
| `CleanHover` | 0.10 s | a clean step hovered no longer and started no near-fall |
| `CleanTime` / `CleanTimeMin` | 0.02 / 0.90 | each clean step in a row: Set, Reach, Plant 2% shorter, to 90% |
| `CleanTip` / `CleanTipMin` | 0.03 / 0.85 | and tips 3% smaller, to 85% |
| `LongHover` / `ShakyTip` | 0.60 s / 1.12 | after a long hover the next tip is 12% bigger |
| `EaseAfter` / `EaseStep` / `EaseMin` | 2 / 0.10 / 0.60 | unchanged |

Rain, jump ring timing and checkpoints stay as they are.

## Rules
Every tick, in every phase:

    lean    += (stick - lean) * (1 - exp(-response * dt))
    balance += dt * (Lean[i] * factor * balance + lean * Correction + push)
    abs(balance) >= Fall  -> fall

`factor = max(EaseMin, 1 - max(0, falls + 1 - EaseAfter) * EaseStep)`, `falls` = falls on this stretch.

At the start of each step:
1. Pick the side (-1 or 1, random, `SameSideMax`).
2. `tip = random(TipMin, TipMax) * factor`
3. `tip = max(TipFloor, tip * max(CleanTipMin, 1 - CleanTip * cleanInARow))`
4. `* ShakyTip` if the last step hovered over `LongHover`; `* WetTip` if raining.

- **Set:** `push = 0`.
- **Reach:** `push = side * tip / reachTime`.
- **Hover:** entered after Reach if `abs(balance) > Safe`; ends as soon as `abs(balance) <= Safe`. `push = 0`.
- **Plant:** `push = 0`, except a rain slide: `push = +-SlideKick * factor / SlideTime` for the first `SlideTime`.
- **Gust:** add `+-GustForce[i] * factor` for `GustTime` from the start of that step's Reach, Hover included.
  The warning starts 1 s before, so in the previous step. Split the stretch after step 2 into one equal share per gust
  and pick one step in each.
- `balance` and `lean` reset to 0 on landing a jump, as today.

## What the model gives
Kids: 0.35 s reaction, a jittery stick that moves 10 times a second. The fitted **new kid** reads a little ahead of
the wobble (0.08 s), a **practised** kid more (0.15 s).

Tries to get across, with easing (mean):

| Player | Stretch 1 | 2 | 3 | 4 |
| --- | --- | --- | --- | --- |
| Adult 0.25 s | 1.0 | 1.0 | 1.0 | 1.0 |
| Practised kid | 1.0 | 1.2 | 1.3 | 1.9 |
| **New kid** (fitted) | **1.2** | 1.6 | 1.9 | **2.9** |
| Kid, no read-ahead | 2.2 | 2.8 | 3.3 | 4.2 |
| Slow kid 0.45 s | 2.2 | 2.7 | 3.1 | 4.2 |

- No input or a stick held at any strength: 0 crossings on every stretch, also with full easing.
- Good player (adult): 1.17 s a step, whole crossing 84 s. **Kids take 100 to 106 s** with no falls, above the
  70 to 90 s goal, because they hover on about 8 steps in 10.
- A step hovers often by design: every tip can be bigger than the safe middle.
- Stretch 3 has the smallest `Lean` because it always rains there.
- Most of the difficulty is in the rain: a new kid crosses stretch 4 on one try 41% dry, 10% wet.

## Tuning after a playtest
Change one thing at a time. New kid, one try, stretches 1 to 4 (base 81 / 58 / 44 / 18%):

| Change | Result |
| --- | --- |
| all `Lean` -0.1 | 92 / 73 / 61 / 32% |
| all `Lean` +0.1 | 67 / 45 / 28 / 12% |
| `Correction` 0.9 | 93 / 75 / 60 / 28% |
| `Correction` 1.15 | 59 / 40 / 23 / 10% |

Too hard: lower `Lean` first. A stronger `Correction` makes it **harder** for a slow player, who overshoots.
`Safe` 0.40 to 0.48 changes difficulty very little; it mostly changes how long she hovers.

## Not tested
- No Studio, no phone, no child, no playtest. `ParapetStep` does not exist yet, so nothing here ran as Luau.
- The player models are my assumptions. How well a kid reads ahead changes the answer a lot (2.9 against 4.2 tries
  on stretch 4), and the new-kid setting was chosen between those two, not measured.
- A fixed 0.05 s input delay. No real latency or prediction corrections.
- The new camera, how readable the wobble is, and learning over tries are not modelled.
- The three jumps are not modelled: a missed jump adds tries.
- Rapid left-right tapping as a trick was not tried.

## Contract
It works as written. One thing for the Developer: client prediction needs each step's side, tip, gust and slide from
the server. That is inside `ParapetStep` and the remote, not a change to the shared attributes.

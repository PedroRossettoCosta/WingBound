# T-056 Rules check of the Demo 3 plan (Director, 2026-12-28)

Read: `docs/demo3-plan.md`, the code on `origin/feat/demo2` (633ad50) and the Developer's unmerged 1009734.
Direction stays as Pedro gave it. Five changes, most important first. All are reversible numbers, texts or small rules.

## 1. The parapet gets kinder each time you fall on the same part (Developer)
Rough model, chance to finish a part without falling (parts 1 to 4, wind as in 1009734):

| Player | Now | Tip and gust x0.6 |
| --- | --- | --- |
| Calm, 0.25 s reaction | 100, 97, 77, 72 % | 100, 100, 100, 99 % |
| Kid, 0.4 s | 68, 40, 13, 9 % | 97, 91, 71, 69 % |
| Young kid, 0.55 s | 29, 12, 1, 1 % | 61, 57, 41, 35 % |

This is the first minute of the game, and a failed trial sends the player back to it.
- Keep the normal numbers for the first two tries. From the third try on a part, multiply `Tip` and `GustForce` by 0.9, 0.8, 0.7, then 0.6 and stay there.
- Balance falls and missed jumps both count. Reset at the next pier. Missed jumps also widen `Window` by 0.1 s per step, at most 1.0.
- Config: `EaseAfter = 2, EaseStep = 0.1, EaseMin = 0.6, EaseWindow = 0.1, EaseWindowMax = 1.0`. Server and local prediction use the same factor. Say nothing on screen.
- With no input the player still falls: about 5 s at x0.6, 3 to 4 s normally.

## 2. Practice ends when you did it right (Engineer)
Now one missed practice try goes straight to "NOW FOR REAL!". Repeat the same practice entry until one success, at most 3 tries, then go on anyway.
`PracticeTries = 3`. Text after a miss: "Try again!". No hearts, as now. The card is not shown again.
This stretches the plan's "ONE slow practice try": a player who gets it right still does exactly one.

## 3. One colour, one meaning (Engineer)
The ring and the lane for Block are blue, but the texts and the dragon's glow say white. "RUN!" for fire is orange, which means Dash.
- `TrialService`: glow and claw slashes for Block use the ring's blue (90, 170, 255).
- Card and quest line: "Blue: Block. Orange: Dash." Miss text: "Blue means Block!" Start dialog: "Blue ring: Block. Orange ring: Dash."
- "RUN!" becomes yellow (255, 225, 80), like the rim of the fire circle. Orange is only ever Dash.

## 4. Cues grow with the screen (UI Designer)
Ring, big words, card, hearts row and balance gauge are fixed pixels made for a 375 px high phone. The ring's 88 px disc is 23 % of that height, but 8 % on a 1080 px monitor, and Pedro asked for bigger cues.
One shared scale for these five: `clamp(screen height / 375, 1, 2.4)`, offsets included. The phone stays as it is.

## 5. The dragon picker says how hard it is (Engineer)
The button only says "Black / The long night". Choosing wrong costs the whole year.
Add `level` to `ConfigQuest.Trials` and show it: Brown "Easy", Green "Easy", Navy "Medium", Red "Medium", White "Hard", Black "Very hard". Example: "Black / Very hard".
The trial's name still shows when it starts. No dragon is locked and no trial number changes.

## Not a change, but needed
Merge 1009734: on `feat/demo2` each part has one gust, always in the first seconds and never after the jump. Pedro asked for random gusts.

## What this is based on
Code reading and two small simulations with guessed player habits (500 runs per case for the parapet, 4000 per dragon for attack chains). The percentages show the trend, not real kids.
No Studio, no play-test, no phone. Looks, sound and touch feel are not judged here.

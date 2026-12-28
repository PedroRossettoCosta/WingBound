# T-057 | Demo 3 playtest

**Planned, no runs yet.** Based on [Demo 3](../demo3-plan.md) at cd6149a. Wait for the Producer's merged build and Studio turn. Verify WingBound_dev.rbxl before Play. Never use Pedro's demo or the original place.

## Run every ID on all three inputs

| Run | Move / camera | Jump | Block / dash | Draw / light |
| --- | --- | --- | --- | --- |
| Phone, landscape 667x375 | thumbstick / swipe | touch Jump | touch defense / dash | touch sheath / attack |
| Keyboard + mouse | WASD / mouse | Space | F / Q | X / left click |
| Gamepad | left / right stick | A | LT / B | Y / RT |

Use a fresh Play session per bot. Observe local CombatFX, character Balance, player Balancing, TrialCue and TrialHearts when available. Timestamp cue, input, impact and outcome against server time. Drive movement and actions through gameplay controls. Never set results or checkpoint attributes. Restart between bots to clear listeners. J may stage a pier retry in Studio only. Do one uninterrupted crossing per input.

If the bot cannot drive a device, run the recipe with a human operating that device while the bot logs. Mark simulated input and unverified hardware separately. Check PreferredInput, prompts and actual button response together. At phone size keep both thumbs in play and check that text, targets and meters remain visible.

## Parapet

| ID | Bot recipe | Pass criteria |
| --- | --- | --- |
| P1 | Walk off StartTerrace onto the first span, release all controls and time from lock to topple. Repeat with left then right held. | Auto-walk follows the curve. Neutral fails in 3-5 s. Drift grows and the fall matches the needle side. Respawn on the terrace. |
| P2 | Sample Balance every 0.25 s. Lean opposite the sign outside a small central band, release in center. Cross all four spans, using P5. Compare neutral, forward and back on the same stretch. | Calm corrections finish in pier order through GatehousePlaza. Neutral about 15 studs/s, forward faster, back slower. First span teaches balance alone. No old platforms or shortcuts. |
| P3 | On a solid section attempt dash, light, normal jump and shoulder lock. Sweep lean past +/-0.65, recover, step onto a pier and retest controls. | Chase view rolls with lean. No combat, drawn sword, free jump or lock during balance. Soft steps, hips and arms follow lean, arms windmill beyond threshold. Meter shakes in red. Balance clears, Balancing ceases and normal controls return. |
| P4 | Log complete crossings until both gust directions occur. Compare equal lean pulses and release at similar starting tilt on dry and wet stone. Counter each gust. | Streaks, arrow and warning sound on source side about 1 s before a 1-1.6 s push. No gust near gaps. At least one shower per crossing, one message per shower onset, drops, wet sheen and rain audio. Wet tilt grows faster, steering lags and slides after release. |
| P5 | On spans 2, 3 and 4 press Jump halfway through green. Release and press again on the final landing cue. Record approach and touchdown. | One gap each. Slow approach, closing ring with device label, leap and balanced landing. Final gap requires two distinct presses. |
| P6 | Retry each gap separately with an early double tap, a late press and silence. On span 4 also hold the first press through landing. Fall after each checkpoint and restart. | Early feedback and brief lock prevent spam. Late, missed or absent second press drops the player. Respawn at last earned pier with no stale ring or duplicate controls. |

## Trials

Run T1 and T2 for Brown, Green, Navy, Red, White and Black. Compare attack seconds below with the merged config. Record tuning changes separately from runtime discrepancies.

| Dragon | First | Follow-up | Window |
| --- | ---: | ---: | ---: |
| Brown | 2.0 | 1.5-1.8 | 0.55 |
| Green | 1.9 | 1.4-1.7 | 0.50 |
| Navy | 1.8 | 1.3-1.6 | 0.48 |
| Red | 1.7 | 1.3-1.6 | 0.45 |
| White | 1.6 | 1.2-1.5 | 0.42 |
| Black | 1.45 | 1.05-1.35 | 0.38 |

| ID | Bot recipe | Pass criteria |
| --- | --- | --- |
| T1 | Enter each task kind, intentionally miss practice and then live cues until failure. Retry and count cards, practices and hearts. | Icon and at most six words precede one slower free attempt per kind. Live mistakes cost hearts. Retry restores practice. Large top row tracks hearts and progress without covering the action. |
| T2 | Complete each chain. At hit time minus half the window, hold Block through claw impact then release, dash for tail, leave fire zones. Follow the final committed cue on feints. Save first and consecutive hit clips. | Readable windup and filling lane, orange arc or fire circle with tall column match impact. White/blue shield and orange dash turn green during acceptance. Server credits correct responses once and advances through all tasks to bond attempt. |
| T3 | On separate live cues block before green then release, press after impact, and block orange. Mash block on Brown and dash every cue on Navy. | Early, late and wrong-action explanations match the miss, including orange means dash. No double penalty or automatic completion by spamming. |
| T4 | On Green advance on GO, stop on yellow, then deliberately keep moving through red on a separate try beyond grace. | Green GO, yellow stirring warning about 0.6 s before wake, red FREEZE with red screen edge. Stopping preserves hearts, continued movement costs a heart. |
| T5 | On Red circle away from each telegraph, then stand at a marked center through one live impact. | Fire lands at the warned location. Escape is safe and staying costs a heart. |
| T6 | On White and Black record numbered beams, replay in order holding each for StoneHold. Start on the first stone once. Cross another briefly while avoiding fire, then deliberately hold a wrong stone. | Order is legible. First hold counts once, brief transit is free, wrong order cannot advance and correct replay completes. |

## Sword

| ID | Bot recipe | Pass criteria |
| --- | --- | --- |
| S1 | For each of four rack styles and both small and large available hands, loop draw, idle, walk, block, light and sheathe. Capture palm-side and edge-on frames at pose holds and transitions. | Handle stays centered through the fist without exiting underneath. Guard clears knuckles, wrist stays aligned and blade returns to sheath without a jump or duplicate. |
| S2 | Approach a sword NPC, bait an attack, block and retreat. Track its hand and handle from two angles through idle, pursuit, strike and recovery. | NPC grip stays seated throughout. Save worst frame and neighbors alongside matching player pose for Lead Animator review. |

## Wild dragon flight

| ID | Bot recipe | Pass criteria |
| --- | --- | --- |
| F1 | Trigger a wild dragon's pre-trial flight. Track root position and heading each frame, capture side and rear sequences on repeat runs from crouch through orbit. | Crouch and leap flow into a climbing bank. Speed and height vary, wings sail between beats, head and neck lead and tail follows. No vertical lift, rigid seated pose or abrupt snaps. |
| F2 | Follow each available approach through dive, flare, touchdown and trial start. Log closest terrain and tree passes, capture wingtip, feet and tail at closest approach and contact. | Wings tuck then flare wide with strong beats. Legs reach before contact. No visible clipping, floating, ground penetration or camera loss. Trial starts once. Attach close passes for Producer clearance rescan. |

## Evidence

One row per ID, variant and input. Record build, device or emulator, frame rate, attempt, expected vs actual, server timestamps, screenshot or clip and both console logs. Mark pass, fail, blocked or unrun. Record missing random events as uncovered. Review visual frames by eye. Report reproducible defects to the Producer with shortest steps, frequency and impact.

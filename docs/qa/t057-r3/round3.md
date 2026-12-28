# T-057 round 3 · 2ac070f · WingBound_DEMO3.rbxl

## Phone · iPhone 7 landscape 667×375, actual viewport 666×374

**FAIL · Developer / Input.** Hold real emulated Block at (525,266) before walking north from z960. At z917, 1.9 s into balance, button hidden but character Defending still true. Releasing during balance cleared it. Also reproduced with F held across a slip. No stuck defense after release. Distinguish active while held from a stuck latch.

- **Pass** Jump, Block and Dash ring center offsets (0,0) pixels against real buttons of 70, 66 and 46 px. Words above button, readable with center covered. Jump and Block text gaps 51 and 49 px. Jump outer arc cropped at right edge at widest. Simulated touch, no physical thumb test.
- **Pass in active trial** Navy test panel hidden on warning, practice, scored attacks through loss. Present for 89 frames during setup/approach before warning. Six combat controls hidden during balance, restored after slip, at piers and after LoadCharacterAsync. Jump stays visible.
- **T-071 pass** visible streaks and WET immediately, deck darkened with sheen, clear path and meter. Streak opacity 0.01→0.58, deck reflectance 0.01→0.24 in ~1 s then back to zero. Dry 3558 frames / 59.30 s = 60.0 fps, wet 296 / 4.93 s = 60.0 fps. Studio RenderStepped excluding first 0.9 s of state changes. Rain message below quest. No confirmed wet Jump overlap in this phone run.

## Sword · desktop, normal avatar, unmodified game camera at 9 studs

**T-065 pass.** Equipped from rack, real F. Both hands reached the 1.4-stud Grip segment within 0.002 studs. Blade angles below are degrees from character forward. Jog samples only above 8 studs/s. Positive angles show how far the blade points away from straight ahead.

| Style | Idle | Jog minimum | First >3° guard motion after F |
|---|---:|---:|---:|
| Tempest |136.1|119.9|19 ms|
| Duelist |149.1|147.0|19 ms|
| Heavy Guard |66.5|66.4|19 ms|
| Classic |39.5|38.0|33 ms|

X sheath and redraw cycled in all styles. Classic R then hold F 0.17 s into own windup. Server defense came on at Swing (+0.64 s), guard stable by ~0.82 s from windup and held to key release. No stuck guard.

**T-072** Classic 5/5 real clicks registered on buffered (~0.41–0.58 s attack starts), medium (~0.60–0.64 s) and slow (~0.87–0.90 s) chains. No sampled Blade vs Head/UpperTorso oriented box intersections on these chains. No SwordPaths or MocapPlayer console errors.

**Lead Animator review** Classic and Tempest R heavies had brief box contacts. Follow-up mesh edge tests in both directions found no chest triangle crossings on the sampled candidates. Tempest blade mesh cleared head box. Classic heavy at +0.086 s had a blade edge ~0.076 stud inside the corner of the head box, closest blade point 0.72 stud from head center. Head mesh unavailable (Studio asset permission), so actual head clipping is unconfirmed. Normal avatar only, render frames, no swept-volume claim.


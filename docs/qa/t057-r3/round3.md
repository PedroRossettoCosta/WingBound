# T-057 round 3 · 2ac070f · WingBound_DEMO3.rbxl

## Phone · iPhone 7 landscape 667×375, actual viewport 666×374

**FAIL · Developer / Input.** Hold real emulated Block at (525,266) before walking north from z960. At z917, 1.9 s into balance, button hidden but character Defending still true. Releasing during balance cleared it. Also reproduced with F held across a slip. No stuck defense after release. Distinguish active while held from a stuck latch.

- **Pass** Jump, Block and Dash ring center offsets (0,0) pixels against real buttons of 70, 66 and 46 px. Words above button, readable with center covered. Jump and Block text gaps 51 and 49 px. Jump outer arc cropped at right edge at widest. Simulated touch, no physical thumb test.
- **Pass in active trial** Navy test panel hidden on warning, practice, scored attacks through loss. Present for 89 frames during setup/approach before warning. Six combat controls hidden during balance, restored after slip, at piers and after LoadCharacterAsync. Jump stays visible.
- **T-071 pass** visible streaks and WET immediately, deck darkened with sheen, clear path and meter. Streak opacity 0.01→0.58, deck reflectance 0.01→0.24 in ~1 s then back to zero. Dry 3558 frames / 59.30 s = 60.0 fps, wet 296 / 4.93 s = 60.0 fps. Studio RenderStepped excluding first 0.9 s of state changes. Rain message below quest. No confirmed wet Jump overlap in this phone run.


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

## Dragon clearances · pass on sampled routes

Black east terrain gap 8.80 studs at 14.217 s in the 13–16 s window and 11.63 at 25.000 s in the 25–27 s window (410 terrain rays per tip). Repeat flight minimum 8.73 at 14.218 s. Prior build minimum was 1.00. At +0.25 s Black hind foot samples were both 0.11 stud above the actual ObsidianSanctuary_Plateau top y4.25, versus −0.45 last round. At +1 s both were −0.05. Lowest rest vertices tracked by bone weights, so small contact differences may vary by pose.

|Dragon|Frames|Nearest pine|Nearest cliff|
|---|---:|---|---|
|Brown|1977|Pine_49 11.692 R 12.750s (237.8 49.1 -67.4) to (240.9 39.8 -61.0)|35.136 L 17.016s (134.0 72.2 -75.0) to (112.9 46.9 -87.2)|
|Green|1983|Pine_65 20.548 L 31.933s (181.8 14.4 88.8) to (167.4 9.6 102.6)|29.382 L 11.184s (156.4 70.2 106.6) to (132.9 52.7 107.5)|
|Navy|1980|Pine_30 16.560 R 25.601s (305.9 52.4 -165.9) to (303.4 36.1 -168.2)|21.151 L 25.168s (321.9 63.1 -178.3) to (322.0 60.3 -199.2)|
|Red|1975|Pine_67 15.327 R 12.550s (320.7 52.1 155.7) to (320.1 40.5 165.8)|32.144 L 23.033s (326.0 67.3 171.9) to (331.3 59.8 202.8)|
|White|1979|Pine_16 31.401 R 1.334s (462.6 18.5 -54.9) to (492.9 14.7 -62.2)|28.085 L 13.217s (496.5 77.0 -61.1) to (520.1 66.4 -72.0)|
|Black|1969|Pine_17 10.960 L 31.867s (417.8 21.8 88.5) to (408.2 18.2 92.3)|8.799 L 14.217s (510.4 71.3 70.8) to (518.0 66.9 71.8)|

Each route from Pick through ~28 s orbit, south approach and landing. Each entry gives distance in studs, rig tip name L/R, time from SkyAt, world tip and surface coordinates. Both animated extreme wing vertices per frame, closest points on 116 live pine meshes and 82 terrain rays per tip excluding y≤1 floor. Approximate, no swept-volume or other approach guarantee.


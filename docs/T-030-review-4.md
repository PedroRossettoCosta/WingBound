# T-030 review 4: Navy, White and Black

Reviewed `agent/artist-3d` at `c0f2e41`. Seen by eye: compare and side views of all three, the six-dragon silhouette sheet, White front breast, Black front wings. Not opened: the other front, close-up and hero renders. Nothing seen in Studio; triangle counts and UV density are the artist's figures.

## Verdict
- **Navy: PASS.** Long low blade wing, navy with pale chest and cyan eyes.
- **White: PASS.** Tall sail wing, raised neck, antlers and blue membranes read clearly.
- **Black: PASS.** Scales stay readable, plum chest and bull horns work.
- **All six:** told apart in the silhouette sheet by wing, neck and horns.

## Small fixes, not blocking (do at the next rebuild, most visible first)
1. **Navy horns look like thin antennae** (my spec gave no thickness, and 5 degrees was too flat against the picture). Base diameter 0.6 stud, tapering evenly to 0.08; raise to 20 degrees; keep length 4.2. Accept: the horns still show as two solid shapes in a 200 px wide view.
2. **Saddle on Navy and Black renders terracotta orange**, brighter than in the pictures. Seat `#4A2E22`, lip `#5E3D2D`. Accept: reads as dark brown and still stands out from the body.
3. **Brown horns** (from review 3): ram horn second point z 0.34 to 0.70, third -0.18 to 0.20, so the curl shows at least 0.4 stud above the skull in side view.
4. **Brown wing** (from review 3): `f2` tip (6.8, 12.2) to (7.0, 13.2), mid point by half, for a flat top edge.

## Next
No blocker for a Studio import test. Still untested there: colours under both light presets (White against a bright sky most of all), animation on the 17 bones, rider seat position.

## Re-check of the fixes (`d9d0e42`)
Side views of Navy, Black and Brown and the silhouette sheet, by eye: **all four fixes PASS.** Navy horns are raised and solid. The Navy and Black saddles are darker (sampled pixel about 20% darker) and no longer orange. The Brown ram curl shows above the skull and the wing top is flatter. Nothing seen in Studio. Ready to upload.

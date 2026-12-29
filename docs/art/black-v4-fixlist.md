# Black V4: repair and rig (3D Artist)

**Pedro approved the look as it is** ("the appearance is perfect", 2026-12-29). Change nothing you can see: no new skin, colours, scales, snout, teeth, proportions or textures.

Source: `C:/Users/USER/Documents/Roblox Games/WingBound-dev/dragon-models/black/black_v4_model.glb` (15,542 triangles, 1 mesh, no skin). **Work on a copy; the original stays untouched.** Blender only, no ForgeGUI.

## 1. Repair (only what is broken or blocks the skeleton)
- Holes, loose triangles and shards at the wing roots (seen above the back under the near wing); delete hidden inside faces there.
- Tail straight along the centre line in the rest pose.
- Jaw separable from the skull and each leg separable from the belly and the other legs, so they can bend without pulling neighbours.
- Clean loops at the joints (neck, tail, wing elbow and wrist, knees, ankles, front elbows and wrists). Keep UVs and textures.

## 2. Skeleton
The 48 bones and names of `docs/dragon-v3-plan.md`. Saddle seat at the neck base, weighted to `Chest`. No wing weights on the haunches. Legs: thigh, shin, long foot (`_Foot`); there is no toe bone, so check toes against the ground when the ankle bends. Size at the back: **36 studs**. Check the current mesh and bone limits you found before exporting; split into parts only if needed, with no visible seam.

## 3. Show me
Before and after side by side, same camera and light: front, side, head close-up, wing root, legs, beside a 5.2 player. Then the deform test: wings up, down, folded; neck, tail, jaw, knees and elbows bent. No tears, no see-through skin.

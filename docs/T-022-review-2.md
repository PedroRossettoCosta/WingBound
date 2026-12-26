# T-022 red dragon, review 2: FAIL

Reviewed: `agent/artist-3d` at `4e2d55f`, compare, head and chest close-ups, side, front, flying. Visual only, no Studio. Numbers are estimates. H = 6 studs (ground to top of back at the shoulder).

Wings, tail and pose are close: leave them. Agreed: the head is weak and the plates look glued on. Agreed with correction: bake the scales into maps, but **keep the chest/throat V column as real geometry** (it works from the front), and do not bake from a high-poly cage (that made the flecks in v1). The head also failed partly because **my review 1 sizes were too small**; use these instead.

## 1. Head mass (most important)
- Length 0.52 H (3.1), depth brow to chin 0.36 H (2.15), width at brow 0.32 H (1.9). Muzzle stays blunt: tip width 45% of brow width, tip depth 45% of brow depth.
- One skull mesh, not a slat on a loft: the brow is extruded from the skull, a wedge 0.09 H (0.55) thick jutting 0.07 H (0.4), angled 20 deg down toward the nose. The eye sits fully under it, 0.35 wide x 0.18 tall.
- Jaw: 45% of head depth, hinge mass at the back as deep as the brow, **closed** (gap under 0.05). Mouth is a groove, not a hole.
- 3 cheek spikes per side, base 0.3, length 0.6 to 0.9, fused into the jaw hinge.
- Delete the 9 loose head plates.
- Hero pose (frame 10): turn the head so the snout shows in 3/4 profile pointing image-left, as in the picture.

## 2. Scales in normal and colour maps, whole body
- Delete the loose shoulder, thigh, forearm, shin and side-neck plates. Keep the chest column, sunk so only 0.08 studs stands proud and the side edges meet the skin.
- Overlapping rounded-V scales, rows offset 50%, 35% overlap, pointing tailward and down the legs. Width x length in studs: shoulder/thigh 0.8 x 1.0, flank/back/tail 0.5 x 0.65, neck 0.4 x 0.5, legs 0.35 x 0.45, face 0.22 x 0.3. Fade out over the 0.5 studs next to membrane joins.
- Method: compute height on the low-poly surface from spine distance and angle around it (shader or numpy), bake NORMAL from a bump on that same mesh (no selected-to-active). Height 0.07 studs.
- Colour map carries the scale too, because phones may not show the normal map: base `#6E2222`, lower lip (outer 15%) `#8A2E2A`, groove under it (10%) `#3A1012`, plus random value +/-5% per scale.
- Split into body and wings, each with its own 1024 atlas, so body scales get at least 32 px per stud.

## 3. Horns
They read as thin upright antennae. Main pair: base diameter 0.16 H (0.95), length 0.60 H (3.6), leaving the skull **backward** at 20 deg above horizontal, tip curling up to 60 deg, splayed 25 deg out, 6 ridges 0.06 deep. Second pair 60% size, third 35%, low on the skull. Colour as now.

## 4. Value and depth
The model renders as flat mid red-salmon; the picture is deep oxblood with dark undersides.
- Multiply into the colour map: AO at 0.55 strength (distance 1.5 studs) under jaw, belly, armpits, leg insides and wing roots.
- Chest plates use `#7A2826`, not the lighter ridge colour.
- Compare render: Standard view transform, key to fill 4:1, key from upper left, seamless backdrop (no horizon line). A lit flank pixel should read near `#6E2222`.

## Budget
Removing the loose plates frees roughly 1,300 triangles; spend them on the head and horns. Stay under 20,000.

## Next review
Send the compare, a head close-up in 3/4 and side, and one render with the normal map off.

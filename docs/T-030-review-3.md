# T-030 review 3: second Brown, rebuilt Red and Green

Reviewed `agent/artist-3d` at `1294167` (`t030b2_r2` renders). Seen by eye: compare views of all three, Brown side and front breast, the silhouette sheet. Not opened: front wings and breast close-up. Nothing seen in Studio; triangle counts and UV density are the artist's figures.

## Verdict
- **Brown: PASS.** Scalloped wings, deeper muzzle with jaw spikes, horn behind the jaw, overlapping chest plates and a saddle that stands out.
- **Red: PASS.** Chest plates read again.
- **Green: PASS.**

## Two small fixes, not blocking (do at the next rebuild)
1. **Brown horns vanish in the side silhouette** because the curl stays inside the head outline. In the ram horn path, raise the second point from z 0.34 to 0.70 and the third from -0.18 to 0.20. Accept: in the black side view the curl stands at least 0.4 stud above the skull.
2. **Brown's side outline is close to a plain triangle like the others.** Raise the `f2` tip from (6.8, 12.2) to (7.0, 13.2), its mid point by half. Accept: a flat top edge from `f1` to `f2`.

## Next
Navy, White and Black were pushed after this commit (`fc233cd` to `c0f2e41`) and are **not** reviewed here.

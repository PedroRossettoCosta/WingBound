# Dragon flight: what the animals do, and what we take from it

Study for T-084, used by `src/Shared/Modules/DragonFlight.luau` (numbers: `ConfigDragon.Fly`).
Only pages that were really read are used as facts. No animation of another game or film was copied.

| What was measured | Where | What the dragon does |
| --- | --- | --- |
| Bats pull the wings in on the way up: the span is then about 0.3 to 0.4 of the span on the way down (lowest 0.16). Folding costs work, but the whole beat needs about 65 % of what a stiff wing would. | [Riskin 2012](https://pmc.ncbi.nlm.nih.gov/articles/PMC3385481) | Elbow, wrist and fingers fold at once when the upstroke begins and are open again before the top. |
| A flying whooper swan keeps its head steady: it moves on average four times less than the body, about opposite to it. | [Pete 2015](https://pmc.ncbi.nlm.nih.gov/articles/PMC4614461) | The neck takes up what the chest does (`HeadLevel`). |
| In a bat the downstroke is 48 % of the beat. The ankles go down through the downstroke and up almost with the upstroke. | [Cheney 2014](https://pmc.ncbi.nlm.nih.gov/articles/PMC4032239) | Legs swing with the beat, a little late. Our downstroke is longer on purpose (57 %), it looks heavier. |
| Bats roll by pulling in one wing (measured while they turn over to land). | [Bergou 2015](https://journals.plos.org/plosbiology/article?id=10.1371/journal.pbio.1002297) | The inner wing is partly folded in a turn (`InnerFold`). |
| The tail twists against the bank when a turn begins and the other way when it ends. (A study with a drone, not yet reviewed, which refers to birds.) | [Phan and Floreano](https://www.biorxiv.org/content/10.1101/2023.12.29.573672.full) | `TailTwist` follows how fast the bank changes. |
| The faster a bat (Tadarida) flies, the smaller its span on the way up against the way down (0.9 at low speed, 0.61 at high speed). | [Hubel 2012](https://pmc.ncbi.nlm.nih.gov/articles/PMC3350744) | Wings are drawn in and swept back in the dive. |

## Weaker sources
Known only from search results, the pages themselves were not read:
- Steppe eagles tuck their wings for a moment in gusts (PMC4223896).
- Large animals beat more slowly than small ones; in bats roughly with mass to the power -0.26 (PMC11152310). `BeatBySize` follows the idea, not the number.
- The wings are 11 to 20 % of a bat's weight (Iriarte-Diaz 2011), so the trunk answers every beat.

## Not found
Nothing usable on albatrosses, or on how large flyers move their legs when they land. Long sails between groups of beats,
the crouch, the reaching legs and the chest-up brake are our own choice, made by eye.

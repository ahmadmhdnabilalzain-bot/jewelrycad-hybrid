# Rebuild results: recognize-and-rebuild and stones in every render (#194, ledger #52–#54)

**Verdict:** _filled in below from the final runs._ Summary of what this round changed:

1. **Every blind ring is now clean parametric CAD.** H1, H2, H3 and H6 no longer ship any Tripo surface.
   `engine/rebuild.py` builds them from the building-block library: heads, halo and pavé shanks, plus two new
   blocks, a bypass leaf (H2) and an openwork butterfly outline (H3). The Tripo mesh only supplies proportions
   (head height and footprint, shank width).
2. **Every render has a stone in every seat.** `engine/seat_stones.py` finds seats on any mesh, so designer STLs
   get stones too. Each seat gets a stone of its own cut and size. `render_judge.seat_check` fails any view with
   an empty seat.
3. **A catalogue studio and a higher render bar.** Renders are 4000 px, physically based gold per karat, use AgX
   tone mapping, a dark studio with softbox bands, a sectored tent for the stones, slight depth of field, and a
   contact shadow on a light sweep. Each job, and each re-rendered design, is delivered in two options:
   `with_stones` and `metal_only`. `render_judge` now asks for ≥ 3000 px, a piece ≥ 2500 px across, fill ≥ 0.6,
   and catalogue tone ranges. The gold-v1 mermaid render fails this bar.
4. **A minimum-wall gate.** A wall under the CONVENTIONS §4 floor of its part escalates the job, which is then
   never delivered.

## Runs (Ubicloud, 0 Tripo credits)

All runs come from `.github/workflows/rebuild.yml`. A push to `analysis/rebuild/run.json` starts the stages it
names.

| run | rev | stages | commit | result |
|---|---|---|---|---|
| [39548570644](https://github.com/ahmadmhdnabilalzain-bot/jewelrycad-hybrid/actions/runs/39548570644) | 2 | jobs, gold | 912700d | green; gold gate 5/9 (bar new) |
| [39566364427](https://github.com/ahmadmhdnabilalzain-bot/jewelrycad-hybrid/actions/runs/39566364427) | 3 | jobs, gold | f934113 | green; gold gate 5/9 + bracelet metal-only |
| [39583167518](https://github.com/ahmadmhdnabilalzain-bot/jewelrycad-hybrid/actions/runs/39583167518) | 4 | jobs, gold | 53c0e4f | green; **gold gate 9/9 in both options, 0 empty seats** |
| [39587840996](https://github.com/ahmadmhdnabilalzain-bot/jewelrycad-hybrid/actions/runs/39587840996) | 5 | score | 1861d7c | score of the run-4 jobs (superseded, see below) |

Releases:
- **`rebuild-194`**: gold re-renders and job renders in both options (`gold_<design>_<option>_sheet.jpg`,
  `_render_01..03.png`, `.json`), the before/after sheets (`before_after_*.jpg`) and the per-axis designer
  comparison (`COMPARE.md`, `compare.json`).
- **`phase3-jobs-v3`**: the rebuilt blind jobs `H*_job.zip`, `H*.job_report.json`, and the score.

## Renders: every renders-gold-v1 design re-rendered (run 4)

The before column is `renders-gold-v1` as published before this round: the #166 studio, 2048 px.

**Note:** this branch's push runs of `render.yml` re-published those baselines once with the #166 code
(2026-10-21 01:28–01:37 UTC), before render.yml was told to ignore this branch. That code is the same studio as
main's, so the "before" is main's renderer.

The after columns are the hero view of each option, rendered at 4000 px.

| design | gate with stones | gate metal only | seats found / empty | hero: mean luma · range · clipped · fill · piece px | before (gold-v1 hero): luma · range · fill · px |
|---|---|---|---|---|---|
| mermaid | CATALOGUE 8/8 | CATALOGUE 8/8 | 101 / 0 | 0.56 · 0.80 · 0.6 % · 0.70 · 3348 | 0.77 · 0.68 · 0.36 · 2048 |
| panther ring | CATALOGUE 8/8 | CATALOGUE 8/8 | 12 / 0 | 0.54 · 0.85 · 0.9 % · 0.70 · 3324 | 0.77 · 0.85 · 0.36 · 2048 |
| dragon signet | CATALOGUE 8/12 | CATALOGUE 8/12 | 5 / 0 | 0.56 · 0.83 · 1.4 % · 0.68 · 3257 | 0.77 · 0.80 · 0.36 · 2048 |
| panther bracelet | CATALOGUE 7/10 | CATALOGUE 6/7 | 122 / 0 | 0.56 · 0.79 · 0.9 % · 0.70 · 3323 | 0.77 · 0.67 · 0.23 · 2048 |
| braided bangle | CATALOGUE 6/7 | CATALOGUE 6/7 | 9 / 0 | 0.56 · 0.79 · 1.0 % · 0.70 · 3364 | 0.77 · 0.47 · 0.36 · 2048 |
| key pendant | CATALOGUE 8/10 | CATALOGUE 8/10 | 17 / 0 | 0.46 · 0.86 · 2.1 % · 0.68 · 3336 | 0.77 · 0.80 · 0.21 · 2048 |
| 3alola earring | CATALOGUE 7/7 | CATALOGUE 7/7 | 2 / 0 | 0.46 · 0.84 · 2.5 % · 0.65 · 3152 | 0.77 · 0.70 · 0.36 · 2048 |
| rg188 flower cluster | CATALOGUE 8/8 | CATALOGUE 8/8 | 8 / 0 | 0.56 · 0.82 · 0.5 % · 0.70 · 3360 | 0.77 · 0.57 · 0.36 · 2048 |
| rg154 geometric (white) | CATALOGUE 8/8 | CATALOGUE 8/8 | 10 / 0 | 0.56 · 0.81 · 0.4 % · 0.70 · 3326 | 0.77 · 0.49 · 0.36 · 2048 |

- The gate needs a hero view and ≥ 6 catalogue views.
- The views that miss are side and back views of long pieces (fill), and two dragon views (deep crevices).
- On the gold-v1 renders, every view fails the new bar on resolution, fill and mean luma.

**What changed in the studio, and why (measured on these renders):**
- **Gold:** physically based per karat. Complex IOR (Johnson & Christy Au/Ag/Cu, mixed by mass fraction;
  rhodium for white gold) and the Metallic BSDF's physical conductor.
  - AgX greys the gold's mid-tones (the rebuilt H1 read hue 43.9° and saturation 0.27 against its photo's
    37.8° and 0.36). `catalogue_tone` lifts the mid-tone chroma of yellow gold to 40° and 0.40, metal pixels
    only.
  - The linear n,k mix leaves 18k rose nearly as yellow as yellow gold (F0 hue 36.6° against 41°), so rose
    gets its own tone of 20°.
- **Stones:** a uniform white card around the lens made every table an even grey. The stones now see a white
  tent overhead in six sectors between dark cards, so facets alternate white and black.
- **Stones in gold settings (review of the first sheets):** H1's white centre read champagne in its yellow bezel.
  A ray trace of the CZ brilliant (n 2.17) shows why: at the hero's 22° elevation 48 % of the light leaves through
  the pavilion (4 % looking straight down), and in the scene those rays met the seat and bezel lit in full gold.
  Metal seen through a stone now renders as a neutral grey mirror (`render/scene.py` `_seat_shadow`), as the
  shadowed seat under a real stone reads; all black made the stones dead grey.
- **Exposure and tone:** exposure is metered on the piece, then stepped down for highlights. A soft shoulder
  maps 0.85–1.0 onto 0.85–0.975 when more than 2.5 % of the piece still clips (the earring and pendant
  clipped 4–11 %). A contrast stretch about the mean applies when the range is under 0.78 (the braided
  bangle's was 0.62–0.72).
- **Framing:** frames run from 1:3 to 3:1 at 4000 px on the long side, so a bracelet section fills a banner
  frame. The piece's box fills 0.84 of the frame on its tighter side.
- **Seats:** detection now passes only seats that are real. False seats fixed this round:
  - gallery hollows, coves under a halo, and wing loops
  - the open back of a link and relief pockets
  - claw circles through the tips of pavé figures (the bracelet's floating stones)
  - the gap between three touching stones
  - a cluster's opening over its cups (rg188 now finds its 7 cups)
  - a culet in the finger hole

## The blind rings, rebuilt (H1, H2, H3, H6)

**These are development scores, not a blind test.**
- The holdout was revealed in Phase 3 round 1, and the vision judge built these jobs.
- The H2 leaf and H3 butterfly blocks were proportioned from the customer photos. Those are the engine's own
  inputs; the targets were never opened outside the score runner. Even so, it means the blocks were made for
  these designs.
- The general blocks (halo, claws, pavé rails) were not tuned on H data.

**Flush bead setting (review of the first sheets).** The blocks set every girdle at the metal surface under
0.75 mm bead posts, so the beads stood about 0.5 mm over the tables. On H1's halo and H3's wings, the stones
hid between rows of pins. Every block (halo, shoulder rails, leaf, butterfly) now sinks its girdle tops
0.03 mm under the metal (`BEAD_FLUSH`), and its beads stop 0.05 mm over the tables (`BEAD_PROUD`): a 1.6 mm
halo stone's beads are now 0.26 mm domes instead of 0.75 mm pins. The H2 leaf's frame stands 0.15 mm over
its plate instead of 0.3, level with the sunk tables.

| ring | how it is built now | before (phase3-jobs-v2) |
|---|---|---|
| H1 halo | Bezel centre (8.1 mm) in an 18-stone bead-set halo plate, resting on a low gallery with arched windows. The culet sinks into a pocket in the shank top; 14 shoulder stones in sunk rails. | Tripo mesh: grainy surface, blob pavé, a cup with no stone |
| H2 bypass leaf | Bypass band (1.7 × 1.2 mm) whose arms meet the tips of a 22° marquise leaf. A swept polished frame round two rows of 1.4 mm stones plus a 1.0 mm stone at each tip; 10 stones. | Tripo mesh: striated band, leaf on the side, stones on the band |
| H3 butterfly | Four pear wing outlines swept as polished ribbons on a thin band. The two left wings carry one bead-set row (19 × 1.0 mm), the right wings are plain. | Tripo mesh: striated, wings fused, pits without stones |
| H6 princess | 7 mm princess on four round claws over a basket with a gallery rail; 20-stone rail pavé down both shoulders. | Tripo mesh |

_Results table (ID, castability, min wall, weight, design judge, renders): filled in from the final jobs run._

## Per axis, against the designer's own file (ledger #54, issue #196)

_Filled in from the score stage's `COMPARE.md` (`tools/rebuild_compare.py`; only numbers leave the runner)._

## Against real catalogue shots, and the house-level gap

Reference: the product pages of Cartier, Van Cleef & Arpels, Graff and Bulgari, viewed as a visual standard only
(never as designs).

What those shots share:
- a white or very light grey seamless background with a soft contact shadow
- polished gold that reads as dark bands and bright softbox strips, never a flat yellow
- diamonds that are crisp black-and-white with small flashes of colour
- the piece filling roughly 70–80 % of the frame
- sharp focus on the front with the back falling off slightly
- no visible grain at full size

Where we stand on each:

| quality | house shots | ours now (run 4) | gap |
|---|---|---|---|
| background / shadow | white or light grey sweep, soft shadow | light grey sweep, soft contact shadow | none visible |
| gold | contrasty bands, warm, no clipping | bands from the dark studio, physically based colour, range 0.79–0.86, ≤ 2.5 % clipped | our yellow is still a touch paler and our bands softer than the houses' |
| diamonds | crisp black/white, fire | sectored tent gives alternating facets; fire lobes on | stones in closed bezels pick up the gold (H1's centre reads warm); melee is slightly dull at 100 % |
| framing | 70–80 % fill | box fill 0.65–0.70, piece 3150–3360 px of 4000 | none |
| sharpness / grain | sharp, grain-free | adaptive sampling to 0.01 + OIDN with albedo and normal passes, f-stop set for 1.6 px blur at the depth extremes | none visible at 100 % on the sheets |

House-level construction (Van Cleef / Cartier / Graff / Bulgari):
- **Strong:** mirror polish (CAD surfaces, no AI noise), exact symmetry (the blocks are built symmetric),
  machine-even beads and claws (one primitive per size), consistent seat heights (one seat plane per row).
- **Open gaps:**
  - H6 renders its princess with a step-cut mesh, not a modified brilliant.
  - The H2 leaf is a closed plate where the photo's strands run open round the cluster.
  - The H3 wings lie flat where the photo's stand.
  - H1's band is a flat 4.3 mm section, not the photo's rounded shoulders.
  - Our prongs and beads are plain domes and cylinders: no millegrain, no claw tips shaped to the crown.
  - The rebuilt heads have no under-gallery decoration.
- **Detection limits:** the dragon signet's relief still reads as five seats; it could be a flush-set design,
  so it is reported, not hidden. The panther bracelet still shows a few large stones in its link ends, rendered
  dark through the open back.

## Before / after sheets

_Release `rebuild-194`, `before_after_<design>.jpg`:_ mermaid, panther ring, dragon, H1, H2, H3, H6. Each is one
row of 1500 px tiles: [customer photo,] before, after with stones, after metal only.

# Head to head: which designs can prove "better" (step D)

Bar: `MASTER_BENCH.md`, "When may we say better": at least 10 designs with a real designer's file **and** a photo of the same
design, never used to build a tool, most of them sculpted or filigree.

## Answer: we have 0 honest designs. The bar needs 10.

Checked: release `training-data-v1` (both zips, sha256 OK) and `analysis/pairs`. 29 designs have a photo and a designer file.
**All 29 were decoded from the designer's file into `analysis/pairs/<id>.md`**, and those decodings fed
`knowledge/design_grammar`, `knowledge/expert/design_vocabulary`, the castability floors
(`analysis/CASTABILITY_CALIBRATION.md`) and the house finish bar (`finish_metrics.HOUSE`, calibrated on all 29 and the 11
files below). A builder may read everything in the repository (`agent/EXAM.md`), so for these 29 the answer key is on the shelf.

Also not countable:
- `training_designer_stl.zip`, 11 files (011, 1 KOCANLi, 20, 5 (7), 50, 51, 91, EE1, EE2, TAKIM 6, TAKIM 6 R): **no photo**,
  and used for the castability and finish bars. A render of the file is not a photo: it would hand the designer "closer to photo".
- The 7 photos in `training_originals.zip` without a designer file beside them: taken to be H1–H7 (the count matches). Not opened.
- H1–H7: spent (`analysis/BLIND_HOLDOUT.md`). Not opened, not listed, no size used.
- `CB*`, `met*`, `N*` pieces: public photos, no designer file.

## What is missing

All of it: **at least 10 new pairs, at least 6 of them sculpted or filigree** (animals, faces, figures, layered leaves and
scrolls, openwork and filigree, granulation), and a few stone pieces (pavé, halo, a linked bracelet).
How, as in `BLIND_HOLDOUT.md`: a person picks them by photo and file name only, from a senior designer's own work that no
session has seen; the files stay outside this public repository; the engine commit is frozen before the photos are handed
over; each design is used once. Nothing is bought or downloaded from shops by an agent.
Ask the designer for, per design: the STL as cast (mm, stones modelled or a stone list), one photo or render of that same file.

## The 29, for development only

"Build" = a hand-built piece of ours exists (`agent/pieces/<id>`); its builder did not open the designer file.
File quality, measured 2026-12-23: non-manifold edges (nm) / bodies after trimesh's merge; "clean" = 0 nm, few bodies.
A file of many bodies is overlapping shells left un-united (normal for Matrix, not a clean solid).

| design | kind | group | designer file | photo | build |
|---|---|---|---|---|---|
| panther | figurative ring | sculpted | poor: 1832 nm, 2135 bodies | retouched product photo | yes |
| dragon | figurative signet | sculpted | poor: 310 nm, 39 open, 296 bodies | render/photo | |
| mermaid | figurative ring | sculpted | not measured (rar; no `unar` here) | retouched product photo | |
| stark | wolf signet (cm, ×10) | sculpted | good: 2 nm, 28 bodies | render | |
| rg112 | engraved signet | sculpted | clean | render | |
| scrollband | scroll relief band | sculpted | clean | render | yes |
| sunflower | granulated filigree ring | filigree | fair: 705 nm, 20 bodies, webs 0.156 mm | photo | yes |
| earring122 | lattice hoop earring | filigree | clean | render | |
| rg193 | honeycomb leaf + cluster | filigree + stones | poor: 230 nm, 312 bodies | render | yes |
| rg230 | flat scroll curls | filigree (wire) | poor: 227 nm, 288 bodies | render | yes |
| rg190 | interlaced wire loops | wire | poor: 227 nm, 284 bodies | render | |
| neck10010 | key pendant, rosette | filigree + stone | fair: 0 nm, 42 bodies | photo on chain | yes |
| pavedome | pavé dome cocktail | stones | clean | screenshot | |
| ring008 | pin-grid eye ring | plain metal | clean | render | yes |
| ring021 | 12-claw solitaire | stones (none set) | clean | render | |
| r46 | pear cocktail, 2 parts | stones + scrolls | clean | photo | |
| rg154 | leaf split shank | stones | poor: 877 nm, 1091 bodies | render | yes |
| rg158 | loop + pavé ribbon | stones | fair: 16 bodies | render | yes |
| rg168 | twisted halo | stones | fair: 13 bodies | render | |
| rg173 | bypass cluster | stones | poor: 189 nm, 171 bodies | render | yes |
| rg180 | 7-stone flower | stones | fair: 24 nm, 51 bodies | render | |
| rg188 | swirl cluster | stones | poor: 123 nm, 158 bodies | render | |
| fivestone | bar ring | stones | clean | render | |
| adcad323 | emerald half eternity | stones | fair: 180 nm, 12 bodies | photo | |
| glbr0013 | fancy-stone bracelet | stones, linked | poor: 374 nm, 407 bodies | render | |
| glbr0020 | station bracelet | stones, linked | clean | render | |
| glbr0031 | tennis bracelet | stones, linked | fair: 6 nm, 287 bodies (links) | render | yes |
| gpd0006 | princess pendant | stones | clean | render | |
| crossrod | 15-rod pendant (cm, ×10) | plain geometry | clean | lifestyle photo | |

Sculpted 6, filigree or wire 6, stones and plain 17. Who drew these files and how senior they are is not recorded; several come
from marketplace packs. **A win against them would not be a win against a senior designer**, even if they were unused.

## Two more classes (neither may ever prove "better")

**Practice head to head.** Any of the 29 with a build of ours: same tool, same camera, gold and size, names hidden. A loss is
real information and steers the library and the sculpting surface. A win proves nothing. A session that rebuilds one of
these gets the photo only, and is told not to open `analysis/pairs`, the training zips or a practice result of it.

**Render-as-photo.** A clean render of a designer's file stands in for the photo (both sides are then drawn alike). Easier
than a real photo, so always reported as its own class. The candidates are the 11 files of `training_designer_stl.zip`.
**All 11 fed a tool, so all are dry runs only:** each was measured to set the house finish bar (`analysis/launch_gate/PART_C.md`)
and the unit rule (`analysis/units`), and castability floors and gauges cite them.

| file | also fed |
|---|---|
| 011 | castability, seat detection, the two hand-built intents of `analysis/designer_vs_ours` |
| 1 KOCANLi | wire and plate classes in castability, lattice, pendant, earwire joints |
| 20 | bracelet and bench-setting rules, metals-casting findings |
| 5 (7) | seats, detail floors, content gate, bench-setting rules |
| 50, 51 | unit detection, house finish bar |
| 91 | castability and its tests, metals-casting findings |
| EE1, EE2 | proven thickness floors (`engine/castability_proven.json`), bangle joints |
| TAKIM 6, TAKIM 6 R | castability, lattice, dome, relief |

None of the 11 has a build of ours yet. To use one, a builder gets the render only.

## Practice comparison on delivered files: sunflower (2026-12-23)

Practice only: the design fed a tool, so nothing here says "better than a senior". Verdict: NOT SHOWN.
Read from the files (ours = the STL the caster gets; the designer's as given):

| | ours | designer's |
|---|---|---|
| weight, 18k (g) | 5.49 | 4.21 |
| thinnest wall, 1st percentile (mm) | 0.163 | 0.151 |
| surface area (mm²) | 2502 | 2968 |
| edge crispness | 0.86 | 0.75 |
| surface noise (µm) | 4.5 | 19.3 |
| shells / open edges | 1 / 0 | 20 / 0 |
| castability | warn | warn |
| openings in the photo view | unmeasured | unmeasured |
| minutes | unmeasured | unmeasured |

We lose on weight and surface area. Outline and detail are left out until the pictures are rerun with the corrected fit.
The first pictures turned our ring the wrong way (an outline cannot tell a ring's turns apart) and are withdrawn.
Panther and scrollband are held back while their pilot builders work.

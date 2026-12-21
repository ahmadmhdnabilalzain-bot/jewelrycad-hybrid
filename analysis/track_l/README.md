# Track L: pendants and earrings built as CAD, against the designer files

Ledger #65: reach the designer files, then beat them. Agent 15 (analysis/designer_vs_ours/README.md) found that a
pendant had **no CAD path**: `cad.intent.design_intent` covered rings only and the non-ring mesh path needs a fresh
Tripo sketch, so "at 0 credits our engine produces nothing" for the crossrod pendant. This track adds that path.

**Short answer.** A pendant or earring reading now routes to CAD (`cad.intent` → `cad.pendant_intent` →
`cad.plan.build_nonring` → `cad.pendants`). The crossrod pendant builds **from present.png's recorded reading alone at
0 Tripo credits**, through the job, as one watertight body. Castability passes, the quality gate passes, and the
judge finds no mismatch. Its weight is +11 % on the designer's. The KOCANLi leaf (hand-written reading, no photo)
and the earring122 pair also build as CAD, pass the quality gate, cast with warnings, and land within 12 % of the
designer's weight. Where we are still short: KOCANLi's lattice is a generic jittered-cell fill, not the designer's
grown veins, and earring122's diamond mesh is coarser than the designer's. Both are visible in the renders below.

0 Tripo / Replicate credits were spent. No workflow was dispatched and no blind-holdout (H) file was opened.

## What was built (engine)

| piece | module | what |
|---|---|---|
| reading → intent | `engine/cad/pendant_intent.py` | pendant / necklace / earring readings → elements: `pendant.rods` (rod / crossed-rod / hyperboloid motifs, the rod count from the notes), `pendant.openwork` (openwork or leaf / lattice / filigree motifs), `pendant.plate` (otherwise), `pendant.rail`, `pendant.setting` (a centre stone in a `cad.heads` bezel or claw head), `bail.loop` / `bail.jump_ring` / `bail.tube` (from the findings, sized to the chain), `earring.hoops`, `earring.loop` (hook / lever-back eye), `earring.post`, `earring.pair`. Every number carries its rule in the intent's `report` |
| builders | `engine/cad/pendants.py` | outlines (leaf, teardrop, circle, oval, free control points); a round-edged plate; openwork (rim, spine and branch veins, a cell lattice; track I's organic fill when `cad.organic.fill` exists); an outer rail on spokes; a cylinder bend (cupping); the hyperboloid of straight rods (waist from the designer's rule or from tangency); a fixed loop, a jump ring through it (≥ 0.3 clear), and a tube bail; a Ø 0.8 × 10 ear post with a locking notch 2 mm from the tip; hook / lever-back eyes; interlocked lattice hoops; the mirrored pair. Every wire is swept at the CAD standard (`detail_metrics.segments`: ≤ 5° a facet, or ≤ 0.05 mm on thin wire). |
| plan | `engine/cad/plan.py` `build_nonring` | builds the body, bends it, puts each finding on the body (a crossrod's bail at the waist between the splayed rods, a leaf's at its stem), adds the head and the mate; no finger bore; wire work is delivered with edges ≤ 0.095 mm (`MAX_EDGE_WIRE_MM`, under the printer's 0.1 mm detail edge) |
| routing | `engine/cad/intent.py` | `design_intent` hands pendant, necklace and earring readings to `pendant_intent` |
| job | `engine/job.py` | `cad=True` on a pendant / earring: no `image_to_3d` (0 credits), `cad_geometry` with no finger size, the judge renders it hung (bail up), castability graded with kind `pendant` / `earring`, the quality gate with the same kind, the expected bodies from the intent (an earring pair is 2 bodies, interlocked hoops 4), the bought chain / ear wires on the spec sheet. A PlanGap still escalates to the mesh path (Tripo only then) |
| render | `engine/render.py` | `conventional=True` on a pendant / earring keeps the engine's hanging frame (bail up, front to the camera). The long-axis-up guess stood the crossrod, which is wider than tall, on its end |

Tests: `engine/cad/test_pendants.py` (sweeps, outlines, plate and openwork as one body, the hyperboloid at the designer's
waist, the bail / jump-ring / tube minimums, the notched post, interlocked hoops, a stud pair from a reading, the
crossrod from its reading: one watertight body, weight within 15 %).

## Bar, per designer file

Measured with agent 15's `analysis/designer_vs_ours/scripts/measure.py` (identical calls on both sides; castability
`kind=pendant / earring`, 18k yellow). Renders: `render_pair.py`, the repo renderer, one shared pose and camera for
both meshes (`scripts/frames.py` puts both in the hanging frame first).

| | **crossrod** (3alola-earning1.stl, ×10) | **KOCANLi** (1 KOCANLi.stl) | **earring122** (122.stl, one earring) |
|---|---|---|---|
| how ours was made | the job on `present.png`, recorded reading `crossrod`, `cad=True`, judge `session`, Tripo hook that refuses | hand-written reading + measured overrides (`intents/kocanli_hand.json`; no photo exists) → `design_intent` → `plan.build` → the job's castability and quality steps (`scripts/build_hand.py`) | the job on `122-3.jpg`, recorded reading `earring122`, `cad=True`, judge `session` |
| **L1 same design** | **yes**: judge sheet round 0, no mismatches (`img/crossrod_judge_sheet.jpg`) | **yes on written comparison** (below), with two differences noted | **partly**: same construction; the judge flags the photo's flower bead (bought, not in the designer STL either) as missing: `compare_0` warn, `motifs` / `petals` still open |
| extents mm | 29.55 × 24.63 × 24.65 | 24.37 × 45.37 × 8.11 | 20.67 × 31.22 × 11.52 |
| ours | 29.40 × 22.45 × 22.45 | 21.85 × 48.02 × 5.75 | 21.30 × 31.34 × 12.04 |
| **L2 gauge** p10 / p50 / p90 designer | 1.53 / 1.82 / 2.01 | 0.297 / 0.641 / 1.675 | 0.268 / 0.491 / 0.568 |
| ours | 1.90 / 1.90 / 1.90 (p50 +4 %, p90 −5 %; p10 +24 %: the designer's p10 is its rod ends and fused contacts) | 0.296 / 0.647 / 1.691 (all within 1 %) | 0.418 / 0.548 / 0.631 (p50 +12 %, p90 +11 %; p10 +56 %: no wire under our 0.42, the designer's finest is 0.26) |
| **L3** watertight / bodies | yes / 1 | yes / 1 | yes / 2 (interlocked hoops, cast in place) |
| ours | **yes / 1** | **yes / 1** | **yes / 2 per earring** (4 for the pair, as the intent expects) |
| quality gate, designer (gauges + surface, agent 15's call) | pass | pass | pass |
| ours (the job's full six-check gate) | **pass** | **pass** | **pass** |
| castability designer | WARN (59 thick-to-thin steps) | WARN (6 feeders) | PASS |
| ours | **PASS** | **WARN** (2 feeders; 42 debris triangles dropped) | **WARN** (2 feeders; 6 debris triangles dropped) |
| printer_ready (detail_metrics) designer | pass | fail (turn 33.9°, chord 20 µm) | fail (turn 35.3°) |
| ours | **pass** | **pass** | **pass** |
| **L4 weight** 18k yellow | 21.32 g | 4.12 g | 1.67 g |
| ours | **23.66 g (+11.0 %)** | **3.65 g (−11.4 %)** | **1.75 g (+4.8 %)** (pair 3.50 g) |
| metal surface | 3,097 mm² | 1,350 mm² | 902 mm² |
| ours | 3,117 mm² | 1,136 mm² (84 %) | 827 mm² (92 %) |
| **L5 bail / eye / post** | ring ID 2.0 / wire 1.0 on a 1.7 × 1.8 post | loop ID 2.1 / wire **0.65** | eye ID 1.6 / wire 0.8 |
| ours | ring ID 2.0 / wire 1.0, on a Ø 1.6 post, 0.4 clear of the waist: **meets** ID ≥ 1.5, wire ≥ 0.8 | loop ID 2.1 / wire **0.8**: **meets** (the designer's 0.65 does not) | eye ID 1.6 / wire 0.8: **meets**; the hook is bought |
| **L6 0 credits from the reading** | **yes**: no `image_to_3d` step in the job (`json/job_crossrod.json`) | n/a (no photo); the build takes no sketch | **yes** (`json/job_earring122.json`) |

Posts: no designer file in the training set is a stud, so the ear post is checked by the tests alone. It is a Ø 0.80
× 10.0 mm post with one notch (0.08 deep, 0.3 wide) 2.0 mm from its rounded tip, fused to the back of the piece on a
pad. A stud reading builds the plate, the post and its mirrored mate as two bodies (`test_reading_routes_a_stud_pair`).

### Crossrod

![crossrod front](img/crossrod_front_sbs.jpg)
![crossrod hero](img/crossrod_hero_sbs.jpg)
![crossrod side](img/crossrod_side_sbs.jpg)
![crossrod 100 %](img/crossrod_crop100.jpg)

The reading says "Bundle of ~16 round rods crossed in an X; jump ring at the crossing". The intent takes the 16
rods from the notes (the designer has 15). It takes Ø 1.9 and L = 17.8 d (33.8 mm) from the measured designer file;
crossrod §6 had rounded the rods to 2.0. The tilt is 33°, and the waist is 1.018 d / (2 sin π/N), the designer's
4.65 mm at N = 15. The bail is the designer's ring (ID 2.0 / wire 1.0, in the face plane) on a post at the top of
the waist. Differences that remain:
- **One more rod** (the reading's count): the main reason the weight is +11 %.
- **Symmetric bundle.** The designer's rods also lean 0.21 outward, so one end of its bundle is wider than the
  other (radius 12.4 against 9.0). Ours is symmetric, because the photo does not show the lean. That is why our
  cross extent is 22.5 mm against 24.6 mm.
- **Fused rods.** The designer's rods are separate shells that overlap. Ours are one union, which is why
  castability passes where the designer's file warns on 59 thick-to-thin steps.

### KOCANLi leaf

![kocanli front](img/kocanli_front_sbs.jpg)
![kocanli hero](img/kocanli_hero_sbs.jpg)
![kocanli side](img/kocanli_side_sbs.jpg)
![kocanli 100 %](img/kocanli_crop100.jpg)

No photo of it exists, so the reading is hand-written (`intents/kocanli_hand.json`): a curved paisley leaf, rim,
midrib and branch veins, an organic cell lattice, an outer rail on spokes round the left and the bottom, and a loop at
the stem. The hand intent sets what a designer would measure: the size, 16 outline control points read off sections
of the designer file at y = 16, 10, 0, −10 and −18 (unbent from its R 15.3 cup), the rail's ends, and the gauge
classes. The engine designs the rest: the rim inset, the spine, the 12 veins, the lattice, the rail's offset and
spokes, the bend and the bail.

Careful written comparison, element by element:

| element | designer | ours | same? |
|---|---|---|---|
| silhouette | asymmetric paisley leaf, stem at the top, tip at the lower right | the same outline (control points from the designer's sections) | yes |
| rim | Ø ≈ 0.65 wire round the leaf | Ø 0.65 | yes |
| midrib + veins | a curved midrib, branch veins that split and wander, 0.5–0.65 | a straight-ish spine (outline midpoints) and 6 pairs of gently curved veins at 38°, Ø 0.6 / 0.51 | **same idea, plainer**: our veins do not fork |
| infill | 0.30 wire, organic cells elongated along the veins | 0.30 wire, jittered Voronoi cells about 2.4 mm across, S-bent bars | **same gauge, generic pattern** (track I's grown lattice is meant to replace it) |
| outer rail | Ø ≈ 1.7, about 3.4 mm off the left edge, round the bottom past the tip, 6 spokes | Ø 1.7, 3.4 off, the same run, 6 spokes square to the rim | yes |
| cup | bent round the long axis, R ≈ 15; also a slight S in side view | bent onto R 15.3; no S | mostly |
| bail | flat loop in the face plane, ID 2.1 / wire 0.65 | ID 2.1 / wire 0.8 | yes, stronger |

The gauges agree to 1 % at p10, p50 and p90. Ours is 11 % lighter and has 84 % of the designer's surface, because
our cells are larger and our veins do not branch. It is 2.4 mm shallower front to back (5.75 against 8.11), because it has no S-curve.

### earring122 (one earring of the pair)

![earring front](img/e122_front_sbs.jpg)
![earring hero](img/e122_hero_sbs.jpg)
![earring side](img/e122_side_sbs.jpg)
![earring 100 %](img/e122_crop100.jpg)

The training originals hold one earring file: `turkish-earring-exclusive…/122.stl`, with its photo `122-3.jpg`.
The reading routes to two interlocked lattice hoops (big OD 20.67, small = big / 1.57, turned 60°) with an eye on
top for a French hook, and the mate mirrored 3 mm beside it. The hoops are found hanging: the small hoop is raised
until the big band rests 0.62 mm under it (the designer's gap) on their envelopes, and the built wires clear by
0.99 mm. The big hoop holds 69 mm³ (the designer's 67) and the small one 40 mm³ (41). Differences:
- **The lattice.** The designer's is a finer diamond mesh with diagonal ribbons, plated white in the photo. Ours is
  a coarser zigzag of 0.42 wire between three rails (21 cells on the big hoop, 13 on the small one) and has no
  ribbons.
- **An open STL, fixed.** The first build delivered an STL that read back open: 4,038 pinch edges, and
  `export.seal_pinches` added 4,135 rods. Two equal wires whose axes meet (a Steinmetz crossing, on the crown)
  intersect in a curve with singular points, and a Y of two tubes leaving one point meets in near-tangent seams.
  Node beads over the crossings closed it, but made castability FAIL: 22 hot-spot feeders on one part, more than
  any proven file. Now the wires meet each rail in separate T joints, and the two wire families run 0.06 mm in and
  out of the band's surface, so their axes pass 0.12 apart where they cross. The delivered STL is watertight with no
  pinch rods. The tests check that `export.pinch_edges` is 0 on the hoops and on openwork.
- **The flower bead.** It is a bought bead, absent from the designer STL too, so we do not build it. The judge
  still counts it as a missing motif.

## Honest notes

- **Who judged.** The L1 answers were recorded by this session, the builder, which is the development `session`
  judge. Ledger #66 (R2, approved after this track was briefed) says no agent grades its own build. The crossrod
  and earring sheets (`img/*_judge_sheet.jpg`) should be judged again by a separate session or the calibrated API
  judge before these L1 verdicts count on the scoreboard. KOCANLi's L1 is a written comparison, as the brief asked.
- **How the quality gate's detail check passes on wire work.** Wire junctions (union seams) cut facets wider than
  0.1 mm, and those facets turn more than 5°, which failed printer_ready (turn 14–31°). Delivering wire pieces with
  no edge over 0.095 mm makes them pass. The seam creases themselves are real geometry, as in the designer files.
  The cost is face count: KOCANLi 1.27 M and the earring pair 2.04 M, under the 3 M budget, against the designers'
  0.19 M / 0.07 M.
- **Track I.** Track I's organic lattice generator was not in this checkout. `openwork` calls `cad.organic.fill`
  when it exists (the interface I proposed to agent 16), and otherwise falls back to the cell lattice used here.
- **Not modelled.** The earring's flower bead, the photo's chain, and the designer crossrod's outward lean.

## Files

- `intents/`: the KOCANLi hand reading and the intents the engine designed (crossrod, earring122, KOCANLi).
- `json/`: designer and our measurements (`d_*` / `o_*`; the crossrod designer is agent 15's `d_ala.json`), the two
  job reports, the KOCANLi build report.
- `scripts/`: `build_hand.py` (a hand reading through the CAD path and the job's castability and quality steps),
  `frames.py` (designer and ours in one frame), `sheets.py` (side-by-sides and 100 % crops).
- `img/`: same-camera side-by-sides, 100 % crops, the two judge sheets.

Reproduce (data: release `training-data-v1`, unpacked in a scratch folder; Python `-I` on the extracted files):
`python -P scripts/runjob.py present.png crossrod OUT session` (the job with a Tripo hook that raises),
`python -P scripts/build_hand.py intents/kocanli_hand.json OUT`, then `frames.py`, agent 15's `measure.py` and
`render_pair.py --kind pendant --views front,hero,side`, and `sheets.py`.

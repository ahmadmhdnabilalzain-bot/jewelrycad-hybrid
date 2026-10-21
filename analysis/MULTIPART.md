# Multi-part, articulated and paired pieces (#68)

Gap 2 of the complex benchmark (`analysis/COMPLEX_BENCHMARK.md`). Both of its DIFFERENT verdicts came from this
gap: CB17 (a pair fused into one object, rigid tassels) and CB16 (drops fused into cups, an oversized ring bail,
a 0.037 mm fusing gap). This report covers `engine/parts.py`, the bench run `tools/multipart_bench.py` and the
workflow `multipart` (Ubicloud).

**Answer in one paragraph.**
- **Construction: done.** Every multi-part bench piece (CB10, CB16, CB17, CB18, CB23) now comes out as separate,
  watertight castings laid out flat, joined by real findings (jump rings, interlocked eyes, hinge knuckles, posts,
  a bail, box clasp). Every joint clears by ≥ 0.3. Castability is never FAIL: WARN on all 5 pieces, flat and cast
  in place, with 0 fusing pairs. Before this, CB16 FAILed on a 0.037 mm fusing gap and CB17's pair came back as
  one object. A pair costs ONE generation (CB17, CB18).
- **Judge: the issue's bar is met (≥ PARTIAL), and CB16 reaches its MATCH target.** Both former DIFFERENT
  verdicts moved up: **CB16 1.90 → MATCH 3.3** (per part 3.5, geometry agrees), CB17 1.30 → PARTIAL 2.9. CB18 is
  MATCH. What still holds the other MATCHes back is the sculpt, not the parts:
  - CB17: the pavé ribbon collar the tassels hang from, and the bare snout (§5);
  - CB10's openwork comes back as relief;
  - CB23's hinge posts show between the links.
- **Face settings on sculpted heads** (`parts.face_features`, builder-d): the reading's eyes, nose and spots get
  bezel seats and inlay cells, and polished areas a pavé keepout. A Tripo head laid back is turned to the front
  (`segment.tilt_deg`), and a pair the photo shows facing each other is mirrored (`segment.pair`).

## 1. What the engine does now (`engine/parts.py`)

| step | what | reuses |
|---|---|---|
| copies | `find_copies` finds the copies a photo shows (separate mask components, or a cut at the emptiest middle column when they touch); `crop_one_copy` crops ONE for Tripo; `split_copies` cuts a pair Tripo fused; the pair is mirrored (`earring.mirror_score`, copy when the piece is itself symmetric) | `judge.object_mask`, `earring.mirror_score` |
| part graph | `DesignSpec.parts` (new field, validated, in the JSON schema and reading step 14): a tree of parts, each `sculpted` / `engineered` / `bought`, with its parent and joint (`jump_ring`, `interlock`, `hinge`, `pin`, `weld`, `post`, `bail`, `chain`) | `engine/design_spec.py`, `engine/understand.py` |
| segment | `segment` cuts a fused AI mesh at thin necks: manifold3d slices → voxels → erode by 0.45 → label → each label's region cut from the ORIGINAL surface (the cut shows only at the necks); `reframe` turns the Tripo frame (front +X) into the engine frame (front +Z); a keep window from the reading drops what Tripo fused on (rigid tassels, cups, a ring bail) | manifold3d, scipy |
| sculpted part | only the figurative part (a panther head) is kept from Tripo, scaled to the reading's anchor; its melted pavé is rebuilt by the rules (`pave_sculpted` → `surface_pave`) | `engine/surface_pave.py`, `engine/repair.py` |
| engineered parts | `bar_link` (bezel bar with an inlay cell for onyx / lacquer), `pave_link` (slanted lozenge plate with pavé), `pave_drop` (pear plate with pavé, point up), `drop` (collet bezel drop), `clip_bail`, `cluster_link` (every stone in a GLBR-0020 basket, hinge leaves under the gallery), `hinged_line` (one link repeated to the ordered length + box clasp) | `seats.py` (seat cutters, beads, `_hex_layout`), `bracelet.basket`, `export._outline` |
| joints | jump ring through two in-plane eyes (`hang`), eyes interlocked in place (`interlock`), hinge knuckles with the neighbour's knuckles cut out (`cluster_link`), post seat on the back (`post_on_back`), bail on a ring (`bail_above`) | `findings.jump_ring`, `findings.post_seat`, `findings.ear_post`, `findings.hinge_knuckles`, `findings.knuckle_clearance_cutter`, `findings.box_clasp` |
| layout | `cast_groups` (single parts, and interlocked strands as one articulated casting), `layout_flat` (rows of `bracelet.layout_flat`, every casting on z = 0, ≥ 2 mm apart); bought rings, posts, clips, pins and chains go to the 3DM Findings layer and the spec sheet | `bracelet.layout_flat`, `export.deliver` |
| judge | `judge_piece`: the rubric on the assembled hang AND on every distinct part type (`judge.aggregate_parts`); a MATCH needs both, and the geometry to agree (#96 rule): every part built, every casting watertight and castable, every joint ≥ 0.3, 0 fusing or touching pairs cast in place, silhouette ≥ 0.49 (the bench's lowest MATCH) | `engine/judge.py` |

### The joint rule (CONVENTIONS §5: interlocked or hinged parts cast in place need ≥ 0.3)

A jump ring through two in-plane eyes: the ring wire must clear each eye hole by 0.3, and the two eyes, one ring
diameter apart, must clear each other by 0.3:

    eye ID  = ring wire + 2 × (0.3 + 0.05)                      18k: 1.40 (eye wire 0.6, OD 2.6)
    ring ID = eye ID + 2 × eye wire + 0.3 + 0.05 − ring wire     18k: 2.25 (wire 0.7, OD 3.65)

Measured on every built joint: ring-to-eye 0.349, eye-to-eye 0.35, interlocked eyes 0.399, hinge knuckles 0.35
(axial gap 0.35, radial cutter 0.35). The ring ID 2.25 is 0.15 above the designer's 2.1: two in-plane eyes need
it for the 0.3 rule (noted on the spec sheet). Wires are karat-scaled (21k: ring 2.45 / 0.85, 22k: 2.55 / 0.90).
The 0.05 margin covers facets: the rings and eyes are manifold3d revolves at 64 × 24 segments (chord error
≈ 0.002 mm), which also made `min_gap` 20× faster than CadQuery's tessellation.

## 2. The bench pieces

The multi-part readings of the complex benchmark are CB10, CB16, CB17, CB18 and CB23
(`analysis/bench_complex/readings.json`). The part graph of each is recorded as data in
`analysis/multipart/part_readings.json` (read from the photos in `analysis/multipart/probe/`).

Run `multipart` 39518398619 (CB16, face settings), a local run of `tools/multipart_bench.py run --only CB17` at
fd68a80 (CB17: tilt, face settings, mirrored pair; the Ubicloud report of run 18 could not commit) and
39479258106 / 39477445422 / 39463490117 (the others). The judge is
this Claude session scoring the sheets with the calibrated rubric v2 (`analysis/multipart/judgments.json`, ledger
#35). The verdict is `parts.judge_piece`: the lower of the assembled and the per-part rubric verdicts, a MATCH only
with geometry agreement.

| id | parts | castability (flat) | clearance cast in place | judge assembled / per part | geometry agrees | verdict |
|---|---|---|---|---|---|---|
| CB16 | 9 castings, 8 joints (min gap 0.349 mm) | WARN | pass (0 fusing) | 3.3 / 3.5 | yes | **MATCH** |
| CB17 | 8 castings, 10 joints (min gap 0.349 mm) | WARN | pass (0 fusing) | 2.9 / 2.967 | no | **PARTIAL** |
| CB18 | 2 castings, 0 joints (min gap None mm) | WARN | pass (0 fusing) | 3.9 / 3.9 | yes | **MATCH** |
| CB10 | 1 castings, 0 joints (min gap None mm) | WARN | pass (0 fusing) | 2.5 / 2.5 | no | **PARTIAL** |
| CB23 | 21 castings, 18 joints (min gap 0.35 mm) | WARN | warn (0 fusing) | 2.9 / 3.0 | yes | **PARTIAL** |

"judge assembled / per part" is the rubric's weighted score (MATCH ≥ 3.0 with motif ≥ 3).

"geometry agrees: no" means one #96 signal failed:
- CB10, CB17: the assembled silhouette is under 0.49 (CB17 0.385). The photo shows a chain (CB10) or a 3/4 pose
  with splayed tassels (CB17).

None of these changes a verdict here: the vision verdicts are already PARTIAL.

| id | before (bench-complex-v1) | now |
|---|---|---|
| **CB16** Panthère pendant | DIFFERENT 1.90; drops fused into cups; ring bail; **FAIL**: a 0.037 mm fusing gap | The Tripo head is cut at its necks and the collar: the bail ring (151 mm³) segmented off, the cups cut below the collar. The head is hollowed from the back (1.5 mm wall; 18k weight 69.8 → 27.9 g), with 414 rules-built pavé seats. 7 graduated collet drops (1.5–2.4) hang on jump rings from eyes around the collar arc, and an engineered clip bail hangs on a ring. The face is set from the reading: 2 pear emerald eyes in closed 0.4 bezels and an onyx triangle nose cell, the pavé kept clear of them. 9 castings, 8 jump rings bought. Castability WARN, 0 fusing. **MATCH** (3.3; per part 3.5) |
| **CB17** Panthère tassel pair | DIFFERENT 1.30; pair fused; tassels rigid bars; no links or findings | Split into 2 copies, one kept, its head cut from the fused tassels and turned 38° to the front (Tripo laid it back: the face looked up in the hang), hollowed (1.2 mm) and paved (89 seats). Its face is set from the reading: an emerald pear eye in a bezel, onyx cheek-spot and nose cells, the polished ear kept clear of the pavé. It carries a post seat + bought post and clip, and 3 tassels on jump rings. Each tassel is cast in place as interlocked eyes (0.399): lacquer / onyx inlay bars, pavé lozenge links, pavé pear drops. The second earring is the mirror image, so the heads face each other as in the photo (the reading's `pair`; the bulk mirror score 0.015 would have copied it). 8 castings (22 bodies). WARN, 0 fusing. **PARTIAL** (2.9) |
| **CB18** Hawaii chandeliers | MATCH 3.40; omega clip absent | The welded original stays one casting (no segmentation). One copy is kept and scaled to 42 mm, with a post seat on the top circle; the post and omega clip are bought. The pair is a copy. WARN, 0 fusing. **MATCH** (3.9) |
| **CB10** Ramage medallion | not generated | One generation of the photo cropped to the cast part, then a multiview generation: both stopped at the medallion's diameter (half medallions). It was completed by mirroring the symmetric half (`mirror_complete`), kept as one welded casting with Tripo's own bail; the chain is bought. WARN. **PARTIAL** (2.5) |
| **CB23** floral cluster line | not generated | Nothing to sculpt. One engineered '>' chevron spray link (round centre, 2 marquise + 2 pear petals, 4 round accents, each stone in a GLBR-0020 basket) is hinged to the next by bracelet-scale rivet knuckles (pin 0.8) under the gallery. It is repeated 19× to 175.7 mm for the 177.8 mm order (never scaled), plus a box clasp. 21 castings, 18 hinge pins bought, hinges 0.35. WARN, 0 fusing. **PARTIAL** (2.9; per part 3.0) |

Sheets per piece: `analysis/multipart/<id>/segmentation.jpg` (the Tripo mesh, its copies and segments),
`sheet_assembled.jpg` (photo vs the assembled hang), `sheet_parts.jpg` (#96: one close-up per part type + the flat
casting layout), `report.json`, `castability_*.json`.

### What the bench runs taught (fixed here)

- `surface_pave` tessellated beads and seat cutters at the fine default. A paved Tripo head reached 3–11 M faces and
  took a 32 GB runner down. It now uses `seats.MELEE_TESS`, as `seats.pave_field` does since #85: retainer faces
  3.37 M → 0.17 M, memory 5.7 → 1.0 GB.
- `export.metal_report`'s ray wall estimate exhausts memory on a large round part. The bench now passes the wall
  castability measured (`min_wall_mm`); `export.py` itself is a follow-up.
- A solid paved head FAILs the flow check (41 hot spots, more than any proven file). Cast heads are shells:
  `open_back`.
- The bench's PCA frame lays a tassel sideways and turns a chandelier upside down. Multi-part sheets are drawn in
  the hang frame.
- A paved thin ear webs. Tilted to the front, CB17's ear took pavé holes and its shell webbed at 0.11 mm
  (castability FAIL, under the dragon's proven 0.135). The photo shows the ear polished, so the reading marks it
  `plain` (a keepout, no setting) and the piece is WARN again.
- Openwork wires are necks too. Segmenting CB10 cut it into five pieces; welded designs skip segmentation
  (`weld`).

## 3. Cost

- CB16, CB17, CB18: the cached `bench-complex-v1` GLBs, 0 credits. CB17's pair was ONE generation already; the
  engine splits it and mirrors one copy.
- CB10: never generated by the bench. One generation of the photo cropped to the cast part (the chain is bought):
  **40 credits** (40 of the 120 allowed), stored in the Tripo cache (`8b02bdace56c`) and on release `multipart-v1`.
- CB23: nothing to sculpt (the stones are the design), built fully engineered: 0 credits.

## 4. Reproduce

- Offline self-check: `cd engine && uv run python test_parts.py` (copies, the joint rule at 14–22k,
  segmentation, the synthetic 3-link tassel + earring pair with castability `clearance` PASS and 0 fusing pairs,
  the hinged line, the recorded part graphs as valid DesignSpecs).
- Bench: edit `analysis/multipart/RUN` on a `claude/**` branch (line 1 the stages, e.g. `run`; line 2 optional
  ids). One Ubicloud job per piece, then a report job that judges and commits `analysis/multipart/<id>/`
  (report, castability JSON, judge sheets) and `results.md`; the cast STL / 3DM / spec sheets go to release
  `multipart-v1` (`multipart_cast.zip`).

## 5. What is not solved here

- **Face settings: done for CB16 (MATCH); CB17 is PARTIAL.** `parts.face_features` / `apply_face` find each
  feature of the reading (`features` on the sculpted root in `part_readings.json`: kind, cut, L × W, (u, v) on the
  head box, angle) on the sculpt with a front ray. Then:
  - an eye gets a fancy seat in a closed bezel (0.4 flat rim, karat-scaled);
  - a nose or spot gets an onyx inlay cell (0.5 rim, 0.8 deep, as `bar_link`);
  - a `plain` area (a polished ear) only keeps the pavé off;
  - `pave_sculpted(keepout=)` keeps the melee out of each feature plus its rim.

  The reading is taken on `analysis/multipart/<id>/face_grid.jpg`, the sculpt seen from the front with the (u, v)
  grid. Self-check: `engine/test_face_features.py`.
  - **CB17 still misses** the pavé ribbon collar the tassels hang from (cut away with the fused tassels: it needs an
    engineered collar band on the neck), and its snout and muzzle are bare metal: `front_only` pavé skips the
    side-facing surfaces of a three-quarter head. Its tassels hang straight (silhouette 0.385 against the photo's
    tossed pose). These belong with the figurative-identity work (#69 / #95 follow-ups).
- **CB10's openwork** is relief, not pierced. Lattice regeneration on a sphere is #73's domain. Both of CB10's
  generations stopped at the diameter: the crop (`analysis/multipart/CB10/tripo_input.jpg`) should be checked
  before any new spend. 90 of the 120 credits are used.
- **CB23's hinges** show between the links from the top; an articulated hidden-hinge link (the designers' GLBR
  tab and eye) would hide them.
- **`export.min_wall_estimate`** needs an embree or bounded ray query (it runs out of memory on round parts).
- **Jump-ring size.** Two in-plane eyes need a ring ID of 2.25 at 18k, 0.15 above the designer 2.1. An eye turned
  90° (as the interlock does) would allow the designer ring.

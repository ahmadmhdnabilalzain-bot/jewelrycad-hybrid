# The design judge on complex pieces (rubric v3)

Written 2026-10-20 by agent gap-judge-complex (issues #78, #96, #87; PR #125). Founder rules #31 (no human judges),
#48 (the mermaid ring is the minimum difficulty) and #50 (launch gate: zero failures on the hard benchmark).

**Answer.** Two independent blind rounds scored 138 comparisons with `engine/judge.py` rubric v3. Of these, 90 are
negatives: 29 training same-family, 29 cross-family and **32 complex same-family pairs** from bench-complex-v1. In
**both** rounds:
- **0 of the 90 negatives is rated MATCH.**
- **27/29 matched pairs are MATCH.** The same 27 in both rounds; the 2 misses are laid-flat bracelets that the
  vision judge scored below 3.0.
- Inter-round agreement is κ = 0.90.

**Matched-pair margin.**
- No negative meets the MATCH conditions other than the weight, so the 3.0 threshold has headroom in both rounds:
  0 of the 90 have motif ≥ 3, stone layout ≥ 2, no gate below 3 and no two deviations.
- Pieces in one part (127 sheets): lowest matched pair 3.20, highest negative 3.10, a gap of **+0.10**.
- All pieces: the gap is **−0.70 / −0.58**, because the two laid-flat matched pairs score 2.4–2.8. There is still no
  clean weighted-score gap, as in round 3.
- Lowest matched pair rated MATCH: 3.05 / 3.20.

The one negative above 3.0 (the rg180 STL vs the rg188 photo, 3.10 in both rounds) was a MATCH under the v2 rules in
both rounds. The v3 two-deviation rule rejects it (§4). That rule was fixed after round A, frozen in efd0df9 before
round B, and held out of sample in round B.

Without vision, the synthetic judge now accepts no different design that the spec can see (§5). Synth judge:
**320/320** in run 10 (259/320 before). Every twin of the same design is MATCH, no different design is MATCH, and
every tension ring and bangle reads its piece type correctly (0/14 and 0/14 before).

## 1. Protocol

**Data** (cloud session; `holdout_targets.zip` was never downloaded):
- `training-data-v1` / `training_originals.zip` (sha256 checked against `training.sha256`), its nested zips and the
  mermaid `.rar`
- the 7 `phase0-tripo` GLBs and `blind-holdout-v1` / `holdout_photos.zip`
- `bench-complex-v1`: `bench_complex_v1.zip` (20 photos) and `bench_repaired_stl.zip` (the 12 repaired Tripo meshes)

**Comparisons** (`analysis/judge_calibration/blind_complex.py`):

| set | n | what |
|---|---|---|
| matched | 29 | each training STL vs its own photo |
| hard_negative | 29 | the next training design of the same family (calibrate.py) |
| cross_negative | 29 | a design of another family |
| tripo | 7 | the phase-0 Tripo outputs vs the holdout photos |
| bench_own | 12 | each bench-complex Tripo mesh vs its own photo (ground truth unknown: Tripo quality) |
| **hard_negative_complex** | **32** | 24 bench meshes vs the photo of the nearest OTHER complex design, plus 8 designer STLs vs a bench photo of the same family |

The complex same-family negatives were chosen to be as close as possible:
- the panther bypass ring vs the tiger ring, and vs the crouching-panther ring
- the Serpenti coil vs the skull-and-snake ring, and vs the double snake cuff
- the mermaid signet vs the goddess mermaid ring, and the reverse (mermaid STL vs mermaid signet photo)
- the intaglio signet vs the acanthus signet, and vs the dragon signet
- the lotus vs the openwork leaf band, and vs the sunflower
- the lattice bombé vs the pavé dome
- the panther cuff vs the double snake cuff, and vs the panther ring
- the panther earrings vs the Hawaii earrings, and the reverse
- the Lalique head pendant vs the panther pendant
- the princess tennis STL vs the floral cluster bracelet photo

The full list is `BENCH_NEGATIVES` and `DESIGNER_VS_BENCH` in the script.

**Sheets (rubric v3 layout, §3):**
- the 4 standard point-splat views and the photo-matched view
- for laid-flat pieces: an assembled strip of 3 copies of the main part, and one 384 px top-down close-up per part type
- a photo that shows a pair is cropped to one copy, unless it is a multi-view photo of one piece

The 138 sheets were labelled C001..C138 (key sealed).

**Blind rounds:**

| round | seed (mapping sha256) | judges | scores committed before unblinding |
|---|---|---|---|
| A | fa00c45e… | 6 clean-context Claude judges, 23 sheets each | 16f8c6c |
| B (confirmation, rules frozen in efd0df9) | cd8bc120… | 6 new clean-context judges | 53fd7ac |

- **What each judge could open:** only the rubric text (`judge.RUBRIC` v3 plus the line format) and its own Y sheets.
  No repository, key, readings, earlier judgments or web.
- **Scores:** the raw lines are in `judge_calibration/scores_complex*.txt`. The JSON (`judgments_complex*.json`) holds
  the mapping hash and, after the join, the unblinded rows.

**Disclosure.**
- The orchestrating session wrote the comparison list and looked at two sheets with their C ids, to check the layout:
  C008 (laid flat) and C030 (a crop bug, fixed before shuffling). It scored nothing.
- In round A, 14 lines from one judge left out the `x=` flag. They were recorded as `x=0`, the default of
  `parse_judgment`, and marked `flag_defaulted`. Round B has every flag.

## 2. Geometry features on complex pieces (#78 item 4, #87 item 2)

`find_bore` now also finds **open bores**: tension, bypass and cuff shanks leave a gap.
- An open bore is the largest hole inside the convex hull of the projection, accepted only when metal surrounds it
  on at least 65 % of the directions.
- Both bore kinds are also tried on a morphological opening of the occupancy, which removes thin inner arcs.

`classify_bore` gives a piece class: `ring`, `ring.open`, `bangle`, `cuff` or `other`.
- In millimetres, a wrist ID (≥ 32 mm) is a bangle or a cuff. The scale-free rule used to let bangles through as rings.
- In arbitrary units (AI output, nominal scale), a bore wider than 0.35 of the piece is a ring. It was 0.45: the
  big-head rings CB05 and CB09 are at 0.375 and 0.393; the nearest non-ring, the gpd0006 pendant window, is at 0.282.

| piece | before | now |
|---|---|---|
| CB01 panther bypass ring | other | **ring.open** |
| CB05 tiger ring (head as large as the band) | other | **ring** |
| CB09 lotus between the fingers | other | **ring** |
| CB21 panther-head cuff | other | **cuff** |
| synth tension rings | other (0/14) | **ring.open** (14/14) |
| synth bangles | ring (0/14) | **bangle** (14/14) |
| 23 training rings, 6 training non-rings, 7 Tripo outputs | | unchanged |

Not fixed: CB08, a mermaid signet whose shank the photo never shows, so Tripo built it as a solid block. Its
geometry has no bore; only the reading can vouch for it. earring122 has a hoop and still reads as a ring, which
predates this change.

Mesh-vs-mesh calibration (`calibrate.py geometry`, 468 pairs):
- same design: 60/62 MATCH (was 58/62)
- different design: 13/406 MATCH (unchanged)

So geometry alone still never confirms a match (§5).

## 3. Laid-flat multi-part pieces (#96)

- **Parts.** `judge.part_layout` finds spatially separate parts as islands of a voxel occupancy. It does not use
  mesh components: designer files overlap many shells inside one part, so rg154 has 37 components but 1 island.
  - The 3 training bracelets lay out 5–9 islands; every ring has 1–2.
  - `laid_flat` means ≥ 3 islands of ≥ 2 % of the surface each.
  - Part types are islands within ±15 % in surface share and in each sorted extent.
- **Sheets.** `judge.part_closeups` makes the assembled strip and the per-part close-ups for `blind_complex.py` and
  for the engine's own bench sheets (`tools/bench_complex.py judge_sheet`).
- **Seat check.** `judge.seat_layout` finds the enclosed seat-size openings (1–10 mm) in a 0.08 mm top-view raster of
  a flat piece, with a shape class each (round / square / elongated). `compare_seats` compares them with the stones
  read from the photo.

| designer bracelet | stones in the STL | seats measured | vs its own reading | vs the glbr0031 (princess) reading |
|---|---|---|---|---|
| glbr0013 | 27 | 26 (16 elongated, 10 round) | MATCH | PARTIAL |
| glbr0020 | 15 | 15 (elongated) | MATCH | **DIFFERENT** |
| glbr0031 | 31 | 30 (29 square) | MATCH | MATCH |

- **The geometry agreement rule.** `judge_design_match` gives a vision MATCH on a laid-flat piece only when a geometry
  signal agrees: the mesh comparison, or the seats at MATCH. Otherwise it is PARTIAL.
- **Where the seat check counts.** It counts only on laid-flat pieces with stones read, which is where it is
  validated. On one-piece work it is recorded and ignored: the neck10010 key pendant's openwork reads as 8 seats.
- **Self-verification.** `engine/verify.py` passes the seats measured on the delivered STL when the judgment is per
  part.

**Results on the 11 laid-flat sheets (A / B):**
- **The round-3 false MATCH is gone.** The glbr0020 STL vs the glbr0031 photo now scores DIFFERENT 0.40 / 0.60, and
  the seats say DIFFERENT. Round 3 had it at MATCH 3.30.
- **0 laid-flat negatives are MATCH** in either round.
- **glbr0031 matched: MATCH** 3.05 / 3.55. It was PARTIAL 2.75 in round 3.
- **glbr0013 and glbr0020 matched: PARTIAL** 2.4–2.8. The seats agree (MATCH), but the judges could not resolve the
  mixed stone shapes in the 384 px close-ups. Their reasons: "only oval and round seats while the photo mixes pear,
  emerald, oval and cushion"; "no princess seats, about 15 stones against roughly 18". glbr0020 against its own
  photo was DIFFERENT 1.00 / 0.40 in rounds 3 and 3b, so it improved, but not to MATCH. The #96 criterion "the 3
  laid-flat matched pairs are MATCH" is therefore **1/3, not met**.
- **Tripo H7** (earrings in 4 islands, arbitrary units, so the seat check does not apply): a vision MATCH (3.55 /
  3.30) is now capped at PARTIAL by the agreement rule. This is the intended conservative behaviour.

### 3b. Part types by shape, real-part strips and long-part details (#96 closed)

**Cause of the two PARTIAL pairs.** `part_layout` grouped islands by surface share and extents only.
- glbr0013 lays out 5 rows of round, heart, emerald, pear and oval links. All the rows are the same size, so they
  became one part type, and the sheet drew only the round row. The judges' "only oval and round seats" was correct
  for what they were shown.
- glbr0020's 5 mixed 3-stone links were likewise one type.

**Fix (`engine/judge.py`):**
- **Shape typing.** A part type now also needs the same top-view shape. `_top_mask` builds a 96 px occupancy of
  the island on its own principal axes; `_mask_agreement` is the one-pixel-tolerant coverage, best over the four
  flips; `PART_SHAPE_MIN` = 0.95.
  - Identical cast copies score 1.00 (the glbr0031 halves).
  - Same-size links with a different stone shape score 0.56–0.905.
  - glbr0013 now has 7 types and glbr0020 has 5. glbr0031 (4) and H7 (2) are unchanged.
- **Strip.** It shows real parts in a row, never one part pasted 3 times.
- **Long-part detail.** A part more than 4× longer than wide (`PART_LONG_RATIO`; the glbr0031 ladders are
  4.4–5.5) also gets a zoomed detail of one end, tilted 45°, so the box walls and corner posts of each seat show.
- **Sheets.** Up to 9 close-ups (`MAX_CLOSEUPS`).
- **Rubric text.** A mixed-shape piece's stone layout is all of its close-ups together.

**Blind re-score of the 11 laid-flat sheets** (`judge_calibration/blind_laidflat.py`):
- Same C ids and the same sealed-mapping protocol.
- Each round was scored by a fresh judge that saw only the shuffled sheets and the rubric.
- Rounds A/B used the shape-typed sheets. Rounds C/D used the final sheets, with the long-part details added.

| comparison | #125 A / B | A / B (shape types) | **C / D (final)** |
|---|---|---|---|
| glbr0013 matched | PARTIAL 2.40 / 2.53 | MATCH 3.46 / 3.14 | **MATCH 3.41 / 3.33** |
| glbr0020 matched | PARTIAL 2.80 / 2.80 | MATCH 3.50 / 3.50 | **MATCH 3.30 / 3.00** |
| glbr0031 matched | MATCH 3.05 / 3.55 | PARTIAL 2.55 / 2.73 | **MATCH 3.26 / 3.35** |
| 8 laid-flat negatives: MATCH | 0 | 0 | **0** (highest 1.34 / 2.16) |
| H7 Tripo (agreement rule) | PARTIAL | PARTIAL | PARTIAL |

- **#96 done criteria are met on the final sheets:** 3/3 matched pairs MATCH and 0 laid-flat negatives MATCH.
- **One-piece sheets are unchanged.** `laid_flat` depends only on the island count. The type split and the detail
  panel draw only on laid-flat sheets, so the 127 other sheets of rounds A/B stand.
- **#78 follow-on.** Training matched pairs go 27/29 → **29/29**. The two misses were these laid-flat bracelets.
- **Margins are narrow.** glbr0020 was exactly 3.00 in round D. glbr0031 moved 2.55–3.55 across six rounds on
  near-identical sheets. The engine verdict still needs the seat agreement on a laid-flat MATCH, and the seats
  agree on all three.

## 4. Rubric v3 (#78)

Two **gates**, scored 0–4 but not weighted. Either one below 3 caps the verdict at PARTIAL.
- **legibility:** lettering, monograms and emblems must be readable.
- **signature:** the house-style signature elements the photo shows must be present: Serpenti scale tiles, Panthère
  spots, Buccellati rigato, an Alhambra beaded edge, a hedgehog's spikes… The judge lists them in
  `signature_elements`.

The gates fired as follows:
- **CB13** (the "SECRET DOORS" intaglio signet) is PARTIAL by rule.
  - The recorded bench judgment: its own reason says the lettering is illegible, so it carries `legibility: 1`.
  - Both blind rounds: legibility 2, signature 2.
  - The other 11 recorded bench verdicts do not change.
- **Lost brand signatures.** The judges also gave signature 2 to CB01 (spots and articulated head softened) and CB17
  in round B, and to CB16 in round A. Those three were below 3.0 anyway; only CB13 was capped by a gate alone.

**Pairs.** The reference is cropped to one copy when the reading says several copies and the candidate is one piece
(C089: the earring122 pair).

**The two-deviation rule.** `MOTIF_EXACT = 3.5`: a MATCH with details < 3 needs an exact motif (4, or a part mean
≥ 3.5).
- **Why.** The rubric's own anchors define "partial" as a piece a buyer notices is different. A motif one element off
  (3) together with a secondary detail missing (2) is two deviations.
- **When it was chosen.** After round A's unblinding, as the one change that removes round A's only false MATCH: the
  rg180 STL vs the rg188 photo, motif 3, details 2, weighted 3.10. That judge's own reason named the missing crescent
  surround and the missing bypass shank.
- **Validation.** It changes **no** verdict in runs 1, 3 or 3b, or in the 12 recorded bench judgments: every earlier
  details-2 MATCH has motif ≥ 3.5 (H4, glbr0031, CB21, CB18).
- **Out of sample.** It was frozen before round B. The same pair came back in round B at 3.10 / motif 3 / details 2,
  a MATCH under v2, and the rule held.

Per-rule effect on the 90 negatives (MATCH count, A / B):

| rules | false MATCH |
|---|---|
| v2 (weighted ≥ 3.0, motif ≥ 3, stones ≥ 2, no extraneous geometry) | 1 / 1 |
| + v3 gates | 1 / 1 |
| + two-deviation rule (**v3**) | **0 / 0** |

Matched pairs are 27/29 under every row.

**Seat shapes on complex rings** (point splats cannot show pavé seats, #78 item 2): this is still open. The seat check
is validated only on flat parts. On rings and sculpted pavé, the seats come from the construction step (`seats.py`,
`surface_pave.py`) and are checked there, not by the judge.

## 5. The judge without vision (#87)

`compare_spec`:
- Now also scores `techniques` and `shank_style` (`DesignSpec.compare_dict`, synth `judge_spec`).
- Has **critical fields** that block a MATCH whatever the weighted score:
  - `setting_types`, `techniques` and `stone_count` must agree fully (stone count within the PLAN tolerance)
  - `motifs` and `stone_pattern` at ≥ 0.5, as before

`judge_design_match` without vision returns the **weakest** of geometry, spec and seats. Before, a geometry MATCH
outvoted a spec PARTIAL.

| synth case vs its foil (run 7) | geometry | spec before | now |
|---|---|---|---|
| C0306 4-prong vs C0290 bezel solitaire | 0.828 MATCH | MATCH | PARTIAL (setting types) |
| C0217 solitaire vs C0185 halo + pavé | 0.888 MATCH | PARTIAL, but geometry decided MATCH | PARTIAL |
| C0058 4-stone vs C0042 3-stone bar | 0.899 MATCH | MATCH 0.87 | PARTIAL (count) |
| C0129 bangle with vs C0017 without a groove | 0.926 MATCH | MATCH | PARTIAL (techniques) |
| C0305 bezel ring vs C0289 with a sculpted relief | 0.834 MATCH | MATCH (techniques 1 of 2) | PARTIAL (run 10 fix) |

Synth judge column (`analysis/SYNTH_RESULTS.md`, workflow `synth`):

| run | judge pass | foil MATCH | piece type wrong |
|---|---|---|---|
| run 7 (before) | 259/320 | 31 | 28 (14 tension, 14 bangle) |
| run 9 | 318/320 | 2 (bezel + sculpted relief) | **0** |
| **run 10** (techniques veto) | **320/320** | **0** | **0** |

Every twin of the same design still MATCHes.

## 6. Bench-complex own pairs (Tripo quality, not ground truth)

| | A | B |
|---|---|---|
| MATCH | 10/12 | 8/12 |
| PARTIAL | 2 | 4 |

- **CB13:** PARTIAL in both rounds (legibility).
- **Flips between the rounds:** CB01, CB16, CB17 and CB18 changed verdict between the judges. These are the
  borderline Tripo outputs: softened panther heads, a pair with a missing omega clip.
- **The Tripo phase-0 set:** H1 and H6 MATCH. H2, H3 and H4 are PARTIAL with the extraneous-geometry flag, the same as
  rounds 3/3b. H7 is PARTIAL (§3). H5 is DIFFERENT.

## 7. Acceptance status

| criterion | status |
|---|---|
| **Task exit:** 0 false MATCH on hard negatives, including complex same-family pairs | ✅ 0/61 hard (29 training + 32 complex), and 0/29 cross, in both blind rounds |
| matched-pair margin reported | ✅ §0: +0.10 on one-piece work; −0.70 / −0.58 overall (the laid-flat glbr0013/0020) |
| #78: CB13 PARTIAL by rule; no other bench verdict changes without a reason | ✅ |
| #78: training calibration 0 wrong accepted and ≥ 28/29 matched MATCH | ⚠️ 0 wrong accepted; matched 27/29 (round 3 was 26/29, 3b 27/29); the 2 misses are laid flat |
| #78: complex ring families in `geometry_features` | ✅ CB01, CB05, CB09, CB21 (CB08 has no visible shank) |
| #96: 0 laid-flat negatives MATCH; geometry agreement before a vision MATCH; a test | ✅ |
| #96: the 3 laid-flat matched pairs MATCH | ❌ 1/3 here; ✅ 3/3 after PR #174 (builder-d, two fresh blind rounds: training matched pairs 29/29) |
| #78 item 2: the judge checks pavé seats on rings and sculpted pieces | ✅ §8: a measured floor check; 0/59 known-good models vetoed, 5/8 uncut Tripo pavé meshes DIFFERENT and 0/8 MATCH |
| #87: the synth judge column ✅ for `head.tension`, `piece.bangle` and every head block | ✅ runs 10 and 11 (merged with main): judge 320/320, every block 100 % |

**Still open:**
- **Laid-flat stone shapes.** Mixed stone shapes on laid-flat links are below what a 384 px point-splat close-up shows.
  Next: Blender close-ups of each part type (`engine/render.py`, #63), or a per-part seat-shape signal that replaces
  the judge's stone-layout score when the seats agree with the reading. That needs its own blind round.
- **Seat checks on rings and sculpted pavé:** closed by §8. This is a floor check, not seat-shape recognition.

**Synth run 11** (this branch merged with main, including the #110 builders): judge **320/320**; castability 318/320.
Run 10, on the branch before the merge, showed castability 282/320. That drop came from main's state at the time and
is gone on current main (#167, closed).

Reproduce:

```
blind_complex.py render  --data <d> --out <o>
blind_complex.py sheets  --data <d> --out <o>
blind_complex.py shuffle --out <o> --blind <dir> --mapping <sealed.json>
blind_complex.py record  --scores <lines.txt> --blind <dir> --mapping <sealed.json> [--name judgments_complex_B.json]
blind_complex.py join    --out <o> --mapping <sealed.json> [--name ...]
```

`<d>` follows `calibrate.py`, plus `bench/` (the 20 photos) and `bench_stl/` (the repaired STLs).

## 8. Pavé seats on rings and sculpted pieces (#78 item 2)

Point-splat sheets cannot show pavé seats. Before this section, a ring or sculpted piece whose pavé field had no
seats cut (an AI mesh of bumps, or a field the construction missed) could pass the vision judge, because the
seats were checked only at construction (`seats.py`, `surface_pave.py`). The judge now **measures** them.

**How it works:** `judge.pave_seat_layout`.
- **Height fields:**
  - A ring uses its outer radius, unwrapped around the bore (u = arc length, v = along the finger). The seam goes
    where the field is quietest.
  - Any other piece gets 12 fields: the ±PCA directions and the ±axes of the model's own frame. The model frame
    is needed because a bail tilts a bar pendant's PCA frame by 22° (synth C0004: 1 of 6 seats in the PCA
    fields, 5 in the model's +z).
- **Grid and detrend:** a 0.08 mm grid. The form is detrended with a 1 mm Gaussian, so a seat on a slope or a
  curved bar is still a closed pit.
- **Pits:**
  - Closed basins come from grayscale hole filling, and must be deeper than 0.2 mm.
  - They are split at their separate minima (h-maxima 0.12 mm, watershed).
  - A seat pit is 0.2–10 mm across (equivalent diameter), elongation ≤ 2.5 and solidity ≥ 0.6.
  - Count = the most seat pits in one field.
- **What is and is not a pit:** a seat cup or a through-hole is a closed pit. Beads, prongs and the plate between
  beads are not, because the plate drains to the field's edge.

**Verdict:** `judge.compare_pave_seats`. It is a **floor check** against the stones read in cut-seat settings
(`pave`, `channel`, `flush`), and only when at least 6 are read.
- **MATCH:** the measured seats reach the read count within the PLAN tolerance. More pits than stones is fine,
  because openwork, prong clusters, grids and texture also make pits.
- **DIFFERENT:** fewer than ⅓ of the read count. The ⅓ allows for readers who over-count large fields: pavedome
  was read as 160 stones against about 57 holes.
- **PARTIAL:** anything in between.

**Where it is used:**
- In `judge_design_match(pave_seats=…)`, a DIFFERENT caps a vision MATCH at PARTIAL, by the existing "a feature
  signal is DIFFERENT" rule. Without vision, the weakest signal decides.
- `verify.check_design_match` measures it on the delivered STL for one-piece work. Laid-flat pieces keep §3's
  check.

**Calibration** (`analysis/judge_calibration/pave_seats.py`, results in `pave_seats.json`): 138 models measured
once each, about 4 s per model on 4 cores, with 2 M surface samples. None of the data is holdout data.

| set | models | known answer | result |
|---|---|---|---|
| synth (plan.json, no defect) | 105: every pavé, halo and cluster case, plus 3 of each other mix | ground-truth DesignSpec | 53 have ≥ 6 seat-set stones: **53/53 MATCH**, e.g. signet pavé 99/99, 90/90, 110 vs 107; cylindrical 8/8, 32/32; channel 7/7, 9/9; bar rows 6/6; halo 18 → 18–29 |
| designer STLs (training-data-v1) | 21 | recorded blind readings (`readings_r2.json`); pair notes | 6 readings with ≥ 6 seat-set stones: rg154 16 vs 11 read, rg158 8 vs 6, rg168 13 vs 10, rg173 8 vs 7, ring008 21 vs 16 → MATCH; pavedome 69 vs 160 read (about 57 holes in the STL) → PARTIAL |
| Tripo, uncut (bench-complex-v1 repaired meshes) | 12 | image-to-3D makes pavé as bumps, never as cut seats | 8 read with pavé: **5 DIFFERENT** (CB01 8/140, CB02 0/160, CB03 0/24, CB09 41/126, CB21 2/200), 3 PARTIAL (CB05 7/12, CB16 43/90, CB17 40/120), **0 MATCH** |

- **Known-good models vetoed: 0/59.**
- **Smooth negatives:** the synth plain, engraved, signet, tension, bezel and prong models measure 0–4 pits.
  - Openwork, grids and prong clusters measure 6–43.
  - That is why the check never confirms pavé; it only catches missing seats.
- **Crossed:** each reading with ≥ 6 seat-set stones was run against every model whose truth has no seat-set stones
  (4,010 pairs): 2,448 DIFFERENT, 711 PARTIAL, 851 MATCH.
  - Every MATCH involves a pitted model (openwork, prong clusters, texture).
  - The vision rubric still decides those.

**Limits:**
- The 3 PARTIAL Tripo meshes have bump fields whose interstices close into pits (CB16, CB17) or few stones read
  (CB05).
- A missing field shows up as DIFFERENT only when it is most of the read stones.
- Seat shapes (princess vs round) on curved pieces are not classified.

Reproduce (data: `training_originals.zip`, `bench_repaired_stl.zip`; never the holdout):

```
uv run python analysis/judge_calibration/pave_seats.py measure --set synth
uv run python analysis/judge_calibration/pave_seats.py measure --set designer --data <training_originals dir>
uv run python analysis/judge_calibration/pave_seats.py measure --set tripo --data <bench_repaired_stl dir>
uv run python analysis/judge_calibration/pave_seats.py report
```

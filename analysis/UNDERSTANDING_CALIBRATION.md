# Phase 2 calibration: photo → DesignSpec → recommended dimensions

**Verdict: Phase 2 exit NOT met yet.** Piece type passes, but stone count and setting type fall short.

| PLAN Phase 2 exit | Target | Blind result on 29 training photos | Met? |
|---|---|---|---|
| Piece type | 100 % | **100 %** (29/29) | ✅ |
| Stone count within ±10 % (counts ≤ 20) | all | **80 %** (20/25) | ❌ |
| Setting type | ≥ 90 % | **78 %** (18/23 pieces with stones); 83 % (24/29) counting stoneless pieces | ❌ |

All five count misses and all five setting misses come from four reading mistakes (§4). These are now
written into the reading rubric as v2 (`engine/understand.py`, rule 11). v2 is **not calibrated** until a new
blind round scores it, because these photos are no longer blind to this reader.

The recommended dimensions match the designer STLs closely, but that agreement is **in-sample** (§3). The
proportion ratios were measured on these same files.

How to reproduce: `cd engine && uv run python ../analysis/understanding/calibrate.py`. This writes
`analysis/understanding/results.json`.

## 1. Protocol (blind)

1. **Read first.** A Claude session acted as the development vision provider (founder #35). It read the 29
   training photos and the 7 holdout photos from `training_originals.zip` and recorded one DesignSpec per photo
   in `analysis/understanding/readings.json`. The readings were committed and pushed (`ca5c562`) before
   anything else was opened: `analysis/pairs/*`, the designer STLs and `CONVENTIONS.md`.
   - **Disclosure.** The photo → pair file map came from `analysis/judge_calibration/calibrate.py`. That table
     also lists each pair's family and category, so the piece-type result is not fully blind. Every category is
     obvious from its photo anyway.
2. **Holdout photos.** H1–H7 were read the same way. `holdout_targets.zip` was never downloaded and no holdout
   STL was opened. Their readings wait for the Phase 3/4 blind tests.
3. **Truth extraction.** After that commit, three read-only sub-agents extracted structured truth from
   `analysis/pairs/*.json` and `GROUP_*.md`, quoting their evidence, into `analysis/understanding/truth.json`.
   These are the pair analysts' designer-STL measurements. The truth includes:
   - piece category
   - stone positions built in the STL
   - setting families
   - ID
   - shank bottom W×T
   - stone sizes, prong Ø, hole and bead sizes
4. **Scoring.** `calibrate.py` scores readings against truth.
   - **Stone count tolerance** follows `engine/judge.py compare_spec`: exact up to 5 stones, at least ±1 above 5,
     ±10 % up to 20, ±20 % above 20.
   - **Setting type** is correct when the set of setting families equals the truth's set.
   - **Dimensions.** `recommend.py` is run at each designer's own ID, and its numbers are compared with the STL
     measurements.

## 2. Understanding: per pair

✓ = correct, ✗ = miss. Counts are shown as read / truth.

| pair | piece | stones read / STL | ok | settings read → truth | ok |
|---|---|---|---|---|---|
| rg154 | ring ✓ | 12 / 14 | ✗ | pave, prong | ✓ |
| rg158 | ring ✓ | 6 / 6 | ✓ | pave | ✓ |
| rg168 | ring ✓ | 11 / 11 | ✓ | pave, prong → pave | ✗ |
| rg173 | ring ✓ | 8 / 8 | ✓ | bezel, prong | ✓ |
| rg180 | ring ✓ | 7 / 7 | ✓ | prong | ✓ |
| rg188 | ring ✓ | 7 / 7 | ✓ | prong | ✓ |
| rg190 | ring ✓ | 1 / 1 | ✓ | bezel | ✓ |
| rg193 | ring ✓ | 7 / 7 | ✓ | prong | ✓ |
| rg230 | ring ✓ | 1 / 1 | ✓ | bezel | ✓ |
| ring008 | ring ✓ | 16 / 0 | ✗ | pave → none | ✗ |
| ring021 | ring ✓ | 1 / 0 | ✗ | prong → none | ✗ |
| rg112 | ring ✓ | 0 / 0 | ✓ | none | ✓ |
| fivestone | ring ✓ | 5 / 5 | ✓ | prong → pave | ✗ |
| adcad323 | ring ✓ | 6 / 6 | ✓ | prong | ✓ |
| stark | ring ✓ | 0 / 0 | ✓ | none | ✓ |
| r46 | ring ✓ | 1 / 1 | ✓ | prong | ✓ |
| dragon | ring ✓ | 0 / 0 | ✓ | none | ✓ |
| mermaid | ring ✓ | 151 / ~100+ (unresolved) | – | pave, prong | ✓ |
| panther | ring ✓ | 6 / 5 | ✗ | pave → prong | ✗ |
| pavedome | ring ✓ | 200 / ~55–82 visible (unresolved) | – | pave | ✓ |
| scrollband | ring ✓ | 4 / 3 | ✗ | prong | ✓ |
| sunflower | ring ✓ | 0 / 0 | ✓ | none | ✓ |
| crossrod | pendant ✓ | 0 / 0 | ✓ | none | ✓ |
| earring122 | earring ✓ | 0 / 0 | ✓ | none | ✓ |
| glbr0013 | bracelet ✓ | 26 / 27 | ✓ (>20, ±20 %) | prong | ✓ |
| glbr0020 | bracelet ✓ | 15 / 15 | ✓ | prong | ✓ |
| glbr0031 | bracelet ✓ | 28 / 31 | ✓ (>20, ±20 %) | prong | ✓ |
| gpd0006 | pendant ✓ | 1 / 1 | ✓ | prong | ✓ |
| neck10010 | pendant ✓ | 1 / 1 | ✓ | bezel | ✓ |

**Large counts.** Mermaid and pavedome have no exact STL seat count in the pair files, so they are left out
of the count score. The pavedome reading of 200 is probably 2–3× too high: the file reports 55–82 detected
holes.

**Truth-label caveat.** Fivestone and panther are built the same way: one row of melee held by shared
beads/prong tips between neighbours. The extractors labelled them differently (fivestone "pave", panther
"prong"). Any consistent label for both gives the same 18/23, because one of the two readings is then wrong.
v2 fixes the definition: a bead-set row is pave.

## 3. Recommended dimensions vs the designer STLs

`recommend.py` was run on each blind reading at the designer's own ID (22 rings with a measured shank).

| quantity | n | result |
|---|---|---|
| Ring ID from the size | 22 | Every designer ID lies on the US scale (ID = 11.63 + 0.8128 × US). 17/22 are within ±0.05 mm of a quarter size; the worst is Stark 0.085 (labelled by metric ID 19.5) |
| Shank bottom width | 22 | median \|error\| **0.03 mm** (0.9 %); within 0.2 mm on 12/22 |
| Shank bottom thickness | 22 | median \|error\| **0.05 mm**; within 0.2 mm on 18/22 |
| Prong Ø, rule fed the true stone size | 17 | median \|error\| **0.03 mm** |
| Seat through-hole | 14 | rule 0.45 × stone; designer 0.31–0.55 (median 0.45). Rg168's 0.91 is the illusion centre's light hole |
| Pavé bead Ø | 5 | rule 0.5 × stone, clamped 0.43–0.65. Over by 0.05–0.10 on fivestone/pavedome/rg158; by 0.18 on mermaid (figurative beads are 0.35–0.45; `recommend` uses those when the piece is figurative) |
| Main stone size end to end (read size → snapped) | 20 | median relative error **17 %**; within 20 % on 11/20 |

**Read this honestly:**
- **The shank rules are in-sample.** The `band_width_by_archetype` ratios in `proportions.yaml` and the shank
  families come from these same designer files. They prove the rules are wired correctly, not that they
  generalise. Out-of-sample proof comes from the Phase 3/4 blind tests.
- **Archetype misses.**
  - ring008 was read as a cocktail with a medium shank and got a classic 3.2 W shank; the designer used a
    1.0 × 1.1 wire.
  - rg154 (1.43 vs 1.20) and rg180 (1.60 vs 1.28) were given the stock widths, not their own.
  - Dragon's 2.44 thickness is above the wide family's 1.4–1.75.
  - Sunflower's lattice band is 1.06 thick, not the 1.4 sizing segment. Its shank is openwork all the way
    round, the case CONVENTIONS §2 notes as "absent in 1.stl".
- **Prong Ø was changed on this evidence.** The first rule over-sized large stones (0.15 × stone) and
  under-sized 5 mm princess corners (0.85). It is now:
  - stones over 8 mm: max(1.2, 0.13 × width) (r46 1.47 vs 1.50; mermaid 1.3 vs 1.0–1.4)
  - cornered stones of 5 mm and up: 1.07 (glbr0031 and gpd0006 exact)

  Both are cited to CONVENTIONS §3 and to the bench_setting note. Fancy stones are measured by width.
- **Remaining prong outliers.**
  - Panther: the "prong" in its truth is a 1.33 shared bead, not a claw.
  - glbr0013 round 4 mm: 0.84 vs 0.70.
- **Stone sizes from the photo are the weak link.**
  - Small stones are read 0.2–0.5 mm off. Rg188/rg190/rg193 were read 25–33 % small; rg154/rg158/fivestone
    18–40 % large.
  - Adcad323's east-west emeralds were read along their length (4.9 vs 2.6 across).
  - Snapping to calibrated sizes cannot fix a wrong read. The end-to-end 17 % median error is why the
    recommendation step should, in Phase 3, take stone sizes from the AI mesh's seats where it can, not from
    the photo ratio alone.

## 4. The four reading mistakes (now rubric v2, rule 11)

1. **Counting visible stones instead of seats.**
   - rg154: 12 vs 14. The designer filled the pave arc under the leaves.
   - Scrollband: 4 vs 3. Assumed one per quadrant; the seats are 120° apart.
   - Panther: 6 vs 5, a plain miscount.
2. **A decorative pin lattice read as pave seats (ring008).** The dark circles in the render are the gaps
   between solid pins, not bores.
3. **A stoneless claw crown read as a solitaire (ring021).** Its inner posts would block a pavilion; the pair
   file judges it decorative or unfinished. v2 asks for a visible seat ledge or bearing before counting a stone.
4. **Setting family boundaries.**
   - A bead-set row (fivestone) was read as prong.
   - An illusion centre (rg168) was read as prong.
   - v2 defines both as pave.

No re-scored number is claimed for v2. These photos are no longer blind to this reader, and the panther
miscount would survive any rule. Only a fresh blind round with rubric v2 can show whether it reaches the exit,
for example the 20-photo `bench-complex-v1` set once it has designer truth, or the next training batch.

## 5. What was built

- **`engine/design_spec.py`.** A typed DesignSpec covering:
  - piece and view
  - styles, motifs and techniques
  - stone groups (role, shape, count, size_rel, arrangement, setting family, prongs)
  - shank, head and gallery
  - symmetry, openwork, metal, findings and brand markers
  - concept/variable fields derived from `variation_grammar.yaml`

  Every id is validated against `design_vocabulary/`. `json_schema()` gives the structured-output schema.
- **`engine/understand.py`.**
  - `RecordedProvider` (development; replays `readings.json`).
  - `AnthropicProvider` (launch only; the rubric plus the JSON schema; no key is used now).
  - `READING_RUBRIC` v2.
- **`engine/recommend.py`.** It fills:
  - ring ID, karat, colour and density
  - stone sizes snapped to calibrated sizes (melee steps, diamond carat weights, coloured L×W table)
  - shank family and W×T (bottom and top)
  - head width and height, gallery
  - per-group setting parameters: prong Ø/count/height, cup, hole, beads/plate/pitch, collet OD/walls,
    channel bar
  - halo OD, coverage, eternity count
  - findings, bracelet length and links, gauges and floors
  - soft 21k/22k scaling through `engine/karat.py`

  Every value is a `Value(value, unit, rule, source)`. `shank_kwargs()` feeds `shank.make_shank` (tested: it
  builds a watertight shank at ID ±0.05). `settings()` names the `seats.py` builder per group.
- **Self-checks.** `engine/test_design_spec.py` and `engine/test_recommend.py`.

## 6. Next

1. Run rubric v2 blind on new photos with designer truth and score it here. Phase 2 exit is met only then.
2. Phase 3: take stone sizes from detected seats on the AI mesh when available, and use the photo ratio only as
   a fallback.
3. Widen the shank archetypes with out-of-sample files: a thin wire under a cocktail-style head (ring008), a
   heavy figurative signet (dragon 2.4 T), and an all-openwork band (sunflower).

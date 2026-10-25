# Phase 2 calibration: photo → DesignSpec → recommended dimensions

**Verdict (round v5, §12): the PLAN Phase 2 exit is met on a fresh blind set of 24 synthetic pieces.** Piece
type 24/24, stone count within ±10 % 18/18, setting type 23/23. Round v4 (§11) had missed stone count, 13/16;
rubric v5 fixed the cause, short bead-set rows derived from the plate instead of counted (§11.3). Both rounds were
scored on synthetic pieces, not on customer photos (caveats in §11.4, which apply to v5 too). Counts of large
pavé fields (above 20) are outside the exit tolerance and still overshoot (§12.3). The two-reader rounds on the 29
training photos are kept below, unchanged.

| PLAN Phase 2 exit | Target | Reader 1, blind (29 training photos) | Reader 2, blind and independent | Met? |
|---|---|---|---|---|
| Piece type | 100 % | **100 %** (29/29) | **100 %** (29/29) | ✅ |
| Stone count within ±10 % (counts ≤ 20) | all | **80 %** (20/25) | **84 %** (21/25) | ❌ |
| Setting type | ≥ 90 % | **78 %** (18/23 pieces with stones) | **70 %** (16/23) | ❌ |

- **Reader 1** is `analysis/understanding/readings.json` (commit `ca5c562`).
- **Reader 2** is `analysis/understanding/readings_r2.json`: a second session that never saw reader 1's readings,
  the pair files or the truth. It was committed in `f2862eb` before `truth.json` existed. Reader 2 also read the
  21 complex photos (§6) and, under rubric v2, the 7 holdout photos (§7).
- **Shared misses.** Reader 1 misses on 7 pairs and reader 2 on 8. Seven of those pairs are the same:
  - rg154, ring008, ring021, scrollband: counts
  - fivestone, rg168, panther: setting boundaries

  The two readers agree with each other on the setting set for 27/29 photos and on the count for 26/29. A
  two-reader vote therefore cannot reach the exit. Only clearer rules can (§4).
- **In-sample ceiling of v2.** If the v2 rules are applied to these same 29 photos:
  - Setting type becomes 22/23. Panther stays wrong because its truth label is "prong" for shared beads; see the
    truth-label caveat in §2.
  - Count becomes 24/25. Reader 1's plain panther miscount stays wrong.

  This ceiling is NOT a score: these photos taught the rules.

The recommended dimensions match the designer STLs closely, but that agreement is **in-sample** (§3). The
proportion ratios were measured on these same files.

How to reproduce: `cd engine && uv run python ../analysis/understanding/calibrate.py`. This scores both readers,
the dimensions and the complex-set agreement, and writes `analysis/understanding/results.json`.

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
3b. **Reader 2 and a second truth extraction** (session p2-finish, issue #71).
   - **Reading.** Reader 2 read the same 29 photos plus the 21 complex photos from the release ZIPs. It opened
     none of these first:
     - reader 1's readings (only rg154's record was seen, as a format sample)
     - the pair files
     - `CONVENTIONS.md`
     - the bench designer readings

     The readings were committed in `f2862eb`. The builder script is `analysis/understanding/build_readings_r2.py`.
   - **Truth cross-check.** Three more extraction agents, which never saw any reading, re-extracted the truth
     from the pair files on their own. They agree with `truth.json` on piece, stone count, setting families, ID
     and shank W for all 29 pairs, with two exceptions:
     - **ring021.** Stone count 1 (a claw head built for one stone) vs 0 (decorative crown). `truth.json` keeps 0,
       following the pair file's judgement. With 1, both readers would gain one count and one setting.
     - **scrollband.** Bottom thickness 1.0 (field wall) vs 1.4 (rims).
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

## 6. Complex photos (`bench-complex-v1`, mermaid level and harder, ledger #48)

Reader 2 read all 21 photos of `bench_complex_v1.zip` blind (`readings_r2.json`, split `bench-complex-v1`). There
is no designer STL for them, so they cannot be scored against truth. Instead the reading is compared with the
benchmark's own designer reading (`analysis/bench_complex/readings.json`, 20 photos; CB20 has none), which
reader 2 did not open first.

| agreement, reader 2 vs the bench designer reading (n = 20) | % |
|---|---|
| piece category | **100** |
| exact taxonomy type | 85 |
| has stones / no stones | **100** |
| setting families identical | 70 |
| setting families overlap (at least the main family matches) | **100** |
| stone count within ±20 % (±1 up to 5) | 80 |
| brand flagged / not flagged | 85 |

**What this shows for complex designs:**
- **Structure transfers.** Both readings agree on what the piece is, whether it has stones and its main setting
  family on all 20 photos. That holds for pavé panthers, serpents, the lotus, the enamelled tiger and skull, and
  the signets.
- **Setting sets differ on small secondary groups only.**
  - Rubover eyes: bezel vs pavé.
  - Rose-cut halos: bezel vs pavé.
  - Collet drops: bezel vs prong.
  - Kite stones: flush vs bezel.

  These are the eyes and inlays of gap #3 in `COMPLEX_BENCHMARK.md` (#69). Their construction is the same small
  seat either way.
- **Large pavé counts are estimates.** CB02, CB06, CB09, CB21 and CB23 differ by 25–60 % (e.g. CB09 207 vs 127).
  No reader can count 100–400 melee from one photo. Recommend therefore lays pavé by pitch over the surface (rule
  R1: stone + 0.05), not by the read count. The read count only sizes the quote.
- **Brand flags.** The 3 misses are reader 2 not naming David Webb (CB04, CB05) or Lydia Courteille (CB06).
  The iconic houses (Cartier, Bulgari, Boucheron, Van Cleef, Buccellati, Tiffany) were all flagged. This is
  flag-only (founder #20); it never blocks a design.

## 7. Rubric v2 out of sample: holdout photos H1–H7

The rubric v2 rules were written first (`engine/understand.py` rule 11 and this session's equivalent R1–R5).
Reader 2 then read the 7 holdout photos, before looking at any holdout fact. `holdout_targets.zip` was never
downloaded. The readings were committed in `3e39d0d` (pushed with `b995608`) and their photo sha256 equal reader
1's.

| | H1 | H2 | H3 | H4 | H5 | H6 | H7 |
|---|---|---|---|---|---|---|---|
| reader 1 (v1): type | ring.halo | ring.cluster | ring.fashion.motif | bracelet.station | pendant.drop | ring.solitaire.accented | earring.drop |
| reader 2 (v2): type | ring.halo | ring.cluster | ring.bypass | bracelet.station | necklace.lariat | ring.solitaire.accented | earring.drop |
| stones v1 / v2 | 33 / 45 | 8 / 8 | 22 / 24 | 51 / 45 | 42 / 34 | 21 / 23 | 0 / 0 |
| settings (v1 = v2) | bezel, pavé | prong | pavé | pavé, prong | pavé | pavé, prong | none |

**Published holdout facts.** The only ones are the revealed descriptions in `PHASE3_RESULTS.md` and
`PHASE4_RESULTS.md`:
- H1: halo, round bezel centre, pavé band
- H3: pavé loops
- H4: three halo stations
- H6: princess 4-claw, pavé shank

The v2 readings agree with every one of them. On piece type the readers differ only on H5: v1 read a pendant on a
chain, v2 a designed Y-necklace. `BLIND_HOLDOUT.md` calls it a "butterfly Y-necklace", which v2 matches.

**Not yet scored.** The holdout stone counts and setting families have never been published from the sealed STLs,
so v2 has **no out-of-sample count or setting score yet**. Producing one needs the sealed-target `score` stage (an
Actions run that opens the targets, counts seats and writes only the scores). That is the next step for the
Phase 2 exit. This session did not open the targets, as instructed.

## 8. Gold, karat and stone type in the recommendation

- **Gold only** (founder #38/#40/#42).
  - The alloy row and density come from `knowledge/expert/gold_production/engine_defaults.yaml` `metals:`
    (18k Y 15.5, 18k R 15.18, 18k W(Pd) 16.0, 21k 17.06, 22k 17.8, 14k 13.07–14.5).
  - 21k and 22k have yellow rows only, so a rose or white read falls back to yellow, with the reason recorded.
- **Karat minimums.** At 21k/22k, these parts become max(designer value, karat minimum, value × multiplier) via
  `engine/karat.py scale_part`:
  - shank thickness
  - prong Ø
  - pavé beads
  - bezel walls
  - jump-ring wire

  18k and 14k keep the designer value. Filigree, pavé plates and decoration are never scaled. Tension in 21k/22k
  and micro-pavé under 1.0 mm in 22k become warnings.
- **Stone type** (founder #43). `recommend(..., stone_type=...)` applies `engine/stone_policy.py
  construction_rules` to every stone group. It records, each citing `knowledge/expert/stone_types/rules.csv` row
  ids:
  - cast in place vs setter-set
  - the seat mode and fit
  - thicker prongs or bezel walls for fragile stones or soft karats
  - extra prongs
  - forced setting changes (opal prongs → bezel)

  Tested in `engine/test_recommend.py`. `engine/job.py` still offers the options with `stone_policy.options_for`;
  the chosen type is then passed to `recommend`.

## 9. Next

1. Score the v2 holdout readings (§7) with the sealed-target `score` stage, or run v2 blind on new photos with
   designer truth. The Phase 2 exit is met only then.
2. Phase 3: take stone sizes from detected seats on the AI mesh when available, and use the photo ratio only as
   a fallback.
3. Widen the shank archetypes with out-of-sample files: a thin wire under a cocktail-style head (ring008), a
   heavy figurative signet (dragon 2.4 T), and an all-openwork band (sunflower).

## 10. Pavé counts measured, not counted (#91, rubric v3)

The first synthetic readings (PR #61, `analysis/synth/readings.json`) missed **every** pavé field count, by
−33 % to +54 %; §6 found the same on the complex photos (CB09 207 vs 127). Counting 20–400 melee from a photo does
not work. A reader can instead measure two things reliably: the field's extent and the melee size.

**Rubric v3, rule 12** (`engine/understand.py`): the reader gives `field_rel`, the extent of the field edge to edge
of its outermost stones in `size_ref` units (`[along]` for a row, `[along, across]` for a field, plus an optional
fill fraction for a non-rectangular outline). `engine/stone_count.py` then derives the count from the pitch rule
`seats.pave_field` builds with (stone + 0.05, hex packing), and `understand.parse_spec` replaces the eye count and
says so in `notes`. Readings without `field_rel` (all recorded ones so far) are unchanged.

**Check on the 4 failed synthetic cases** (`uv run python analysis/understanding/pave_counts.py`). The true field is
laid with `seats.py`'s own layout; "exact" measures it edge to edge; "±5 %" is the worst of the four sign
combinations of a 5 % error on each extent; "reader's size" keeps exact extents but uses the melee size the
recorded reading gave.

| case | true | eye | eye err | exact | ±5 % extents (worst) | reader's melee size |
|---|---|---|---|---|---|---|
| C0015 cyl 19.5×2.7 mm, 1.4 mm | 26 | 40 | +54% | 26 (+0%) ✓ | 24 (-8%) ✓ | 28 (+8%) ✓ |
| C0076 flat 10.2×7.4 mm, 1.15 mm | 56 | 80 | +43% | 56 (+0%) ✓ | 56 (+0%) ✓ | — |
| C0120 flat 11.0×8.3 mm, 1.0 mm | 90 | 60 | -33% | 90 (+0%) ✓ | 81 (-10%) ✓ | 90 (+0%) ✓ |
| C0162 cyl 10.1×3.6 mm, 1.3 mm | 21 | 30 | +43% | 21 (+0%) ✓ | 21 (+0%) ✓ | 36 (+71%) ✗ |

- Measured extents give the count within ±10 % in 4 of 4 cases, against 0 of 4 by eye.
- **The remaining error is the melee size.** C0162's reading gave 0.07 × ID where the truth is 0.092, a 24 % size
  error, and the count goes with the inverse square of the pitch. Rule 12 therefore asks for the melee size
  carefully; melee snap to the calibrated sizes in `recommend.py` afterwards.
- `engine/test_stone_count.py` checks that measuring a built field and deriving gives back exactly the built count
  (96 fields), and that a 5 % misread of either extent stays within the tolerance on fields of 20+ stones.
- **Halos stay counted.** `stone_count.halo_count` gives the ring `seats.halo_head` would lay, but on the recorded
  training readings it would have turned rg168's correct 10 into 9 and H4's 42 (three halo stations) into 15.

**Caveat.** These are the extents of known synthetic fields, not new blind readings. The rule is calibrated only
when a fresh blind reading with `field_rel` is scored. Once PR #61 merges, add those readings to
`analysis/synth/readings.json` (at least 3 per pavé block) and score them with
`uv run python engine/synth.py rescore-understand`.

## 11. Round v4: rubric v4 scored blind on 24 fresh pieces (#98)

### 11.1 Protocol

1. **Rule first.** Rubric v4 rule 13 decides the setting family by what holds the girdle, checked in a fixed
   order: bezel → flush → channel/bar → tension → pave → prong. A height tie-break settles pave vs prong. The rule
   was committed before any case existed (`engine/understand.py`, first commit of PR #111).
2. **Fresh pieces.** `analysis/understanding/blind_v4.py prepare --n 24 --seed 98`:
   - draws 24 synthetic pieces from `engine/synth.py` with new seeds (none in `analysis/synth/plan.json`)
   - stratifies them over the stone-bearing blocks, then shuffles them
   - renders 3 preview views of each (three-quarter, front, top)
   - writes the case list only to a sealed file and prints only the ids
3. **Reading.** This session read the 24 PNGs and committed `readings_v4.json` (`dacde1b`). Only then was the
   sealed list opened.
4. **Scoring.** `blind_v4.py score` rebuilds each case from its seed. The truth is the generator's own
   DesignSpec: exact piece, stone count and setting family per group. The reading is scored the way the engine
   uses it, through `understand.parse_spec`, so pavé counts are derived from `field_rel` (rule 12). Tolerances
   are those of §1.4. The sealed list is committed as `blind_v4_cases.json`; per-case rows are in
   `results_v4.json`.

### 11.2 Result

| PLAN Phase 2 exit | Target | Round v4, blind (24 fresh pieces) | Met? |
|---|---|---|---|
| Piece type | 100 % | **100 %** (24/24) | ✅ |
| Stone count within ±10 % (counts ≤ 20) | all | **81 %** (13/16) | ❌ |
| Setting type | ≥ 90 % | **100 %** (23/23 pieces with stones) | ✅ |

**What the set contained:**
- tension ×3
- bead-set bar rows ×4
- 1+6 claw clusters ×4, one of them with pavé shoulders
- halos ×4, three of them with pavé shoulders
- prong solitaires ×2
- bezel ×2: a solitaire, and a pendant over a lattice
- channel ×1
- pavé signet ×1
- pavé bangles ×2
- a plain signet with no stones ×1

Exact taxonomy type was right on 18/24. The misses:
- **Bar heads, 4 cases.** Read as ring.band; the truth is ring.five_stone.
- **Organic ornament under a solitaire, 2 cases.** Read as ring.solitaire; the truth is ring.figurative.

### 11.3 The misses, with causes

| Case | Stones (scored / truth) | Eye count | Cause |
|---|---|---|---|
| V11 bar row | 6 / 5 | **5 ✓** | Rule 12 derived the count from `field_rel`. The reader measured the plate (margin included), not edge to edge of the outer stones, which gives +1 stone. The eye count was right. |
| V19 bar row | 5 / 4 | **4 ✓** | Same as V11. |
| V04 bar row | 4 / 3 | 4 ✗ | The stones are hidden between the beads; the reader counted beads minus one. |

Two of the three count misses were therefore **created by rule 12 on short rows**, where every stone is visible
and the eye count was correct.

**Proposed rule 12 fix for the next round** (not applied here; it would be tuned on this set): keep the eye count
for a single row of up to 20 stones the reader can see one by one, and derive the count only for 2-D fields.
Applied as rubric v5 and scored blind in §12. Re-scored under v5, this set gives 15/16 (V04 stays wrong); that is
in-sample and not a score.

**Large pavé fields (above 20, not part of the exit tolerance).** Derived counts overshoot badly: V24 187 vs 49,
V13 191 vs 110, V20 138 vs 76. On these fields the eye counts were closer: 79, 127 and 80. Arc lengths read too
long on curved shoulders, and melee read too small, explain it. This belongs to #91 and is reported there, not
fixed here.

### 11.4 Caveats (read before quoting the numbers)

- **Synthetic, not photographs.**
  - The pieces are the engine's own building blocks, rendered by the preview renderer: point-based, with stones
    in the metal colour.
  - The cues are clean: there are no reflections, watermarks, wear or occlusion.
  - The set has no flush, invisible or bezel-halo pieces.
  - A customer-photo score still needs either the sealed holdout `score` stage, which must count seats and
    classify settings from the sealed STLs inside its workflow, or a new training batch with designer STLs.
- **The reader knew the generator's labels.** Before the round it had read `synth.ground_truth_spec`, so it knew
  that synth calls a halo's melee prong and a bar head's row pave. It never saw a case's blocks, seed or
  parameters.
  - The four halos were the reader's one hesitation (notes in `readings_v4.json`: "prong vs beaded halo
    ambiguous").
  - Counting all four as wrong gives the lower bound: setting type 19/23 = **83 %**.
  - The exit on customer photos is therefore not proven by this round alone. What is proven is that rule 13
    separates tension, channel, bezel, bead-set rows, claw clusters and claw solitaires without error on
    unseen pieces.
- **One reader.** The two-reader agreement of §1 is not repeated here.

### 11.5 Stone sizes from the AI mesh's seats (§9 step 2)

`recommend.recommend(..., seat_mm={group index: width})` now takes a seat width measured on the AI mesh. It
replaces the photo size of that group, with the photo size kept in `how`.
- A measurement outside 0.5–2× the photo size is treated as a wrong seat (a merged pair, a bead ring). The
  photo size stays and a warning is recorded.
- With no photo size, the seat is used directly.
- Tested in `engine/test_recommend.py` (`test_measured_seat_beats_photo_ratio`).

The seat **detector** on a Tripo mesh, which supplies those widths, is a separate follow-up.

## 12. Round v5: rubric v5 scored blind on 24 fresh pieces (#98)

### 12.1 What changed (rubric v5, rule 12)

A single row of up to 20 stones keeps the reader's eye count (`stone_count.ROW_EYE_MAX`,
`stone_count.eye_counted`). The count derived from `field_rel` is only a cross-check, written to `notes`
("Eye counts kept: …"). Longer rows and 2-D fields are still derived. The rubric text also says how to count such a
row: count the stone tables, not the beads or bars (a row with a bead at each end has one bead more than stones),
and measure `field_rel` edge to edge of the outer stones, not of the plate. Committed in PR #172 before any v5
case existed.

### 12.2 Protocol and result

The protocol is §11.1 with `--round 5`:
- `blind_v4.py prepare --round 5 --n 24 --seed 598`, with seeds of round v4 excluded and case ids `W01 … W24`.
- This session read the 24 PNGs (and enlarged crops of them) and committed `readings_v5.json` (`ef89a67`).
  Only then was the sealed list opened and scored.
- Scoring: `blind_v4.py score --round 5`, which writes `results_v5.json` and `blind_v5_cases.json`.

| PLAN Phase 2 exit | Target | Round v5, blind (24 fresh pieces) | Met? |
|---|---|---|---|
| Piece type | 100 % | **100 %** (24/24) | ✅ |
| Stone count within ±10 % (counts ≤ 20) | all | **100 %** (18/18) | ✅ |
| Setting type | ≥ 90 % | **100 %** (23/23 pieces with stones) | ✅ |

**What the set contained:**
- bead-set bar rows ×3 (3, 5 and 7 stones)
- a bead-set row on the band ×1 (12 stones)
- channel rows ×3
- claw halos ×4 (three rings, one pendant)
- claw clusters ×4: two 1+5 without shoulders, and a 1+5 and a 1+6 with pavé shoulders
- prong solitaires ×3
- bezel ×3: two solitaires (one with pavé shoulders) and a pendant over a lattice
- tension ×1
- a pavé field on a band ×1
- a pavé pendant plate ×1
- an engraved signet with no stones ×1

**The rule change was what decided it.** Under the v4 rule the four short rows derive one stone too many each
(W01 8/7, W07 13/12, W16 4/3, W19 6/5). Two of them, of 3 and 5 stones, have zero tolerance, so v4 would have
scored 16/18 (89 %). Every row's eye count was exact.

**Halo counts were within tolerance but not exact:** W02 21/20, W10 19/18, W18 21/19. The reader counted claw
tips and added the centre.

**Exact taxonomy type was right on 17/24.**
- Bar heads ×3: read as ring.band; the truth is ring.five_stone. This is the same as v4.
- Channel rows ×3: read as ring.band; the truth is ring.eternity.half.
- The pavé pendant plate and the claw-halo pendant: read as geometric and medallion, the truth the other way
  round.

None of these is scored by the exit (category is).

### 12.3 Large pavé fields still overshoot (outside the exit, follow-up)

Fields above 20 stones are not in the exit tolerance, but the construction lays exactly the count the
understanding reports, so the error matters later.

| case | truth | derived (rule 12) | eye |
|---|---|---|---|
| W04 cluster + pavé shoulders | 145 | 227 (+57 %) | 167 (+15 %) |
| W09 bezel + pavé shoulders | 53 | 153 (+189 %) | 91 (+72 %) |
| W14 pavé pendant plate | 80 | 224 (+180 %) | 130 (+63 %) |
| W17 cluster + pavé shoulders | 32 | 150 (+369 %) | 106 (+231 %) |
| W24 pavé field on a band | 32 | 36 (+13 %) | 32 (exact) |

- The flat field seen square-on (W24) derives within 13 %.
- Every curved shoulder and the plate overshoot by 1.6–4.7×, worse than the eye count.
- Round v4 showed the same (V24, V13, V20).
- The likely causes are those of §11.3. The arc length is read too long on shoulders seen at an angle, and
  `field_count` treats a bead-set shoulder (beads and stones alternating along rails) as a dense hex field.
- This is filed as a follow-up. It is not fixed here, because the fix would be tuned on this set.

### 12.4 Caveats

§11.4 applies unchanged: synthetic pieces, a preview renderer, one reader, and a reader who knows the generator's
label conventions. That reader had also seen round v4's cases and truth. The exit is met on the engine's own
building blocks. A customer-photo score still needs the sealed holdout `score` stage, or a new training batch with
designer STLs.

## 13. Large pavé fields: counted grid, rubric v6 (#173)

### 13.1 Root cause: the reading, not the model

`analysis/understanding/pave_errors.py` rebuilds every large-field miss of rounds v4/v5 from its sealed seed. It
lays the true field with `seats.py`'s own layout and derives the count four ways. Counts are per field; a ring with
pavé shoulders has two identical fields.

| case | layout | melee true / read (mm) | true grid | true | exact extents + size | read extents only | read size only | as scored |
|---|---|---|---|---|---|---|---|---|
| V24 | rail | 1.40 / 0.87 | 1 × 15 | 15 | 15 | 34 | 46 | 84 |
| V13 | hex | 1.50 / 1.04 | 3 × 17 | 51 | 51 | 48 | 96 | 92 |
| V20 | hex | 1.15 / 1.00 | 4 × 19 | 76 | 76 | 100 | 110 | 138 |
| W04 | hex | 1.30 / 0.95 | 4 × 17 | 68 | 68 | 64 | 115 | 110 |
| W09 | hex | 1.40 / 0.95 | 2 × 13 | 26 | 26 | 39 | 57 | 76 |
| W14 | hex | 1.00 / 1.00 | 10 × 8 | 80 | 80 | 224 | 80 | 224 |
| W17 | rail | 1.50 / 0.87 | 1 × 13 | 13 | 13 | 28 | 44 | 72 |
| W24 | hex | 1.10 / 1.21 | 4 × 8 | 32 | 32 | 50 | 28 | 36 |

- **The pitch model (`field_count`) is exact:** true extents and the true melee size give the true count in 8 of 8
  cases. Cause 2 of the issue, a wrong field model, is ruled out.
- **The melee size was read 25–45 % small against the field** (cause 3). The count goes with 1/d², so this alone
  overshoots 1.7–3.4×.
- **Single bead-set shoulder rows were read as 2-row fields** (V24, W17): the reader's "across" took in the bead
  pairs.
- **W14's scale reference was inconsistent with its own size estimate:** 0.9 × 16.7 mm on an 11 mm plate.
- The arc length (cause 1) was close on hex shoulders (within ±5 %) but long on the rails.

### 13.2 The fix: rubric v6, rule 12 grid

A reader cannot measure a melee size to 10 % from a photo. It can count small integers.

- **What the reader gives:** `rows` (stone rows across the field, 1–12) and `per_row` (stones in ONE full row,
  counted table by table, or over a marked part and scaled).
- **What the engine derives:** the count is rows × per_row × fill (`stone_count.counted`), because `seats._hex_layout`
  lays every row with the same count.
- **Cross-checks:**
  - `field_rel` and `size_rel` are still asked for. When the two counts disagree by more than 20 %, `notes` says so.
  - The counted row also implies the melee size (`stone_count.implied_stone_mm`, exact on every built field). A
    misread size is noted, so the size error that caused the overshoot is visible in the spec.
- **Unchanged:** groups without a grid keep the v5 behaviour, so every recorded reading parses as before.

### 13.3 Round v6, blind, pavé-only

**Protocol:**
- Cases: `blind_v4.py prepare --round 6 --n 16 --seed 6601`. Only pieces with a pavé field are drawn, stratified over
  piece × head × pavé. Ids are X01…X16, and seeds of v4/v5 are excluded.
- Reading: this session read the 16 PNGs plus enlarged crops into `readings_v6.json` and committed it (`fc00f41`)
  before the sealed list was opened.
- Scoring: `score --round 6` writes `results_v6.json` and `blind_v6_cases.json`.
- A first draw with seed 6173 was discarded unread, because a dry run of the draw printed its blocks.

**How the grid was counted in these preview renders:**
- Stones render in the metal colour, so the beads are the clearest cue.
- Stone rows = bead rows − 1, and stones per row = beads per row − 1.
- On shoulders, bead bumps in the front-view profile sit half a pitch apart.

| | Target | Round v6 (16 fresh pieces) |
|---|---|---|
| **Fields above 20 within ±20 %** | ≥ 80 % | **100 % (15/15)**; 12 of 16 pieces exact |
| Same readings under the v5 rule (grid stripped) | — | 67 % (10/15): X04 +41 %, X06 +47 %, X08 +31 %, X15 +49 %, X16 +41 % |
| Piece type | 100 % | 100 % (16/16) |
| Counts ≤ 20 within ±10 % | all | 1/1 |
| Setting type | ≥ 90 % | 100 % (16/16) |

**What the set contained:**
- pavé shoulders under halos, clusters, claw and bezel solitaires: 9 pieces, with 1–5 rows of 9–18 stones
- pavé signet tables: 2
- pavé pendant plates: 3, with 7 × 7 up to 12 × 12 stones
- pavé bangle panels: 2
- a pavé band: 1

**The misses within tolerance:**
- X04: 188 vs 218. 5 rows were counted where there are probably 6, and the field runs almost to the bottom of the
  band.
- X06: 72 vs 75. X15: 48 vs 51.
- X14: 56 vs 52.

All four come from counting a long row one stone short or long, or rows ±1. These errors are linear, not quadratic.

### 13.4 Caveats

- §11.4 applies: synthetic pieces, a preview renderer, one reader.
- **The reader knew more than in earlier rounds.** It wrote the v6 rule and had seen the true grids of the 8
  rebuilt v4/v5 cases. It never saw a v6 case's blocks, seed or parameters.
- **The `field_rel` and `size_rel` cross-check values in v6 are rough,** so the v5-rule comparison row is indicative
  only.
- **Counting relies on clean renders.** Bead rows read cleanly on these renders. On customer photos, reflections
  and wear will make rows harder to count, which is still to be proven on real photos.

## 14. Reading confidence: re-read before any Tripo spend (#337, rubric v7)

**Rule.** A DesignSpec now has a confidence for each field:
- `field_confidence.piece` and `field_confidence.metal`;
- `confidence` on each stone group, covering its role, count, shape and setting.

A field with no value of its own falls back to the reading's overall `confidence`, so the older readings keep
working.

The job step `reading_check` (`understand.check_reading`) runs right after `understand` and before
`image_to_3d`. A reading whose weakest field is below `READ_CONFIDENCE_MIN` = **0.6** is read again:
1. the primary photo with the customer's extra views (skipped when there are none);
2. then a multiview reading: the primary photo with generated views of the hidden sides.

The first re-read that clears 0.6 becomes the job's reading. The `understand` step's report then holds the new
`spec`, with the first reading kept as `first_spec`. If no re-read clears it, the job ends `escalated` with
`escalation.reason = 'reading'` and spends 0 credits; `retry.guarded_job` stops on it, as in #335. The check
never asks the customer for a photo, because only the photo gate may say the photo's quality is the cause.

**Calibration** (`analysis/understanding/confidence_calibration.py` → `confidence_calibration.json`). Known
answers only. A reading counts as wrong when its piece, count or setting misses the truth.

| set | readings | wrong | flagged < 0.6 | of them wrong | wrong, not flagged |
|---|---|---|---|---|---|
| 29 training pairs × 2 blind readers, vs the designer truth | 58 | 15 (26 %) | 3 | 2 (ring008 × 2) | 13 |
| complex bench, reader 2, vs the designer reading | 20 | 8 (40 %) | 8 | 6 | 2 |

- Below 0.6, 8 of the 11 flagged readings were wrong (73 %), against 26–40 % overall.
- At 0.65 every complex miss is flagged, but so are 4 right readings (8/12). On the training pairs it adds only
  1 hit for 3 false alarms.
- 0.6 keeps every reading the launch gate replays accepted: `bench_complex/readings.json` and the job readings
  are all ≥ 0.6. Mermaid, at 0.6, delivers (#270).
- **What the threshold cannot do:** most wrong readings on the training pairs (13 of 15) were made at 0.6 or above.
  So a confident reading is not proof of a right one. The per-field values (rubric v7) are meant to sharpen
  this, but they have not yet been scored blind. The next blind round must give them and be scored here.

**Self-check:** `engine/test_reading_check.py`.
- A low reading is accepted on the views re-read or the multiview re-read, or it escalates.
- A provider that cannot re-read escalates.
- In the job, Tripo is never called on an unaccepted reading. An accepted re-read reaches `image_to_3d` as the
  job's spec.

**Not done yet:**
- In the job, the multiview views must be passed in (`run_job(multiview_views=…)`). Generating them from Tripo
  `image-to-multiview` (10 credits) when none are cached is the next step.
- Part 2 of #337 (stones Tripo baked into the metal) is done in `engine/baked_stones.py`; see §15.

## 15. Stones Tripo baked into the metal (#337 part 2)

**Cause on W2** (release demo-web-inputs, cached GLB, 0 credits). The photo's pale pink morganites under warm
light give **0 pink pixels** in `inlays.colour_classes`; the whole ring reads gold. So `inlays.detect` returned no
stone region, and the job cut nothing into the plates where the ten ovals go.

**Change:** `inlays.run` now completes a coloured stone group the photo leaves short from the mesh
(`baked_stones.complete`, rings only).
- `cad.fit` finds the flat plates and raised domes on the mesh. The reading sets the count; the mesh gives the
  centre, table normal, long axis and the measured size, snapped to a calibrated size.
- `inlays.build` cuts each stone as the holder the policy picks (prong seats for ovals in claws), the same as a
  stone the photo shows.
- `verify.check_stone_seats` now also checks the inlay step's stones against the policy for their own stone type.

**Guard:** the job mesh is scaled to the ordered ID, so a mesh stone is only taken when it is about the reading's
size:
- the fit's consensus scale must be in 0.7–1.45;
- each stone's length, width and aspect must be within 0.7–1.45 of the reading's.

| Case | Photo | Mesh | Seated |
|---|---|---|---|
| synthetic band, 3 flat oval plates, all-gold photo (`test_baked_stones`) | 0/3 | 3/3, each within 0.3 mm of its plate | 3, one watertight body, `check_stone_seats` pass |
| the same plates, read as stones 2.2× wider | 0/3 | 0 (the 16 × 5.5 mm head top fails the aspect check) | 0, 3 recorded missing |
| **W2**, the job's seats mesh | 0/10 | 0: the fit's scale is pinned at 0.50 | 0, 10 recorded missing |

- **W2 is not fixed by this.** Its cluster came out of Tripo as one melted dome (19.6 × 12.8 mm). The "plates" the
  fit finds on it are 1.2–3.3 mm facets.
- Without the guard, the job seated 4 such facets at the head's corners as 4 × 2 mm ovals, which is worse than
  none.
- What W2 needs is the dome split into the reading's 10 ovals (DESIGN_INTENT: the melted-cluster segmentation is
  not stable yet), or the photo's stones found by their facets and sparkle rather than their colour. This is in a
  follow-up issue.

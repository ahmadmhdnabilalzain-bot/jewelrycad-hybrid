# Judge calibration, blind re-run: does `engine/judge.py` hold up?

Run 2026-10-20 in a fresh cloud session. The first calibration ([`JUDGE_CALIBRATION.md`](JUDGE_CALIBRATION.md))
scored **87/87**, but the session that judged it had already read the photo→STL pair decodings, so its
"blind" scores could have been helped by recognising the designs. This re-run repeats the vision-rubric part
with a judge that never had that knowledge.

## Verdict

**Partly.** The judge holds up blind where it matters most. The exact 87/87 result does not reproduce.

| Question | First run | Blind re-run |
|---|---|---|
| Wrong design accepted as MATCH (58 negatives) | **0/58** | **0/58** |
| Right design rated MATCH (29 matched) | 29/29 | **28/29** (1 PARTIAL, weighted 2.90) |
| Binary accuracy (MATCH vs not) | 87/87 | **86/87** |
| Lowest matched score / highest negative score | 3.50 / 2.70 | **2.90** / 2.60 |
| Gap that separates them perfectly | 2.70 < t ≤ 3.50 (width 0.8) | 2.60 < t ≤ 2.90 (width 0.3) |
| Matched sheets at or below MATCH = 3.0 | 0 | **3** (2.90, 3.00, 3.00) |
| Tripo, 7 holdout comparisons | 4 MATCH / 2 PARTIAL / 1 DIFFERENT | 6 MATCH / 0 PARTIAL / 1 DIFFERENT |
| Same rule verdict as the first run | – | 90/94 sheets |

What this means:

1. **The safety side is solid.** Neither run ever called a wrong design a MATCH. The highest negative was the
   same sheet both times (rg180 STL vs the rg188 photo: the same 7-stone cluster with different framing),
   at 2.6 and 2.7.
2. **The match side was inflated by contamination, or at least is less sure than it looked.** Blind, the
   matched pairs scored lower on average. The lowest matched sheet dropped from 3.50 to 2.90. Two more sat
   exactly on the 3.0 line.
3. **All three weak matched sheets come from two rubric/rendering gaps, not from random disagreement.**
   Bracelets cast as loose parts laid flat (2 sheets at 3.00) and thin prongs blurred by the point-splat
   preview (1 sheet at 2.90). Both have concrete fixes (below).
4. **The Tripo H2/H3 verdicts depend on the judge.** Each has a flat floor sheet fused to the ring. The
   first judge counted it against the design (PARTIAL); I treated it as non-jewelry geometry outside the
   design (MATCH). The rubric does not say which is right. The PLAN Phase 3 exit ("3/4 rings rated same
   design") reads 2/4 under one judge and 4/4 under the other, so the rubric must decide this explicitly.

**Recommendation:** keep the thresholds (MATCH ≥ 3.0, DIFFERENT < 2.0) and fix the rubric and the previews
(§5). Then re-run blind once more, ideally with `AnthropicVisionProvider`, which would be a third
independent judge. Do not lower MATCH to 2.8. It would make both runs perfect, but only by fitting one
sheet, with a 0.1 margin on each side.

## 1. Protocol and blindness

**What I did not open** before every score was recorded: `analysis/pairs/`, `judge_calibration/key.json`
(regenerated), `results.json`, `judgments.json`, `JUDGE_CALIBRATION.md`, `CONVENTIONS.md`, any
`*_RESULTS.md`, and the phase0 `H*.json` score files. `holdout_targets.zip` was never downloaded.

**What I did read:**
- `README.md` and `PLAN.md`
- `calibrate.py` lines 1–34 and 86–219: the stage code, but not the `PAIRS`/`TRIPO` table at lines 35–85,
  which is the decoding
- `judge.RUBRIC` and `rubric_verdict`

**Steps:**

1. **Data.** I downloaded `training_originals.zip` (training-data-v1), `holdout_photos.zip` only
   (blind-holdout-v1) and `H1–H7.glb` (phase0-tripo). The `ext/` paths that `PAIRS` expects come from
   nested archives. Small resolver scripts checked them against `PAIRS` and printed only counts, never the
   pairings. One path was still missing (a `.rar` inside a zip), so I printed that single STL path,
   `ext/mermaid/STL....stl`. It names one model but no photo. The archive was extracted with `unar`.
2. **Sheets.** I ran `calibrate.py render` (36 designs, 4 min) and then `calibrate.py sheets`, unchanged.
   That rebuilds C01–C94 with the first run's seed 20261020. The new `key.json` was moved to a sealed
   folder without being opened.
3. **New anonymisation.** C01–C94 already exist and are tied to the first run, so `blind_rerun.py shuffle`
   renamed them X01–X94 under a fresh `secrets` seed. It also painted over the old C id in each sheet header.
   The X→C mapping and the seed (**1840256961**) were written to a sealed file.
4. **Judging.** I scored all 94 X-sheets in order, from the image and `judge.RUBRIC` alone: piece-type gate
   plus five 0–4 criteria, the judge's own call and a one-line reason. I zoomed one sheet (X08) to look at
   its panels; it showed nothing beyond the sheet itself.
5. **Proof of order.** The 94 scores were committed (`judgments_blind_rerun.json`, commit `925a8fc`) before
   the mapping or any key was opened. The PR history shows that commit ahead of the unblinding.
6. **Unblinding.** `blind_rerun.py join` mapped X→C and applied `judge.rubric_verdict`. It also checked that
   the regenerated key is identical to the first run's pairs and labels in `results.json`, which held for
   all 94 sheets.

**Limits on how independent this is:**
- I am also a Claude model, the same family as the first judge and the production provider. The design
  knowledge is gone, but shared model biases are not.
- Each reference photo appears on 3 sheets (its matched sheet plus two negatives). Within a session the
  judge sees the same photo against different candidates, which helps consistency; the first run had the
  same structure.
- A run on a single day gives a single sample. The per-criterion disagreement in §4 shows how large the
  noise between two careful judges is.

## 2. Confusion matrices (rule verdicts, `judge.rubric_verdict`)

**Training pairs (87):**

| Truth \ verdict | match | partial | different |
|---|---|---|---|
| matched (29) | **28** | 1 | 0 |
| hard negative, same family (29) | 0 | 1 | 28 |
| cross negative (29) | 0 | 1 | 28 |

First run for comparison: matched 29/0/0, hard negatives 0/2/27, cross negatives 0/1/28.

- The rule agreed with my own three-way call on **94/94** sheets (the first run: 85/87).
- The 3-way agreement with the first run on the 87 training sheets is 85/87.

**Tripo (7 holdout photos vs Phase 0 GLBs, no ground truth):**

| ID | Piece | Blind re-run (sil/motif/stones/prop/details → weighted) | Verdict | First run | Verdict |
|---|---|---|---|---|---|
| H1 | halo solitaire, pavé shank | 4/4/4/4/4 → 4.00 | MATCH | 4/4/3/4/3 → 3.70 | MATCH |
| H6 | princess solitaire, pavé shank | 4/4/4/4/4 → 4.00 | MATCH | 4/4/4/4/3 → 3.90 | MATCH |
| H7 | flower drop earrings | 4/4/4/4/4 → 4.00 | MATCH | 4/4/4/3/3 → 3.75 | MATCH |
| H4 | bracelet, 3 halo stations | 4/4/4/4/3 → 3.90 | MATCH | 3/4/3/3/2 → 3.20 | MATCH |
| H2 | wave ring, pavé cluster | 3/4/3/3/3 → 3.30 | **MATCH** | 2/3/2/3/2 → 2.45 | PARTIAL |
| H3 | open bow ring, pavé | 4/4/4/4/4 → 4.00 | **MATCH** | 2/3/2/3/2 → 2.45 | PARTIAL |
| H5 | butterfly Y-necklace | 1/0/0/1/0 → 0.40 | DIFFERENT | 1/1/0/1/1 → 0.80 | DIFFERENT |

- **The flips are H2 and H3.** On both, I read the fused floor sheet as a print support or background slab,
  not part of the design. The first judge read it as a deformed silhouette (§5, fix C).
- **I was more generous to Tripo than the first judge on every ring**, by +0.1 to +1.55. A blind judge
  that scores melted pavé and solid stones as "4" is following the rubric's "ignore missing gemstones",
  but it may be too lenient for a product. That is the castability and seat checks' job, not this
  judge's.

## 3. Thresholds: do MATCH ≥ 3.0 and DIFFERENT < 2.0 still separate?

The sweep counts matched pairs called MATCH (of 29) and negatives called MATCH (of 58). It includes the
gates motif ≥ 3 and stone layout ≥ 2.

| MATCH threshold | blind re-run | first run |
|---|---|---|
| 2.50–2.60 | 29 / **1** | 29 / 0 |
| 2.70–2.90 | **29 / 0** | **29 / 0** |
| **3.00 (current)** | 28 / 0 | 29 / 0 |
| 3.25–3.50 | 26 / 0 | 29 / 0 |
| 3.75 | 25 / 0 | 25 / 0 |

- **MATCH = 3.0 no longer separates perfectly.** It costs one matched pair (C26, 2.90). Two more matched
  pairs (C23, C38) score exactly 3.00 and pass with zero margin.
- **The band that works for both runs is 2.7 < t ≤ 2.9.** It is 0.2 wide; the first run claimed 0.8.
- **The error at 3.0 is on the safe side.** A missed match becomes PARTIAL, which in the engine means
  "regenerate or repair", never "ship a wrong design". No negative came within 0.4 of 3.0.
- **DIFFERENT < 2.0 still does its job.** No matched pair fell below 2.0; the lowest was 2.90. The
  negatives that land in PARTIAL (2.0–3.0) are the honest "same family" cases:
  - C61, rg180 vs the rg188 photo: the same 7-stone cluster, a different shank (2.60)
  - C22, Stark vs the dragon signet: two signets (2.30)

  A third case moved out of PARTIAL: C48, the five-stone bar vs the six emerald cuts, went from 2.15 to
  1.90, which is DIFFERENT.
- **The motif and stone-layout gates were not needed this time.** No negative reached a weighted 3.0, so
  neither gate changed a verdict. The nearest case is C61 (motif 3, stones 4, weighted 2.6): had its
  proportions and details scored one point higher, only the weighted threshold would have stopped it.
  This is the case to watch.

## 4. Per-sheet agreement with the first run

- **Verdicts:** the same on 90/94 sheets. 4 flips:

| Sheet | Truth | Blind re-run | First run | Why |
|---|---|---|---|---|
| C26 (X91) | matched, ring021 six-prong solitaire | PARTIAL 2.90 | MATCH 4.00 | the splat preview shows the six prongs as lumpy, fused, branch-like blobs, and I docked details and stones for it |
| C48 (X35) | hard negative, five-stone bar vs six emerald cuts | DIFFERENT 1.90 | PARTIAL 2.15 | 0.25 apart near the 2.0 line; both runs say "not this design" |
| C09 (X81) | Tripo H2 | MATCH 3.30 | PARTIAL 2.45 | floor sheet ignored vs penalised |
| C52 (X59) | Tripo H3 | MATCH 4.00 | PARTIAL 2.45 | floor sheet ignored vs penalised |

- **Weighted scores:** Pearson r = **0.967**. The mean absolute difference is 0.26. On average the re-run
  scored lower: −0.09 on matched pairs, −0.13 on hard negatives and −0.15 on cross negatives.
- **Per criterion**, exact agreement / within ±1, out of 94:

| Criterion | Exact | Within ±1 |
|---|---|---|
| piece type | 93 | 93 |
| silhouette | 70 | 93 |
| motif | 78 | 93 |
| stone layout | **51** | 92 |
| proportions | 59 | 92 |
| details | 76 | 92 |

- **Stone layout is the least reproducible criterion** even though it carries 0.20 of the weight. The
  rubric defines only 0, 2 and 4, and two judges fill in 1 and 3 differently.
- **The one piece-type disagreement is C74 (X04)**, the crossed-rod pendant STL against the hoop-earring
  photo. I read the rod bundle with its small loop as an earring hoop and gave piece type 4. The first run
  gave 0, which is correct, since the model is a pendant. Both runs still call it DIFFERENT (1.95 vs 0.00),
  but it shows the piece-type gate is only as good as the judge's reading of an unassembled part.

## 5. Proposed fixes, justified by the data

Each fix targets the sheets that moved. Before any threshold moves, re-run once more with a blind judge
under the amended rubric.

**A. Cast parts laid flat: score the parts, not the layout.** The two bracelets laid out as loose links
(C23 glbr0013 and C38 glbr0020) are matched pairs, and both scored exactly 3.00. I docked silhouette and
proportions to 3 because the layout does not look like a closed bracelet, even though the rubric says to
ignore the layout. Add to `RUBRIC`:

> When the candidate is cast parts laid flat, judge silhouette and proportions on one part against the
> matching section of the reference, and judge stone layout per part times the number of parts. Do not
> lower any score because the parts are not assembled.

![X08](judge_calibration/img/blind_X08_matched_glbr0013.jpg)

**B. Splat previews blur thin prongs: judge count and placement, not surface.** C26 (ring021) is a
designer STL, but at 384 px the point-splat renderer turns its six prongs into lumpy, branched blobs. I
scored that as a different detail (2.90, PARTIAL). The first judge, who knew the design, gave it 4.00. Two
fixes:
- **Rubric line:** "Preview renders may blur thin wires, prongs and beads. Judge their number, position and
  direction, not their surface."
- **Better previews:** raise the splat density or resolution for heads under about 2 mm, or use the
  Blender renders once Phase 3b exists (already next step 2 in `JUDGE_CALIBRATION.md`).

![X91](judge_calibration/img/blind_X91_matched_ring021.jpg)

**C. Non-jewelry geometry needs an explicit rule, and it belongs in the verdict rule, not the
weights.** Two blind judges disagreed on H2 and H3 by about 1.5 points because the rubric is silent on a
fused floor sheet. Penalising it through silhouette alone is not enough: with silhouette at 2 and the
other criteria at my scores, H2 still reaches 3.05 and H3 3.50. The clean fix:
- **Schema:** add a boolean `extraneous_geometry` ("a floor plate, background slab, support or blob that
  is not part of any jewelry") to `RUBRIC_JSON_SCHEMA`.
- **Verdict rule:** make `rubric_verdict` cap the result at PARTIAL when it is true.
- **Rubric:** in the rubric itself, judge the design as if that geometry were removed.

This keeps "is the design right" (the motif is right, so Phase 3 can repair it) separate from "can this
mesh ship as is" (no). With it, the Phase 3 exit reading becomes judge-independent: H2 and H3 are PARTIAL
because of the plate, not because one judge happened to weight it into silhouette.

![X81](judge_calibration/img/blind_X81_tripo_H2.jpg)

**D. Anchor stone layout at 1 and 3.** Two judges agreed exactly on only 51/94 stone-layout scores. Add
anchors to the rubric:
- 3: same pattern, count off by one or two, or seat shapes not resolvable in the preview
- 1: only the stone count of the principal stone matches

**Threshold changes: none proposed.** The data supports 2.7 < t ≤ 2.9 across both runs, but that band is
defined by one blurred-preview sheet (C26) and one hard negative (C61). Fixes A and B address all three
weak matched sheets directly; moving the threshold would hide them. Keep MATCH = 3.0, whose error goes the
safe way, and DIFFERENT = 2.0, which no matched pair came near.

The hardest negative, for reference. Both runs put it at PARTIAL, 2.6–2.7:

![X87](judge_calibration/img/blind_X87_hardneg_rg180_vs_rg188photo.jpg)

## 6. Files and reproduction

| File | What it holds |
|---|---|
| `judge_calibration/judgments_blind_rerun.json` | `judgments`: the 94 blind scores by X id, as committed before unblinding (`925a8fc`); `unblinded`: seed, X→C mapping, label, rule verdict and the first run's verdict per sheet |
| `judge_calibration/blind_rerun.py` | the `shuffle`, `record` and `join` stages used here |
| `judge_calibration/img/blind_*.jpg` | the four sheets shown above, as the blind judge saw them |

```sh
# data: training_originals.zip (+ nested zips/rar → ext/), holdout_photos.zip only → hph/, H*.glb → tripo/
python calibrate.py render --data D --out O
python calibrate.py sheets --data D --out O        # move O/key.json away unopened
python blind_rerun.py shuffle O/sheets X sealed/mapping.json
# judge X/X01..X94.jpg from the image and judge.RUBRIC only → scores.txt
python blind_rerun.py record scores.txt judgments_blind_rerun.json   # commit here
python blind_rerun.py join judgments_blind_rerun.json sealed/mapping.json O/key.json
```

The compute ran in this cloud session: rendering took 4 min on the session container. Nothing ran on the
founder's laptop.

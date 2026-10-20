# Judge rubric v2: third blind calibration round

Written 2026-10-20 (issue #54, PR #29). This round tests `engine/judge.py` `RUBRIC` v2 (`RUBRIC_VERSION = 2`).
v2 adds four things to the vision rubric:
- per-part scoring for cast parts laid out flat
- a "judge structure, not sharpness" rule for preview blur
- an `extraneous_geometry` flag that caps the verdict at PARTIAL
- written anchors for scores 1 and 3

The preview renderer also changed: it now draws depth-edge and outline shading, and uses 16 splats per pixel
instead of 9.

The earlier rounds are in [`JUDGE_CALIBRATION.md`](JUDGE_CALIBRATION.md) (run 1) and
[`JUDGE_BLIND_RERUN.md`](JUDGE_BLIND_RERUN.md) (run 2, blind).

## Protocol

1. **Data.** Everything ran in a cloud session. The inputs were:
   - `training-data-v1` / `training_originals.zip` (sha256 checked), with its nested zips and the mermaid rar
   - the 7 `phase0-tripo` GLBs
   - `blind-holdout-v1` / `holdout_photos.zip` only. `holdout_targets.zip` was never downloaded.
2. **Sheets.** The sheets were rebuilt with the v2 previewer: `calibrate.py render`, then `calibrate.py sheets`.
   That gives 94 sheets: 29 matched, 29 hard negatives (the next design of the same family), 29 cross
   negatives and 7 Tripo outputs. Each sheet shows the reference photo against the candidate. Then
   `blind_round3.py shuffle` re-anonymised them as Y01..Y94 under a fresh `secrets` seed. The sealed mapping's
   sha256 is `199dcb6ddbd884182e519526d556c3e819c929c76a8291379685724455b29f45`.
3. **Blind scoring.** The judge was a clean session. It had not read `analysis/pairs/`, the key, any
   `results*.json` or `judgments*.json`, `JUDGE_CALIBRATION.md`, `CONVENTIONS.md` or any `*_RESULTS.md` before
   the scores were committed.
   - It scored every sheet with rubric v2: six criteria, the `x=` flag, `parts` for laid-flat pieces, its own
     verdict and a reason.
   - The raw lines are in [`judge_calibration/scores_round3.txt`](judge_calibration/scores_round3.txt).
   - `record` wrote [`judge_calibration/judgments_round3.json`](judge_calibration/judgments_round3.json) with
     the mapping hash, and that was **committed and pushed (ac12f8e) before the mapping or the key was
     opened**.
4. **Join.** `blind_round3.py join` checked the mapping hash, joined with the key and computed the numbers
   below. The unblinded rows, seed and mapping are now in the same JSON. The deterministic
   `judge.rubric_verdict` gives every verdict below; the judge's own call agreed with it on all 94 sheets.

## Results

| | Run 1 (not blind) | Run 2 (blind, v1) | **Run 3 (blind, v2)** |
|---|---|---|---|
| Wrong design rated MATCH (58 negatives) | 0/58 | 0/58 | **1/58** (a hard negative, a laid-flat bracelet) |
| Right design rated MATCH (29 matched) | 29/29 | 28/29 | **26/29** (2 PARTIAL, 1 DIFFERENT) |
| Binary accuracy (MATCH vs not) | 87/87 | 86/87 | **83/87** |
| Lowest matched / highest negative score | 3.50 / 2.70 | 2.90 / 2.60 | **1.00 / 3.30** (no clean gap) |
| Mean weighted score: matched / hard negative / cross negative | | | 3.67 / 1.00 / 0.34 |

**Confusion matrix (rule verdict, MATCH / PARTIAL / DIFFERENT):**

| label | MATCH | PARTIAL | DIFFERENT |
|---|---|---|---|
| matched (29) | 26 | 2 | 1 |
| hard negative (29) | 1 | 2 | 26 |
| cross negative (29) | 0 | 1 | 28 |
| Tripo (7) | 3 | 3 | 1 |

**Threshold sweep.** MATCH requires a weighted score ≥ t, motif ≥ 3, stone layout ≥ 2 and no extraneous
geometry.

| t | matched rated MATCH | negatives rated MATCH |
|---|---|---|
| ≤ 2.7 | 28/29 | 1/58 |
| 2.8–2.9 | 27/29 | 1/58 |
| 3.0–3.25 | 26/29 | 1/58 |
| 3.5 | 24/29 | 0/58 |

The one false MATCH scores 3.30, so no threshold removes it without losing 5 true matches. The error is a
misreading of the sheet, not a calibration problem. **The thresholds stay at MATCH ≥ 3.0 and DIFFERENT
< 2.0.**

**Agreement with earlier rounds (same verdict, 94 sheets):**
- 89/94 with run 1
- 85/94 with run 2
- 85/94 across all three runs

Exact per-criterion agreement with run 1:

| criterion | exact | within 1 |
|---|---|---|
| silhouette | 68/94 | 90/94 |
| motif | 79/94 | 92/94 |
| stone layout | 51/94 | 90/94 |
| proportions | 63/94 | 92/94 |
| details | 74/94 | 89/94 |

Stone layout and proportions are still the least stable criteria. The new 1 and 3 anchors moved
disagreements into "within one" but did not make the exact scores repeat.

## The 4 errors

Three of the four errors are on **laid-flat multi-part bracelets**. On the 76 training sheets that involve no
laid-flat bracelet, run 3 is 75/76 with no false MATCH.

| sheet | case | verdict | why |
|---|---|---|---|
| Y10 (C13) | glbr0020 STL vs the glbr0031 photo (princess tennis), hard negative | **MATCH 3.30** (false) | The photo-matched view and the side view showed a close-up of box-shaped hinge parts with tube bars, which looked like the princess box settings. The top view showed what the parts really are: marquise and pear outlines. The judge read the close-up, not the layout. |
| Y48 (C38) | glbr0020 STL vs its own photo (a double chain with slanted marquise and pear stones) | DIFFERENT 1.00 | The same misreading in reverse. |
| Y80 (C31) | glbr0031 STL vs its own photo | PARTIAL 2.75 | Square four-post settings were scored as "box frames not clearly there". |
| Y05 (C37) | fivestone STL vs its own photo | PARTIAL 2.90 | The photo is a 3/4 close-up in which the bar looks raised over a split shank. The previews read it as flush, so proportions and details were scored down. This is the same angle and scale gap that run 2 had on this pair. |

**Rubric gap found (follow-up).** Per-part scoring (v2) works only when the sheet shows each part type
readably. In a laid-flat layout of 20–40 small parts, the 288 px previews are dominated by hinges and
connectors. The silhouette search then picks a close-up that resembles the photo, which is not what we need.
Proposed fix, as a follow-up issue rather than a change to this PR:
- For laid-flat pieces (many disconnected parts, `aggregate_parts` territory), the sheet adds one close-up
  per distinct part type: a top-down seat view, cropped to that part, at 384 px.
- The photo-matched panel is replaced with an "assembled" strip that lays N copies of the link in a row.
- Until then, the engine must not accept a vision MATCH on a laid-flat piece without the geometry signal.
  `judge_design_match` already combines both signals; the laid-flat case should require the geometry signal
  to agree.

## Tripo verdicts (7 phase-0 outputs)

| Tripo | run 1 | run 2 | **run 3** | weighted | note |
|---|---|---|---|---|---|
| H1 | match | match | **match** | 3.30 | halo + pave shank; the centre reads as a closed disc |
| H2 | partial | match | **partial** | 3.80 | design right, **extraneous sheet** → capped |
| H3 | partial | match | **partial** | 3.80 | butterfly right, **stray floor sheet** → capped |
| H4 | match | match | **partial** | 3.30 | three halo stations right, **flat sheet along the chain** → capped |
| H5 | different | different | **different** | 0.75 | no butterflies, fused to a large disc (flagged) |
| H6 | match | match | **match** | 4.00 | |
| H7 | match | match | **match** | 3.75 | |

v2 changes three Tripo verdicts, and these are the intended changes. The design scores stay high (3.3–3.8),
but the `extraneous_geometry` cap now refuses to call a mesh MATCH when it carries fused plates or sheets
that cannot ship. Run 2 had called H2 and H3 MATCH. The flag fired on exactly these four Tripo outputs and on
**no** designer file (0/87).

## Figurative and complex pieces (ledger #48)

The figurative pairs behaved well:
- **mermaid, panther and dragon signet** against their own photos: MATCH at 3.45–3.75.
- **Figurative negatives** (panther vs mermaid, mermaid vs dragon, a scale signet vs a heraldic signet):
  motif 1 ("same broad category"), all DIFFERENT or PARTIAL. No figurative negative came near MATCH.
- **Dense filigree** (sunflower, filigree earrings, leaf head) matched at 3.75–4.0.

Gaps seen on complex designs, besides the laid-flat one above:
1. **Seat shape** (emerald vs round, princess vs round) is rarely resolvable in point-splat previews. The
   v2 "3 = not resolvable" anchor absorbs this, but it means stone shape is effectively unjudged. A
   seat-level geometry check (`engine/seats.py`) should carry that signal.
2. **Pave on sculpted surfaces** reads as fused beads. The rule "count bumps, else 3" worked: the mermaid
   tail scored 3.
3. **Off-angle photos** (a 3/4 close-up of a bar band) still cost proportions and details on the right
   design. Rendering a view matched to the photo's camera, not only its silhouette, would help. Issue #75
   (hidden-side and off-angle inference) covers the same problem from the generation side.

## Round 3b: independent blind replication (builder-c)

Run 3 had one judge. To test whether rubric v2 is **repeatable**, and not just right once, a second blind
round was run independently on the same 94 comparisons:
- **Sheets.** The sheets were rebuilt from the release data in a separate cloud session (same v2
  previewer) and re-anonymised under a **different** fresh seed. The sealed mapping sha256 is
  `aa93bce9e527727f95f94871e3e89e847b5ee3e4862bd2b00d6b8bc2f5ec6190`.
- **Judges.** Four clean-context judges each scored about a quarter of the sheets. Each opened only the
  `RUBRIC` text and its own Y sheets: no repository files, no key, no pairs, and no earlier judgments or
  reports.
- **Scores first.** The scores ([`judge_calibration/scores_round3b.txt`](judge_calibration/scores_round3b.txt),
  [`judge_calibration/judgments_round3b.json`](judge_calibration/judgments_round3b.json)) were committed and
  pushed (9f3bad7) **before** the mapping was joined.
- **Disclosure.** The orchestrating session had read `calibrate.py` (including the deterministic C-id
  shuffle) and the names of the few example sheets in `judge_calibration/img/`. It did not score anything,
  and the Y order came from a new `secrets` seed.
- `holdout_targets.zip` was never downloaded.

**Round 3b alone:**

| | Run 3 | **Run 3b** |
|---|---|---|
| Wrong design rated MATCH (58 negatives) | 1/58 | **0/58** |
| Right design rated MATCH (29 matched) | 26/29 | **27/29** (1 PARTIAL, 1 DIFFERENT) |
| Binary accuracy | 83/87 | **85/87** |
| Highest negative weighted score | 3.30 | **2.55** |
| Tripo M/P/D | 3/3/1 | **3/3/1** |

Run 3b's MATCH threshold sweep gives 0/58 negatives rated MATCH at every t from 2.5 to 3.75. Matched pairs
rated MATCH:

| t | 2.5–2.9 | 3.0–3.1 | 3.25 | 3.5 |
|---|---|---|---|---|
| matched rated MATCH | 28/29 | 27/29 | 26/29 | 22/29 |

**Inter-judge agreement, run 3 vs run 3b (by comparison id):**
- **Verdict.** The same 3-class verdict on **89/94** sheets, Cohen's κ = **0.90**. MATCH vs not agrees on
  90/94.
- **Weighted score.** The mean absolute difference is 0.25. The maximum is 2.6, on C13 below.
- **Per criterion, exact (within 1) out of 94:**
  - piece type 94 (94)
  - silhouette 67 (93)
  - motif 81 (93)
  - stone layout 72 (88)
  - proportions 69 (92)
  - details 68 (93)

  Stone layout is now 72/94 exact between two independent judges; it was 51/94 between runs 1 and 3.
- **Tripo.** The same verdict on all 7: H1, H6 and H7 MATCH; H2, H3 and H4 PARTIAL, with the extraneous
  geometry flag set on exactly these three; H5 DIFFERENT. Designer files were flagged 0/87 again.

**The five sheets where the two rounds disagree:**

| id | case | run 3 | run 3b | reading |
|---|---|---|---|---|
| C13 | glbr0020 STL vs the glbr0031 photo (hard negative, laid flat) | **MATCH 3.30** | DIFFERENT 0.70 | run 3's only false MATCH is not reproduced. The error is an unstable laid-flat read, not a systematic one |
| C06 | glbr0013 STL vs the glbr0020 photo (hard negative, laid flat) | DIFFERENT 1.75 | PARTIAL 2.55 | laid flat |
| C31 | glbr0031 matched (laid flat) | PARTIAL 2.75 | MATCH 3.20 | laid flat |
| C37 | fivestone matched (off-angle photo) | PARTIAL 2.90 | MATCH 3.30 | near the threshold, off angle |
| C30 | rg193 matched | MATCH 3.90 | PARTIAL 2.90 | near the threshold |

C38 (glbr0020 against its own photo, laid flat) is DIFFERENT in **both** rounds, at 1.00 and 0.40. That is the
one reproducible miss, and it is again a laid-flat bracelet.

**What the replication shows:**
1. **Rubric v2 is repeatable.** Two independent blind judges agree at κ 0.90, and their Tripo verdicts are
   identical. Their errors do not coincide, except for C38.
2. **Non-laid-flat pieces are stable.** Every disagreement off the laid-flat bracelets sits within 0.1 of
   the 3.0 MATCH line (C30 2.90, C37 2.90). Neither round produced a false MATCH outside the laid-flat case.
3. **The laid-flat gap is confirmed independently.** Four of the five disagreements, and the one miss shared
   by both rounds, are laid-flat bracelets. Run 3's conclusion stands: until the per-part sheet fix (#96)
   lands, a vision MATCH on a laid-flat piece must not be trusted without geometry agreement.
4. **Thresholds stay** at MATCH ≥ 3.0 and DIFFERENT < 2.0. In 3b, 3.0 already gives 0 false MATCH, and
   lowering the bar to 2.9 would only recover C30.

## Follow-up: the laid-flat gap (#96)

The per-part close-up sheets, the assembled strip and the geometry-agreement rule are in rubric v3, re-scored blind
twice on all 138 training and complex sheets: [`JUDGE_COMPLEX.md`](JUDGE_COMPLEX.md) §3.
- The C13 false MATCH is now DIFFERENT (0.40 / 0.60), and the seats measured on the STL disagree with the reading too.
- 0 laid-flat negatives are MATCH; glbr0031 matched is MATCH.
- glbr0013 and glbr0020 matched stay PARTIAL.

## Decision

- **Keep rubric v2 and the thresholds unchanged.** The extraneous-geometry cap, per-part aggregation and the
  new anchors all behaved as designed. Every Tripo plate or sheet is now caught, and designer files are never
  flagged.
- On the 76 training sheets without a laid-flat bracelet, run 3 is 75/76 with 0 false MATCH. That is in line
  with runs 1–2.
- **Open gap:** laid-flat multi-part pieces (3 of 4 errors, including the only false MATCH). This needs a
  sheet/preview fix and a geometry-agreement rule; it is filed as a follow-up. Until it is fixed, a vision MATCH
  on a laid-flat piece is not trusted alone.

Reproduce:

```
calibrate.py render
calibrate.py sheets
blind_round3.py shuffle   (a new seed)
blind_round3.py record <scores>
blind_round3.py join <json> <mapping> <key.json> judgments_blind_rerun.json
```

The data paths are as in the `calibrate.py` docstring.

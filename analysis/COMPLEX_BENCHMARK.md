# Complex-design benchmark (bench-complex-v1)

Founder rule (ledger #48): customers bring complex designs from any brand. The training mermaid ring is the
**minimum** difficulty, not the stretch. The 7 blind holdouts are mostly simple, so they cannot prove the engine
works. This benchmark is the standard regression set at mermaid level or harder. Ledger #50 makes it a launch
gate: never decline for complexity; zero failures on the hard benchmark before launch.

**Answer in one paragraph.**
- **The visible form holds up.** Tripo v3.1 Ultra on the preprocessed photo gets it right on 6 of 12
  generated designs. The calibrated rubric rates them MATCH: Serpenti coil, hedgehog, mermaid signet,
  engraved signet, panther cuff, Hawaii earrings. 4 are PARTIAL and 2 are DIFFERENT, both multi-part pieces.
- **Not one is production-ready yet.** Every pavé field came back as a melted texture with no seats, every
  set stone and enamel inlay as metal, and no open shank can be sized. Castability gives
  **1 PASS / 8 WARN / 3 FAIL**.
- **What is missing is the engineered layer, not the sculpt.** The 9 ranked gaps below have one issue each.

| Run | Workflow run | Credits |
|---|---|---|
| fetch (photos, duplicate check vs training) | 39400349551, 39400874143 | 0 |
| probe: balance 2100, need 480 | 39401171734 | 0 |
| generate 7 + 5 | 39401505410, 39404862816 | **480 = 12 × 40** (each task's own `credits_consumed`) |
| evaluate (repair → castability → judge sheets) | 39407065585 | 0 |

Release `bench-complex-v1` holds the outputs. They are for internal evaluation only; do not redistribute the
photos.
- `bench_complex_v1.zip` (20 photos) and `manifest.csv`
- `CB*.glb`, `CB*.task.json`, and the exact Tripo uploads (`CB*.input.png`)
- `bench_eval.zip` (judge sheets, castability reports and heatmaps) and `bench_repaired_stl.zip`
- `results.json`, also in [`bench_complex/results.json`](bench_complex/results.json)

Run it again: Actions → `bench` → stage `fetch` / `probe` / `generate` / `evaluate`. Existing GLBs and paid
task ids are never paid again, and the total is capped at 12 generations / 480 credits.

## 1. The set: 20 photos, none from training

Sources are public product, auction and museum pages (`bench_complex/candidates.json`, with the source URL
of each photo in `manifest.csv`).
- **Resolving the pages.** The `fetch` stage runs on Ubicloud, because this session's network policy does not
  reach the brand sites. It resolves each page's `og:image` / JSON-LD photo.
- **Not training designs.** Every photo was perceptual-hashed (16×16 dHash) against all
  `training-data-v1` originals. The nearest distance is 54 of 256 bits (a duplicate is ≤ 40), and every photo
  was also checked by eye. The training figurative pairs are a crouched full-body panther, a dragon signet,
  a scroll band, a pavé dome, a sunflower and the goddess-of-the-sea mermaid; no benchmark design is any of
  them.
- **Brand sites blocked.** Bulgari, Van Cleef & Arpels, Tiffany, Phillips and the1916company return 403 to
  runners, so those designs come from 1stdibs, Sotheby's and dealer listings of the same pieces.
- **Excluded.**
  - CB12: the MFA page is behind a bot challenge.
  - CB19: 403.
  - CB20: the listing now shows a plain bangle, below mermaid level.

| id | category | design (brand / style) | why it is hard | view | generated |
|---|---|---|---|---|---|
| CB01 | figurative ring | Cartier Panthère ring (pavé panther head, bypass) | pavé on a doubly curved head, stone eyes, open bypass shank | 3/4 | ✅ |
| CB02 | figurative ring | Bulgari Serpenti Viper (2-coil, pavé scale tiles) | helix shank, ~160 stones in tapering tiles, hidden underside | 3/4 | ✅ |
| CB03 | figurative ring | Boucheron Hans the hedgehog | ~60 faceted pyramids on a bombé, pavé face, bypass | 3/4 | ✅ |
| CB04 | figurative ring | David Webb double lion | two chased lions, collar plaques, shank hidden | near vertical | – |
| CB05 | figurative ring | David Webb-style tiger | body-as-shank, enamel stripes, cabochon collet | side | ✅ |
| CB06 | figurative ring | Lydia Courteille skull + snake | two-colour pavé skull, carved coral part, undercuts | top | – |
| CB07 | openwork ring | Buccellati two-colour openwork band | pierced leaf openwork, rigato engraving, centre bezel | front | – |
| CB08 | figurative signet | Antique mermaid signet | human figure relief, monogram, shank never shown | top | ✅ |
| CB09 | floral pavé ring | Van Cleef & Arpels Lotus Between the Finger | 16 layered pavé petals, two-finger shank | front | ✅ |
| CB10 | pendant | Buccellati Ramage openwork sphere | openwork on a closed sphere, tiny in frame, chain | front | – |
| CB11 | openwork ring | Openwork lattice bombé | regular lattice dome, bright-cut bars at the floor | 3/4 | ✅ |
| CB13 | engraved signet | "Secret doors" intaglio signet | intaglio skull/crown + lettering, enamel groove | 3/4 | ✅ |
| CB14 | engraved signet | Hand-engraved acanthus signet | 0.1–0.25 mm hand engraving, two-tone panel | top | – |
| CB15 | pendant | René Lalique female head with serpent hair (V&A) | enamel over a gold relief, face detail, black background | front | – |
| CB16 | pendant | Cartier Panthère pendant | pavé head, hanging drops, clip bail, floor reflection | front | ✅ |
| CB17 | earrings | Cartier Panthère tassel earrings (pair) | pair, articulated tassels, inlay links | 3/4 | ✅ |
| CB18 | earrings | Buccellati Hawaii chandeliers (pair) | ~20 interlocking circles each, omega clip | front | ✅ |
| CB21 | bracelet | Panther-head open cuff (pavé head and tail) | wrist-sized open cuff, pavé on both ends | 3/4 | ✅ |
| CB22 | bracelet | Victorian double snake cuff | mirrored heads, scale chasing, two-tone collars | front | – |
| CB23 | bracelet | Diamond floral cluster bracelet | ~20 hinged cluster links, stones hide the metal | 3/4 | – |

Coverage of the founder's list:
- figurative rings: panther, serpent, animal heads, mermaid
- dense floral pavé
- openwork, lattice and bombé
- engraved signets
- 3 pendants, 2 earrings, 3 bracelets
- harder angles: side (CB05) and top-down (CB06, CB08, CB14)

The 12 generated were picked by priority (`bench_complex/selection.json`, `generate`) so that every
category is covered. The other 8 are in the set for the next engine versions; ledger #49 forbids paying to
learn.

## 2. The designer reading (recorded before any generation)

`bench_complex/readings.json` records, for each of the 20 photos, the reading a 20-year designer makes:
- the **DesignSpec** (the `engine/design_spec.py` schema of PR #30). All 20 validate against the design
  vocabulary, and concept and variable fields come from PR #30's `classify_fields`.
- the parts that are **SCULPTED** (AI image-to-3D) and the parts that are **ENGINEERED** (shank, seats, pavé
  field, lattice, findings)
- the expected difficulties and the scale anchor

It was committed (`c1ed5d3`) before any Tripo output existed.

Summary of the 20 readings:

| What the reading says | Photos |
|---|---|
| pavé on a freeform (sculpted or curved) surface | 12 |
| set coloured stones or enamel / lacquer / onyx inlays | 11 |
| openwork, lattice or repeated elements to generate, not sculpt | 9 |
| open or non-circular shank (bypass, coil, two-finger, body-as-shank, cuff) | 8 |
| engraving, chasing or lettering below 0.5 mm | 8 |
| hidden shank or main part (side or top view, occlusion) | 6 |
| multi-part, articulated, or a pair | 5 |
| **nothing to sculpt at all** (pure ornament generators: CB07, CB10, CB11, CB13, CB14, CB18, CB23) | 7 |

The last row matters: a third of complex pieces have no free sculpt, which confirms the figurative playbook
(`pairs/GROUP_figurative.md` §2). Tripo still drew the form of those well (CB11, CB13, CB18), but the exact
parts (gauges, lettering, circles) must come from code.

## 3. Results per photo

Pipeline: `engine/preprocess.py` (BiRefNet) → Tripo `v3.1-20260211`, detailed geometry, autofix → scale to the
category's nominal size → `engine/repair.py` → `engine/castability.py` → judge sheet. The judge sheet shows the
reference **photo** against point-splat renders of the **repaired** mesh: the photo-matched view plus 4 standard
views (the calibrated layout of `analysis/judge_calibration`).
- **Vision judge:** this Claude session (ledger #35), scoring with `judge.RUBRIC`.
- **Verdict:** `judge.rubric_verdict`.
- **Scores and failure modes:** recorded in `bench_complex/judgments.json`.
- **What the merged code does not do yet:** `engine/pipeline.py` (PR #39) and `job.py` (PR #46) are not merged,
  and no merged module can fit seats, an open shank or findings to these forms. So the evaluation stops at
  repair → castability → judge, which is exactly where the gaps begin.

**Preprocessing: 12/12 clean.** The CB16 floor reflection was removed, the CB11 lattice holes and CB18 circles
stayed open, and the CB17 pair was kept intact. Every repaired mesh is watertight (shells 102–461 → 1–4).

| id | sculpt quality (what Tripo got) | judge: type / sil / motif / stones / prop / details | weighted | verdict | castability | failure modes |
|---|---|---|---|---|---|---|
| CB01 | bypass + head right; pavé melted to scale-like bumps; head soft | 4 / 3 / 3 / 2 / 3 / 2 | 2.70 | PARTIAL | WARN (thickness, flow) | no seats; eyes/nose lost |
| CB02 | 2-turn coil, tapering tiles, open tile backs: very close | 4 / 4 / 4 / 2 / 4 / 3 | 3.50 | **MATCH** | **FAIL** (flow: 24 feeders, 23 porosity risks) | pavé as dots; tiles on 0.22–0.45 necks |
| CB03 | pyramid array and dome right; face soft | 4 / 4 / 4 / 2 / 4 / 3 | 3.50 | **MATCH** | WARN (flow) | pavé face melted; solid dome |
| CB05 | striped body around the finger; head misread from the side | 4 / 3 / 3 / 2 / 3 / 2 | 2.70 | PARTIAL | WARN (flow) | head → rosette; stripes raised, not cells |
| CB08 | relief face (figure, shell, monogram) excellent; shank invented | 4 / 3 / 4 / 4 / 3 / 3 | 3.50 | **MATCH** | WARN (flow) | hidden shank unverified; letters soft |
| CB09 | flower, right leaf, segmented two-finger shank | 4 / 3 / 3 / 2 / 3 / 2 | 2.70 | PARTIAL | WARN (flow) | occluded leaf lost; petal layers flattened; 2.6 M faces (decimation did not reach 500 k) |
| CB11 | open lattice dome on a split shank, but flat | 4 / 2 / 3 / 4 / 2 / 2 | 2.70 | PARTIAL | **FAIL** (thickness: bars p5 0.20, 4.6 mm² < 0.18) | bombé lost; facets lost; bars under the floor |
| CB13 | signet body and emblem right; lettering illegible | 4 / 4 / 3 / 4 / 4 / 2 | 3.50 | **MATCH** (judge's own call: partial) | WARN (flow) | lettering illegible; intaglio → soft relief; enamel groove lost |
| CB16 | lumpy "bulldog" head, oversized ring bail, drops fused | 4 / 2 / 2 / 2 / 2 / 1 | 1.90 | **DIFFERENT** | **FAIL** (clearance: 0.037 mm fusing gap) | identity lost; articulated drops fused |
| CB17 | pair fused into one object; tassels rigid bars, splayed | 4 / 1 / 2 / 1 / 1 / 1 | 1.30 | **DIFFERENT** | WARN (thickness 0.7 mm² thin, flow) | pair fused; no links/findings; inlays lost |
| CB18 | two separate chandeliers of welded interlocking circles | 4 / 3 / 4 / 4 / 3 / 2 | 3.40 | **MATCH** | **PASS** | omega clip absent; a few circles short |
| CB21 | open cuff, pavé head one end, pavé tail the other | 4 / 4 / 4 / 2 / 3 / 2 | 3.25 | **MATCH** | WARN (flow) | pavé as texture; head small and soft |

**Totals:** judge **6 MATCH / 4 PARTIAL / 2 DIFFERENT**. Castability **1 PASS / 8 WARN / 3 FAIL**.
Stone seats are present on **0 of 9** pieces that have stones.

Nominal weight in 18k yellow, at the nominal size, so indicative only (`results.json`):

| | CB16 | CB21 | CB17 | CB05 | CB08 | CB13 | CB01 | CB09 | CB02 | CB03 | CB11 | CB18 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| grams | 62 | 58 | 19 | 17 | 14 | 14 | 14 | 12 | 10 | 9 | 4 | 3 |

Flow is WARN or FAIL on 11 of 12, because the AI figures are solid.

Reading the table:
1. **Form is no longer the bottleneck on rings and cuffs.** Coils, bypasses, spike arrays, lattices, relief
   faces and the cuff came through. Phase 0 predicted that "fine detail is procedural"; this set confirms it at
   a higher difficulty. Tripo's misses are the parts a designer would engineer anyway.
2. **Multi-part pieces fail outright** (CB16, CB17). These are the only DIFFERENT verdicts.
3. **The castability fails are all fixable by construction:**
   - CB11: lattice gauge
   - CB02: necks between segments
   - CB16: a fused bail gap
   None means the design is impossible.
4. **The judge disagreed with itself once** (CB13: the rule says MATCH, the judge's own call is PARTIAL),
   in the accepting direction (Gap 9).
5. **The budget counter needed a fix during the run.** The account balance is shared with other workflows
   (in the first generate run the balance fell by 460 for 7 tasks that consumed 40 each: 180 went to other jobs
   on the same key, most likely PR #46's `job` runs). The bench now counts
   each task's own `credits_consumed`, across runs. `tools/tripo_generate.py` still uses balance deltas: safe,
   but it over-counts when other jobs run.

## 4. Engine gaps, ranked

The rank combines how many complex pieces a gap blocks (readings + results) with how badly it fails.
**Each issue has a complete brief and an acceptance test on these same meshes, with no new credits** (ledger #49).

| # | Gap | Blocks (photos) | Evidence on the 12 | Issue |
|---|---|---|---|---|
| 1 | **Freeform pavé**: seats and beads on a sculpted, doubly curved surface | 12 / 20 | pavé melted on all 7 pavé pieces; stones ≤ 2 on all; `seats.py` does only plane/cylinder | [#67](https://github.com/ahmadmhdnabilalzain-bot/jewelrycad-hybrid/issues/67) |
| 2 | **Multi-part, articulated and paired pieces** (tassels, drops, links, pairs) | 5 / 20 | both DIFFERENT verdicts (CB16, CB17); pair fused; drops fused; clearance FAIL | [#68](https://github.com/ahmadmhdnabilalzain-bot/jewelrycad-hybrid/issues/68) |
| 3 | **Set stones and colour inlays** recognised and cut (eyes, cabochons, enamel, onyx) | 11 / 20 | eyes lost (5), cabochon merged (CB05), enamel stripes as ridges (CB05), groove lost (CB13) | [#69](https://github.com/ahmadmhdnabilalzain-bot/jewelrycad-hybrid/issues/69) |
| 4 | **Open and non-circular shanks** sized exactly (bypass, coil, two-finger, cuff) | 8 / 20 | 7 of 12 generated have one; the forms MATCH but cannot be sized | [#70](https://github.com/ahmadmhdnabilalzain-bot/jewelrycad-hybrid/issues/70) |
| 5 | **Openwork, lattice and repeated segments made castable** (gauges, necks, layers) | 9 / 20 | CB11 thickness FAIL (bars 0.20), CB02 flow FAIL (24 feeders), CB09 petals flattened | [#73](https://github.com/ahmadmhdnabilalzain-bot/jewelrycad-hybrid/issues/73) |
| 6 | **Hidden-side and off-angle inference** (multiview, conventions) | 6 / 20 | CB05 head misread, CB09 leaf lost, CB08 shank invented | [#75](https://github.com/ahmadmhdnabilalzain-bot/jewelrycad-hybrid/issues/75) |
| 7 | **Detail below 0.5 mm:** lettering, intaglio, chasing, bright-cut | 8 / 20 | CB13 lettering illegible, CB08 letters soft, CB11 facets lost | [#76](https://github.com/ahmadmhdnabilalzain-bot/jewelrycad-hybrid/issues/76) |
| 8 | **Lightening and feeding of solid sculpted figures** | 12 / 12 sculpts are solid | flow WARN/FAIL on 11 of 12; 9–62 g nominal | [#77](https://github.com/ahmadmhdnabilalzain-bot/jewelrycad-hybrid/issues/77) |
| 9 | **The design judge on complex pieces** (legibility, seats, parts, real renders) | all | CB13 rule-vs-judge disagreement; point splats cannot show seats; pairs judged as one | [#78](https://github.com/ahmadmhdnabilalzain-bot/jewelrycad-hybrid/issues/78) |

Why this order:
- **Gaps 1 and 3** decide whether a factory can set the piece at all. Without them, no complex pavé design
  ships.
- **Gap 2** is the only source of DIFFERENT verdicts.
- **Gap 4** is the step from "looks right" to "fits the customer".
- **Gaps 5–8** turn WARN/FAIL into PASS and fix fidelity.
- **Gap 9** keeps the judge honest as the parts get finer.

Already tracked elsewhere and not duplicated here:
- Blender renders (#62)
- the render judge (#63)
- castability on designer files (#66)
- soft-karat minimums (#34, PR #58)
- weight variants (PR #41)
- findings (PR #51)
- the Tripo cache and benchmark policy (PR #61), which already plans to include the bench-complex-v1 designs;
  the 12 paid GLBs and their exact uploads are on the release for its backfill

## 5. Protocol and limits

- **No blind target exists for these photos.** They are public product shots with no designer STL, so the
  score is the photo-vs-model judge plus software castability, as for a real customer.
- **The judge is a Claude session.** Each sheet shows the photo next to the candidate, so blinding by id
  would not hide anything. The scores follow the calibrated rubric; the judge's own overall call is recorded
  next to the rule's verdict.
- **Sizes are nominal.** Each mesh is scaled to the category's typical largest extent (ring 22–26 mm, pendant
  40, earrings 35, bracelet 68), so grams and absolute gauges are indicative. Castability ratios (necks,
  transitions) and the topology do not depend on scale.
- **One Tripo sample per design.** Run-to-run variation is not measured (ledger #49: no paying to learn).
- **Holdout untouched.** `holdout_targets.zip` was never downloaded, and the blind holdout was not touched.

## Reproduce

```bash
# no credits (data from release bench-complex-v1)
uv run python tools/bench_complex.py evaluate --work bench   # needs bench/{photos,tripo,manifest.csv}
uv run python tools/bench_complex.py report --work bench     # table from results + recorded judgments
uv run python tools/test_bench_complex.py                    # offline self-check (CI)
# Ubicloud: Actions → bench → fetch | probe | generate | evaluate
```

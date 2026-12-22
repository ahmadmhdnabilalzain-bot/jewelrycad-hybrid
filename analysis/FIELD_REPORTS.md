# Factory field reports → rule candidates + regression cases (PLAN Phase 6.3, issue #133)

> 2026-12-22: feeder counts and the limit 21.85 below predate the re-baseline. The limit is `castability.MAX_FEEDERS` (16) and
> dragon measures 13 (`engine/castability_proven.json`), so a piece called near the limit here is over it.

There is no test factory (ledger #30). The only feedback from real casting is a customer's factory reporting a
problem on a delivered order. This loop turns each report into:
- a re-check of the delivered file;
- a **rule candidate** that is never applied by itself;
- a **regression case** the engine must keep satisfying.

## The loop

1. **Report.** The web app's "Report a casting problem" form on a delivered order sends:
   - a plain-language category;
   - the karat actually cast;
   - the printer/resin (optional);
   - the part (optional): prong, shank, filigree, wall, head, stone…;
   - up to 4 photos and free text.

   The report, its photos and the delivered files stay in the app's private storage. The public issue labelled
   `field-report` carries one ```json block with an opaque `report_id` and nothing else.
2. **Re-check.** `.github/workflows/field-report.yml` runs on GitHub Actions. Nothing starts it by itself (ledger
   #63): dispatch it with the number of every open `field-report` issue. It calls
   `engine/field_report.py recheck`:
   - It reads the report, the delivered STL and its `job_report.json` from `GET /api/engine/reports/<id>` with the
     engine's secret, and refuses a file whose sha256 is not the delivered one.
   - It re-runs `castability.analyse` on it, then `verify` (castability, ring_id, watertight) on that same report.
   - It stores the answer with the order (`POST` to the same address); the same `GET` then carries it as `result`.
   - Nothing of the order reaches the log, an artifact, a release or the issue: this repository is public.
3. **Category → checks → feature** (`CATEGORIES`):

   | Category | Checks that should catch it | Feature measured at the reported spot |
   |---|---|---|
   | porosity | flow, thickness | `flow.starved_mass`: modulus of a thick mass ÷ modulus of the neck feeding it (the neck freezes first, the mass shrinks without feed metal) |
   | incomplete fill | thickness, flow, print | `thickness.thin`: the thinnest wire/plate patch |
   | broken prong, stone loose | thickness, clearance | `thickness.prong`: the thinnest claw/bead |
   | size wrong | ring_id | the delivered ID against the ordered one (±0.05 gate); a piece whose size nobody measured is answered "not measured", never "in tolerance" |
   | surface defect, print failed | print (flow) | `print.min_feature` |
   | other | thickness, flow, print, clearance | none (per-check levels only) |

   The spot is chosen in this order:
   - the reported point, when the report gives one;
   - else the thinnest patch of the reported part's class;
   - else the thinnest of the feature's class anywhere.

   The result says whether the engine **missed** the defect (pass), **warned** about it, or already **failed** it.
4. **Rule candidate.** This is the floor that would have stopped this file. For a thickness feature it is the
   measured value + 0.02 mm, rounded up to 0.01, as the new fail floor (the warn floor is raised to match if it is
   lower). For a starved mass it is 0.95 × the measured ratio as a FAIL-from ratio; today a starved mass only
   warns, with its own feeder point.
5. **Proven-file guard** (`proven_guard`, founder rule #23 / #80). It counts how many of the **47
   production-proven designer files** would FAIL under the candidate.
   - It reads their committed castability reports in `analysis/castability/out`, the same set
     `proven_floors.py` uses. So it runs offline in seconds.
   - It is conservative: when a report's patch list was truncated, the class's 5th percentile is added. That
     can only add files to the FAIL list.
   - **A candidate with even one failing proven file is rejected.** One with 0 may be applied, in a separate PR
     that carries the guard output. Nothing in this loop changes `castability.THRESHOLDS`.
6. **Regression case** (`regression-suite`, kind `field_report`), only for a piece built in code: the suite is a public
   release, so a customer's file never goes there. The PR that applies a candidate carries a synthetic piece with the
   same defect. The case holds the STL plus the level the engine must reach at that spot:
   - **FAIL** when the candidate passed the guard (applying it makes the file fail);
   - else at least **WARN**;
   - for size, the gate's own outcome: an in-tolerance file must stay in tolerance, an off file must fail.

   `engine/regression.py` re-checks field cases on every engine change. A case reads `still_failing`, and opens
   its follow-up issue, until the engine meets it.

## Dry run: 3 synthetic reports

`uv run python analysis/field_reports/dryrun.py` builds the three pieces in code and runs each report through
`field_report.run`. It writes `analysis/field_reports/results.json` (real numbers below, 15–18 s each in
this cloud session).

| | 1. Porosity, 22k pendant | 2. Broken prong, 18k ring | 3. Wrong size, 21k ring |
|---|---|---|---|
| Piece | solid sculpted figure: head Ø7, body 10 × 7 × 6, tail Ø4, joined by Ø1.2 necks, bail | 4-claw head on a 1.8 mm band, one claw Ø0.38 (others Ø0.9) | the same ring with four Ø0.9 claws, delivered 0.03 mm over the ordered ID |
| Castability re-run | WARN: 2 masses need their own feeder (1 severe), 184 abrupt steps | WARN: 1 prong patch under the engine floor; clearance "1 thin prong" | PASS |
| Verify | castability WARN, ring_id n/a (pendant), watertight pass | castability WARN, ring_id 17.195 (error 0.000), watertight pass | ring_id **pass**: 17.195 against 17.165, +0.030, inside ±0.05 |
| Measured at the spot | body mass: modulus 0.999 on a 0.313 neck, **ratio 3.19**, 166 mm³ | **0.377 mm** claw at (1.62, 1.64, 12.83) | ID +0.030 mm |
| Engine | flagged WARN | flagged WARN | delivered a file inside the size gate |
| Rule candidate | starved mass FAILs from ratio **3.03** | prong fail floor 0.33 → **0.40 mm** (warn stays 0.50) | none: sizing, not a castability floor |
| Proven guard | **4 of 47 FAIL**: `20` 7.18, `91` 3.66, `EE1` 3.68, `5 (7)` 3.58. **Rejected** | **0 of 47 FAIL**; the thinnest proven prong is GLBR-0020 0.497. **May be applied** with this proof | n/a |
| Regression case | `flow.starved_mass` ≥ WARN at the body | `thickness.prong` must reach **FAIL** (today WARN, so it reads still_failing) | `ring_id` must stay PASS at 17.165 |

What the three runs show:

1. **Porosity is not a floor problem here.** Designers ship masses on necks up to 7.2 × thinner in modulus, and
   they cast them with their own feeders. So the engine's WARN with a feeder point is the right call, and a
   stricter rule would fail four proven files.
   - The actionable finding goes to the factory: feed the mass at the suggested sprue point.
   - Or it goes to the engine's lighten/hollow step: a 166 mm³ solid lump is also the weight problem of #41.
2. **The prong candidate passes the guard.** No proven claw or bead is under 0.497 mm in the proven files. A
   0.40 fail floor (with the 18k/22k soft-karat warnings of `engine/karat.py` on top) would turn this
   delivered-with-WARN claw into a FAIL. The engine's repair then thickens it before delivery.
   - It is **not applied here**.
   - It is a ready, evidence-backed candidate for a separate PR, once a real report confirms it.
3. **A wrong size on a file inside the gate is a factory or shrinkage question.** The file was right. The case
   guards the measurement itself, so a later engine that delivers the same file off-size fails the suite.

`engine/test_field_report.py` checks the same paths on synth data:
- the issue parser takes an id and nothing else;
- a report end to end against a stand-in for the shop: read with the secret, answered, nothing in the log, and a file
  that is not the delivered one refused;
- the guard on known values: a 0.60 prong floor fails GLBR-0020, a 10-feeder limit fails `dragon` (19), and a
  starved-mass ratio of 8.0 passes;
- the planted Ø0.38 claw is found, gets the 0.40 candidate at 0 / 47, and its case re-runs `still_failing`
  through `regression.rerun_item`;
- an all-Ø0.9 ring reported broken is a **miss**: its 0.92 candidate is rejected by 4 proven files and the case
  stays WARN;
- the size case.

## Web side

- **The form.** "Report a casting problem" sits under the downloads of a paid order (`components/DesignFlow.tsx`
  `ReportProblem`).
- **The API route** is `POST /api/jobs/[id]/report` (`web/lib/reports.ts`). It:
  - validates the category, karat, part, ≤ 4 photos (≤ 8 MB, JPG/PNG/WebP) and ≤ 5 reports per order;
  - stores the report and photos with the order, emails and phone numbers cut from the free text;
  - raises the `casting_report` alert (`web/lib/alerts.ts`): a webhook and the `field-report` issue, with the id only.
- **Playwright** (mock mode, `tests/api.spec.ts`, `tests/flow.spec.ts`):
  - 409 before payment;
  - 400 on a bad category, karat or part;
  - the redaction, and no internal fields in the response;
  - the flow sends a report after the download.

## Open

- The prong candidate (0.33 → 0.40, 0 / 47) is evidence for a separate floor PR once a real report confirms it.

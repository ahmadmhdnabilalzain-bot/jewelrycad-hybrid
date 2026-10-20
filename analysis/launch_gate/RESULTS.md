# Launch gate: current numbers

**Verdict: FAIL.** Run 3, 2026-10-20, engine `eb40087`, workflow `launch-gate` run
[39456100684](https://github.com/ahmadmhdnabilalzain-bot/jewelrycad-hybrid/actions/runs/39456100684), on Ubicloud
standard-16 (64 GB) runners. Cached meshes only: 0 Tripo calls and 0 credits. The full report is on the release
`launch-gate` (`LAUNCH_GATE_REPORT.md`, `launch_gate.json`, `result-39456100684-<id>.json`, `job-39456100684-<id>.json`).
The rule is in [`../LAUNCH_GATE.md`](../LAUNCH_GATE.md). Nothing is excluded: a design that cannot run counts as a
failure.

| Part | Designs | Pass | Declined photo | Escalated | Not runnable | Crashed | Failures | Verdict |
|---|---|---|---|---|---|---|---|---|
| A: stratified hard benchmark | 49 | **0** | 0 | 17 | 32 | 0 | **49** | FAIL |
| B: fresh never-seen set | 0 of ≥ 15 assembled | — | — | — | — | — | — | FAIL (not assembled; it is built after the engine freeze) |

## What blocks it, largest first

The checks listed are each design's attempt-0 failing checks, the report's "First failing" column. Run 3's "Final
failing" column shows the last attempt, which in 7 designs crashed in the shank step and lists every check. Since
`e32c7af`, an escalated job reports its closest attempt instead.

| # | Blocker | Designs | What it means |
|---|---|---|---|
| 1 | **No cached Tripo mesh** | 32: H4, H5, H7, CB04, CB07, CB10, CB12, CB14, CB19, CB20, CB22, CB23, 12 training pairs, N1–N8 | These designs were never generated in the benchmark setting. The one-time budget is in `BENCHMARK_POLICY.md` §2 (about 1,300 credits for these). The gate cannot judge them until they are generated. |
| 2 | **`weight` fails on every ring that builds** | All 10 rings that built at attempt 0 (H1, H2, H3, H6, CB01, CB02, CB03, CB11, CB13, mermaid). Weight is the only failing check on H1, H3, CB03 and CB13. | The delivered grams fall outside the predicted range (`verify.check_weight`). This is the known Phase 3 weight gap (#81): stones are modelled as metal and the AI sections are heavy. No escalation strategy fixes it: the shank rebuild, the recipes and the region rebuilds were all tried. |
| 3 | **Non-ring pieces cannot be built** | 4: CB16 (pendant), CB17 (earrings), CB18 (chandelier earrings), CB21 (bangle) | `engine/job.py` builds rings only ("Phase 3 jobs are rings"), so every attempt stops after `understand`. The non-ring builders exist (`findings.py`, `pendant.py`, `earring.py`, `bracelet.py`, #51), but no job path drives them (#90). |
| 4 | **`watertight`** | H2, H6 (with weight) | The seated mesh is not one closed solid. |
| 5 | **`design_match`** | CB01, CB11, mermaid | The recorded judgment of the Tripo form is PARTIAL for CB01 and CB11. Mermaid has no recorded judgment, so it cannot be verified. |
| 6 | **The whole job fails from attempt 0** | CB05, CB08, CB09 | The first attempt already fails every check (`job`). Their last attempts fail in the shank step, and in CB05 that step stalls for 9–10 minutes. The cause is in `job-39456100684-<id>.json` on the release. |
| 7 | **`castability`** | CB02 (with weight) | Thickness FAIL on the Serpenti, as in the complex benchmark. |

## What the escalation did

- Every runnable design went through the base ladder and then the escalation ladder. Up to 10 attempts ran per
  design: region_surface_pave, region_lattice and region_shank, then recipes (solitaire, halo, eternity_band,
  pave_band, pendant_with_bail, stud/drop earring, tennis_bracelet), then split_parts. `tripo_multiview` did not
  run, because a gate run allows 0 Tripo calls.
- No design passed, so all 17 runnable designs ended `escalated`. A customer would have seen "your design is being
  finalized" and an ETA, and would not have been charged. Each escalated job is now a regression item on the release
  `regression-suite`.
- Follow-up issues (label `launch-gate`) cover one building block each, plus one for the designs that are not
  runnable.

## Infrastructure found on the way

- **Runs 1–2** lost their runners in the export step: on 32 GB in run 1, then again on 64 GB in run 2.
  `export.min_wall_estimate` cast 3,000 rays in one batch, which needs more than 12 GB of ray-triangle candidates on a
  500k+ face mesh. It now casts them in 100-ray chunks: on 1 M faces this peaks at 1.3 GB and gives the same wall.
  The gate also runs each design under a 52 GB address-space cap, so a runaway step fails its attempt instead of
  taking the runner down.

## Next steps, in the order that moves the gate most

1. Generate the 32 missing benchmark meshes once, through the cache (§2 budget). The gate cannot judge these
   designs until then.
2. Fix weight (#81): stones out of the metal volume, AI section thinning, and the weight-range model.
3. A non-ring job path (#90) that uses the merged Phase 4 builders.
4. Make CB05, CB08 and CB09 build at attempt 0 (the shank step), and stop later escalation attempts from crashing in
   the shank step (`split_parts`, `region_shank`).
5. Once part A has zero failures: freeze the engine, assemble the fresh set of 15 or more (part B), and run the gate
   with `--vision anthropic`.

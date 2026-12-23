# Launch gate: log of the development runs (October 2026)

Notes written while the gate was started by pushes, newest first. All are partial or recorded-judge runs of older
engines: none is a gate result. Since then a run is described by its inputs (`.github/workflows/launch-gate.yml`), not
by a file in this folder.

- run 18 (#312, partial): the CB gate subset with job.step_finish on the Tripo skin (branch claude/builder-a-finish-step).
  CB07/CB08/CB14 (run 12) and CB05 (run 16) delivered before the finish step; this checks they still deliver with it
  applied and its guards (ID, castability, volume, watertight) passing. CB01 OOMs in `seats` at 13.9 GB in a 16 GB cloud session.
- run 17 (#241, partial): fivestone with the bar ring rebuilt on the main path, the band's waist outside the bar ends (engine/bar_ring.py WAIST; fivestone+bar_ring judged MATCH).
- run 16 local: H6 DELIVERED at attempt 0 (MATCH 3.70, ID 17.315, 5.46 g, 1 watertight body, castability WARN,
  6 catalogue renders). Both designs verified locally (gate runners congested); the only: line is removed.
- run 16 local re-check on aa844da (main 9852dea merged), final preset, 0 credits: mermaid DELIVERED at attempt 1 via
  retry.plan_regions (design_match vetoed by the pavé-seat signal -> rebuild_region ['surface_pave']), no failing check:
  MATCH 3.70, ID 17.320, 13.65 g, watertight 880.9 mm3 1 body, castability WARN, 7 catalogue renders.
- run 16 (#142, partial): mermaid + H6 on the fixed head. Local guarded jobs in a cloud session, 485a48c, 0 credits:
  H6 delivered at attempt 1; mermaid failed only design_match on every attempt (measured pavé seats 28 vs 150 read, a
  DIFFERENT signal) and its region_surface_pave rung crashed (KeyError 'cover', fixed here, from #268). With the fix,
  surface_pave lays 60 stones, 70 pits measured (PARTIAL), and mermaid is DELIVERED (MATCH 3.70, ID 17.322, 14.55 g,
  castability WARN). rebuild_region now names surface_pave when the pavé-seat signal vetoes design_match.
- run 16, local on d55412c (only the cover fix, not plan_regions): mermaid delivered at attempt 2 via the
  escalation's region_surface_pave rung (attempt 1 failed design_match only).
- run 16b (#275, partial): run 16 sat queued on the suspended runners; re-run on GitHub Actions (main #272 merged in).
- run 16 (#275, partial): CB05 with the photo guard (the photo shows its bore; the tiger stands 1.13 x ID there, so it is
  not shrunk) on the current lighten (locally 29.8 g recommended, accepted 3.2-31.4); CB04 re-checked under the guard.
- run 15 (#135, partial; #270 is run 14): CB04 with the figure envelope (job.FIGURE_RISE_MAX): the lions stood 1.46 x ID on Tripo's invented bore (48 g).
- run 14 (#142, partial): mermaid with its first recorded judgment (Tripo form, MATCH 3.70) and H6 after #225's seat rule.
- run 14 first try = 39625553238: both design jobs lost their runners (account suspended, ledger #56); re-run on GitHub Actions.
- run (#141/#143, partial): local gate jobs on 3aee44f (main 47ebb90 in): CB07 delivered attempt 1 with the rigato rails;
  CB13 fails only design_match (recorded Tripo-form judgment, predates #233); the only: line is removed.
- run 14 (#141/#143, partial): the texture step in the job (job.step_texture, seats guarded; a pinch the input had no longer vetoes it), on GitHub Actions.
- run (#260, partial): local guarded job on 2f43201 (main 47ebb90 merged in; CI runners cancelled): pass, delivered at
  attempt 3 region_pave_dome (MATCH 3.00, 6.93 g, castability WARN flow only, 8/8 catalogue); the only: line is removed.
- run (#260, partial): pavedome re-run on GitHub Actions after main (#272) merged in; run 39646425573 on 1acf6a8 was cancelled before it started.
- run (#260, partial): pavedome after the phased lattice and the count as seen (a1 0.8, 278 stones); local attempt on 844f6e9: pass.
  (run 39641036770 on 844f6e9 was cancelled with its plan job still waiting for a runner)
- run (#260, partial) = 39618854075: pavedome after the low beads and the crown field to the tile sides: pass,
  delivered at region_pave_dome (MATCH 3.00, 6.97 g, castability WARN flow only, 6/6 catalogue); the only: line is removed.
- run 13 (#245, partial): N4 with the bypass rebuilt on the main path (attempt 1; engine/bypass.py, N4+bypass judged MATCH).
- run 12 = 39591385376 (#209, partial: CB08 CB14 mermaid H2): CB08, CB14, H2 pass; the only: line is removed,
  so the next RUN change is a full run. Per-run files: launch-gate-run-<run id> (#249).
- run 11 (#209, partial): CB08 with the sealing kept out of the finger hole; CB14, mermaid, H2 re-checked (watertight).
- run 10 = 39570209650: CB08 delivered for the first time; only ring_id failed (16.449 against 17.320).
- run 10 (#209, partial): CB08 after the hidden-shank completion in step_canonicalise (Tripo made only the face).
- run 9 = 39558665442: CB04 gets through the finger hole (weight only); CB08 still had no hole.
- run 9 (#209, partial): CB04 after the nominal-window seed fix (shank._mic_2d), CB08 (same missed-bore signature).
- run 8 (#209, partial): CB14 after the ball sealing, CB05 after the cabochon girdle fix. Run 7 = 39544015677
  (H2, CB07 pass; CB13 and mermaid now watertight); run 6 = 39540143939 was cancelled (pending, no jobs).
- run 7 (#209, partial; main merged in): the ring-delivery fixes on the designs they target; CB04 waits for #212's scale bound.
- run 6 (#181): CB12, CB19, CB20, N1-N8 added from gate-meshes (49 of 49 runnable), recorded gate judgments

## Part C

- part C run 1 (#196): 13 runnable training pairs + 7 holdout engine sides, 0 Tripo credits run 2: designer extraction fixed

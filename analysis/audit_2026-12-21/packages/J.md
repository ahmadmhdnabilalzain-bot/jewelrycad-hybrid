# Package J: Tests, docs, knowledge base, housekeeping

31 items: 0 P0, 3 P1, 17 P2, 11 P3

## JUDGE-13 (P1, test, CONFIRMED) "Phase 2 exit met" rests on 24 clean synthetic renders; on real designer photos the reader missed the target

- **Where:** `analysis/UNDERSTANDING_CALIBRATION.md:3`
- **Evidence:** Computed one-sided 95% lower bounds: 24/24 -> 88%, 18/18 -> 85%, 23/23 -> 88%. On the 29 designer images: counts 20/25 (80%), settings 18/23 (78%), main stone size median error 17%. 15 of 58 readings were wrong and 13 of those 15 were at or above the 0.6 confidence threshold, so the re-read step would not fire. The document discloses the synthetic caveat; the headline does not. No customer photo has ever been scored.
- **Effect:** At 95% per-design reading accuracy the chance of 49/49 is 8%; reading errors alone can block the launch gate while the phase is marked done.
- **Fix:** Re-open the exit: score the live reader on real photos with known truth, and add a second check (independent second reading; build-vs-photo stone count) instead of trusting self-reported confidence.
- **In #334:** . **Effort:** M

## TESTS-08 (P1, test, TRACED) No test that the delivered renders show the delivered piece

- **Where:** `engine/test_render_step.py:70`
- **Evidence:** test_render*, test_verify and test_job check file existence, size > 1000 bytes, look metrics and stored verdicts; test_render.py:454 checks a silhouette helper on synthetic offsets only. No test (or check) compares a render's silhouette with the projected delivered STL, so a stale or other job's PNGs pass.
- **Effect:** Customer approves pictures of a different piece than the factory receives.
- **Fix:** Add verify check + test: project delivered STL+stones with each view's camera from render_report (render.silhouette_mask), IoU with render alpha >= 0.95; store sha256(STL) in render_report and require equality. Test: swap in another ring's PNGs -> fail. Run it in the real-render CI job of TESTS-04.
- **In #334:** . **Effort:** M

## TOOLS-12 (P1, test, TRACED) The blind holdouts are spent: rules were changed after seeing their scores, and the open PRs also commit measurements of the sealed files

- **Where:** `analysis/DESIGN_INTENT.md:235` (also reported as DOCS-08, CAD334-08)
- **Evidence:** DESIGN_INTENT.md:235-293 says round 2 is not blind; PHASE3_RESULTS.md:47 and 169 say the holdout was revealed. pr334/385/386 add tools/holdout_rings_learn.py, which loads the sealed targets, and commit its output knowledge/design_grammar/holdout_rings.json (16.8 kB); track_h_bar.py:265 prints the sample's own designer numbers beside ours. No engine code reads that file. phase0 score stages can be re-run without limit.
- **Effect:** H1-H7 scores no longer estimate performance on unseen designs, yet LAUNCH_GATE.md still counts them as blind.
- **Fix:** Do not merge holdout_rings.json, holdout_rings_learn.py or the own_designer block of track_h_bar.py. Relabel H1-H7 "seen" in benchmark.yaml and LAUNCH_GATE.md. Make a new sealed set, stored privately (TOOLS-01), with a reveal ledger analysis/holdout_reveals.json; score_phase0.load_target refuses a second reveal for the same set without a new freeze commit. CI test: no file under knowledge/ or engine/ names a holdout target.
- **In #334:** ; none (made worse by #334, #385, #386). **Effort:** M

## DOCS-05 (P2, workflow, CONFIRMED) Knowledge numbers were never checked against an opened source, including hallmark fineness and casting limits

- **Where:** `knowledge/expert/gold_production/validate.py:1`
- **Evidence:** Validator output: hallmarking.csv opened 0 / search-excerpt 70 / derived 3; printers.csv opened 0; factory_file_requirements.csv opened 0 (121 excerpt, 20 derived); bench_setting rules_*.csv 100% search-excerpt; stone_types/README.md §0: no page could be opened.
- **Effect:** Legal hallmark and casting instructions can be printed from a search snippet.
- **Fix:** Before launch, open and record the source for every value the engine prints or gates on (hallmark fineness/marks, stone-in-place temperatures, min gauges); add an `evidence: opened` requirement in the validators for those keys.
- **In #334:** . **Effort:** M

## DOCS-10 (P2, workflow, TRACED) README, CHECKPOINT and other docs tell agents and readers things that stopped being true

- **Where:** `README.md:467`
- **Evidence:** README: coordinator merges ready PRs every 15 min (l.~510) and 'Updates' digest every 15 min marked ✅ — every workflow is dispatch-only since #63; 'Secrets: TRIPO_API_KEY' (workflows also use ANTHROPIC_API_KEY, REPLICATE_API_TOKEN, ENGINE_CALLBACK_SECRET); 'Playwright smoke tests in CI'; no mention of the one-hour limit (#72) or no-runs rule (#71). web/README.md:14 and ENGINE_CONTRACT.md:8 say mock is used until engine.yml is on main (it is). CHECKPOINT body still says project stopped, resume by re-enabling routines with ≤8 agents (contradicts #63/#64), read rows #1-#62. BENCHMARK_POLICY.md:98,104, workflow headers (bench, synth, engine, job, inlays-hidden, render, tripo-cache) and RENDER_LIBRARY/INLAYS docs say a push of a RUN file starts a run.
- **Effect:** Agents re-enable paused routines, wait for merges/runs that never happen, or skip current rules (ledger #25 wants GitHub to be the accurate source).
- **Fix:** Rewrite the README status section with date and rows #63-#73; replace CHECKPOINT with a current one (or a one-line pointer to the ledger); delete every 'push of RUN starts' sentence and the dead `if: push` jobs; remove the coordinator/15-minute claims.
- **In #334:** . **Effort:** M

## DOCS-11 (P2, bug, TRACED) README says Phase 2 and Phase 3b exits are met; PLAN says both are not met

- **Where:** `README.md:257`
- **Evidence:** README.md:257 'Phase 2 exit is met' and :188 'Phase 3b exit is met (5/5)'; PLAN.md:173 (stone count 80%, setting 78%) and :207 (render judge 2/5) say not met. Phase 2 'met' is synthetic-only (JUDGE-13); 3b was reached on tuned designs (JUDGE-15).
- **Effect:** Readers think understanding and renders are done.
- **Fix:** In both files state one status with its scope: 'Phase 2: met on synthetic pieces only; on real photos stone count 81% (not met)'; 'Phase 3b: met on 5 tuned designs, no held-out check'.
- **In #334:** . **Effort:** S

## DOCS-12 (P2, workflow, TRACED) Ledger rows shown done or running have no working mechanism, and several rows are not met

- **Where:** `FOUNDER_INSTRUCTIONS.md:46`
- **Evidence:** #32 ✅ live status issue and #37/#44 (coordinator, 15-min updates) depend on status.yml/coordinator.yml which are dispatch-only since #63. #45 deadline 25 Oct passed, still 🔄. Not met: #1 and #50 (launch_gate/RESULTS.md: FAIL, 11/49; CAD path 0/49 per #334 docs), #52/#54/#58 (PART_C.md: FAIL, designer preferred 11/11), #59 (main run_job has no cad parameter, so the Tripo mesh is still delivered), #19 (change requests, JUDGE-05), #28 (sources unopened), #41-#43 web options still 🔄, #72 (CPU renders alone about 4.6 h, RENDER-04), #73 (private storage not built). #68 is met: all 68 runs-on are ubuntu-latest, Namespace appears only in historic ledger text.
- **Effect:** The founder's ledger overstates progress.
- **Fix:** Add a status 'not met' and apply it to these rows; mark #32/#37/#44 superseded by #63 or run the updates from the session; record met/not met with the evidence path per row.
- **In #334:** . **Effort:** S

## GEOM-11 (P2, test, TRACED) The "47 designer files, 0 FAIL / 7 raw Tripo, all FAIL" check reads committed JSON reports; it never runs castability.py on a mesh

- **Where:** `engine/test_castability.py:205`
- **Evidence:** Section 7 globs analysis/castability/out*/*.json and asserts their stored verdicts; proven_floors.py --check re-derives the table from the same JSONs. A change to the measuring code leaves it green. The synthetic cases grade a shank only for uniform bands, and the sealed-void case is a cube, so GEOM-01 and GEOM-06 are untested.
- **Effect:** The calibration that founder rule #23 rests on can drift with no red test.
- **Fix:** Run 3-4 small designer files live and compare with the committed extremes; add the 0.30 mm side, bottom notch and flat-void cases.
- **In #334:** . **Effort:** M

## GEOM-12 (P2, test, CONFIRMED) The open-hole test uses a hole of radius 0.06 mm at pitch 0.05, the only size the remesh can close

- **Where:** `engine/test_repair.py:58`
- **Evidence:** test_repair section 4: hole < 0.06, voxel_or_manifold_remesh(pitch=0.05), then repair(broken) asserts only path and watertight, not volume. With r 0.3 the result is 0.4 mm3 (GEOM-02).
- **Effect:** Hides GEOM-02.
- **Fix:** Add r 0.3 and 1.0 cases and assert the volume within 2 %.
- **In #334:** . **Effort:** S

## JUDGE-14 (P2, test, TRACED) The judge's two-deviation rule is called out-of-sample but was tested on the same sheets it was tuned on

- **Where:** `analysis/JUDGE_COMPLEX.md:229`
- **Evidence:** The rule was added after round A to remove its one false MATCH (rg180 vs rg188). Round B re-judged the same 138 comparisons with new judges, so it tests judge repeatability, not new designs. 0/90 false matches has a 95% upper bound of 3.3% (0/61 hard: 4.8%). JUDGE_RUBRIC_V2 round 3 had 1/58. The laid-flat 3/3 was also reached after redesigning the sheets on the same 11 cases.
- **Effect:** The false-MATCH rate at launch is less certain than "0 of 90" reads.
- **Fix:** Freeze the rubric and score a fresh set of near-miss pairs once; report intervals.
- **In #334:** . **Effort:** M

## JUDGE-15 (P2, test, TRACED) Render exit was reached on the tenth tuning round over the same five designs

- **Where:** `analysis/RENDER_JUDGE_CALIBRATION.md:363`
- **Evidence:** Rounds: 2/5, 3/5, 4/5, 4/5, 2/5, 4/5, 4/5, 3/5, (9 unscored), 5/5, with colour and sharpening tuned to these pieces between rounds. Two judges disagreed on the panther hero in round 7. 5/5 has a 95% lower bound of 55%. Yellow gold only, so white and rose gold were never scored.
- **Effect:** Catalogue quality on unseen designs and other gold colours is unknown.
- **Fix:** Score one untouched set covering white and rose gold with the live API judge.
- **In #334:** . **Effort:** M

## JUDGE-16 (P2, test, CONFIRMED) The CI check of the render calibration cannot fail when the judge changes

- **Where:** `engine/test_render_judge.py:150`
- **Evidence:** I replaced render_rubric_verdict with "always CATALOGUE" and made judge_render raise; the test still passed, because it re-counts verdict strings stored in the JSON. It also returns silently if the file is missing. test_blind_v5_round_meets_the_phase2_exit likewise only re-counts stored booleans.
- **Effect:** A rule or threshold change that breaks calibration stays green.
- **Fix:** Recompute each verdict from the recorded scores with the current rules; fail if the file is missing.
- **In #334:** . **Effort:** S

## JUDGE-22 (P2, workflow, TRACED) PR #386 calls it the "calibrated API judge", but only Claude sessions were ever calibrated

- **Where:** `analysis/JUDGE_INDEPENDENT.md:3`
- **Evidence:** JUDGE_CALIBRATION.md l.123-129 and l.297: the API re-run of the 94 sheets is still to do and the provider is to be accepted only at 87/87. judge_sheets and compare.AnthropicProvider also use different prompts and image layouts under one label.
- **Effect:** Scoreboard numbers would carry a calibration claim nobody has tested.
- **Fix:** Run the 94 + 138 calibration sheets through judge_sheets first and store the result next to the label.
- **In #334:** . **Effort:** S

## ORCH-30 (P2, test, TRACED) The stone_seats test uses a mismatch the pipeline cannot produce; no test has an uncut or missing seat

- **Where:** `engine/test_verify.py:100`
- **Evidence:** The failing case sets setting='bezel' by hand, while step_seats copies the policy value. test_job.py:213 asserts gems_placed == 1 on a 13-stone design with every step ok.
- **Effect:** The suite stays green over ORCH-01 and ORCH-02.
- **Fix:** Add: uncut centre, unplaced accents, missing inlay stone, two bodies, 1 of 6 renders; each must fail.
- **In #334:** . **Effort:** S

## ORCH-32 (P2, test, TRACED) Ladder tests use verifiers that return every check, so the deferred-render ranking is never tested

- **Where:** `engine/test_retry.py:57`
- **Evidence:** gate() always returns all V.CHECKS and a custom verifier disables deferral; test_render_after_the_checks covers one attempt only. No test covers an unverifiable check or a decline after attempt 0.
- **Effect:** Hides ORCH-07, 08 and 09.
- **Fix:** Port orch3.py's three scenarios.
- **In #334:** . **Effort:** S

## STONES-12 (P2, bug, TRACED) The max_stones cap is applied before clashing and plate-less stones are dropped, so fields come out under the count

- **Where:** `engine/surface_pave.py:1112`
- **Evidence:** l.1112-1117 cut P to max_stones; girdle_clashes (1124) and exclude_near (1126) drop more after it and nothing refills from the stones cut away.
- **Effect:** Fewer stones than read/quoted although there was room.
- **Fix:** Move the truncation below the exclude_near filter (on keep). Self-check: region holding 60, max_stones 40, one exclude point: 40 stones.
- **In #334:** . **Effort:** S

## STONES-13 (P2, bug, TRACED) Beads are counted as planned, never checked on the metal; a bead off the field edge is silently dropped as a chip

- **Where:** `engine/surface_pave.py:1249`
- **Evidence:** surface_pave calls bead_sites(..., region=None), so pass 3 puts border beads anywhere round an edge stone; apply() (1337) removes bodies < 0.5 mm3 (a bead is about 0.05-0.1 mm3) and only returns a count. complex_seats.measure copies rep['beads_per_stone'] and has no rule on it, so a stone with 0-1 real beads is 'ok'.
- **Effect:** Edge pave stones with one or no bead: they fall out after setting.
- **Fix:** Pass `region` to bead_sites; in measure(), for every seat count beads whose tip centre is inside the final metal and over the girdle; problem when any stone has < 2 (bead/shared) or < 3 with none opposite. For the CAD path add the same row to stone_checks (its cradle test already refuses 1 and 2 adjacent claws: probes/st_one.py). Self-check: a field on a plate edge reports the unheld stones.
- **In #334:** . **Effort:** M

## TESTS-03 (P2, test, CONFIRMED) Symmetry metric is only tested on a perfectly symmetric torus: a metric that always returns 1.0 passes

- **Where:** `engine/test_finish_metrics.py:63`
- **Evidence:** In the scratch copy finish_metrics.symmetry was replaced by `return score 1.0, error 0.0`; test_finish_metrics.py: 'all checks passed', exit 0. symmetry() also swallows every exception into {'error':...}.
- **Effect:** House-level/launch-gate symmetry grading could silently go blind.
- **Fix:** Add a negative: torus with one off-plane boss (e.g. sphere r=2 unioned at (6,7,0)) must give error_mm > 0.2 and score < 0.9; assert 'error' not in s.
- **In #334:** . **Effort:** S

## TESTS-05 (P2, test, TRACED) Existing tests that pin behaviour other findings report as bugs; each must change with its fix

- **Where:** `engine/test_seats.py:97`
- **Evidence:** (a) test_seats.py:97-98 asserts prong tip = 0.8 and within 0.6-1.0 (STONES-04: fix raises it). (b) test_retry.py:124 asserts ('switch_holder','failed') 'cut_seats=False exists today' (ORCH-02). (c) test_judge.py:495 asserts gate-less judgments keep their verdicts (JUDGE-12). (d) test_bracelet.py:25-27,50,61 assert the open slot/tab dims and pitch 5.37 (SURFACE-01 captive joint). (e) test_verify.py:29,89: the 'all checks pass' job claims a 6.5 mm prong centre on a bare torus with no stone or seat (ORCH-01: once verify reads the mesh, make_job must build a seated head).
- **Effect:** Fixes turn CI red, or a fixer keeps the old value to keep it green.
- **Fix:** In the same PR as each fix: (a) assert metal above girdle top and tip >= 0.35 above it for d=2..10; (b) assert no attempt ever has cut_seats False (or the rung is 'unavailable'); (c) assert missing gates => not MATCH for rubric_version>=3; (d) assert a neighbour link cannot be translated free in any direction with its pin placed; (e) make_job's good mesh = a ring with a real seated 6.5 head, plus a negative with the seat filled.
- **In #334:** . **Effort:** S

## TOOLS-17 (P2, test, CONFIRMED) Two long CAD tests run twice in every CI run

- **Where:** `engine/test_cad_shanks.py:1`
- **Evidence:** engine/test_cad_shanks.py and engine/test_cad_ornaments.py only runpy the files in engine/cad/, which ci.yml now also runs by its own glob. CI log 40343800446: 188 s + 230 s and 175 s + 179 s.
- **Effect:** About 6 min of wasted runner time per CI run.
- **Fix:** Delete both wrapper files. Self-check: tools/test_ci_shards.py asserts no test file in engine/ only runpys another test.
- **In #334:** . **Effort:** S

## DOCS-07 (P3, bug, TRACED) Knowledge rules contradict each other and the code (face cap, prong floor, densities, shrinkage, hole size, karat scaling)

- **Where:** `knowledge/expert/cad_workflow/production.yaml:1`
- **Evidence:** max_faces 500000 (also metals vs_designer_files 'decimates to <=300-500k', printer_profiles header <=300k) vs gold engine_defaults face_cap 5,000,000 and ledger #57; production prong_min 0.45 vs castability warn 0.50/fail 0.33; platinum 950 21.4 vs 20.7 in export/castability; castability own densities (18k white 14.7, 14k 13.1) vs gold YAML 16.0/13.07; shrink range 1.02-1.05 vs 1.015-1.02; finishing_allowance warn not implemented; min hole 0.35/0.4/0.5 in three files; stone_policy.karat_scale (cube root of HV, 18k=135) gives bezel 0.515/0.547 at 21k/22k vs karat.py 0.60/0.65.
- **Effect:** Whoever reads one file implements the wrong limit; recommend and policy paths differ.
- **Fix:** One table per quantity: delete the 500k/300k figures; point densities at one module; keep karat.py/gold YAML for karat floors and have stone_policy call it; state one shrink range and one min hole with its source; drop or implement finishing_allowance.
- **In #334:** . **Effort:** M

## DOCS-13 (P3, workflow, CONFIRMED) analysis/audit/ is already the old designer-convention audit; the ledger sends the new report there

- **Where:** `FOUNDER_INSTRUCTIONS.md:79`
- **Evidence:** analysis/audit/ holds AUDIT.md, a01-a10 scripts and outputs from the construction-conventions re-measurement. PR #334's ledger also lacks rows #67-#73 while main lacks #65/#66.
- **Effect:** Reports get mixed up; ledger merge conflict.
- **Fix:** Put the new report in analysis/audit_2026-12/ and merge the ledger rows in order when #334 merges.
- **In #334:** . **Effort:** S

## DOCS-14 (P3, upgrade, CONFIRMED) 57 MB of regenerable .npz arrays and one-off study output are committed; only 25 of 190 analysis scripts are used

- **Where:** `analysis/pairs/scripts_figurative/out:1`
- **Evidence:** HEAD is 188 MB, analysis/ 180 MB; 14 .npz = 57.4 MB (read only by their own study scripts); study folders A1-E, pairs/scripts_*, audit non-md = 30.4 MB (88 scripts); castability heat PNGs 6.4 MB. 25/190 scripts are referenced by engine/tools/workflows. No syntax errors; 31 hard-code a Windows user-profile path and cannot run elsewhere. Root file `7)` is an empty accident (commit af65021, #233).
- **Effect:** Slow clones and runner checkouts; a personal path in a public repo.
- **Fix:** Delete `7)` and the .npz; move study scripts/logs to a release archive keeping every notes.md (knowledge CSVs cite them); move heat PNGs too and fix links in CASTABILITY_CALIBRATION.md. About 94 MB off HEAD. KEEP: analysis/pairs/*.json\|md, */readings.json, judgments, castability/out*.json, launch_gate, benchmark, synth plan and the 25 referenced scripts (engine reads them). Do not rewrite history.
- **In #334:** . **Effort:** S

## DOCS-15 (P3, security)

- Open. Details are withheld while the repo is public and are added with the fix.

## KNOWDATA-12 (P3, bug, CONFIRMED) prong_diameter table is non-monotonic and contradicts CONVENTIONS and seats

- **Where:** `knowledge/expert/bench_setting/engine_defaults.yaml:0`
- **Evidence:** 8.0 mm -> 0.20x = 1.6; above 8 -> 0.15x, so 8.5 mm -> 1.28; CONVENTIONS >=5: 0.85-1.08 and seats.prong_diameter clamps 1.08. Read by no code today.
- **Effect:** Trap for anyone wiring the table.
- **Fix:** Replace the two upper rows with {stone_max: 99, value: 'clip(0.17*stone,0.85,1.08) (karat/stone-type scaling on top)'}.
- **In #334:** . **Effort:** S

## KNOWDATA-13 (P3, bug, CONFIRMED) Outlier and non-monotonic rows: almandine SG 4.97; 0.85 mm 0.002 ct after 0.80-0.85 0.0024 ct

- **Where:** `knowledge/expert/gems_settings/calibrated_sizes.csv:368`
- **Evidence:** SG-016 4.115 (3.93-4.30) vs SG-017 4.97; MEL-003 0.0024 vs MEL-070 0.002; MEL-007 0.0045 at 1.00-1.05 vs MEL-124 0.005 at 0.90-1.10.
- **Effect:** Wrong carat/weight if those rows are picked.
- **Fix:** Delete SG-017; mark vendor duplicates MEL-070/124 as alternates and have readers take one vendor.
- **In #334:** . **Effort:** S

## KNOWDATA-14 (P3, workflow, TRACED) Castability note still says seven designer files FAIL next to its own result of 0 of 47

- **Where:** `analysis/CASTABILITY_CALIBRATION.md:184`
- **Evidence:** Header: 0 of 47 FAIL (7 former FAILs now WARN); a later section keeps 'The 7 FAILs are the same real violations listed in §3' with the §3 FAIL table.
- **Effect:** Agents may re-tighten floors or distrust the gate.
- **Fix:** Label the old table 'first run, superseded'.
- **In #334:** . **Effort:** S

## KNOWDATA-15 (P3, workflow, TRACED) Printer profile header still says default export <=300k faces (contradicts never-decimate rule and 5M cap)

- **Where:** `knowledge/expert/gold_production/printer_profiles.yaml:2`
- **Evidence:** Header line 2; engine seats.MAX_FACES=DELIVER_FACES; ledger #57. production.yaml mesh_export.max_faces 500000 is stale the same way (partly DOCS-07).
- **Effect:** Someone may decimate a delivered file.
- **Fix:** Remove both numbers or point to engine DELIVER_FACES.
- **In #334:** . **Effort:** S

## NOTESA-08 (P3, bug, CONFIRMED) EXPORT_FORMAT still promises a light STL and decimation to 300k; the code does neither

- **Where:** `analysis/EXPORT_FORMAT.md:11`
- **Evidence:** EXPORT_FORMAT.md lines 11-12 and 177: '..._light_mm.stl' is always written, STL decimated above 1M faces/50 MB. export.py:49-52 and 817-821: deliverables are never reduced, over face_cap raises ValueError, LIGHT_FACES is internal only (ledger #57, #280). Same text in pr334.
- **Effect:** Anyone building the web delivery or factory instructions from the contract expects a file that does not exist.
- **Fix:** Delete the light row and the decimation clause; state UPLOAD_NOTE behaviour (full STL by link or zipped; over face_cap the export fails).
- **In #334:** . **Effort:** S

## NOTESA-09 (P3, bug, CONFIRMED) COVERAGE.md shows pave.freeform as missing with no builder; building_blocks.yaml says built

- **Where:** `analysis/COVERAGE.md:29`
- **Evidence:** COVERAGE.md:29 'pave.freeform \| pave \| missing'; knowledge/coverage/building_blocks.yaml pave.freeform: status built, engine seat_detect + complex_seats. The report says it is regenerated by engine/synth.py report and was not. finding.ear_hook, link.chain_clasp, link.hinge, texture.surface are 'built' but never synthesised.
- **Effect:** Capability planning from the matrix is wrong in both directions.
- **Fix:** Run engine/synth.py report and commit; add a synth case for pave.freeform, ear_hook, chain_clasp, hinge and texture.surface (synth: null today) and a test that each built block's status matches the report.
- **In #334:** . **Effort:** S

## TESTS-09 (P3, test, TRACED) Wall-clock assertion in a correctness test

- **Where:** `engine/test_repair.py:118`
- **Evidence:** test_repair.py:118 `assert dt < 30` on whole-file run time; fails on a loaded or slower runner (e.g. if CI is sharded per TOOLS-16) with no code fault. tools/test_bench_complex.py:35,77,95 and test_surface_pave_batch.py:120 skip assertions if committed data files disappear (they exist today); cad/test_ornaments.py texture guard is now dead.
- **Effect:** False red CI, or silent loss of assertions if a data file is moved.
- **Fix:** Print dt instead of asserting; replace `if X.exists():` with `assert X.exists()` in the two files; delete the find_spec('texture') guard.
- **In #334:** . **Effort:** S

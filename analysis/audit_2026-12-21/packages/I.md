# Package I: Launch gate, tools, workflows and CI

35 items: 6 P0, 14 P1, 13 P2, 2 P3

## TOOLS-02 (P0, bug, CONFIRMED) A design that crashes before writing its result is counted with the result of an earlier run (pass)

- **Where:** `tools/launch_gate_local.py:332`
- **Evidence:** Probe: out/CB07/result.json left from an old run with outcome pass, child exits 1 at once -> run_one returned outcome "pass" with metrics exit:1. Lines 332-335 read result.json if it exists and never look at m["exit"] or the file's age.
- **Effect:** The launch gate can say PASS for a design that crashed on this engine.
- **Fix:** In run_one: before watch(), shutil.rmtree(out, ignore_errors=True) and recreate it. After watch(): if m["exit"] != 0 and not m["killed"], force outcome=status="crashed" with the exit code. Put a run nonce (run + engine_sha) into result.json from the child and treat a mismatch as crashed. Self-check in test_launch_gate_local.py: stale pass + child exit 1 -> crashed.
- **In #334:** ; none (#385 checked). **Effort:** S

## TOOLS-03 (P0, bug, CONFIRMED) merge() reads leftover results of an earlier merge, so designs with no result in the bundles count as passed

- **Where:** `tools/launch_gate_local.py:461`
- **Evidence:** Probe: a merge of one bundle with only CB01 into an --out that held an older full merge printed "48 runnable designs have no result (counted as crashed)" but part A had 0 failures and passed True. rdir is never cleared (461-464) and report() globs */result.json. c_merge (545) has the same code.
- **Effect:** A gate verdict built from old engine results; the warning and the verdict contradict each other.
- **Fix:** In merge() and c_merge(): shutil.rmtree(rdir, ignore_errors=True) before writing. In launch_gate.report and launch_gate_c.report take expected_sha and turn any row whose engine_sha differs into crashed ("stale result"). Self-check: merge full bundle, then CB01 only into the same out -> 48 crashed, verdict FAIL.
- **In #334:** ; none (#385 checked). **Effort:** S

## TOOLS-04 (P0, bug, CONFIRMED) Gate says PASS when every photo is declined, or for any outcome word it does not know

- **Where:** `tools/launch_gate.py:255`
- **Evidence:** Probe on G.report: all designs declined_photo -> verdict PASS (A 0 pass/49 declined, B 0 pass/15 declined). All outcomes "pending" -> PASS with 0 pass and 0 failures. Cause: fails only sums FAILURES (line 54, 256), so anything else is silently not a failure. #385 adds render_pending to FAILURES, which closes that one word only.
- **Effect:** LAUNCH_GATE.md:23 says an unjustified decline is a gate bug; the code lets it pass, so launch could be approved with no design delivered.
- **Fix:** report(): ok = every row is "pass" or a declined_photo whose id is in a reviewed list (analysis/launch_gate/justified_declines.yaml: id, reason, reviewer); any other value counts as crashed. Benchmark photos already passed the photo gate, so the list starts empty. For part B require passes >= 15, not designs >= 15. Self-checks: all declined -> FAIL; outcome "pending" -> FAIL.
- **In #334:** ; none (#385 closes render_pending only). **Effort:** S

## TOOLS-05 (P0, bug, CONFIRMED) Later re-runs overwrite failures; uncommitted, partial or recorded-judge runs can still say PASS

- **Where:** `tools/launch_gate_local.py:456`
- **Evidence:** Probe: a full bundle with CB01 escalated and dirty:true, plus a later bundle with only CB01 pass -> 0 failures, part A passed True, dirty True. Lines 455-458 "a later re-run of a design wins"; merge.json records dirty/partial/vision but the verdict ignores them. ENGINE_PATHS (345) leaves out render/, pyproject.toml, uv.lock, analysis/design_intent and the recorded readings, so runs with different Blender code, dependencies or inputs count as the same engine.
- **Effect:** Re-running a flaky design until it passes satisfies the zero-failure rule; the verdict may describe an uncommitted engine.
- **Fix:** merge(): 1) a design with results in more than one bundle takes the WORST outcome (list both); 2) force verdict "NOT A GATE RUN" when dirty, partial, --only, allow_mixed, or vision != {"anthropic"}; 3) ENGINE_PATHS += render, tools/launch_gate_local.py, pyproject.toml, uv.lock, analysis/understanding, analysis/launch_gate, analysis/benchmark, analysis/design_intent. Apply the same rule in c_merge and in #385 tools/scoreboard.py load_results. Self-check: the probe above -> FAIL.
- **In #334:** ; none (#385 checked). **Effort:** M

## TOOLS-06 (P0, bug, CONFIRMED) Part C fidelity, render and A/B scores are replayed from run 39530929612 for any new engine output

- **Where:** `tools/launch_gate_c.py:434`
- **Evidence:** analysis/launch_gate/part_c/judgments.json: 22 entries, all run 39530929612, fields hold no mesh hash, image hash or engine commit. fidelity_score looks up "<id>:engine" only; compare() uses it for whatever the engine built today. launch-gate.yml part C with vision=anthropic still reads these files. Same root as JUDGE-02 (part A), but a different code path and files.
- **Effect:** Three of the nine axes and the engine-vs-designer preference measure an old mesh; a worse engine keeps the old marks.
- **Fix:** Store sha256 of the judged STL and sheet plus engine_sha in each judgment; fidelity_score/render_judge/ab take the current hash and return None on mismatch (the axis already fails on None). c_merge(judgments=dir) must raise if any of the three files is missing instead of keeping the recorded one (565-568). Self-check: judgment with another hash -> fidelity axis not ok.
- **In #334:** . **Effort:** M

## TOOLS-07 (P0, bug, CONFIRMED) Part C counts an escalated (not delivered) job as a pass

- **Where:** `tools/launch_gate_c.py:595`
- **Evidence:** Probe: run("rg154") with an engine job status "escalated", failing castability and watertight, and axes ok -> outcome "pass". Lines 595 and 612 look at the axes only; engine_output (342) falls back to a non-delivered attempt. Refuted part: a castability FAIL alone is still caught by the house_finish axis; other failing checks (design_match, seats, render) are not.
- **Effect:** The engine-vs-designer gate can pass on a design the customer would never receive.
- **Fix:** In run(), score_c and refresh (688): if job status != "delivered" set outcome "not_delivered" (keep the axes for reading) and add it to FAILURES and the counts at 733. Self-check: the probe above -> not_delivered, report FAIL.
- **In #334:** . **Effort:** S

## CAD334-09 (P1, test, CONFIRMED) Track H pass bars do not measure closeness to the designer

- **Where:** `tools/track_h_bar.py:269`
- **Evidence:** bar.json H3 is 7/7 PASS, but the intent caps head height and band width at the training maximum and H3 then tests that they are below the training maximum: H1 and H6 heads sit exactly on the limit, 0.414. The designers' own files, printed beside, read 0.591 and 0.706, so our heads are 30 % and 41 % low; H1's band is 0.171 against 0.231, 26 % narrow. H5 is scored by the building session; H2's sheet was given MATCH while the quality gate said escalate. H1 and H2 of the bar check the intent, not the mesh.
- **Effect:** Green tables that say done when proportions are up to 41 % off.
- **Fix:** Score only on the built mesh against designer files outside the training set; refuse a judge answer while the gate fails; accept only independent judge ids (#386).
- **In #334:** ; #386 (judge ids only). **Effort:** M

## CAD334-10 (P1, test, CONFIRMED) Track F replaced its designer bar when it failed

- **Where:** `tools/track_f_bar.py:437`
- **Evidence:** TABLE.md: F2 against the designer failed on all four rings (band path off by 2.53 mm on H2, 1.15 on H6, 0.75 on H3; stones 33 found vs 1 on H1). It became F2a (fit vs the same sketch) and F2b (stones of 2.5 mm and more; H2 and H3 have none, so they pass 0/0). The amendment is recorded on #293. F2a still fails (H3 0.261, W1 0.174 mm). Fair parts: F1 is real known-answer testing, 140/140; B4 and E6 compare with training designer files; track C checks only sizes and solidity.
- **Effect:** The sketch is not accurate enough to set band shape, yet intent.py takes band W and T from it.
- **Fix:** Keep F2 as the headline number; use the sketch only for layout, never for a dimension.
- **In #334:** . **Effort:** M

## CAD334-11 (P1, bug, TRACED) The missing-builder ranking cannot see dropped elements

- **Where:** `tools/scoreboard.py (#385):149`
- **Evidence:** missing_pieces reads the templates of the saved intent. The intent drops signets, tension, channel, engraving and relief before saving (CB08, CB13, CB14 hold only 'shank.tapered'; N2 only prong_4), so nothing is listed as missing. Such a build can end pending_gpu, for which missing is [] by code.
- **Effect:** Phase 1's order is chosen from this table; signet, tension, channel and engraving will rank too low or not appear.
- **Fix:** Compare the reading (head.style, motifs, techniques, arrangement) with the intent templates and list every one not carried.
- **In #334:** . **Effort:** S

## CAD334-18 (P1, workflow, CONFIRMED) Merge order: #391 first; then #386 and #385 with #334; one track at a time after

- **Where:** `.github/workflows:None`
- **Evidence:** Simulated with git merge-tree, each step on the last. main+391: clean, 0 Namespace workflows left. +334: 1 hunk, FOUNDER_INSTRUCTIONS.md, still 0 Namespace. +386: clean. +385: clean. +381: replicate_render.yml, 12 hunks. +melted-caps: clean. +390: clean. +387: job.py, 1 hunk. +389: intent.py, plan.py, job.py, 7 hunks. +388: intent.py, plan.py, 6 hunks. +384: intent.py, plan.py, techniques.yaml, 9 hunks. Counts after the first conflict are estimates because its markers were carried on. #363 and #369 have 0 commits that #334 lacks. In the 334+385+386 tree test_job_cad, test_content, test_compare, test_verify and test_retry pass; the full suite was not run.
- **Effect:** A wrong order means solving the same conflicts several times and bringing the stopped runners back.
- **Fix:** 1) #391. 2) Close #363 and #369. 3) In #334: delete the holdout files (CAD334-08), merge #386 then #385, fix CAD334-02 and -03, full suite, merge with a merge commit (a squash would break every stacked branch). 4) #381, taking the main version of runs-on. 5) melted-caps. 6) #390, #387, #389 one by one, each rebased, full suite, independent judge. 7) #388 and #384 stay on hold.
- **In #334:** . **Effort:** L

## JUDGE-24 (P1, upgrade, TRACED) Prove the live path end to end before spending more on the engine

- **Where:** `tools/launch_gate_judge.py:38`
- **Evidence:** Reader, design judge, render judge, variation judge and A/B judge have only been exercised with recordings or fake clients.
- **Effect:** This is the largest unknown between the recorded gate and a real customer.
- **Fix:** One small live run with a cost cap: the calibration sheets through each API judge, plus about 20 real photos with known truth through the reader; bind every stored judgment to a mesh digest; make that run the entry condition for the launch gate.
- **In #334:** . **Effort:** M

## ORCH-14 (P1, workflow, TRACED) The build has a 300 min limit but no time budget, and the timeout tells the customer it failed

- **Where:** `.github/workflows/engine.yml:34`
- **Evidence:** guarded_job allows 6 + 8 attempts and its comment gives about 2 h per Cycles render on 4 cores; contract passes max_seconds only if params has it, and web stageParams never sends it. max_seconds is also checked only between attempts. On timeout the `failure() \|\| cancelled()` step posts `failed`.
- **Effect:** Hard designs end in a visible failure and all work is lost.
- **Fix:** Set max_seconds by default (about 4 h minus one attempt) and answer finalizing on timeout.
- **In #334:** . **Effort:** S

## TOOLS-09 (P1, test, CONFIRMED) The gate cannot pass today: part B has 0 of 15 designs and no way to run one; part C has 16 pairs that can never run

- **Where:** `tools/launch_gate.py:103`
- **Evidence:** launch_gate.plan(): 49 designs, all part A; fresh n 0, frozen_at None. fetch("F1") -> SystemExit "not runnable (no source)" because it reads sources.yaml only. Nothing creates release launch-gate-fresh; gate_generate.missing() reads benchmark.yaml only. Part C plan: 36 pairs = 29 training (13 runnable) + 7 holdouts, and not_runnable counts as a failure.
- **Effect:** Every gate run must end FAIL whatever the engine does, so it gives no launch signal and costs hours.
- **Fix:** plan(): give fresh rows a source {release: launch-gate-fresh, glb, photo, reading} from fresh_set.yaml, and let fetch() take the plan row. gate_generate: --set fresh, writing to launch-gate-fresh. Enforce in plan(): max(15, min_designs), >= 3 piece types, frozen_at present and an ancestor of the tested commit, no id or photo hash already in the benchmark. Part C: list the 16 pairs with the missing input each and generate it, or have the founder drop them from the pair list; do not relax the rule in code. Self-check: a one-design fresh fixture fetches and runs; min_designs 1 still needs 15.
- **In #334:** . **Effort:** M

## TOOLS-10 (P1, bug, CONFIRMED) The gate accepts designs that take 4.5 hours; the founder limit is one hour

- **Where:** `tools/launch_gate.py:58`
- **Evidence:** MAX_SECONDS = 270*60. Probe: 20000 s per design still counts as pass. No over-time outcome exists.
- **Effect:** A PASS does not mean the product promise is met.
- **Fix:** LIMIT_SECONDS = 3600. run(): time from photo to delivered files, plus the recorded Tripo generation time of the cached mesh (store it in sources.yaml; if unknown, use a fixed allowance), and set outcome "over_time" when over; add to FAILURES. Pass max_seconds=3000 to guarded_job so it stops itself; kill at 3900 s. Same in launch_gate_c, launch_gate_local --max-seconds and workflow timeouts (90 min). Self-check: result with 3601 s -> over_time.
- **In #334:** . **Effort:** S

## TOOLS-11 (P1, test, TRACED) Even with vision=anthropic the photo reading and the Tripo mesh are recorded, and delivered files are not re-checked

- **Where:** `tools/launch_gate.py:198`
- **Evidence:** run(): reader is always RecordedProvider and glb is always the cached mesh; only the design_match judge changes. outcome "pass" is taken from rep["status"]; the delivered STL/3DM is never re-opened by the gate. A+B and C verdicts are separate files with no shared commit check.
- **Effect:** The live reader (JUDGE-01), the live Tripo call and the final export are outside the gate, so "launch gate PASS" does not cover the customer path.
- **Fix:** Add --live-reading (AnthropicProvider) and make it a condition of the final verdict. After a pass, re-load the delivered STL from disk and run castability.analyse, watertight, body count and ring ID on it; a mismatch -> outcome "bad_delivery". Add launch_gate.py final --ab launch_gate.json --c part_c.json that returns PASS only if both PASS, same engine tree, clean, live judge. Self-check: corrupt the delivered STL -> bad_delivery.
- **In #334:** . **Effort:** M

## TOOLS-13 (P1, workflow, CONFIRMED) A "full" launch-gate run started by hand runs only 4 designs

- **Where:** `.github/workflows/launch-gate.yml:99`
- **Evidence:** The Plan step reads `only:` from analysis/launch_gate/RUN on every event; RUN now says "only: CB07 CB08 CB14 CB05", and runnable_ids with that line returns those 4. RUN/RUN_C were push triggers and pushes no longer start anything (ledger #63).
- **Effect:** An expensive run gives a partial result nobody asked for.
- **Fix:** Add workflow_dispatch input `only` (default empty) passed through env; delete the RUN/RUN_C reading, the BEFORE..HEAD diff logic, and both files (move their run log to analysis/launch_gate/HISTORY.md). Print the number of designs in the job summary. Self-check: a test that greps the workflow for launch_gate/RUN and fails.
- **In #334:** . **Effort:** S

## TOOLS-14 (P1, workflow, TRACED) regression.yml and job.yml never install Blender, so their render-quality check cannot pass

- **Where:** `.github/workflows/regression.yml:48` (also reported as TESTS-04)
- **Evidence:** grep: only launch-gate.yml (152, 282) and non-ring-jobs.yml (44) run render/setup.sh; regression, job and field-report do not. render.py:1814 raises "Blender not found", verify.check_render_quality then has no renders and is not a pass.
- **Effect:** Every regression item reports a regression that is not one, after up to 240 min in one serial job.
- **Fix:** regression.yml: add the render/setup.sh step (cached by requirements hash), a matrix of shards from suite.json (one item per 60 min job, fail-fast false) and an aggregator; the same step in field-report.yml. Delete job.yml. Self-check: `python -c "import bpy"` step right after setup.
- **In #334:** . **Effort:** M

## TOOLS-15 (P1, security)

- Open. Details are withheld while the repo is public and are added with the fix.

## TOOLS-16 (P1, upgrade, CONFIRMED) CI plan: 95-100 min serial suite to about 12-14 min with 12 shards, same required check name

- **Where:** `.github/workflows/ci.yml:34`
- **Evidence:** Per-test times from the logs of two green runs (40343800446: 111 files, 95 min; 40321550416: 77 min). Longest: test_nonring 720/778 s, test_fine_detail 383, test_lighten 318, test_sculpt 316, test_seat_detect 274, cad/test_shanks 230. Balancing all 116 unique files (7 files newer than those logs estimated: test_quality 553 s, others 60 s) gives 110 min: 10 shards = 10.8 min each, 12 shards = 8.8 min each, except the shard holding test_nonring (13 min). The runs were on 4-vCPU external runners, so ubuntu-latest speed is an estimate; at 1.3x slower 12 shards take about 11.5 min plus 2 min setup. The local results.txt times are inflated by a loaded machine (test_seat_detect 986 s there, 274 s in CI).
- **Effect:** A 100 min check blocks every merge and wastes most of a day per fix round.
- **Fix:** 1) New tools/ci_shards.py: glob tools/test_*.py, engine/test_*.py, engine/cad/test_*.py; weights from analysis/ci/timings.json (seed: a reader probe), unknown = 120 s; greedy longest first; `--shard i/12` runs its files one by one from their own folder (-P for engine/cad), keeps going after a failure, prints a table, exits 1 if any failed. 2) ci.yml job `test-shard`: matrix shard 1..12, fail-fast false, ubuntu-latest, timeout 30. 3) Job named exactly `self-checks`: needs [test-shard, web], if: always(), fails unless both results are "success". 4) Split test_nonring.py at line 182 (sections 1-7 / section 8, the end-to-end job) into two files. 5) Remove the dead pull_request conditions. 6) tools/test_ci_shards.py asserts the union of shards equals the glob, each file once, and every file is non-empty in one shard. GitHub free allows 20 jobs at once, so 12+web fits.
- **In #334:** . **Effort:** M

## WEB-10 (P1, workflow, TRACED) Ledger #63 left factory reports unprocessed while the app promises a re-check

- **Where:** `.github/workflows/field-report.yml:11`
- **Evidence:** The issues trigger was removed; the only trigger is workflow_dispatch and nothing dispatches it. The UI says "We re-check your file against the problem", the issue body says the workflow comments here, FIELD_REPORTS.md says it runs on the label. Signed photo links expire after 14 days.
- **Effect:** A paying customer's casting failure sits unread; the only real casting feedback is lost.
- **Fix:** Until launch, list open field-report issues in the session start checklist; at launch let the app dispatch it (its token already has Actions: write). Copy the photos into the run.
- **In #334:** . **Effort:** S

## DOCS-06 (P2, test, CONFIRMED) 6 of the 7 knowledge validators are run by no test or workflow

- **Where:** `tools/test_gold_production_knowledge.py:1`
- **Evidence:** Only gold_production/validate.py is called. check_rules, check_recipes, check_vocabulary, check_tables, check_sizing_findings, metals_casting/validate.py are not referenced anywhere; all pass when run by hand today.
- **Effect:** A broken or contradictory knowledge edit ships unnoticed.
- **Fix:** Add tools/test_knowledge_all.py running all seven as subprocesses and asserting exit 0; include it in the self-check list.
- **In #334:** . **Effort:** S

## JUDGE-21 (P2, bug, CONFIRMED) PR #386: one truncated answer loses every judgment already paid for

- **Where:** `tools/judge_sheets.py:194`
- **Evidence:** Fake client, 3 sheets, second answer thinking-only: StopIteration after 2 paid calls, answers file not written. JSON parsing sits outside the try block and results are written only after the loop. engine/cad/compare.py l.316 has the same pattern with max_tokens=4000 for up to 42 answers.
- **Effect:** A 60-sheet run can cost its full price and return nothing.
- **Fix:** Move parsing into the try, treat stop_reason != end_turn as failed, write after every answer, raise compare's max_tokens to 16000.
- **In #334:** . **Effort:** S

## RENDER-17 (P2, workflow, TRACED) The look calibration can never run, so the gate's colour bounds stay provisional

- **Where:** `.github/workflows/render.yml:91`
- **Evidence:** library and calibrate outputs are filled only when GITHUB_EVENT_NAME = push; the workflow has only workflow_dispatch, and the else branch writes library=[] and calibrate=false.
- **Effect:** MATRIX_RANGES stays advisory (root cause of RENDER-02).
- **Fix:** Make them dispatch inputs.
- **In #334:** . **Effort:** S

## RENDER-18 (P2, workflow, TRACED) The gold render job cannot finish within its 180 min limit

- **Where:** `.github/workflows/render.yml:200`
- **Evidence:** It runs render_job (2 options x 8 views). At dry3's 907-1,391 s per view that is about 4.6 h. Not run on ubuntu-latest.
- **Effect:** Three hours of runner time, then cancelled without results.
- **Fix:** One matrix job per 2 views, or the reduced preset.
- **In #334:** . **Effort:** S

## TOOLS-18 (P2, workflow, TRACED) CI stops at the first failing test, so one run shows one failure

- **Where:** `.github/workflows/ci.yml:34`
- **Evidence:** `shell: bash` runs with -e; the for loop has no `\|\| fail=1`.
- **Effect:** Each extra failure costs another 100 min run.
- **Fix:** Covered by ci_shards.py (TOOLS-16). Until then: `\|\| failed="$failed $t"` and exit 1 at the end if it is not empty.
- **In #334:** . **Effort:** S

## TOOLS-19 (P2, workflow, TRACED) Two phase0 runs can pay for the same sketches; render.yml throws away hours of work

- **Where:** `.github/workflows/phase0.yml:43`
- **Evidence:** phase0.yml has a paid generate stage and no concurrency group. render.yml:49-51 has cancel-in-progress: true on a job that takes hours.
- **Effect:** Tripo credits spent twice, or a nearly finished render lost.
- **Fix:** One `tripo` workflow (see TOOLS-23) with `concurrency: {group: tripo-paid, cancel-in-progress: false}` that lists the cache release before each POST; render.yml cancel-in-progress: false.
- **In #334:** . **Effort:** S

## TOOLS-20 (P2, workflow, TRACED) Three workflows rewrite the regression-suite index with no shared lock

- **Where:** `.github/workflows/launch-gate.yml:230`
- **Evidence:** launch-gate.yml:230-241 downloads suite.json, merges and uploads with --clobber; regression.yml and field-report.yml write the same asset; their concurrency groups differ.
- **Effect:** Lost regression cases when two finish together; the suite silently shrinks.
- **Fix:** Upload one <id>.json per item and build the index when reading (regression.py), or put only the publish jobs in one group `regression-suite-write`. regression.py must fail if the item count drops below the last recorded count.
- **In #334:** . **Effort:** S

## TOOLS-21 (P2, security)

- Open. Details are withheld while the repo is public and are added with the fix.

## TOOLS-22 (P2, workflow, TRACED) Gate jobs do not fit GitHub's 6 h limit with the current render time

- **Where:** `.github/workflows/launch-gate.yml:135`
- **Evidence:** RENDER-04..06 measured about 4.6 h of Cycles per design on CPU. Design job limit 350 min; c_pair (266) builds the engine piece and renders engine and designer; phase0 score-c has a 110 min step.
- **Effect:** Designs are lost as "crashed" for time, not quality.
- **Fix:** After the one-hour render fix: design 90 min, c_pair 120 min, one pair per job. Until then do not dispatch parts AB or C.
- **In #334:** . **Effort:** S

## TOOLS-23 (P2, workflow, TRACED) 35 workflows; the product needs 8

- **Where:** `.github/workflows:0`
- **Evidence:** All read in full. One-off experiments whose push triggers were removed: castability-calibration, castability-publish (hard-coded SOURCE_RUN), complex-multiview, export-examples, fine-detail, finish, inlays-hidden, lattice-regen, multipart, non-ring-jobs, ornaments, phase1, photo-gate, sculpt, shank-gate, symmetry-calibration, texture, units-audit, variations. job.yml is replaced by engine.yml + launch-gate. replicate_render.yml calls render/replicate/*, which is not on main (render/ holds library.py, requirements.txt, scene.py, setup.sh). #334/#385 change no workflow; #386 adds only judge.yml (ubuntu-latest), so merging does not bring old runners back.
- **Effect:** Dead workflows with write tokens; nobody knows which one to dispatch.
- **Fix:** KEEP: ci, engine, launch-gate, regression, field-report. MERGE into launch-gate: launch-gate-judge, phase0 score-c. MERGE into one `tripo` (stages probe\|generate\|list; sets benchmark\|fresh\|holdout; one lock): bench, gate-generate, tripo-cache, phase0 generate and the paid stages of inlays-hidden, multipart, complex-multiview. MERGE into one `render` (one mesh): render. One `judge` from #386. MERGE synth into a hand-run tool. DELETE: the 19 above plus job, coordinator, status, replicate_render. Their numbers stay in analysis/. Self-check: tools/test_workflows.py asserts the file list, dispatch-only triggers, SHA pins, runs-on ubuntu-latest, and that every script path named in a run: line exists.
- **In #334:** . **Effort:** M

## TOOLS-24 (P2, workflow, CONFIRMED) The branch overlay does nothing useful now and can change the tree being tested

- **Where:** `scripts/overlay_modules.sh:18`
- **Evidence:** Ran it in a throwaway clone with the two branches named in regression.yml:35 and job.yml:57: both conflict and the script falls back to "took only its new files"; HEAD did not move. A branch pushed later under those names would be merged into the test checkout.
- **Effect:** A regression result can describe code that is not the commit shown.
- **Fix:** Delete the script and the overlay steps (regression.yml:66-75, job.yml:160 and 237).
- **In #334:** . **Effort:** S

## TOOLS-25 (P2, bug, TRACED) The scoreboard in #385 inherits the same weak spots

- **Where:** `tools/scoreboard.py:1`
- **Evidence:** File exists only in PR #385. pr385 tools/scoreboard.py: missing results are crashed and pending_gpu is not a pass (good), but load_results lets the later re-run win, bundles from different commits are listed and not refused, and measure() re-uses o_<id>.json from an earlier CAD build when it has `seconds`.
- **Effect:** The scoreboard can show old measurements for a new build.
- **Fix:** Before merging #385: worst-outcome rule from TOOLS-05, refuse mixed engine trees, and key o_<id>.json by the STL sha256. Self-check: change the STL -> re-measured.
- **In #334:** ; none (bug is in #385). **Effort:** S

## WEB-19 (P2, workflow, CONFIRMED) Ledger #63 made the engine dev path and part of job.yml unreachable

- **Where:** `.github/workflows/engine.yml:101`
- **Evidence:** engine.yml jobs setup-dev/dev need event push, which no longer triggers, so analysis/engine_contract/run.json and contract_loopback.py never run. job.yml: parsed the dispatch inputs; results, intent and intent_only are read from INPUTS but are not declared, so phase3-jobs-v2 and the intent-only score cannot be run. The customer stage job itself still dispatches correctly.
- **Effect:** No end-to-end check of the contract on a runner before launch.
- **Fix:** Add a dispatch input for the dev runs and the three job.yml inputs, or delete the dead jobs; run the loopback inside a session.
- **In #334:** . **Effort:** S

## TOOLS-26 (P3, workflow, TRACED) Status board and updates digest are dead and say things that are not true

- **Where:** `scripts/status_board.sh:1`
- **Evidence:** status text says "Auto-updated every ~10 min" but schedules are gone; updates_digest.sh:29 throttles on the first 100 comments only (page 1 is the oldest), so past 100 comments it would post every time.
- **Effect:** Misleading status issue.
- **Fix:** Delete status.yml, status_board.sh, updates_digest.sh; close the pinned status and updates issues by hand.
- **In #334:** . **Effort:** S

## TOOLS-27 (P3, bug, TRACED) Any missing file inside the engine is reported as "not runnable"

- **Where:** `tools/launch_gate.py:224`
- **Evidence:** `except FileNotFoundError` wraps the whole guarded job, not only the input check. It still counts as a failure, but under the wrong name.
- **Effect:** Engine crashes are filed as missing data.
- **Fix:** Raise a private InputMissing for the glb/photo check at 199-202 and catch only that. Self-check: guarded stub raising FileNotFoundError -> crashed.
- **In #334:** . **Effort:** S

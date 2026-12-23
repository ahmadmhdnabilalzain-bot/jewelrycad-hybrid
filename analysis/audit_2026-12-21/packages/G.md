# Package G: Job flow, retries, engine contract

41 items: 4 P0, 18 P1, 18 P2, 1 P3

## CAD334-03 (P0, workflow, TRACED) --cad silently falls back to the raw Tripo mesh path and stays deliverable

- **Where:** `engine/job.py:2061`
- **Evidence:** When cad_geometry returns None the job writes report['cad_escalation'] = {... 'to': 'mesh path (ring_geometry)'} and calls ring_geometry; construction = 'mesh'. verify.undeliverable_steps never reads cad_escalation or construction, on #334, #385 or #386. Every non-ring (cad = cad and not non_ring) and every figurative head (P.build gets no ref, so PlanGap) takes this route. #385 adds cad_only but its default is False.
- **Effect:** Breaks ledger #59/#66 (Tripo is only a reference): the melted sketch can be the product.
- **Fix:** Make cad_only the default when cad=True, and have verify fail any job whose construction is not 'full_cad'.
- **In #334:** . **Effort:** S

## ORCH-02 (P0, bug, CONFIRMED) The switch_holder rung uses cut_seats=False: it 'repairs' a failing stone_seats by cutting no seat

- **Where:** `engine/retry.py:328`
- **Evidence:** run_job has no `holder` parameter, so plan_holder returns cut_seats=False; step_seats then writes 'placed only (seats not cut)'; orch2.py shows verify passes that row. Same code in pr334, pr385 and pr386.
- **Effect:** A seat failure turns into a delivery whose centre stone has no seat (the AI's metal stone body is left in the head).
- **Fix:** Remove the cut_seats=False fallback, or accept it only for setter-set stone types with a note on the spec sheet; add a real `holder` parameter.
- **In #334:** . **Effort:** S

## TOOLS-01 (P0, security)

- Open. Details are withheld while the repo is public and are added with the fix.

## TOOLS-08 (P0, bug, CONFIRMED) A timeout on a paid Tripo generation is retried, so the same design can be paid for up to five times

- **Where:** `tools/tripo_generate.py:70`
- **Evidence:** Probe with requests stubbed: ReadTimeout on the first POST /generation/image-to-model, success on the second -> 2 paid POSTs, second task id returned, the first is lost. call() retries every RequestException and 5xx for POST and GET alike. test_tripo_retry.py covers GET only.
- **Effect:** Credits spent with no result and no record; the per-job credit budget does not see the extra charge.
- **Fix:** call(): add paid = method == "POST" and "/generation/" in url. When paid, retry only on 429 and codes 1007/2000 (refused before start) and on requests.ConnectTimeout; on ReadTimeout, ConnectionError after send, or 5xx raise TripoUnknownCharge(TripoError). Callers record the attempt as spent and stop. Self-check: ReadTimeout on a generation POST -> exactly one POST and TripoUnknownCharge.
- **In #334:** ; none. **Effort:** S

## CAD334-12 (P1, bug, TRACED) The check that no Tripo surface is delivered never runs in a job

- **Where:** `engine/job.py:1828`
- **Evidence:** step_quality passes reference=None (7th argument), so quality.provenance_check has nothing to compare. Same on #385 and #386.
- **Effect:** The one check that enforces ledger #59 reports n/a.
- **Fix:** Pass the canonical sketch as reference, and make a missing reference a warning when a sketch exists.
- **In #334:** . **Effort:** S

## JUDGE-05 (P1, bug, TRACED) Customer change requests never reach the build

- **Where:** `engine/contract.py:486` (also reported as ORCH-13, WEB-06)
- **Evidence:** web review route stores up to 5 change rounds and engine.ts sends change_requests; stage_build only copies them into the report after the guarded job has finished, and build_result prints them as a note. ENGINE_CONTRACT.md says build uses them. Same in pr334.
- **Effect:** A customer asks "make the band thinner", waits for a full rebuild and gets the same design back; each round costs a build.
- **Fix:** Parse the requests into spec edits before guard(), pass the edited spec, and verify each edit; if one cannot be applied, say so.
- **In #334:** . **Effort:** M

## JUDGE-07 (P1, bug, TRACED) The chosen variation's edited spec is dropped; the build uses the original photo's reading

- **Where:** `engine/contract.py:470`
- **Evidence:** stage_build sets spec_key/provider from the original photo and only swaps the image. variations.choose/variation_spec have no caller outside variations.py and its test. At launch (no recording) the variation image is read again from scratch.
- **Effect:** Customer picks "oval centre stone"; seats, stone sizes and the spec sheet can still say round.
- **Fix:** Send the variation id to variation_spec and pass that DesignSpec into run_job.
- **In #334:** . **Effort:** M

## JUDGE-08 (P1, workflow, TRACED) Variation images are shown without the concept-lock judge

- **Where:** `engine/contract.py:348`
- **Evidence:** stage_variations calls run_job without judge=; AnthropicVariationJudge has no caller. Images are then shown with judged: false. README l.241 says a vision judge filters every concept image. The remaining silhouette screen is switched off for any non-plain backdrop: I ran a ring replaced by a green bar; plain background rejected (IoU 0.09), busy background accepted (IoU forced to 1.0).
- **Effect:** A variation that redrew the piece can be offered, approved and built.
- **Fix:** Pass AnthropicVariationJudge() when a key exists and refuse to show unjudged images; fix max(iou, 1.0) by segmenting both images.
- **In #334:** . **Effort:** S

## NOTESA-02 (P1, upgrade, TRACED) A pave-dome design first paves the Tripo dome (over 47 min in seats) before the ladder reaches the pave_dome rebuild

- **Where:** `engine/escalate.py:621`
- **Evidence:** analysis/JOB_SPEED.md 'Not done here': pavedome attempt 0 spent over 47 min in seats; the reading-only test escalate.wants_pave_dome could send it straight to pave_dome. escalate.py:621 is still MAIN_PATH = ('channel_band','bypass','bar_ring') in main and pr334. Ledger #72 allows one hour per design. Not re-timed today.
- **Effect:** A pave-dome order spends most of its hour on metal that is thrown away, then still has the rebuild, checks and renders to do.
- **Fix:** Add 'pave_dome' to MAIN_PATH and to the wanted map of main_path_regions (it is already in replaces_ring). Update test_escalate expectations. Self-check: main_path_regions(dome spec) contains 'pave_dome' and attempt 0 of the pavedome gate design records shank as replaced_by pave_dome.
- **In #334:** . **Effort:** S

## NOTESB-02 (P1, bug, TRACED) Soft-gold (21k/22k) and recommendation warnings are computed but never printed on the spec sheet

- **Where:** `engine/job.py:1856`
- **Evidence:** meta['warnings'] = [metal_note] only (job.py:1856; same in #334 job.py ~2118). recommend's rec.warnings (no micro-pave under 1.0 mm in this karat, tension not allowed, coloured-stone hardness, seat size outside photo ratio; recommend.py:189,593,638,674-681) stop in job_report (job.py:332,947). step_castability (job.py:1303-1310) calls castability.analyse without karat, so karat_warnings (castability.py:1567-1588: SOFT_KARAT, CLAW_DIAMOND_22K, TENSION_NOT_ALLOWED, CAST_SPRING) are never produced; grep shows no other consumer. karat.py:11 says they are 'printed on the spec sheet' (gold_production rules say the same). DOCS-01 is the cast-in-place text; this is a different channel.
- **Effect:** A 21k/22k order whose prongs or shank are under the soft-gold minimum, or claw-set diamonds in 22k, reaches the factory with no warning.
- **Fix:** job.py: pass karat (and parts built from stone_rows, mapping setting 'prong' -> 'claw' with stone type) into step_castability -> C.analyse(..., karat=k, parts=parts); set meta['warnings'] = [metal_note] + [w['text'] for w in cast.get('karat_warnings',[])] + the customer/factory-relevant rec.warnings (strip internal file-path citations). Self-check: a 22k diamond-prong fixture job's export meta['warnings'] contains the CLAW_DIAMOND_22K text and the PDF text contains it.
- **In #334:** . **Effort:** S

## NOTESB-03 (P1, workflow, TRACED) The unsure-reading rescue never runs: no production caller supplies extra views or multiview views, so one low confidence escalates the job

- **Where:** `engine/job.py:1773`
- **Evidence:** understand.check_reading (understand.py:291-335) has two rungs, 'views' and 'multiview' (REREAD_STAGES l.49, READ_CONFIDENCE_MIN 0.6). grep multiview_views=: only job.py:1712 default None; retry.py, contract.py and tools never pass it (also none in #334/#385/#386). contract.run_stage downloads one photo_url, so the photo gate's extra_views is always empty. Both rungs return 'n/a'; job.py:1782-1792 then sets status escalated reason 'reading', and retry._reading_failed (retry.py:706) stops the ladder. analysis/UNDERSTANDING_CALIBRATION.md and understand.py describe generated-view re-reads as part of the flow.
- **Effect:** Any photo with one field below 0.6 confidence ends as 'being finalized' with no second look: a direct launch-gate zero-failure blocker.
- **Fix:** retry.guarded_job (or contract.stage_build): pass multiview_views=callable that runs Tripo image-to-multiview (factor that step out of tools/tripo_generate.generate_multiview), cached and counted against the job Budget, returning image paths; optionally let the web contract send extra photos. Self-check: test with a stub provider whose first reading is 0.4 and read_views 0.9, with a stub view callable: job continues and report reread == 'multiview'.
- **In #334:** . **Effort:** M

## NOTESB-04 (P1, bug, TRACED) Open item (SHANK_GATE_RESULTS 'Still open'): a closed ring's head, seats and shoulders scale with ring size

- **Where:** `engine/job.py:577`
- **Evidence:** analysis/SHANK_GATE_RESULTS.md:215-224: same solitaire at US 12 has a head x1.36 of its US 5 head. Still so today: step_canonicalise sets goal=target_id for closed non-figure shanks and does out.apply_scale(k) (job.py:577; #334/385/386 same). This breaks the founder rule quoted in SHANK_RESULTS.md:13 (never uniformly scale a stone-set ring). The gate runs US 7 only, so it cannot see it. The doc deferred it to the full-CAD path, which is not merged. Related open limit: SHANK_RESULTS.md:97-108, long rigid stone rows float/stretch at US 12.
- **Effect:** Head proportions and metal weight depend on the customer's finger size; stones (snapped to calibrated mm) no longer match the head around them at large/small sizes.
- **Fix:** job.step_canonicalise: for closed stone-set rings scale to a fixed reference ID (US 7, 17.33 mm) and let step_shank's resize (head-rigid) bring the bore to target_id; or retire this path for #334's CAD head built at its own size. Self-check: run a solitaire fixture at US 5 and US 12: head bbox width differs < 3 %, both IDs within 0.05 mm.
- **In #334:** . **Effort:** M

## ORCH-07 (P1, bug, CONFIRMED) Attempts are ranked by the number of failing checks although deferred renders run fewer checks on the worse ones

- **Where:** `engine/retry.py:604`
- **Evidence:** orch3.py A (default deferred path, mocks): region_surface_pave fixed castability and failed only design_match + render_quality (2) while all others failed castability (1). Result: its region was not kept, the later attempts went back to failing castability, best_attempt 0, failing ['castability'].
- **Effect:** The ladder drops the change that fixed the geometry, burns the remaining attempts, and reports the wrong blocker and follow-up block.
- **Fix:** Rank by (failed a geometry check?, count over the same check set); an attempt that reached the render always beats one that did not.
- **In #334:** . **Effort:** S

## ORCH-08 (P1, workflow, CONFIRMED) A judge outage or crashed check is treated as a design failure and spends money

- **Where:** `engine/retry.py:216`
- **Evidence:** orch3.py C: design_match returns 'could not verify: 529 overloaded' every time -> 11 full runs, 4 paid Tripo calls, 160 credits (mock), escalated. verify already marks data.unverifiable=True; retry never reads it.
- **Effect:** One API outage costs hours and credits per order and delays every customer.
- **Fix:** On unverifiable checks retry the check with backoff on the same attempt; if it still fails, park the job without running the ladder.
- **In #334:** . **Effort:** S

## ORCH-09 (P1, bug, CONFIRMED) A good customer photo is declined because the engine's own reprocessed copy fails the photo gate

- **Where:** `engine/retry.py:586`
- **Evidence:** orch3.py B: attempt 0 accepted the photo, reprocess_photo's image was declined -> job 'declined', callback needs_attention 'Please upload a sharper photo.' _declined(adir) is applied to every attempt.
- **Effect:** The customer is told that an already accepted photo is bad, and the remaining ladder is skipped.
- **Fix:** Honour a decline only on attempt 0 / the original photo; later it is just a failed attempt.
- **In #334:** . **Effort:** S

## ORCH-11 (P1, bug, CONFIRMED) sys.exit in the Tripo helpers escapes every handler, so the customer gets `failed`

- **Where:** `tools/tripo_generate.py:106`
- **Evidence:** orch5.py: pick_base exits 'key rejected by both regions' -> SystemExit passes through guarded_job and contract.run_stage (`except Exception`); callbacks sent: ['running'] only; callbacks.json not written. engine.yml then posts status failed. Same for api_key() at line 67.
- **Effect:** A Tripo outage or expired key shows 'Something went wrong', against ledger #50.
- **Fix:** Raise RuntimeError in the helpers (sys.exit only in the CLI) and answer `finalizing` for a build infrastructure error.
- **In #334:** . **Effort:** S

## ORCH-17 (P1, bug, CONFIRMED) PR #385: the rerender rung is skipped as 'identical CAD inputs'

- **Where:** `engine/retry.py:479`
- **Evidence:** orch6.py on pr385: cad_inputs_key(kw) == cad_inputs_key(kw + render_kwargs={'exposure': -0.5}) -> True; line 620 then marks the attempt skipped.
- **Effect:** On the CAD path a render that is slightly too bright can never be corrected, so the job escalates.
- **Fix:** Re-render the saved attempt with the new render_kwargs instead of re-running run_job.
- **In #334:** ; not fixed; introduced by #385. **Effort:** S

## ORCH-18 (P1, workflow, TRACED) The web product stays on the mesh path after #334/#385/#386, and the CAD default judge cannot answer in production

- **Where:** `engine/contract.py:483`
- **Evidence:** contract.py is unchanged in all three worktrees (git diff --stat) and never passes cad/cad_only/judge. run_job there defaults to judge='session': compare.provider raises Pending without a recorded answer -> Stub -> verify.undeliverable_steps fails 'job'.
- **Effect:** The approved CAD-only path (ledger #66) would not reach customers; switching it on without judge='anthropic' fails every new design.
- **Fix:** Pass cad=True, cad_only=True, judge='anthropic' from stage_build, with a contract test on an unrecorded design.
- **In #334:** . **Effort:** S

## ORCH-19 (P1, bug, CONFIRMED) A cache upload error after a paid generation throws the mesh away

- **Where:** `engine/tripo_cache.py:256`
- **Evidence:** orch5.py: store.put raising CacheError (HTTP 502) after 1 paid generation -> generate_cached raises; the task is not returned. The same put is not wrapped in ReleaseStore.
- **Effect:** Paid credits lost, and the ladder pays again.
- **Fix:** Make store.get/put best effort: log and return the generated mesh.
- **In #334:** . **Effort:** S

## ORCH-34 (P1, upgrade, TRACED) Make jobs resumable: save the best attempt, re-render and re-judge without rebuilding, resume an escalated order

- **Where:** `engine/retry.py:497`
- **Evidence:** rerender runs the whole geometry again (the render input is deleted after use); ORCH-07, 08, 10, 12, 14 and 22 all come from having no saved job state.
- **Effect:** Fewer lost builds and a real path from `finalizing` to `done`.
- **Fix:** Persist mesh, gems, reading, report and callback data per attempt; add render-only, judge-only and resume entry points.
- **In #334:** . **Effort:** L

## WEB-03 (P1, bug, CONFIRMED) The terminal callback is not retried on 5xx/429, and the run still exits 0

- **Where:** `engine/contract.py:103` (also reported as ORCH-10)
- **Evidence:** Ran Callbacks.send with a fake post: 504, 500, 429 → 1 POST each, terminal recorded as sent; 422 → 4 POSTs. run_stage with every callback answered 504: error None, exit 0, callbacks.json terminal=done, so engine.yml's failure step does not run (and would exit "already sent").
- **Effect:** One bad app response and a finished design never reaches the customer: "Making your design" until stale, then a full paid rebuild.
- **Fix:** Retry terminal callbacks on any non-2xx except 401/404 with backoff over ~10 min; exit 1 if no 2xx; let the failure step resend the stored terminal body.
- **In #334:** . **Effort:** S

## WEB-04 (P1, workflow, CONFIRMED) No callback during the catalogue render, so good builds are offered "Try again" and restarted

- **Where:** `engine/contract.py:392` (also reported as ORCH-15)
- **Evidence:** Ran StepWatcher with the deferred-render order: after "judge" it sends nothing while render_deferred runs, because (attempt,"render") is already seen and steps[-1] is judge. LAUNCH_GATE.md: 16 renders ≈ 4.6 h on 4 cores. On the 16-core runner that is about 1.2 h if it scales linearly (not measured). web/lib/jobs.ts:27 marks 45 min of silence as stale and retry/route.ts then accepts a new dispatch, whose attempt number makes the finished build ignored.
- **Effect:** Every passing build can look stuck; one click discards it and pays for another. The page promises 10-20 minutes.
- **Fix:** Send a heartbeat every 5 min and one callback per finished view; a stale retry must first check whether the run is alive; correct the time in the copy.
- **In #334:** . **Effort:** S

## CAD334-16 (P2, bug, TRACED) After a judge correction the gate can still expect the old stone count

- **Where:** `engine/job.py:1931`
- **Evidence:** expected_stones = len(d[stones]) uses the first intent, while the mesh is built from the corrected one.
- **Effect:** False fail or a missed loss after a correction.
- **Fix:** Use the intent that was built.
- **In #334:** . **Effort:** S

## GEOM-08 (P2, bug, TRACED) Weights are computed at the yellow-gold density whatever colour was ordered

- **Where:** `engine/job.py:1280`
- **Evidence:** job.step_lighten and step_castfix call W.exact(...) without colour; weight.exact defaults colour="yellow". weight.density: 14k yellow 13.07 / white 14.5; 18k yellow 15.5 / white 16.0 / rose 15.18. export.metal_report uses the ordered alloy, so the PDF notes ("recommended = X g") and its weight table disagree; verify.check_weight compares the yellow grams with a range computed in the ordered colour.
- **Effect:** 14k white is quoted 10 % light, 18k white 3 % light, 18k rose 2 % heavy; two different weights on one sheet.
- **Fix:** Pass colour to step_lighten/step_castfix and on to W.exact (also step_weigh in #334).
- **In #334:** . **Effort:** S

## GEOM-10 (P2, bug, TRACED) "Minimum wall" on the spec sheet is the 1st percentile of thickness, not the minimum, and says source "checks"

- **Where:** `engine/job.py:1868`
- **Evidence:** job.run_job sets meta min_wall_mm = thickness_mm.p1; export L729 prints "Minimum wall X mm (checks)". Any thinner wall on under 1 % of the surface is not in the number. In p7.py the measured gap was small (p1 0.145 vs web 0.147 on a fin big enough to count), so this is a labelling defect proved by reading, not a measured large error.
- **Effect:** The factory reads a guarantee that the number does not give.
- **Fix:** Print the smallest graded location (thickness.locations) next to p1, or rename the line.
- **In #334:** . **Effort:** S

## KNOWDATA-08 (P2, upgrade, TRACED) Full-CAD path only weighs: figurative and dome masses are never opened from the back

- **Where:** `pr334/engine/job.py:2082`
- **Evidence:** job.py 2082-2084 runs step_weigh when cad and lighten.versions only otherwise. CONVENTIONS §1 / grammar.yaml head.figurative: open-back scoop with 1.0-1.2 wall (WEIGHT_VARIANTS: karat floors 1.25 recommended).
- **Effect:** Solid figure/dome heads cost the customer far more gold and cast with porosity.
- **Fix:** Run lighten.versions (or an open-back cut on figurative parts before union) on the CAD path, then re-run castability and quality. Self-check: max inscribed thickness of head <=3 mm, wall >=1.0, cavity open to the bore.
- **In #334:** . **Effort:** M

## NOTESA-03 (P2, bug, TRACED) A whole-ring rebuild keeps the inlay solids placed on the discarded mesh and drops their gems

- **Where:** `engine/job.py:1487`
- **Evidence:** job.py:1480-1495: step_inlays runs on the unfitted band when a whole-ring region is planned and returns inlay_solids; the regions step then sets gems = more (inlay gems gone) and stone_rows = rows_from_gems, but never clears inlay_solids. They go to step_texture, export.deliver (3DM Inlays layer) at 1823/1871, and verify.inlay_stone_rows still reads the inlays step as passed. analysis/JOB_SPEED.md records the carried solids as known and unfixed. Unlike ORCH channel_band finding: this is pave_dome/bypass/bar_ring (escalate.py:590 replaces_ring).
- **Effect:** 3DM shows enamel/onyx solids floating at the old, unfitted scale; coloured stones (eyes) reported as set are absent from the 3DM and the rebuilt metal.
- **Fix:** In _ring_from_shank: when whole is set, skip seat_detect, seats, gallery and inlays (record them n/a like step_shank_replaced, and make verify.check_stone_seats read the regions step), and run step_inlays AFTER the regions step on the rebuilt ring. Minimum: if whole_seats: inlay_solids = [] and fail the job if the inlays report listed stones or cells. Also saves seat_detect (about 70 s) + seats. Self-check: a bypass spec with two eye stones delivers gems/inlay solids whose distance to the STL surface is < 1 mm.
- **In #334:** . **Effort:** M

## NOTESA-04 (P2, bug, TRACED) Castability repair is skipped for every non-ring, although castfix.fix supports them and the open flow FAIL (CB21, a cuff) is non-ring

- **Where:** `engine/job.py:1836`
- **Evidence:** job.py:1836 'fixed = None if non_ring else steps.run(castfix ...)'. castfix.fix(kind=None) is documented for pendants/earrings (castfix.py:146-150: no shank, no finger hole; shank_pad and bore checks are already guarded by hole0). analysis/COMPLEX_SEATS.md: CB21 and CB16 fail flow as seated (33+ feeders); the feeder limit is now 16 (CASTABILITY_SPEED.md), and the widen_necks repair is never tried on the bangle/cuff. Not run.
- **Effect:** Pendants, earrings and bracelets that fail only on starved necks or thin walls are escalated instead of repaired.
- **Fix:** Call step_castfix(mesh, grams, karat, seat_settings, None if non_ring else 'ring') for all categories. Self-check: test_castfix synthetic pendant (thick mass on a thin neck) run through run_job records castfix changed=True and castability no longer fails flow.
- **In #334:** . **Effort:** S

## ORCH-20 (P2, workflow, CONFIRMED) The retry ladder never uses the shared Tripo cache for its budget or multiview

- **Where:** `engine/retry.py:120`
- **Evidence:** orch1.py: default_cache() -> LocalTripoCache (tripo_cache has no `TripoCache`). So a release-cache hit inside T.generate still counts as a paid call against Budget and still needs a 40-credit balance; generate_multiview has no release cache (read), so a fresh runner pays again. LocalTripoCache.key also omits the default model version.
- **Effect:** Hard designs run out of budget on free hits; multiview is paid on every rerun.
- **Fix:** Give tripo_cache one key/get/put adapter used by retry, multiview included, keyed by model.
- **In #334:** . **Effort:** M

## ORCH-21 (P2, bug, CONFIRMED) Reported grams always use yellow-gold density

- **Where:** `engine/job.py:1280`
- **Evidence:** orch8.py: 1000 mm3 at 18k: default 15.5 g, white 16.0 g. step_lighten:1280 and step_castfix:1298 call W.exact without colour, while the expected range and the metal key use it. 21k/22k are unaffected (same density for all colours).
- **Effect:** 18k white is quoted 3.1 % light and rose 2.1 % heavy; the price table can disagree with the spec sheet.
- **Fix:** Pass the job's gold colour to W.exact.
- **In #334:** . **Effort:** S

## ORCH-22 (P2, bug, TRACED) Escalation builds on the latest Tripo mesh, not the best one

- **Where:** `engine/retry.py:600`
- **Evidence:** ctx.glb = _attempt_glb(adir) after every attempt; ctx.tripo_options likewise at 602. region_*, recipe_* and split_parts take ctx.glb. `best` stores only a count.
- **Effect:** A bad third seed becomes the base of all 8 escalation attempts.
- **Fix:** Store glb/options with the best attempt and use those.
- **In #334:** . **Effort:** S

## ORCH-23 (P2, bug, SUSPECTED) channel_band rebuilds the whole ring but keeps the old gems, stone rows and seat settings

- **Where:** `engine/escalate.py:590`
- **Evidence:** WHOLE_RING includes channel_band, but 'replaces_ring' (590) does not and its branch does not reset `settings`; job.py then does gems = gems + more. Test: run N1/N3 and compare gems_placed before/after when seat_detect finds a field on the Tripo band.
- **Effect:** Doubled stones in the 3DM, render and stone table.
- **Fix:** Use WHOLE_RING for the gem/row reset; keep UNFITTED only for the shank skip.
- **In #334:** . **Effort:** S

## ORCH-24 (P2, bug, CONFIRMED) split_parts drops a part it cannot repair and still reports pass

- **Where:** `engine/escalate.py:756`
- **Evidence:** orch8.py: 8 mm + 4 mm boxes, second repair raises -> volume 576 -> 512, watertight True, 'by parts (1 of 2)'; job.step_repair_parts maps that to verdict pass.
- **Effect:** A petal or claw can vanish without a geometric check noticing.
- **Fix:** Fail (or warn and block delivery) when mans < parts by more than debris volume.
- **In #334:** . **Effort:** S

## ORCH-26 (P2, bug, TRACED) Gallery and region rebuilds use the read stone sizes, not the measured ones

- **Where:** `engine/job.py:1421`
- **Evidence:** detect_and_seat rebinds rec/stones locally and returns only (mesh, gems, rows, centre, settings); _ring_from_shank then passes the old rec to step_gallery and step_regions.
- **Effect:** Rebuilt pave uses a different melee size than the seats and stone table.
- **Fix:** Return the updated rec from detect_and_seat.
- **In #334:** . **Effort:** S

## ORCH-29 (P2, bug, CONFIRMED) wants_lattice matches the word 'flower' and replaces it with a flower-of-life net

- **Where:** `engine/escalate.py:316`
- **Evidence:** orch4.py on 67 recorded readings: CB23 (custom:flower_cluster, pave, openwork False) -> 'flower_of_life'.
- **Effect:** An escalation attempt is wasted on, or damages, a flower ring.
- **Fix:** Match exact motif ids and require openwork or a lattice technique.
- **In #334:** . **Effort:** S

## RENDER-14 (P2, bug, CONFIRMED) The rerender strategy does not understand the matrix gate's failures

- **Where:** `engine/retry.py:331`
- **Evidence:** _RANGE_FAIL needs 'name=val outside'; matrix_check writes 'name val outside', and findall returned [] for both sample strings. 'fill' in 'fill_side ...' sets reframe, which only makes the piece smaller (FILL * 0.85), even if it was too small. Other failures get exposure +0.3. The retry also goes through run_job from the GLB, so geometry is rebuilt. scripts and outputs in a reader probe
- **Effect:** A render failure costs a second geometry run plus 16 renders and is rarely fixed.
- **Fix:** Pass structured failures; keep render_input.pkl and rerun only render_deferred for the failed views.
- **In #334:** . **Effort:** M

## STONES-10 (P2, bug, TRACED) Seat results are written to the wrong row when two stone groups share a role

- **Where:** `engine/job.py:1105`
- **Evidence:** `row = next((x for x in rows if x['role'] == br['role'] and x['shape'] == 'round'), None)`: two 'accent' round groups both update the first row; the second keeps the policy's numbers. br['group'] is available (complex_seats rows carry group).
- **Effect:** Parts list, carats and the gate see the wrong size/count for the second group.
- **Fix:** row = rows[br['group']] (rows are appended one per spec stone in order). Self-check: two accent groups of 1.0 and 1.5 mm keep their own size_mm and count.
- **In #334:** . **Effort:** S

## SURFACE-22 (P2, workflow, TRACED) Finish and handwork notes never reach the factory sheet

- **Where:** `engine/job.py:1858`
- **Evidence:** texture.step_texture returns notes (satin, sandblast, "chase by hand") in its step report; meta["notes"] in job.py 1851-1862 holds only gold, weight, stones and bought parts. Same for inlay material/fill instructions and clasp notes.
- **Effect:** The factory polishes a ring that was ordered satin.
- **Fix:** Collect rep["notes"] of texture, inlays, findings, fine_detail into meta["notes"] and a "Finish and handwork" row in the spec sheet. SELF-CHECK: satin spec -> the text is in the PDF/3DM notes.
- **In #334:** . **Effort:** S

## SURFACE-23 (P2, test, CONFIRMED) The finish step reports pass without measuring the finish

- **Where:** `engine/job.py:1546`
- **Evidence:** FINISH_MEASURE is off unless the env var is 1; finish.apply then has no grade_after and `house = ...get("house_level", True)` gives verdict pass. finish_metrics.house_level({}) also returns passed True (surf9.py); finish_surface.grade with every value None returns house_level True.
- **Effect:** The gate and the reader of the report believe the metal reached the house bar when nobody looked.
- **Fix:** apply(): when not measured return verdict "pass" plus "graded": false and show "finish not measured"; house_level/grade: passed=None when no metric could be read. Use a cheap measure (curvature_noise with n=8000 on the skin faces only). SELF-CHECK: house_level({})["passed"] is None.
- **In #334:** . **Effort:** S

## WEB-13 (P2, bug, TRACED) Customer builds have no time budget, so a hard design ends as "Something went wrong"

- **Where:** `engine/contract.py:465`
- **Evidence:** guarded_job stops starting attempts only when max_seconds is set; the app never sends it (stageParams). engine.yml kills the job at 300 min and the cancelled() step sends failed, which the page shows as a failure. Up to 6 + 8 attempts are allowed; the gate uses 4.5 h for the same ladder. An uncaught build error also sends failed (contract.py:547).
- **Effect:** Breaks "the customer never sees a failure" exactly on the hard designs.
- **Fix:** Default max_seconds below the workflow limit minus one attempt and the render; for stage build send finalizing plus an internal alert, never failed.
- **In #334:** . **Effort:** S

## STONES-23 (P3, bug, TRACED) Stones added by step_regions are always 'round diamond', whatever the order's stone type

- **Where:** `engine/job.py:1263`
- **Evidence:** export.Stone('round', (d,), position, direction, s.kind): material is left at its default 'diamond' (export.py:79) while step_seats passes rules['export_stone'].
- **Effect:** CZ/coloured orders list and draw diamonds for region stones; compounds GEOM-09's carat error.
- **Fix:** Build with the policy: **S.construction_rules(stone_type,'round',d,karat,'pave').get('export_stone',{}). Self-check: a CZ job's 3DM has no diamond material.
- **In #334:** . **Effort:** S

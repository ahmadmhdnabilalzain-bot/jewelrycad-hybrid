# Founder instruction ledger

Every instruction the founder gives is recorded here, so nothing is missed, by any agent or session.

**Rules for anyone working on this repo (humans and AI agents):**
1. Read this file before starting work.
2. Add each new founder instruction as a new row: date, the instruction (quoted or closely paraphrased), its
   status and where it is applied.
3. A later instruction can **supersede** an earlier one. Mark the old row "superseded by #N"; never delete rows.

Status key: ✅ applied · 🔄 in progress · ⏳ planned (phase) · 🔁 standing rule (applies always) · ⛔ superseded

| # | Date | Instruction | Status | Where applied |
|---|---|---|---|---|
| 1 | 2026-10-20 | **Goal:** any single jewelry photo + main size (ring size / bracelet length) → castable resin STL ready for factory casting, sold at $20 per design to all factories. The engine recommends stones and all dimensions; the customer never gives exact dimensions | 🔄 | README, PLAN.md |
| 2 | 2026-10-20 | **Hybrid approach:** AI image-to-3D for the visible design; standard engineered construction only for hidden parts; an exact parametric shank and sizing; then automatic casting repair and checks | 🔁 | PLAN.md §2; engine/ |
| 3 | 2026-10-20 | First task: analyze the designer STLs to extract construction conventions, and hold out photo+STL pairs for blind tests | ✅ | analysis/CONVENTIONS.md, analysis/BLIND_HOLDOUT.md |
| 4 | 2026-10-20 | "Use as many agents as needed"; later: **always use more agents in parallel, and keep them running in the cloud** | 🔁 | cloud sessions per module (see the status issue) |
| 5 | 2026-10-20 | Context: Codex worked about 2 months and couldn't achieve this; the founder handed over to Claude Code | ✅ noted | README decision log |
| 6 | 2026-10-20 | Once the analysis is done, create a plan to develop the app to the target | ✅ | PLAN.md |
| 7 | 2026-10-20 | Reduce the load on the laptop; keep things running in the cloud | 🔁 | Ubicloud Actions + cloud sessions |
| 8 | 2026-10-20 | Start Phase 0 (Tripo) | ✅ | analysis/PHASE0_RESULTS.md |
| 9 | 2026-10-20 | "You can use the browser and access whatever"; use **Microsoft Edge** | 🔁 | pages are opened in Edge |
| 10 | 2026-10-20 | **Nothing remains on the laptop; the whole setup lives on GitHub** | 🔁 | repo + releases; local copies deleted |
| 11 | 2026-10-20 | **GitHub Actions always run on Ubicloud** | 🔁 | all workflows `runs-on: ubicloud-*` |
| 12 | 2026-10-20 | Delete the local project files once moved to GitHub (keeping the training data locally was allowed at first) | ⛔ superseded by #13/#35 | — |
| 13 | 2026-10-20 | Keep the new repo ("do what is right; I need to reach the target") | ✅ | jewelrycad-hybrid |
| 14 | 2026-10-20 | **Don't rely on the founder to do things; the founder only copies and pastes** | 🔁 | memory rule; pages and prompts pre-opened |
| 15 | 2026-10-20 | Migrate the Tripo integration V2 → V3 using the supplied SKILL.md: show the changes first, wait for confirmation, then apply and run the checklist | ✅ | tools/tripo_generate.py, PR history |
| 16 | 2026-10-20 | Verify the workflow, code and knowledge before generating (don't jump straight to spending) | ✅ | probe stage, code review, knowledge audit |
| 17 | 2026-10-20 | **Don't rely on anything Codex made** | 🔁 | README decision log; old-repo assessment kept only verified facts |
| 18 | 2026-10-20 | Use Blender and CadQuery in the pipeline | 🔄 | CadQuery: engine/seats.py; Blender (Cycles, bpy wheel): engine/render.py + render/scene.py |
| 19 | 2026-10-20 | **Customers are anyone**; output = **metal STL + 3DM**; the engine creates **variations** keeping the concept; **photoreal renders** from several angles before the STL; customer approval, then STL | 🔄 | PLAN.md (3c); export: engine/export.py; renders: engine/render.py (`render_job`, karat gold; 9/9 complex designs, release renders-gold-v1), analysis/RENDER_RESULTS.md; Phase 3b exit met: 5/5 complex gold designs CATALOGUE, render judge in the per-view gate (#166) |
| 20 | 2026-10-20 | We're design software: never refuse a request; flag branded designs, customer proceeds at own risk; ToS/privacy must protect us worldwide | ⏳ deferred (see #21) | PLAN.md Phase 5 |
| 21 | 2026-10-20 | Don't spend time on legal now; make the engine work first | 🔁 | — |
| 22 | 2026-10-20 | **Tripo is the 3D engine** (sharper than Replicate); Replicate only for GPU compute if needed | 🔁 | PLAN.md Phase 0 |
| 23 | 2026-10-20 | The training STLs are valid (from the designer, or posted online by designers) | 🔁 | CONVENTIONS: designer minimums are the floors |
| 24 | 2026-10-20 | The engine must learn **how a photo became its STL** | ✅ | analysis/pairs/ (29/29 decoded) |
| 25 | 2026-10-20 | **GitHub is the source of truth:** anyone opening it must understand everything A–Z | 🔁 | README, PLAN, decision log, this ledger |
| 26 | 2026-10-20 | Follow proper GitHub standards (branches, merges) | 🔁 | branch → PR → CI → squash-merge; protected main |
| 27 | 2026-10-20 | Scan the laptop fully and remove all project leftovers | ✅ | Codex leftovers + handover ZIP deleted |
| 28 | 2026-10-20 | Ingest knowledge to the level of a **20-year expert jewelry designer** | 🔄 | knowledge/expert/* (6 domains) |
| 29 | 2026-10-20 | (Question) OpenRouter? → not needed; Claude + Tripo + code | ✅ decided | README decision log |
| 30 | 2026-10-20 | **There will be no test factory** | 🔁 | PLAN Phase 6; engine/castability.py |
| 31 | 2026-10-20 | **Judge results without relying on anyone** (no human reviewers) | 🔁 | engine/judge.py, calibrated; pavé seat floor check `judge.pave_seat_layout` (#188) |
| 32 | 2026-10-20 | Provide a link to see live progress and how many agents are running | ✅ | pinned issue "📊 Live project status" |
| 33 | 2026-10-20 | Won't buy books; use only legitimate free sources (never pirated copies) | 🔁 | knowledge/expert/bench_setting |
| 34 | 2026-10-20 | The old repo will be deleted by the founder once the assessment is done; Topaz not needed; a new Replicate key later if needed | ✅ | analysis/OLD_REPO_ASSESSMENT.md |
| 35 | 2026-10-20 | During development use Claude sessions (the founder's plan), not the Anthropic API; the API only at launch | 🔁 | README decision log; RecordedVisionProvider |
| 36 | 2026-10-20 | **Always record the founder's instructions in a ledger, so nothing is missed** | 🔁 | this file |
| 37 | 2026-10-20 | Keep working without the founder prompting: a **coordinator every 15 minutes** merges finished work and starts follow-ups | 🔁 | `.github/workflows/coordinator.yml` (every 15 min, mechanical) + hourly cloud routine (judgement) |
| 38 | 2026-10-20 | **The product is always gold:** mostly 18k, 21k and 22k, rarely 14k; other metals only if a customer explicitly asks. Every delivered file must work at any gold factory worldwide (UAE, Turkey, India, Italy, Hong Kong) | 🔁 | `knowledge/expert/gold_production/engine_defaults.yaml`; engine follow-up issues |
| 39 | 2026-10-20 | **All builders and agents run on Opus 5.5** | 🔁 | builder A/B routines, hourly coordinator routine and every cloud agent session use `claude-opus-5-5` |
| 40 | 2026-10-20 | **Always gold:** mostly **18k, 21k, 22k**, rarely 14k; other metals only if a customer asks. Factories can be anywhere (UAE, Turkey…), so files must suit the printers, formats and technical requirements common in gold factories worldwide | 🔁 | `knowledge/expert/gold_production/` (agent kb-gold-production); karat-aware weights, minimums and export profiles: `engine/karat.py` (#58), `engine/printers.py` (#60) |
| 41 | 2026-10-20 | **Two weight versions per design: "recommended" and "lightest possible"**, with gram estimates like a real designer gives ("hollow ≈ 3–4 g, solid ≈ X g"), because gold is expensive. A selectable option in the web app | ✅ engine; web option 🔄 | `engine/lighten.py` (versions, castability-gated, karat floors from engine/karat.py), `engine/weight.py` (photo estimate + exact grams); calibration on 40 designer files × 4 karats in `analysis/WEIGHT_VARIANTS.md` (#41, issue #72; full-res sunflower #186); web app option: PLAN Phase 5; sculpted figures: `engine/sculpt.py` (#77, analysis/SCULPT_LIGHTENING.md) |
| 42 | 2026-10-20 | **The customer selects the karat** (18/21/22k, rarely 14k) | 🔄 | web app choices step (`web/`); PLAN Phase 5; karat-aware weights and minimums (agent kb-gold-production follow-ups) |
| 43 | 2026-10-20 | **After analyzing the photo, offer the possible stone types** (zirconia, diamond, lab diamond, …); **the customer selects**, because it changes the stone holders in the STL and how the piece is cast | 🔄 | agent p-stone-types: engine/stone_policy.py, knowledge/expert/stone_types/ |
| 44 | 2026-10-20 | **Send the founder an update every 15 minutes** | 🔁 | `scripts/updates_digest.sh` posts a comment on the pinned "📣 Updates" issue every 15 min (GitHub app/email notification); the merge coordinator is also event-driven |
| 45 | 2026-10-20 | **Finish the project THIS WEEK** (by Sun 25 Oct); stop moving slowly | 🔄 | all remaining phases started in parallel (3, 3b, 3c, 4, 5); builders C (:10) and D (:50) added, for 4 builder runs per hour |
| 46 | 2026-10-20 | **The coordinating session must keep working, not idle, while cloud agents run** | 🔁 | the coordinator session actively merges, resolves conflicts, reviews drafts and launches work |
| 47 | 2026-10-20 | Run every remaining phase in parallel, never sequentially, to meet the deadline | 🔁 | agents p3-end-to-end, p3b-renders, p3c-variations, p4-categories, p5-webapp, plus the module and knowledge agents |
| 48 | 2026-10-20 | **Customer photos will be COMPLEX: any model from any brand. The mermaid ring is the MINIMUM difficulty, not the stretch.** Simple solitaires barely matter. The engine must be extremely smart at designing complex pieces | 🔁 | complex benchmark (agent bench-complex, release bench-complex-v1); freeform pavé, lattice regeneration and Tripo multiview (agent complex-construction); every phase is judged on complex designs |
| 49 | 2026-10-20 | **Don't 'learn' by testing thousands of designs on Tripo.** Build the engine to generalize and to be trustworthy without that spend | 🔁 | building-block coverage matrix + free synthetic tests + Tripo cache (each design paid once) + a small stratified hard benchmark (agent generalization); per-job self-verification, auto-retry, `needs_attention` fallback and a regression suite from real jobs (agent self-verify) |
| 50 | 2026-10-20 | **No launch until the app can design ANY design, however complex.** The ONLY allowed reason to decline a photo is its QUALITY (low resolution, unclear, worn or occluded so the sides don't show). Never decline for complexity; never show a customer a failure | 🔁 | photo-quality gate `engine/photo_gate.py` (#65, `analysis/PHOTO_GATE.md`); `needs_attention` became an internal escalation (`engine/retry.py` escalation ladder + `engine/escalate.py`, follow-up issue per failing block; web shows "being finalized" + ETA, #57); LAUNCH GATE = zero failures on the stratified hard benchmark + a fresh never-seen complex set (`analysis/LAUNCH_GATE.md`, workflow `launch-gate`, #57); launch is decided by the gate, not the calendar |
| 51 | 2026-10-20 | Use more than 4 agents if needed, but **never more than 6 dedicated agents in parallel** | ⤴ superseded by #55 | the coordinating session counts running agents before starting new ones; extra work waits as `follow-up` issues (whether the 4 builder routines count is pending the founder's answer) |
| 52 | 2026-10-21 | **Output quality bar: the H1 sample "looks horrible".** Customer-facing output must look like a designer's CAD: clean polished metal, crisp seats/prongs/beads, stones visible in the renders, no grain. Standard parts (heads, halos, bezels, pavé, shanks) are REBUILT as clean CAD; the Tripo mesh is kept only for truly sculpted parts | 🔁 | #194 (recognize-and-rebuild in engine/job.py, stones + denoised renders); a job whose output is not clean cannot deliver |
| 53 | 2026-10-21 | **Renders in 2 options: with stones and without** (metal only, with clean, intentional empty seats), from the same views. **Render quality must be higher**: the mermaid gold render "feels low"; the target is a high-end catalogue/brand e-commerce look (studio HDRI + softboxes, physically correct karat gold, AgX, no grain, 3000 px or more, correct gem fire) | 🔁 | #194 (render.py two sets, render_judge bar raised) |
| 54 | 2026-10-21 | **High-jewelry house standard: "think of a designer working for Van Cleef, he will definitely do much better than what you showed me."** **"I am expecting perfection from the engine. It should be better than the most senior jewelry human designer ever existed."** Every output must match or beat a top designer's file on every measurable axis (design fidelity, construction, castability, weight efficiency, surface finish, stone setting, renders) | 🔁 | launch gate part C (#196, `analysis/LAUNCH_GATE.md` §5, `tools/launch_gate_c.py`, house-level finish metrics `engine/finish_metrics.py`): a blind designer-vs-engine A/B round where, on the designer pairs, the judge must NOT prefer the designer file, with no axis worse. First run: FAIL, designer preferred 11/11 (`analysis/launch_gate/PART_C.md`). The quality reference is the high-jewelry houses (Van Cleef & Arpels, Cartier, Graff, Bulgari): flawless polish, perfect symmetry, crisp even beads/milgrain/prong tips, and catalogue renders at their level |
| 55 | 2026-10-21 | **"use more agents. 8 instead of 6 is fine always"**: up to 8 dedicated building agents in parallel (supersedes the cap of 6 in #51) | 🔁 | the coordinating session keeps 8 builders busy (routines A–D + cloud sessions); extra work waits as `follow-up` issues |

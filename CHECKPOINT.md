# Checkpoint: PAUSED 2026-10-28 14:45 UTC (Phase 0 of the approved plan in progress)

> Founder: "lets pause after 1 hour and we continue later". Every agent committed its work and stands by. Nothing runs.
> Read first: FOUNDER_INSTRUCTIONS.md #63–#66, and the audit/plan page https://claude.ai/artifact/6aniJmFumQRyjZ5oYeLFst (ledger #66: rules R1–R6, CAD-only delivery, phases 0–3, founder approves each phase). The founder wants updates only as "Phase N done" (+ blockers).

## Phase 0 status (consolidate and measure)

| Step | State | Where |
|---|---|---|
| 0.1 everything on main | track C (#378 @9571cbb), W1 memory (#380 @b73c761), designer comparison (#383 + c45909f) merged into `claude/elegant-tesla-0rm92x` with the full suite green and pushed. Left: agent 13's fit fix (branch `claude/melted-caps`, F1–F5 re-run in progress), agent 22's PR #386, then merge #334 → main and close the superseded PRs #363/#369 | PR #334 |
| 0.2 render verify ($0) | **done**: run 40686131452 passed (exact image on CPU = local renderer, 7/7 views SSIM ≥ 0.9998). Paid mode only pushes the verified image. Billing: private model pays setup + idle + active, ≈ $0.52 max per full proof set. Phase 0 render budget ≤ $10 | PR #381, release `replicate-verify-40686131452` |
| 0.3 scoreboard v1 | agent 21: CAD-only gate run (`--cad-only --no-render`, 45-min cap, identical-input rungs skipped), resumable lanes; stone_seats now reads the CAD quality gate for full-CAD builds; rg154 = builder crash (heads._rail offset2D). Partial results committed | PR #385, `analysis/scoreboard/README.md` (resume commands) |
| 0.4 measurement fixes | agent 22: design-content check (47/47 designer files pass, plain-band builds fail, 7/7 samples pass), judge.yml + R2 judge-id refusal (123 answers now `unverified-self`), export read-back + cleaner (topology bar for our deliverables only). Open: make clean_for_stl incremental (011 OOM), re-run 011 + suite | PR #386 |

## Agents (all on hold)

| # | Session | Branch / PR | Next step on resume |
|---|---|---|---|
| 21 scoreboard | session_01CnH9wqbLDGzMQSQbvPF3Ga | claude/scoreboard-v1, #385 (held at 6b26d67) | 4/49 done (H2, H6 render_pending; H4, CB01 escalated); H1, CB03 re-run. Resume: `nohup setsid tools/scoreboard_lanes/sb2_lane.sh 1 "<lane-1 ids>"` and lane 2, ids in `analysis/scoreboard/README.md` ("Resumable"), `--resume` skips done designs; then compare sheets → judge pending |
| 22 measurement | session_01CnH9wsaadkB19fyGLWaPKv | claude/measurement-fixes, #386 | incremental clean_for_stl, 011 end to end, full suite |
| 13 fit | session_01CnH9wrtoivUbFKiPddL4SY | claude/melted-caps (held at d42e290) | on 93b0ecd: F2a 7/7 (0 melted), F2b/F3/F4 pass, F046 regression fixed. Left: F1 (140) + F5 on 93b0ecd, quality gate on 7, TABLE.md, draft PR into claude/elegant-tesla-0rm92x (~2 h) |
| 14 Replicate | session_01CnH9wt1gErnjKrVEXKsnrT | claude/replicate-render, #381 | done for Phase 0 (merge #381 in 0.1) |
| 6, 12, 15 | track C, W1, designer comparison | merged | done |
| 10 proof sheets | claude/track-h-bar | parked: redo on GPU after Phase 0 |
| 16–20 tracks I/J/K/L/M | #384 (I) + branches | parked until Phase 1's order; #384 needs independent judging |
| 17 track J | session_01CnH9wsu9qJaKb1irtXViJJ | claude/track-j-relief @0e03343, draft #388 | on hold. relief.py/rosette.py/dome.py, tests green; TAKIM 6 R via intent+plan: 1 watertight body, +12.4 % mass; J1 self-recorded fail (~0.2 mm shoulder notch), needs separate judge (R2). Not done: final quality gate (OOM/1 h at 3.9M faces), J6 STL check 5/8. Risk: 3–4M faces vs designer 315k. Proposal (needs Phase 1 approval): port lattice.py patterns + texture.py no-texture zones into relief.py, cut face counts |
| 20 track L | session_01CnH9wrYS7ZNewhECjjN63G | claude/track-l-pendants, draft #389 | on hold. Non-ring routing to CAD (pendant_intent.py → plan.build_nonring → pendants.py), 0 credits. Crossrod: 1 watertight body, cast+quality PASS, +11 % weight (16 vs 15 rods). KOCANLi: −11 %, cast WARN, generic lattice (wire track I's organic). earring122: +5 %, cast WARN. L1 answers self-recorded (needs judge, R2); last regression batch stopped mid-run (re-run test_escalate/verify/render). Fix if approved: wrap findings.py (karat-scaled bails, rings, posts) instead of pendants.py copies; pair mode from earring.mirror_score |
| 18 track K | session_01CnH9wscQ28DkgJbJotqSKN | claude/track-k-bracelets @8b7c520, draft #387 | finished 16:51 UTC (worked past the pause), now idle. cad/bracelets.py (strips, bangles, hinge, box clasp, curb/link) wired intent → plan.build_bracelet → job, 0 credits; tests green. Self-reported: K1 MATCH 4/4, K3 watertight + quality pass (cast warn), weights −9.9…+11.4 %. Misses: braid strands 19–22 % thick, EE2 plates, residual 7.5–8.2 vs 3.4 µm; plait softer, no diamond-cut. Needs independent judge (R2). Port plan if approved: manifold knuckle/pin hole into findings.py, bracelet.bangle calls cad.bracelets, parts.layout_flat for halves, parts.hang for 20's link, shank.measure_inner sizing |
| 19 track M | session_01CnH9wrnsY83P7DzhtSmbak | claude/track-m-filigree @a1227ab, draft #390 | on hold 17:20 UTC (let in-flight local builds finish, $0). cad/filigree.py via intent → plan → job (no sketch). 011: 88 % of designer area, 14.19 vs 13.81 g, 1 body; sunflower: 98 % area, 4.59 vs 4.21 g; gate pass, castability warn, M1–M4/M6 self-pass. M5 open (needs independent judge; sunflower job+judge not run, 0 credits). Risks: 011 3.6M faces, castability ~13 GB; reloaded STL 155 non-manifold edges (designer 20). Next: sunflower job + judge, fewer faces. Proposed split if approved: track I = pattern webs + filleted-node solidifier, swap centre dome for organic.dome_lattice, track J relief.py = pierced sheets/plates, filigree.py = petal/shank composition + routing, port petals.py ring stacking + gap rule |

## Resume steps

1. Tell agents 21, 22, 13 to resume their "next step" above (≤ 5 agents, R5).
2. Merge 13's fit PR and #386 into #334 after the full suite, then #381; merge #334 → main.
3. When the scoreboard run ends: dispatch `judge.yml` (independent judge, capped) on its compare sheets, finish the scoreboard, report "Phase 0 done" with the ranked Phase 1 order for approval.
4. Namespace is cancelled (founder, 28 Oct): any workflow needed must move to `ubuntu-latest` first.

---

# Checkpoint: project ON HOLD (2026-10-26), RESUMED 2026-10-27

> **Resumed 2026-10-27 (ledger #63).** A coordinator session runs 5 parallel Claude agents (ledger #64). The routines below stay paused. Every workflow is `workflow_dispatch` only, so nothing runs on Namespace unless Claude dispatches it by hand. Tests, CAD builds and renders run in the Claude session. This replaces resume steps 1–2.

The founder paused the project on 2026-10-26 to start a different one (ledger #62). This file is the single place to
resume from. Read it first, then FOUNDER_INSTRUCTIONS.md (rows #1–#62), PLAN.md and `analysis/FULL_CAD.md`.

## What is stopped

- **Cloud agents:** all idle. Nothing was told to restart; each one's work is on its branch and PR (below).
- **Hourly routines (claude.ai):** all paused. Re-enable them with RemoteTrigger `update {"enabled": true}`:
  - coordinator `trig_01CmcchRsexD3NTH7dpdLysj`
  - builder A `trig_01QKJUedPeHC8vekVh1Czhdo`
  - builder B `trig_012tE4XJ3uUGGY5gTiktti8z`
  - builder C `trig_01LEm6XPFEnzSwMcB5hTxJko`
  - builder D `trig_01CqGxwQaEHuM7g4P7xx7qJt`
- **GitHub Actions:** every queued/running run was cancelled. Workflows are still enabled; with no agent or routine
  pushing, nothing triggers them.

## Money (read before restarting anything)

- **Namespace** (runners, Team plan $100/month incl. 100,000 unit-minutes, period 21 Oct – 20 Nov):
  - **253,024 unit-minutes** were used by 26 Oct, so the upcoming invoice is **$325.21**.
  - The overage came from agents' heavy workflows: the shank-gate jobs ran ~3.7 h each on the 64 GB `jc-16`
    profile, and the CI suite grew to 70+ min per run.
  - Namespace has no spending cap.
  - **Decision (founder, 26 Oct, ledger #62):** at resume time, stay on Namespace for at most 10 days, then move
    ALL processing into the Claude Code cloud sessions and cancel Namespace.
  - The daily brake level was not chosen yet: 3,300/day (plan only) vs 15,000/day (≈ +$225 per 10 days).
  - **Cancel or downgrade the Namespace plan before 20 Nov if the project is still on hold** (founder's call).
- **Ubicloud:** left on 21 Oct. Its account was suspended over a 758 USD charge (ledger #56); unresolved with them.
- **Tripo:** balance 1,700 credits (21 Oct). The key was rotated on 21 Oct. Up to 400 credits are approved for the
  settings A/B test (#298, ledger #61), not run yet.

### Drafted, not merged: the automatic budget brake

`scripts/budget_brake.py` (in the repo, self-checked, NOT wired to any workflow yet; the trigger workflow `budget-brake.yml` still has to be written: run it on `ubuntu-latest` after coordinator/CI runs, throttled to every 20 min, with `actions: write`). It sums today's
unit-minutes from job records and, over the daily budget, disables every heavy workflow and cancels its runs. Build
it first if Namespace is used again. Rule for every agent: run tests, CAD builds and renders inside the Claude
session; Namespace only for the small merge check, Tripo calls and rare approved heavy jobs.

## Where the engine stands

- **Architecture switch (ledger #59–#60):** every piece is BUILT in CAD, and Tripo is only a 3D sketch/reference.
  Contract and tracks: `analysis/FULL_CAD.md`.
- **On main:** `engine/cad/types.py`, `fit.py`, `heads.py`, `intent.py`, `ornaments.py`, `sculpt.py`, `shanks.py`
  (+ tests).
- **Open work (resume from these PRs):**

| PR | Track / topic | State |
|---|---|---|
| #334 | A: `cad/plan.py` (intent → builders → one cast body) + `job.py` | draft |
| #357 | G: quality gate `engine/cad/quality.py` (#294) | draft, WIP |
| #199 | rebuild + stones in every render, two render options (#194) | draft |
| #327 | job finish step (polish the Tripo skin, CAD protected) | draft, WIP |
| #349 | preview renders graded but never delivered; seat match | draft |
| #353 | lighten: smooth scoop keeps the printer bar | ready |
| #355 | CB09 lotus residuals 2 | draft |

- **Track issues:**
  - A #288, B #289, C #290, D #291, E #292, F #293, G #294, H #295, R #296
  - production detail #280; never deliver after a failed understanding #285; Tripo settings A/B #298
  - 54 open `follow-up` issues in total.
- **Last launch-gate report (22 Oct):** 0/49. All 49 "crashed" because the engine moved to full CAD mid-run. The
  gate needs a clean run once track A lands.
- **Founder's verdict on the last never-seen sample** (W2, release `demo-web-v1`): "horrible… Windows 98… 30–40% of
  the shape". This triggered the full-CAD switch. Demo inputs: release `demo-web-inputs` (W1–W3 + `W2.glb`),
  workflow `demo-web` on branch `claude/demo-web`.

## The bar (unchanged)

Better than the most senior designer (Van Cleef level, #54), production-detailed STL at printer resolution (#57),
renders at Matrix Gold / Rhino quality (#58), no customer-facing failure (#50), always gold (#38), launch only on a
zero-failure launch gate (#50).

## How to resume

1. Decide the Namespace daily brake (or move straight to Claude-session compute), and land the budget brake.
2. Re-enable the coordinator routine, then builders as needed (≤ 8 agents, #55).
3. Restart the track agents on their PRs (A first: plan + job integration).
4. Prove on H1–H6 and W1–W3 with before/after sheets, then rerun the launch gate.

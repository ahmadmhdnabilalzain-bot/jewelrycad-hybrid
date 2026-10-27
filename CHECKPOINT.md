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

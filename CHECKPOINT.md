# Checkpoint: project ON HOLD (2026-10-26), RESUMED 2026-10-27

> **History. The current state is in [HANDOVER.md](HANDOVER.md).**

> **Resumed 2026-10-27 (ledger #63).** A coordinator session runs 5 parallel Claude agents (ledger #64). The routines below stay paused. Every workflow is `workflow_dispatch` only, so nothing runs unless Claude dispatches it by hand, and every job runs on GitHub's own runners (ledger #68). Tests, CAD builds and renders run in the Claude session. This replaces resume steps 1–2.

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

- **Runners:** GitHub's own only (ledger #68). Standard runners are free while the repo is public; a private repo gets
  2 vCPU / 8 GB and a monthly allowance instead.
- **Tripo:** balance 1,700 credits (21 Oct). The key was rotated on 21 Oct. Up to 400 credits are approved for the
  settings A/B test (#298, ledger #61), not run yet.

Rule for every agent: run tests, CAD builds and renders inside the Claude session; workflows only for the merge check,
Tripo calls and rare approved heavy jobs.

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

1. Re-enable the coordinator routine, then builders as needed (≤ 8 agents, #55).
2. Restart the track agents on their PRs (A first: plan + job integration).
3. Prove on H1–H6 and W1–W3 with before/after sheets, then rerun the launch gate.

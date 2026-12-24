# Rules for every work session

**Start:** read this page, your brief, `analysis/proof_plan/README.md`, the findings it names in
`analysis/audit_2026-12-21/packages/`, and `analysis/FULL_CAD.md`. List the existing code for your topic first: this
repo already holds a lot, reuse it before you write anything new.

**Branch:** work from the current base, named at the top of [HANDOVER.md](../../HANDOVER.md). Push only to your own branch. Open one
draft pull request with that base. Never push to `main` or to the base branch, never merge, never approve. When the base
moves, merge it into your branch (no rebase, no force push).

**Never:**
- dispatch a GitHub workflow, make a paid call (Tripo, model APIs, Replicate), or start a rented machine;
- open or download the blind holdout targets (`holdout_targets.zip`) or use a number measured from the sealed designer
  files H1-H7;
- commit customer data, secrets, personal details, large meshes or renders: this repo is public;
- deliver a raw 3D sketch surface (ledger #59), loosen a limit, or skip, delete or weaken a test to get green.

**How to work:**
- Setup: `uv sync` once, then run from the repo root as `.github/workflows/ci.yml` does. Your machine is your own: use it.
- Cause, not symptom. Reproduce a finding first; a finding can be wrong, then say so with proof.
- Every fix or builder has a test that fails without it. Tests check the finished solid (closed, one body or the named
  number of bodies, walls, stones held, moving parts that move and do not fall apart), not only that code ran.
- Look at your work: render a quick picture of what you build and compare it with the photo or designer file before you
  call it good. Metrics alone have passed ugly pieces before.
- Small functions, clear names, types, each rule in one place with its source, errors that name the step, the part and the
  number. No silent fallback, no swallowed error, no dead code, no copied code.
- A new public module in `engine/bench` goes into `agent/brief_map.yaml` in the same pull request: under `tools:` of the element it serves, or in `left_out:`.
- Change only the files your brief owns. In shared files add only the lines that call your module, and list them in the
  pull request. If you need more from another brief's file, write it in the pull request under "Needs".
- Every kind of jewelry counts: no assumption of a finger, a shank or a ring size outside ring code.
- Build time matters: a whole design has one hour. State the seconds and the memory of your builder.
- Commit small, one topic each.

**Done** means: your brief's "Ends when" is met, shown by commands and their real output in the pull request. Say plainly
what is not done or not proven. You do not grade your own work: a separate reviewer does.

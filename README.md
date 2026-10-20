# JewelryCAD Hybrid: an AI jewelry designer

**One photo of any jewelry + the main size → design variations → photoreal renders → after approval, a
factory-ready metal STL + 3DM file and a spec sheet.** For anyone: factories, wholesalers, or a private buyer
with a screenshot of a ring they liked. The user never enters dimensions: the engine recommends the stones and
every hidden dimension, based on how professional designers actually build. Price target: $20 per design.

GitHub is the single source of truth for this project: code, data, analysis, decisions and results all
live here. Nothing important exists only on someone's laptop.

## Start here

| You want… | Read |
|---|---|
| **Every founder instruction (read first)** | [`FOUNDER_INSTRUCTIONS.md`](FOUNDER_INSTRUCTIONS.md) |
| The full plan, phases and exit tests | [`PLAN.md`](PLAN.md) |
| How designers build castable jewelry (the engine's rules, with numbers) | [`analysis/CONVENTIONS.md`](analysis/CONVENTIONS.md) |
| Proof those rules were independently re-measured | [`analysis/audit/AUDIT.md`](analysis/audit/AUDIT.md) |
| How a designer got from a specific photo to a specific STL (the engine's playbook) | [`analysis/pairs/`](analysis/pairs/) (`GROUP_*.md` first) |
| Phase 0: how good Tripo really is (scored blind) | [`analysis/PHASE0_RESULTS.md`](analysis/PHASE0_RESULTS.md) |
| The sealed blind-test set and its protocol | [`analysis/BLIND_HOLDOUT.md`](analysis/BLIND_HOLDOUT.md) |
| Gold for factories worldwide: 22k/21k/18k/14k alloys, per-karat minimums, hallmarks, printers, file requirements | [`knowledge/expert/gold_production/`](knowledge/expert/gold_production/) |
| The web app (Phase 5): run, deploy, secrets, engine contract | [`web/README.md`](web/README.md), [`web/ENV.md`](web/ENV.md), [`web/ENGINE_CONTRACT.md`](web/ENGINE_CONTRACT.md) |
| Raw per-group measurements | `analysis/A1_…` to `analysis/E_…` / `notes.md` |

## How the engine works (target design)

1. **Understand** the photo into a structured design spec: piece type, motifs, stones, settings, shank style.
2. **Recommend** every hidden dimension and stone size from `CONVENTIONS.md`.
3. **Optional variations** that keep the concept (pattern, engraving, stones), shown as concept images first.
4. **Visible form** from **Tripo** image-to-3D (the chosen engine).
5. **Exact construction** in code:
   - CadQuery: the shank at the ordered size, stone seats, prongs, bails
   - manifold3d: booleans with the AI mesh
6. **Repair and checks:**
   - watertight, wall thickness at the designers' minimums
   - ring size ±0.05 mm, clearances, weight
7. **Photoreal renders** of the actual model (Blender Cycles), then user approval.
8. **Deliver** STL + 3DM + spec sheet.

## Status (2026-10-20)

- ✅ **Designer files analysed.** 50 training STLs were analysed by 6 analysts, then independently re-measured
  (13 claims confirmed, 9 range-corrected, 3 wrong, all fixed).
- 🔄 **Photo→STL decoding.** 9 of about 30 training pairs decoded so far (rose-gold ring family); the other
  groups are in progress.
- ✅ **Phase 0: Tripo quality ceiling on the 7 sealed blind photos.** Rings: form right at ~1 mm, fine detail not.
  - Done: all 7 generated (v3.1, Ultra geometry, 40 credits each).
  - Done: scored against the revealed designer STLs (see `analysis/PHASE0_RESULTS.md`).
- ⏳ **Phase 1** (repair, exact shank, seats, 3DM export) has not started.
- 🔄 **Phase 5 web app** (`web/`): the full customer flow runs end to end on a mock engine with Playwright
  smoke tests in CI; it switches to the real engine when `job.yml` lands and the keys in `web/ENV.md` are pasted.

## Where everything is

| What | Where |
|---|---|
| Code: Phase 0 Tripo client, scorer, measuring tool, self-checks | `tools/` |
| Workflows (always on Ubicloud runners) | `.github/workflows/phase0.yml`: stages `probe` / `generate` / `score` |
| Training data: designer STLs + photo/STL originals | release **`training-data-v1`** |
| Blind holdout: 7 photos + sealed targets | release **`blind-holdout-v1`** (targets are downloaded only by the `score` stage, after all 7 are generated) |
| Phase 0 outputs: Tripo GLBs, task logs, scores, overlays | release **`phase0-tripo`** |
| Secrets | GitHub repo secrets: `TRIPO_API_KEY` |

Run a stage: Actions → `phase0` → *Run workflow* → choose the stage. Locally: `uv sync`, then
`uv run python tools/<script>.py`. Python 3.13 is pinned, because manifold3d has no wheel for 3.15.

## Founder decisions (log)

| Date | Decision |
|---|---|
| 2026-10-20 | **Hybrid approach:** AI image-to-3D for the visible design; engineered construction for hidden parts; an exact parametric shank; automatic repair and checks |
| 2026-10-20 | **Nothing from the earlier Codex project is reused** (it ran about 2 months without a working result): no code, workflows, outputs or conclusions |
| 2026-10-20 | **Tripo** is the image-to-3D engine (sharper than the Replicate-hosted models tried earlier). Replicate is only a GPU-compute option |
| 2026-10-20 | **Users are anyone.** Outputs are a **metal STL + 3DM**, plus **variations** and **photoreal renders with approval** before production files |
| 2026-10-20 | **The training STLs are valid, production-proven designer work.** Their minimum gauges are the engine's floors, not stricter numbers of our own |
| 2026-10-20 | **Branded designs:** the engine never refuses. A flag plus a logged user acknowledgment, and legal docs; deferred until the engine works |
| 2026-10-20 | **GitHub is the source of truth;** CI runs on **Ubicloud**; nothing stays on the laptop |
| 2026-10-20 | **AI models:** Claude through the Anthropic API reads the photo; Tripo makes the 3D and (via its image-to-image models) the variation concept images. No OpenRouter for now (only later, for model fallback). All geometry is deterministic code. Keys are GitHub secrets |
| 2026-10-20 | **Expert knowledge to the level of a 20-year designer:** researched per domain (gems and settings, sizing and findings, metals and casting, design vocabulary, CAD workflow) into `knowledge/expert/`. Every rule has numbers and a cited source, and is checked against the designers' STLs, which win conflicts |
| 2026-10-20 | **Work runs as parallel cloud agents** (one branch and PR each). Live progress: the pinned **📊 Live project status** issue |
| 2026-10-20 | **No test factory.** Production readiness = the designer standard + software castability analysis (calibrated so every proven designer file passes) + field feedback after launch (PLAN Phase 6) |
| 2026-10-20 | **No human judges.** Same-design, render-quality and castability verdicts come from automated judges, calibrated on the training pairs where the answer is known |
| 2026-10-20 | **AI during development runs on Claude sessions (founder's Max plan), not the API.** Their judgments and readings are recorded as data and replayed by the engine (`RecordedVisionProvider`). The Anthropic API (`AnthropicVisionProvider`) is switched on only at launch (Phase 5) |

## Ground rules for contributors

- **Blind protocol:** never open `blind-holdout-v1/holdout_targets.zip` except through the `score` stage.
  New test designs go into the holdout **before** anyone looks at their STLs.
- **Agents: keep your PR as a draft while working; mark it ready (`gh pr ready`) only when its done-criteria are met.** The coordinator (every 15 min) merges ready PRs whose `self-checks` pass.
- Every module ships with one runnable self-check (`tools/test_*.py`); CI runs them before every stage.
- Accept work only by measured numbers on real files, not by reports or receipts.

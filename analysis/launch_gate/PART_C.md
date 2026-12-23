# Launch gate part C: engine vs designer at high-jewelry house level (ledger #54, issue #196)

**Verdict: FAIL.** The engine is not yet as good as the designer on any of the 11 pairs it could build. A blind
judge preferred the designer's file for the gold factory on **11/11** pairs, for the buyer on **10/11**, and for
finish on **11/11**.

The rule is in [`../LAUNCH_GATE.md`](../LAUNCH_GATE.md) §5, the code in `tools/launch_gate_c.py`, the metrics in
`engine/finish_metrics.py`. Nothing is excluded: a pair that cannot run counts as a failure.

Run 2, 2026-10-21, engine `4f39f43`, workflow `launch-gate` (part C) run
[39530929612](https://github.com/ahmadmhdnabilalzain-bot/jewelrycad-hybrid/actions/runs/39530929612) on GitHub Actions
16 vCPU / 64 GB runners. Cached meshes only: **0 Tripo calls, 0 credits**. Raw results are on the release `launch-gate`
(`c-result-39530929612-<id>.json`, and `c-39530929612-<id>.zip` with the engine STL/3DM, both pieces' renders and the
sheets). A copy of the results and the report is in [`part_c/run_39530929612/`](part_c/run_39530929612/).

## 1. Summary

| Pairs | Not worse on every axis | Worse on an axis | Holdout waiting for `score-c` | No cached mesh | No engine output | Failures |
|---|---|---|---|---|---|---|
| 36 (29 training + 7 holdouts) | **0** | 11 | 4 (H1, H2, H3, H6) | 16 | 5 | **32** (+ 4 not scored yet) |

- **No cached mesh (16):** adcad323, crossrod, dragon, earring122, glbr0013, glbr0020, gpd0006, panther, r46, rg158,
  rg180, rg188, rg190, ring021, stark, sunflower. These photos were never generated in the benchmark setting (the
  launch-gate mesh budget covered 13 training pairs, #177).
- **No engine output (5):** glbr0031 (tennis bracelet), neck10010 (key pendant), H4 (bracelet), H5 (pendant) and H7
  (earrings). `engine/job.py` builds rings only, so every attempt stops with "Phase 3 jobs are rings" (#90).
- **Holdouts:** the engine side of H1, H2, H3 and H6 ran in this workflow from the photo only. Their designer side is
  measured only by the phase0 `score-c` stage (blind protocol). That stage comes with this PR, and phase0 can be
  dispatched only from main, so the holdouts are scored after the merge.

### Per axis: pairs where the engine is not worse (11 compared)

| Axis | Not worse | What decides it |
|---|---|---|
| fidelity to the photo | 6/11 | blind vision rubric (judge.py, weighted 0–4), engine ≥ designer − 0.25 |
| surface (polish, edges) | **0/11** | engine polish residual 2.6–6.1 µm vs designer 0.3–4.7 µm; edge crispness lower on 10/11 pairs |
| stone setting | 2/11 | seats found / stones read; seat Ø and depth CV. The engine's 3DM holds a stone on only 3 of 11 pairs |
| castability | 7/11 | engine WARN where the designer PASSes (rg154, rg173, rg230); pavedome engine FAIL |
| weight (18k, at the order's ID) | 3/11 | see §4: several designer files read no grams in this run (fixed since) |
| wearability | 11/11 | ID exact on every ring (17.317–17.324 mm for US 7, ±0.05); no extra sharp convex edges |
| render quality | **0/11** | blind render rubric mean: engine 2.3–3.8, designer 4.0–4.7 |
| house finish | 6/11 | symmetry and bead/prong regularity vs the designer, plus the absolute house bar |

### Blind A/B judge (engine/ab_judge.py)

| Question | Engine preferred | Designer preferred | Tie | Designer share (pass ≤ 50 %) |
|---|---|---|---|---|
| gold factory | 0 | 11 | 0 | **100 %** |
| buyer | 1 (rg154) | 10 | 0 | **91 %** |
| finish | 0 | 11 | 0 | **100 %** |

The engine stood on the left (A) in 5 pairs and on the right (B) in 6 pairs, so the side did not decide it. The one
engine win, the rg154 buyer vote, was on design fidelity: "A is closer to the design, with open flat kite frames, so
a buyer would prefer its look despite its rippled surface". The same judge gave the designer the factory and finish
votes on rg154.

### House reference (VCA, Cartier, Graff, Bulgari)

**Not judged in this run: 0/15 reference images could be fetched.** The 15 official product pages are in
`part_c/house_reference.yaml`. From the CI runners, vancleefarpels.com, cartier.com and bulgari.com answer 403 (bot
protection) and graff.com loops on a redirect. The development sandbox cannot reach them either. Part C cannot pass
without this check: a "could not verify" counts as a fail. To unblock it, the images need a source that serves them
to a server, for example images saved once by hand into a private release asset (a quality reference only, never
published).

## 2. Calibration of the house bar

`part_c/calibrate.py` measured 40 designer files (the 29 decoded pairs + the 11 files of `training_designer_stl.zip`)
and the 13 raw Tripo meshes of the runnable training pairs, each scaled to its designer file's size. Table:
[`part_c/calibration_table.md`](part_c/calibration_table.md); data: `part_c/calibration.jsonl`,
`part_c/tripo_castability.json`.

**What I found:** the surface metrics alone do **not** separate a raw Tripo mesh from a designer file on an absolute
scale. A raw Tripo GLB (1.9 M faces) is smooth at 0.25 mm: polish residual 0.3–3.8 µm on 12 of 13 (10.8 on neck10010),
against 0.06–19.3 µm on the designer files. Designer pieces also span a wide range, from 011's filigree (edge crispness 0.04) to a plain band
(1.0). What a raw mesh lacks is crisp construction: edges, seats, beads. Compared with the designer file of the same
design, the raw mesh has lower edge crispness on 9/13 pairs (equal on rg230, higher on fivestone, rg112 and rg168).

So the bar has two parts:

- **Absolute house bar** (`finish_metrics.HOUSE`): no worse than the worst production-proven designer file on the
  design-independent metrics (polish residual ≤ 20 µm, normal jitter ≤ 4.5°, bead/prong size CV ≤ 0.35), **and** a
  castable closed solid (`castability` not FAIL).
- **Same-design axes:** crispness, seats, spacing, sharp edges and symmetry are graded against the designer file of
  the same design (the part C axes).

| Set | At the absolute house bar |
|---|---|
| designer files | **40/40** |
| raw Tripo meshes | **2/13** (11 fail castability: no closed solid) |

**The calibration target "raw Tripo must fail" is met on 11 of 13, not 13.** The raw Tripo meshes of pavedome and
rg193 are castable (WARN) and inside every design-independent bar. No finish threshold fails them without also
failing a production-proven designer file. Both do fail the same-design comparison (pavedome crispness 0.19 vs 0.69
and 0 beads vs 318; rg193 crispness 0.52 vs 1.0).

The engine outputs show the same weakness of the absolute bar. **12/15** engine outputs are at the house bar, yet
the blind judge called 10 of 11 engine renders REJECT for rippled, pitted surfaces. The same-design surface axis
caught all of them (0/11 not worse). The gate relies on the same-design axes for finish. The absolute bar only
catches gross defects.

## 3. Per pair

| Pair | Fidelity eng / des | Polish µm eng / des | Edge crispness eng / des | Render eng / des | Castability eng / des | What the judge saw on the engine piece |
|---|---|---|---|---|---|---|
| fivestone | 3.90 / 4.00 | 2.58 / 1.24 | 0.50 / 0.78 | 3.50 / 4.67 | WARN / WARN | rippled, fingerprint-like surface; lumpy prong beads |
| mermaid | 2.50 / 3.80 | 5.18 / 2.46 | 0.46 / 0.68 | 3.50 / 4.67 | WARN / WARN | solid metal plug where the centre stone sits; melted pavé and scales |
| pavedome | 1.70 / 3.65 | 6.13 / 0.27 | 0.73 / 0.69 | 2.33 / 4.00 | **FAIL** / WARN | **three overlapping, intersecting copies of the ring**; 16.96 g vs 6.58 g |
| rg112 | 3.60 / 4.00 | 3.64 / 0.66 | 0.21 / 0.75 | 3.17 / 4.67 | WARN / WARN | streaky, torn reflections; ragged piercings |
| rg154 | 3.25 / 2.60 | 5.75 / 4.67 | 0.26 / 1.00 | 3.50 / 4.50 | WARN / PASS | striations; blobby centre setting (but closer to the design than the designer file) |
| rg168 | 3.80 / 3.05 | 3.45 / 3.13 | 0.10 / 0.88 | 3.50 / 4.33 | WARN / WARN | rippled twist; soft, lumpy halo beads |
| rg173 | 2.25 / 3.00 | 4.51 / 2.61 | 0.52 / 1.00 | 3.17 / 4.33 | WARN / PASS | stair-step ripples; kinked squared shoulders |
| rg193 | 3.65 / 3.15 | 4.70 / 2.76 | 0.23 / 1.00 | 3.83 / 4.33 | WARN / WARN | lumpy, fused cluster head (keeps the leaf openwork better) |
| rg230 | 3.75 / 4.00 | 5.42 / 2.37 | 0.88 / 1.00 | 3.33 / 4.33 | WARN / PASS | staircase banding and speckled pitting |
| ring008 | 3.30 / 3.00 | 3.35 / 1.27 | 0.02 / 1.00 | 3.17 / 4.17 | WARN / WARN | blotches, pits, melted seat grid |
| scrollband | 1.75 / 3.80 | 5.09 / 0.50 | 0.46 / 1.00 | 3.00 / 4.33 | WARN / WARN | band distorted, scroll relief illegible |

The engine side of every holdout that ran is on the release, and so are its absolute numbers. H1: 13.3 g at 18k.
H2: polish 5.1 µm. H3: normal jitter above the house bar. H6: castability WARN. Their comparison waits for
`score-c`.

## 4. What this run shows, largest gap first

1. **The surface is not polished.** Every engine piece shows ripples, stair-steps or pitting that the designer files
   do not have: polish residual 1.1–23× the designer's. The raw Tripo GLB is smoother than the engine output
   (fivestone: raw 1.31 µm, engine 2.58 µm, designer 1.24 µm). The roughness therefore comes from the engine's own
   repair, remesh and lightening steps, not from Tripo. This is the main input for #197 (`engine/finish.py`), which
   can import `finish_metrics` to check its own output.
2. **Edges are soft.** Edge crispness is lower than the designer's on 10/11 pairs, down to 0.02 (ring008) against
   1.0.
3. **Stones are missing.** The engine's 3DM holds a stone on only 3 of 11 pairs (mermaid, rg154, rg168, one stone
   each). The rest render as empty or lumpy seats. This is #194's recognize-and-rebuild work (ledger #52).
4. **Construction bugs.** pavedome is three intersecting copies of the ring (castability FAIL, 2.6× the designer's
   weight). mermaid has a solid plug where its centre stone sits.
5. **Non-ring pieces cannot be built** (5 pairs, #90), and **16 photos have no cached mesh**. Neither can be judged
   until it runs.
6. **Weight:** the engine is lighter than the designer on fivestone, rg112 and rg168 at the same size and karat.
   Five designer files read no grams in this run because their mesh is not one closed volume. Since `7f0f918`, both
   sides use castability's union volume, so the next run weighs them.
7. **The house reference images are unreachable** from servers (§1), so the "indistinguishable from VCA" check cannot
   run yet.

## 5. How the judging was done (no human reviewers, ledger #31; Claude-session judgments, ledger #35)

- Two fresh Claude-session judges (a third for pavedome) saw only neutrally named images. For each pair they got
  `fidelity_1/2.jpg` (the photo + 4 views of each piece), `render_1/2.png` and `ab.jpg`. They used the repo's own
  rubrics (`judge.RUBRIC`, `render_judge.RENDER_RUBRIC`, `ab_judge.AB_RUBRIC`). Nothing told them which piece was the
  engine's.
- The 1/2 order was a seeded shuffle, kept in `part_c/blind_key_run39530929612.json`. The A/B order is
  `ab_judge.order` (a hash of the pair id). Both were decoded only afterwards
  (`part_c/record_judgments.py` → `part_c/judgments.json`, `render_judgments.json`, `ab_judgments.json`).
- `c-report` re-judges the stored results at report time. Re-running
  `uv run python tools/launch_gate.py c-report --plan <c-plan json> --results <dir of result.json> --out <dir>` on the
  release assets reproduces this report.
- The launch run replaces the recorded judges with `--vision anthropic` (`AnthropicVisionProvider`,
  `AnthropicABProvider`).

## 6. Runs

| Run | Engine | What happened |
|---|---|---|
| [39529303771](https://github.com/ahmadmhdnabilalzain-bot/jewelrycad-hybrid/actions/runs/39529303771) | `3f2cfb7` | plan failed: the push payload had no file list (fixed) |
| [39529432451](https://github.com/ahmadmhdnabilalzain-bot/jewelrycad-hybrid/actions/runs/39529432451) | `cff35b7` | defaulted to part A by mistake; cancelled before its report job ran, so nothing was published |
| [39530553135](https://github.com/ahmadmhdnabilalzain-bot/jewelrycad-hybrid/actions/runs/39530553135) | `d174dfc` | run 1: every training pair lost in the designer-extraction step (`unzip -d` needs its parent folder; fixed) |
| [39530929612](https://github.com/ahmadmhdnabilalzain-bot/jewelrycad-hybrid/actions/runs/39530929612) | `4f39f43` | **run 2: the numbers above** |
| [39537357208](https://github.com/ahmadmhdnabilalzain-bot/jewelrycad-hybrid/actions/runs/39537357208) | `879bb50` | a merge of main brought main's `RUN` edit, so a part A run started on this branch. It was cancelled, but its `report` job (`if: always()`) overwrote the release's `launch_gate.json` / `LAUNCH_GATE_REPORT.md` with the cancelled designs as crashed, and opened #215 (closed as not planned). Run 39500670191 (`RESULTS.md`) holds the real part A numbers. The parts of a push now come from the branch's own non-merge commits only |

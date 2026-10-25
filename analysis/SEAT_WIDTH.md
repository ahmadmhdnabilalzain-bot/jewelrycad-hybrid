# Seat width: the main stone measured on the AI mesh (#113)

Written 2026-10-22 by builder-a (issue #113, PR #316). Tripo credits: 0. Every mesh is a cached GLB.

## 1. Question

Photo-ratio stone sizes have a 17 % median error end to end (`UNDERSTANDING_CALIBRATION.md` §3). #124
added `engine/seat_detect.py` and `job.step_seat_detect`, which measure the stones on the Tripo mesh and pass
the widths to `recommend(seat_mm=…)`. Recommend keeps a measured width only within 0.5–2× of the photo size.
Nobody had checked those widths against the designer files.

## 2. Method

`tools/seat_width_calibration.py`:

- **Training (`one` / `report`).** Covers every training pair that has both a cached Tripo GLB and a designer
  stone size in `analysis/understanding/truth.json`. That is 10 rings: 8 from `gate-meshes`, plus mermaid and
  panther from `complex-multiview` (`-single`). Each runs the ring job's own steps: `load_glb` → `repair` →
  `canonicalise` at the designer's ID → `job.step_seat_detect`, with the recorded reading and the
  preprocessed photo. It scores the main stone three ways against the truth: *read* (the photo alone),
  *measured* (seat_detect) and *used* (what the job now uses). The truth is the largest designer stone for a
  centre and the smallest otherwise, which is `calibrate.py`'s rule. The framed meshes are kept, so a detector
  change re-runs in about 1–3 min a design (peak 2–3 GB).
- **Synth (`synth`).** `engine/synth.py` prong and bezel rings (6 seeds each, exact stone) with the gem
  fused into the metal, the way Tripo returns a set stone. They are framed by the job's canonicalise and
  detected.

Results are in `analysis/seat_width/results.json` (after) and `results_before.json` (main's detector, 9 of the
10: mermaid finished after the snapshot).

## 3. What main's detector did

| design | main stone | truth | read | measured | used |
|---|---|---|---|---|---|
| fivestone | centre ×5 prong | 1.50 | 2.10 (40 %) | 2.18 | 2.20 (47 %) |
| panther | accent ×6 row | 1.80 | 1.70 (6 %) | 1.10 (field) | 1.10 (39 %) |
| pavedome | melee ×200 | 0.90 | 1.00 (11 %) | 0.80 | 0.80 (11 %) |
| rg154 | centre prong | 1.75 | 2.10 (20 %) | 2.54 | 2.50 (43 %) |
| rg168 | centre prong | 2.00 | 2.10 (5 %) | 2.57 | 2.60 (30 %) |
| rg173 | centre ×7 prong | 1.40 | 1.10 (21 %) | 2.64 | 1.10 (21 %) |
| rg193 | centre ×7 prong | 1.60 | 1.30 (19 %) | – | 1.30 (19 %) |
| rg230 | accent bezel | 1.20 | 1.20 (0 %) | 3.12 | 1.20 (0 %) |
| scrollband | accent ×4 prong | 2.00 | 2.70 (35 %) | 0.80 (field) | 2.70 (35 %) |

**The #113 wiring made the main stone worse.** The used median error was 30 % against 18.8 % read from the photo,
and only 1/9 designs landed within 10 % (photo alone: 3/9). There were two causes:

1. **The dome width does not measure the stone.** The half-height width of a bump at σ 1.6 saturates near
   the smoothing scale. On synth, prong stones of 4.0, 4.9, 6.2, 6.3 and 7.3 mm read 2.8–3.3 mm, and bezel
   stones of 3.2–5.5 mm read 2.5–3.1. Every small photo size inside 0.5–2× of ~2.5 was pulled up to it
   (fivestone, rg154, rg168). The widest bump was also often a scroll or a shoulder, not the stone: rg230's
   3.12 was a filigree scroll, while its 2.0 tube was a 2.06 bump.
2. **A short row was sized as a pavé field.** Panther's 6 bead-set 1.8 mm stones took the texture pitch,
   1.1. Scrollband's 4 claw-set 2.0s took 0.8, which recommend rejected.

## 4. Changes (`engine/seat_detect.py`)

- **`crown_width`.** It takes the up-facing cap connected to a seed (normals within 40° of the dome normal; a
  brilliant's crown is 34° and its girdle 90°) and projects it as an area-equivalent diameter. The result is
  kept only when the cap is a disc round the seed: p95 radius ≤ 1.35 × the equivalent radius, seed within
  0.75 of it, bounded inside the 7 mm reach, and at least 0.8 mm. On an analytic brilliant crown fused to a
  plate it gives 1.2, 4.0 and 7.0 mm exactly. A smooth melted bump is declined.
- **`head_apex_domes`.** A ring's centre crowns the top of the head (canonical +Z). The bump peaks miss a
  centre whose table is wider than the dome scale, so its crown is seeded from the highest up-facing faces.
- **Only a ring's claw-set centre is sized, from its apex crown.**
  - On the training GLBs every crown found at a bump peak was the setting or the motif: panther 4.93 vs 1.8,
    mermaid 1.87 vs 10, rg173 3.43 vs 1.4.
  - A bezel's lip melts into its stone's crown: rg230's apex crown is 1.92, its 2.0 tube, for a 1.2 stone.
  - Bump domes still *locate* stones for the seats step, but never *size* them. When there is no
    measurement, the photo size stands.
- **A pavé field sizes only a pavé-like group:** a `pave_field` or `halo`, or a row/line/scatter of at least 10
  stones (`RULES["field_group_min"]`).

## 5. Results after

**Training**

| design | truth | read | measured | used |
|---|---|---|---|---|
| fivestone | 1.50 | 2.10 (40 %) | – | 2.10 (40 %) |
| mermaid | 10.00 | 9.00 (10 %) | – | 9.00 (10 %) |
| panther | 1.80 | 1.70 (6 %) | – | 1.70 (6 %) |
| pavedome | 0.90 | 1.00 (11 %) | 0.80 | 0.80 (11 %) |
| rg154 | 1.75 | 2.10 (20 %) | – | 2.10 (20 %) |
| rg168 | 2.00 | 2.10 (5 %) | – | 2.10 (5 %) |
| rg173 | 1.40 | 1.10 (21 %) | 1.65 | 1.60 (14 %) |
| rg193 | 1.60 | 1.30 (19 %) | 1.50 | 1.50 (6 %) |
| rg230 | 1.20 | 1.20 (0 %) | – | 1.20 (0 %) |
| scrollband | 2.00 | 2.70 (35 %) | – | 2.70 (35 %) |

- Used median error is **10.6 %**, against 14.9 % read from the photo and 30 % on main.
- **5/10** land within 10 %, against 4/10 for the photo and 1/9 on main.
- The two measured centres (rg173, rg193) move toward the truth.

**Synth.** The 6 claw-set centres are 3.95, 4.97, 6.39, 4.88 and 6.29 against 4.0, 4.9, 6.3, 4.9 and 6.2, all
within 2 %. The 7.3 mm stone under tall claws is declined. Bezel centres are not sized, by the bezel rule
above. Before that rule they read exactly (3.2, 5.5, 3.9, 4.8, 3.8, 4.7), because synth's gem stands proud of
its bezel, which a Tripo bezel does not.

**Read honestly**

- **The #113 exit is not met:** 5/10 within 10 %, not 8/10. The improvement over the photo is real but
  small, and the bezel and bump rules were set on these same 10 designs, so it is in-sample. The guard
  (*don't size from a bump*) is what removes the harm, and that holds without the tuning.
- **On Tripo meshes the set stones are mostly not measurable.** Tripo melts the crown into its claws or bezel,
  so the crisp girdle that `crown_width` keys on is gone. Of the 10 designs, only 2 crowns (rg173, rg193) are
  clean discs.
- **What could reach 80 %** is a reference that keeps the stone: the FULL-CAD reference fit (#293, track F,
  `cad.fit`) fitting a parametric head, or Tripo's `generate_parts` / segmentation (#298), which may return
  the gem as its own part. Either would give `crown_width` a crisp crown to measure. Both are outside #113's
  scope; this PR makes the detector safe and leaves the measurement ready for them.

## 6. Re-running

    uv run python tools/seat_width_calibration.py one rg230 --glb-dir DIR --out OUT   # DIR: <d>.glb + <d>.input.png
    uv run python tools/seat_width_calibration.py report --out OUT --json analysis/seat_width/results.json
    uv run python tools/seat_width_calibration.py synth --n 6 --out OUT

The GLBs are the `gate-meshes` assets `<d>.glb` and `<d>.input.png`, and the `complex-multiview` assets
`mermaid-single.glb` and `panther-single.glb`. `holdout_targets.zip` is never opened.

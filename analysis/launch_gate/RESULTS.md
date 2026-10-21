# Launch gate: current numbers

**Verdict: FAIL (run 5, final: all 38 runnable designs reported).** Workflow `launch-gate` run
[39500670191](https://github.com/ahmadmhdnabilalzain-bot/jewelrycad-hybrid/actions/runs/39500670191), 2026-10-20/21,
engine `8c96046` (#180), Ubicloud standard-16 (64 GB). Cached meshes only: 0 Tripo calls, 0 credits. The 21 meshes
generated for #177 (760 credits, release `gate-meshes`) made 38 of the 49 part-A designs runnable (run 3: 17).
The report (`LAUNCH_GATE_REPORT.md`, `launch_gate.json`) and the per-design files (`result-39500670191-<id>.json`,
`job-39500670191-<id>.json`) are on the release `launch-gate`; the report job finished at 01:30Z.

| Part | Designs | Pass | Escalated | Not runnable | Failures | Verdict |
|---|---|---|---|---|---|---|
| A: stratified hard benchmark | 49 | **11** | 27 | 11 | **38** | FAIL |
| B: fresh never-seen set | 0 of ≥ 15 assembled | — | — | — | — | FAIL (built after the engine freeze) |

Run 3 had 0 passes. **Passed (delivered, every check green):** H1 (after `region_shank`), H3, fivestone, ring008,
rg112, rg154, rg168, rg173, rg193, rg230, scrollband (after `split_parts` + `region_shank`). Weight, the blocker on
every ring in run 3, now fails only CB03.

## What blocks it, largest first

| # | Blocker | Designs | What it means |
|---|---|---|---|
| 1 | **Non-ring pieces cannot be built** (fixed on PR #216, measured in `analysis/NON_RING_JOBS.md`) | 12: H4, H5, H7, CB10, CB16, CB17, CB18, CB21, CB22, CB23, glbr0031, neck10010 | Was: `engine/job.py` stopped with "Phase 3 jobs are rings" on every attempt. Since #216 the 12 run through `engine/nonring.py` and the Phase 4 builders (`non-ring-jobs` runs 2–3, 0 credits). 2 pass (CB18, glbr0031) and 10 reach a typed escalation. The escalations are design_match on the recorded Tripo-form judgment (8, H4 included), H7 and neck10010 castability (AI filigree / flow), weight over the band (H5, CB22) and CB21 watertight. H4 delivers one watertight body at 14.96 g since run 3 (run 2: a shell). |
| 2 | **No photo or reading** | 11: CB12, CB19, CB20, N1–N8 | Not runnable: no public photo and no recorded reading, so no mesh was generated (#181). |
| 3 | **`watertight`** | 5: H2, CB07, CB14, CB13 and mermaid (both with design_match) | The delivered STL is not one closed solid, after every escalation strategy (#209). |
| 4 | **The ring job stops before delivery** | 4: CB05, CB09 ("no finger hole found" on all 10 attempts); CB04 and CB08 (MemoryError: a 7.3–7.6 GiB int64 array of ~1 G elements; CB08 hit it on every one of its 9 attempts, 3 h 10 min in all) | The bore finder misses the finger hole on these sculpted meshes (#209); CB04 and CB08 also ran out of memory under the 52 GB cap. Root cause (#212): the repaired solid had closed the bore, canonicalise fell back to a 0.018 mm rough hole and scaled the ring x962 to 20 m, then `shank._mic_2d` built a 27 484 x 27 168 grid. Since #212 a scale outside x0.25–4 fails the attempt in seconds as "no finger hole found" (a bore-finder miss, #209), and the grid is bounded. |
| 5 | **`design_match` partial** | 5: CB01 (2.70/4: stone layout, details), CB11 (2.70/4: silhouette, proportions, details), CB13 (3.50/4: details), mermaid (with watertight; 8 attempts, 69 min), pavedome (3.00/4, extraneous geometry: Tripo modelled the photo's 3 copies as 3 interlocked rings; with weight) | The recorded judgment of the delivered form is partial. **pavedome (#228):** the photo is now uploaded as ONE view (`preprocess` `copies=`), and the regenerated mesh `pavedome_1c.glb` (40 credits) is one ring, judged MATCH with no extraneous geometry. In a local gate run, `design_match` still reads partial from the pavé-seat signal (15 seat pits measured against 200 stones read), so the pavé seats still need cutting. |
| 6 | **`castability`** | CB02 | Thickness + flow FAIL on the Serpenti, as in run 3. **Fixed (#135, `engine/castfix.py`):** the hollow scales' 0.43 mm inner sheet is padded from outside the finger circle, and the tiles' necks are widened (`lattice.widen_necks`). Locally on the gate mesh: castability FAIL → WARN (feeders 28 → 19, shank 0.43 → 1.49 mm), ID error −0.007, 10.08 g (`analysis/CASTFIX.md`). |
| 7 | **`weight`** | 2: CB03, pavedome | CB03: 14.52 g against the predicted 2.3–12.1 g (accepted 2.1–13.3). pavedome: 10.74 g against 1.2–6.4 g (accepted 1.1–7.0). **#228 measured** that this is not the extra rings: the one-ring mesh still weighs 10.60 g (684 mm³), because Tripo's dome is solid and `lighten`'s `open_back` saves 0 % (lightest version: 0.6 %). The designer builds hollow tiles on a 0.6 liner, so the fix is a liner strategy for pavé domes. Castability also fails `thickness` on this mesh. |
| 8 | **`stone_seats`** | H6 | "centre: a seat was cut for a fancy princess (setter-only)": the stone policy says a princess centre is set by hand, but the seat was cut. **Fixed (#142):** the rule predated #81, which cuts the AI's metal stone body for every centre cut on purpose; the holder and cast-in-place mode still follow the policy. H6's attempt 0 (run 39543879341) failed only this rule, so it passes on the next gate run. |

## Next steps, in the order that moves the gate most

1. A non-ring job path that runs the Phase 4 builders (12 designs).
2. Photos + readings for the 11 blocked designs (#181), then generate them once through the cache (≈ 540 credits left
   of the #177 cap would cover them).
3. `watertight` on the delivered ring (5) and the bore finder on sculpted rings (CB04, CB05, CB09) (#209); the
   MemoryError on the 1.9 M-face meshes (CB04, CB08).
4. CB01/CB11/CB13 form, CB02 thickness, CB03 weight, H6 princess seat; pavedome: keep one ring of the 3 copies.
5. Once part A has zero failures: freeze the engine, assemble part B (≥ 15 fresh designs), run with
   `--vision anthropic`.

## History: run 3 (2026-10-20, engine `eb40087`, run 39456100684)

0/49: 17 runnable designs, all escalated; 32 not runnable (no cached mesh). Its blockers, in order: no mesh (32),
weight on every ring that built (10), non-ring pieces (4), watertight (2), design_match (3), the job stopped at
attempt 0 (CB05, CB08, CB09), castability (CB02). Runs 1–2 lost their runners in the export step
(`export.min_wall_estimate`), fixed by casting rays in 100-ray chunks and a 52 GB address-space cap per design.

# Ring delivery fixes: finger hole on sculpted rings + a watertight delivered STL (#209)

Launch gate run 5 (`analysis/launch_gate/RESULTS.md`, blockers 3 and 4) had 8 ring designs that never delivered:
- **`watertight`** on H2, CB07, CB13, CB14 and mermaid;
- **"no finger hole found"** on CB05 and CB09;
- **MemoryError** on CB04 and CB08.

#212 (builder-c) bounded CB04/CB08: `step_canonicalise` refuses a scale outside ×0.25–4, and `shank._mic_2d` is
bounded. This PR (#213) fixes the other three causes. Every case was reproduced on the gate's own cached mesh
(bench-complex-v1, or the gate's job folder): 0 Tripo calls, 0 credits.

## 1. Finger hole at nominal size (CB09 lotus)

**Cause.** The photo has no scale, so `job.load_glb` scales a Tripo GLB to `NOMINAL_MM` = 22 mm across. On the
lotus, the flower and its leaves dwarf the band, so the bore is 10.37 mm at that size. That sits on the 10 mm floor
of `RING_ID_RANGE` (10–30 mm), so `find_finger_hole` found nothing. canonicalise then fell back to the rough frame,
whose 0.048 mm "hole" scaled the ring ×360, and `step_shank` stopped with "no finger hole found".

**Fix.** When the absolute window finds no hole, `pipeline.canonicalise` retries a window relative to the
piece: 0.3–0.95 × its largest extent (`nominal_id_range`). Designer meshes in mm take the absolute window first and
find their hole there, so they are unchanged.

**Result on the gate's CB09 mesh:**
- `step_canonicalise` reports `shank (nominal window)`, ID 10.37 at nominal, scale 1.64 (the open-shank nominal
  policy), with rigid sectors found.
- `step_shank` (split-shank resize) gives ID 17.3455 against the 17.35 target, an error of −0.0045 mm (inside
  ±0.05). The result is solid and nothing is dropped. The run took 53 min on 4 vCPU.

## 2. Bore clearing (CB05 tiger)

**Cause.** The AI modelled the tiger's tail curling *inside* the finger hole. In projection the tail splits the
bore: `judge.find_bore` gives r 4.1 at nominal, and the finder fails even with a 5 mm floor.

**Fix.** `pipeline.clear_bore` works in four steps:
1. It takes inward-facing surface samples under the band's outer radius.
2. It fits a circle to them algebraically, trimming the samples inside the circle until the fit settles.
3. It subtracts a cylinder along the finger axis, at the wall's innermost extent (5th percentile), so a lumpy
   sculpted band is not shaved.
4. Guards: it removes at most 2 % of the volume and never splits the piece. Otherwise the mesh is left as it was.

**Result on the gate's CB05 mesh:**
- `step_canonicalise` reports `shank (bore cleared)`, ID 9.90 at nominal and ×1.75 to the order.
- 9.9 mm³ of tail is removed, and the band is intact on the renders.
- `step_shank` gives ID 17.35 against the 17.35 target (error 0.000) and a solid result.

## 3. Watertight delivered STL (H2, mermaid; CB07, CB13, CB14 by the gate run)

**Cause.** The delivered STL is decimated to the face cap (≈ 500 k faces, quadric). That can leave two sheets
meeting on a bare edge, so one edge borders 4 faces. The mesh is closed, but it is not a 2-manifold, so trimesh
reads it back as not watertight.

**Fix.** `export.seal_pinches` runs in `deliver`:
- It counts the pinch edges at the STL's float32 precision (what the factory will read).
- It fuses each one with a 0.24 mm rod, below every gauge floor in `analysis/CONVENTIONS.md`, so the form is
  unchanged.
- A rod can expose the next pinch in a crevice, so it runs up to 8 rounds and drops zero-volume shells.

**Results on the delivered STLs:**

| Design | Pinch edges before | Rods | After | Volume added |
|---|---|---|---|---|
| H2 | 1 | 1 | watertight, one body | +0.003 mm³ |
| mermaid | 17 (17 → 6 → 2 → 2 → 0 over the rounds) | 27 | watertight, winding consistent, one body | +0.144 mm³ |

CB07, CB13 and CB14 have no delivered STL on the release to check offline. The gate re-run below is their check.

## 4. Partial gate re-runs

`launch_gate.py plan --only <ids>` narrows the design matrix; an unknown or not-runnable id stops the run. The
workflow reads the ids from an `only:` line in `analysis/launch_gate/RUN`. A partial run publishes no gate report and
files no follow-up issues, so the last full run's numbers stay the published ones. Self-check:
`tools/test_launch_gate.py`.

## 5. Self-checks

Each of these fails without its fix:
- `engine/test_pipeline.py`:
  - a 9.6 mm bore under a 22 mm head (the nominal window);
  - the same ring with a Ø0.6 rod across the bore, where the hole is found again at 9.6 and about 3 mm³ is removed;
  - a box with no band, where nothing is cleared.
- `engine/test_export.py`: two cubes sharing an edge, which read back watertight after `seal_pinches`.

## 6. CB14: a crevice the rods never close

Gate run 7 left CB14 `watertight` after 4 attempts. Reproduced locally on its cached mesh (base attempt, 0 credits):
the delivered STL still had 10 pinch edges after 135 rods in 8 rounds, all in one crevice about 0.3 mm across at
(1.2, −7.6, 9.2). Each rod there exposed new pinches, so the rounds never converged (10 → 8 → 18 → 4 → 8 → …).

**Fix.** `seal_pinches` keeps the rods for the first round. Every later round groups the pinch edges into clusters
(midpoints within 0.5 mm) and unions one ball per cluster, of radius = the cluster's extent + 0.12 mm × (round + 1).
On the reproduced CB14 base attempt, the delivered STL reads back watertight: every edge on exactly 2 faces,
0 degenerate faces, one body, 49 rods + balls, 2058.12 mm³ (+0.07 mm³). Self-check: the pinched cube pair, sealed by
a ball alone (`engine/test_export.py`).

## 7. CB05: a cabochon centre stopped the seats step

Once CB05 got past canonicalise and shank, every attempt stopped `stone_seats` with `KeyError: 'cabochon'`. The
cabochon is not a faceted cut, so it is placed rather than seated, and `seats.fancy_girdle_height` then looked up a
pavilion depth it does not have. `job.girdle_z` puts a flat-backed cut on the seat plane (self-check in
`engine/test_job.py`).

## 8. Gate re-runs and the Phase 1 exit

**Run 7** ([39544015677](https://github.com/ahmadmhdnabilalzain-bot/jewelrycad-hybrid/actions/runs/39544015677),
main merged in; run 6 sat `pending` with no jobs and was cancelled). Cached meshes, 0 credits.

| Design | Run 5 | Run 7 | Still failing (not #209) |
|---|---|---|---|
| H2 | watertight | **pass** (1 attempt) | — |
| CB07 | watertight | **pass** (1 attempt) | — |
| CB13 | watertight + design_match | watertight passes | design_match 3.50/4 (details): gate blocker #5 |
| mermaid | watertight + design_match | watertight passes | design_match: no recorded judgment for the escalated form |
| CB14 | watertight | watertight (fixed after the run, §6) | — |
| CB05 | no finger hole | finger hole, shank (ID error −0.000) and watertight pass | stone_seats (fixed after the run, §7); design_match 2.70/4; weight 53 g on 6 of 11 attempts |
| CB09 | no finger hole | still running when this was written | — |

**Run 8** re-runs CB14 and CB05 with §6 and §7.

**Phase 1 exit** on this branch ([39544027976](https://github.com/ahmadmhdnabilalzain-bot/jewelrycad-hybrid/actions/runs/39544027976)):
**46/46 pass**. Designer meshes take the unchanged absolute hole window first, so the nominal window does not
move them.

## 9. CB04: a bore under 8 mm at the nominal size

Run 5 failed CB04 with a MemoryError; since #212 the same miss fails fast as "no finger hole found". Reproduced on the
gate's cached mesh (`gate-meshes/CB04.glb`, 1.96 M faces, 0 credits):
- `step_repair` keeps the bore open: watertight, genus 4, 537.8 mm³.
- At the nominal 22 mm the double-lion ring's bore is **8.13 mm**, inside the nominal window (6.6–20.9 mm), but
  `step_canonicalise` still fell back to the rough frame (a 0.0144 mm "hole", ×1.2e3).
- **Cause:** `shank._mic_2d` seeds its empty-circle search only at grid points more than a fixed **4.0 mm** from
  metal. Projected along the finger axis, CB04's best enclosed seed is 3.9 mm from metal, so no seed was tried.

**Fix.**
- `_mic_2d` seeds at `min(4.0, 0.8 × r_lo)` (r_lo = half the window's smallest ID). Every mm window (rings
  10–30 mm, bangles, `None`) has r_lo ≥ 5, so its floor stays exactly 4.0 mm and the Phase 1 paths are unchanged.
- The lower floor lets the nominal window take **one half of a split bore** (the CB05 self-check: a rod across the
  bore read as a 7.0 mm hole). `pipeline.canonicalise` therefore also tries `clear_bore` on the nominal path, and
  keeps the cleared bore when no hole was found or when it is ≥ 1.1 × the uncleared one (`SPLIT_BORE_GAIN`).
- On CB04's repaired mesh: `shank (nominal window)`, ID 8.13 at nominal, ×2.135 to the 17.35 mm order.

**Self-check** (`engine/test_pipeline.py`): a 7.8 mm bore under a 22 mm head reads `shank (nominal window)`, 7.80 mm.
Without the seed fix it reads `rough (no finger hole)`. The CB05 rod case still clears the bore (9.6 mm).
`test_shank` and `test_job` pass.

**Run 9** ([39558665442](https://github.com/ahmadmhdnabilalzain-bot/jewelrycad-hybrid/actions/runs/39558665442))
re-ran CB04 and CB08. **CB04 now gets through the finger hole on every attempt** (5 attempts reach delivery). Its
only failing check is `weight` (47.98 g against 3.4–22.4 accepted): a form issue, not #209. CB08 still stopped with
"no finger hole found" (§10).

**Run 8, CB14:** **pass** (1 attempt, 496 s): `watertight` is closed by the ball sealing (§6).

## 10. CB08: Tripo made only the face (no finger hole to find)

**Cause.** CB08 is a signet photographed straight from the top. Tripo modelled what the photo shows: the face, a
C-shaped plate of about 180° over an open scoop, with no back of the band. Reproduced on the gate's cached mesh
(`bench-complex-v1/CB08.glb`, 1.93 M faces, 0 credits):
- `step_repair` gives a watertight solid of **genus 0**, 689.7 mm³. There is no bore at all, closed or open.
- `pipeline.canonicalise` falls back to `rough (no finger hole)` (a 0.0134 mm "hole").

No bore finder can find a hole that is not there. The missing part is hidden construction.

**Fix.** `engine/hidden_sides.complete` (issue #75) already completes exactly this case: the face is kept, the
invented scoop under it is trimmed, and the family's convention shank goes under it, marked **inferred**. For a
signet that is the `wide` D-section, 4.0 × 1.6 at the bottom, tapering to the face width × 2.4 under the face,
with the ID from the face proportions. `INLAYS_HIDDEN_SIDES.md` judged CB08 MATCH with it, but `job.py` never
called it.
- `job.hidden_shank(mesh, spec, photo, mask)`: the photo-matched pose (`photo_map.fit_pose`), then
  `hidden_sides.complete`. It is kept only when a shank was inferred, and every completion must keep the photo's
  outline within `PHOTO_TOL`.
- `job.step_canonicalise(..., photo, mask)`: only when `canonicalise` finds no finger hole (`rough`) and the job has
  the preprocessed photo, the mesh is completed and canonicalised again. The report records it under
  `hidden_sides`. Rings that have a finger hole never reach this path.

**Result on CB08's repaired mesh** (local, 0 credits):
- canonicalise source `shank`, ID 20.0 at nominal (clamped face proportion), ×0.866 to the 17.32 mm order;
- one body, watertight, 847.6 mm³: face + D-section shank, a true round bore;
- photo outline IoU 0.942 → 0.897 (inside the 0.05 tolerance). The other axis was rejected at 0.787.

**Gate run 10** ([39570209650](https://github.com/ahmadmhdnabilalzain-bot/jewelrycad-hybrid/actions/runs/39570209650),
CB04 + CB08, 0 credits):
- CB08 **delivers for the first time**. The finger hole, `watertight`, `weight`, `castability` and `design_match`
  all pass.
- Its one failure: `ring_id` 16.449 mm against the ordered 17.320 (3 attempts, the same each time).

## 11. Sealing metal inside the finger hole (CB08 `ring_id`)

**Cause.** Reproduced step by step on CB08's completed mesh. The ID is 17.3196 after `shank` and 17.3182 after
`lighten`, so neither moves it:
- `lighten`'s figure scoop (strategy `sculpt`, wall 1.2, rail 1.4) opens to the finger side. It leaves **59 pinch
  edges, all on the bore wall** (r = 8.66 mm = ID/2), in the head sector where the scoop meets the bore.
- `export.seal_pinches` fused them with rods and balls of metal (64), and that metal sits *inside* the finger hole.
  The delivered ID came out at 16.14 locally (the gate read 16.449).

**Fix** (`export.seal_pinches(..., bore=)`). The job passes the finger hole in `meta['finger_hole']`: the canonical
frame, on +Y through the origin, at the ordered ID.
- **A pinch on the bore wall** (within 0.3 mm of it) **is opened, not filled**: the rod or ball is cut out of the
  metal. That leaves a groove of at most 0.5 mm in the wall, so nothing is added inside the hole.
- **Metal added anywhere else** is clipped to stay 0.003 mm outside the wall. A ball on a side face can otherwise
  reach over the bore's rim; it did at CB08's rim, y = −4.26.
- Tried first: re-cutting the whole bore after each round. It re-exposes the scoop's knife edges, the balls grow
  every round, and the run ended at ID 11.4 mm. Rejected.

**Result on CB08's lightened mesh** (`deliver`, local):
- delivered ID **17.3183** (error −0.002, ±0.05 allowed);
- watertight, one body, 0 pinch edges;
- −2.7 mm³ (0.3 %).

**Self-check** (`engine/test_export.py`):
- a pinch on the hole's wall is opened, with no metal added;
- a ball next to the hole is clipped outside it (without the clip it reaches 0.1 mm or more into the hole);
- the clipped result reads back watertight as one body.

**Run 11** re-runs CB08, plus CB14, mermaid and H2, to confirm their `watertight` passes hold with the new sealing.

## 12. Gate run 11 never ran: the `launch-gate` release was full; gate run 12

Run 11 ([39579892430](https://github.com/ahmadmhdnabilalzain-bot/jewelrycad-hybrid/actions/runs/39579892430)) failed
in `plan` with `HTTP 422: file_count limited to 1000 assets per release`: `launch-gate` held exactly 1000 assets.
This branch first sent each run's files to the first `launch-gate[-N]` release with room (run 12's per-run files are
on `launch-gate-2`). Main fixed the same cap independently in #249 (each run's files on its own release
`launch-gate-run-<run id>`), and the main merge keeps main's version; this branch adds only the partial-run
`only:` logic on top.

**Gate run 12** ([39591385376](https://github.com/ahmadmhdnabilalzain-bot/jewelrycad-hybrid/actions/runs/39591385376),
`bb0ed46`, cached meshes, 0 credits):

| Design | Result |
|---|---|
| CB08 | **pass** (1 attempt): the finger hole, `ring_id`, `watertight`, weight, castability and `design_match` all pass |
| CB14 | **pass** (1 attempt), with the sealing kept out of the finger hole |
| H2 | **pass** (1 attempt) |
| mermaid | finger hole and `watertight` pass; escalated after 8 attempts on `design_match` only (no recorded judgment for the escalated form; not #209) |

The `self-checks` timeout went from 45 to 75 min: the suite passed in 43 min on this branch, then ran past 45 and
was cancelled in `test_surface_pave` with every earlier test green.

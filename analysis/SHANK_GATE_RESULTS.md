# Shank building blocks on the launch gate: `shank.split` (#139) and `shank.resize` (#138)

**Status: the shank blocks are done; the designs' remaining gate failures belong to other blocks (§5). PR #265; the section-fit floor (§6) PR #342.** Every number here is measured on the gate's own CACHED Tripo meshes
(releases `bench-complex-v1`, `gate-meshes`, `tripo-cache`): 0 Tripo calls, 0 credits. Workflow
`.github/workflows/shank-gate.yml` (probe runs 1-2 on Ubicloud standard-16; after ledger #56 on Namespace jc-16; every action pinned by SHA), probe
`analysis/shank_gate/probe.py`.

## 1. What the probe measures

For each gate design:

1. **The gate's attempt 0**: `tools/launch_gate.run` with one attempt and no escalation, on the cached mesh. It records
   the time and peak memory of every job step, plus every `engine/verify.py` check.
2. **The shank at US 5, 7, 9 and 12.** From the repaired mesh, the job's own steps run in its own order:
   `step_canonicalise` (scale to the order, or to the nominal size for split, bypass and open figures) →
   `step_symmetry` → `step_shank` (`fit_section`, then `resize_shank` / `resize_ring`). Then:
   - the ID error;
   - the solid bodies;
   - **every arm's gauge**: `shank.arm_gauge`, the W × T of each strand that reaches the bore, per 4° bin, outside
     the rigid sectors;
   - **profile symmetry**: `shank.profile_symmetry`, |T(φ) − T(−φ)|;
   - the rigid sectors.

## 2. Before: the engine on main (`f856bb6`), probe run 1 (39613899020) and run 2 (39621345188)

### Gate attempt 0 at the gate order (US 7, 18k)

| design | block(s) | outcome | failing check | shank step (s) | shank ID error (mm) |
|---|---|---|---|---|---|
| CB01 | split | escalated | design_match (2.70/4: stone layout, details) | 19 | +0.004 |
| CB04 | split | escalated | weight (47.9 g, accepted up to 32.1) | 215 | −0.000 |
| CB08 | split | **pass** | — | 36 | 0.000 |
| CB09 | split | runner lost at 15:46Z (rerun in probe 3) | — | — | — |
| N4 | split, twisted | escalated | design_match (2.70/4: stone layout, details) | **294** | +0.002 |
| H2 | resize | **pass** | — | 45 | −0.000 |
| H6 | resize | **pass** | — | 162 | −0.000 |
| CB11 | resize | runner lost at 15:46Z (rerun in probe 3) | — | — | — |
| CB13 | resize | escalated | design_match (3.50/4: details) | 91 | +0.001 |
| scrollband | resize | **pass** | — | 10 | 0.000 |
| N2 | resize | **pass** | — | 22 | +0.003 |

None of these failing checks is a shank check: `ring_id` passes on every design. The last full gate run reports these
designs as `crashed`, which means the whole escalation ladder ran out of the 5.5 h budget. Every attempt re-runs the
shank step, so on N4 the shank alone takes up to 15 × 294–810 s.

### The shank at US 5 / 7 / 9 / 12 (ID error in mm; arm T = median section of the arms, in mm)

| design | US 5 | US 7 | US 9 | US 12 | arm T at US 5 / 7 / 9 / 12 | head rigid at every size |
|---|---|---|---|---|---|---|
| CB01 | −0.001 | +0.000 | +0.001 | +0.001 | 1.76 / 1.87 / 1.86 / 1.86 | yes (286–290 + 136–144) |
| CB04 | +0.000 | −0.001 | −0.003 | +0.000 | 1.83 / 1.91 / 1.91 / 1.82 | n/a (scaled to the order) |
| CB08 | 0.000 | 0.000 | 0.000 | 0.000 | 1.44 / 1.59 / 1.74 / 1.96 | n/a (closed tapered shank) |
| N4 | +0.000 | +0.001 | −0.001 | −0.003 | 1.18 / 1.34 / 1.19 / 2.06 | **no**: no sector at US 7 and 9, the jaws bend |
| H2 | −0.000 | −0.002 | −0.001 | +0.000 | 1.03 / 1.14 / 1.40 / **1.88** | **no**: 310+58 → 318+14 → none |
| H6 | −0.001 | −0.003 | 0.000 | 0.000 | 1.24 / 1.22 / 1.23 / 1.24 | n/a (closed) |
| CB13 | +0.000 | +0.001 | −0.001 | +0.003 | 1.75 / 1.75 / 1.76 / 1.75 | n/a (closed) |
| scrollband | +0.000 | +0.000 | +0.000 | +0.000 | 1.60 / 1.60 / 1.60 / 1.60 | n/a (closed) |
| N2 | 0.000 | −0.003 | +0.004 | −0.003 | 1.94 / 2.05 / 2.79 / **3.80** | **no** at US 12 (no sector) |

Every ID is within ±0.005 mm, well inside ±0.05, at every size. Every resized piece keeps the number of bodies it came
in with (N4 is 3 bodies before and after, its jaws are left apart by `attach_parts`).

## 3. After: this branch (`84b1b37`), probe run 5 (39639234343, Namespace jc-8)

| design | gate attempt 0 | shank step (s) before → after | rigid head at US 7 / 9 / 12, before | after | ID error at US 5–12 |
|---|---|---|---|---|---|
| H2 | **pass** (as before) | 45 → **14** | 310+58 / 318+14 / **none** | **308+104 / 314+92 / 328+66** | ≤ 0.003 |
| N2 | **pass** (as before) | 22 → **7** | 324+80 / 326+70 / **none** | 324+80 / 326+70 / none (needs #273, below) | ≤ 0.004 |
| CB09 | escalated: design_match 2.70 (stone layout, details), castability FAIL (thickness, print: the lotus petals), weight 14.8 g | — (lost runner) → 311 | — | 300+140 at every size | ≤ 0.005 |
| CB11 | escalated: design_match 2.70 (silhouette, proportions, details: the lattice dome) | — (lost runner) → 252 | — | 300+112 / 300+110 / 298+114 | ≤ 0.005 |

- **H2.** Canonicalise now sees the head (330+62; before: none). The resize holds it rigid at every size, where
  before the whole ring, pavé cluster included, bent at US 12.
- **N2's tension head.** On the canonical mesh it is under both thresholds: its metal rises only ~3.8 mm on a 3.8 mm
  Tripo band. Only #273's fit (the band thinned to the recommended 1.76) makes it stand out. With the fit at the
  bore, the probe holds it at 318+92 at US 12, with arm T 1.94 / 1.93 / 1.92 at US 7 / 9 / 12.
- **The arm gauge still drifts with the size** on both (H2 1.09 / 1.32 / 1.70, N2 2.05 / 2.79 / 3.80) until #273
  lands. With it: H2 1.01 / 0.99 / 1.00, N2 1.94 / 1.93 / 1.92.
- **H2's castability WARN changed wording**, from `wire 0.115` to `solid shank 0.832 < 1.0`. The metal at the bottom
  is the same: the bottom bins are more than 35° from any sector edge, so the blend does not reach them, and the arm
  median moved 1.14 → 1.09. What changed is castability's classification: its bottom ±30° zone now meets its 70 %
  coverage test, so it reads the 1.0 mm thin-family wire as a solid shank (0.83 measured normal to the surface)
  instead of openwork. Still a WARN, as before.

## 4. Findings

1. **Sizing is exact on every gate shank** (±0.005 mm at US 5–12) and never splits a piece. None of the gate failures
   of these designs is a shank check.
2. **Above the nominal size, the head of a bypass / split ring could bend with the shank, and the arm gauge drifted
   with the size** (H2, N2, N4). There are two causes:
   - **`shank.detect_sectors` missed heads over an open gallery (fixed here).** It judged rigidity by section T. Under
     a head the bore rises, so T stays low while the metal stands well above the finger. H2's cluster: 0 bins over
     the threshold. Canonicalise saw no figure, kept the ring at the 16.91 reference, and the resize bent everything.
     The same threshold is now also read on the outer metal's height above the finger circle, as `detect_head` reads
     it.
   - **`job.fit_section` measures heights from target / 2, not from the bore (#271, `engine/job.py`, owned by #194).**
     On a nominal-scaled ring above US 6.5, the band is never fitted and the shoulders are flattened. With the fit
     measured from the bore (probe 2), H2's sector is 308+84 at US 7, 9 and 12, and the arm T is 1.01 / 1.00 / 1.01.
     On the synthetic split it is 1.150 at every size, against 1.15 / 1.35 / 1.56 / 1.56 now.
3. **Shank step time** (N4: 294 s at US 7, 810 s at US 12). This is most of the reason the ladder runs out of time.
   `find_finger_hole`'s Nelder–Mead queries a KD-tree from the centre of a ring of points, the tree's worst case:
   1.3 ms a query at 380k points.
4. **scrollband: a 0.86 mm thin spot under the relief valleys** (castability WARN `solid shank 0.862 < 1.0`). This is
   `fit_section`'s layered fit: the outer 'skin' keeps its relief while the core is compressed to the recommended T,
   measured to the relief's peaks. To be added to #271.

5. **CB09 and CB11 still spend 250–310 s in the shank step** after the cache. The rest is outside the cached
   measurement: `job.fit_section`'s two manifold volumes and `solid_ok`. Not profiled further, to respect the
   ledger #56 cost guard.

## 5. Where the 11 designs stand

The gate files each failure under every block a design uses. These designs fail the gate for checks outside the
shank:

| design | blocking check (attempt 0 on this branch / main) | owner |
|---|---|---|
| CB01 | design_match 2.70/4 (stone layout, details) on the recorded Tripo-form judgment | pavé / stone seats (#124) |
| CB04 | weight 47.9 g (accepted 3.3–32.1) | figure envelope (#274) |
| CB08 | — **passes** | |
| CB09 | design_match 2.70, castability FAIL (lotus petals), weight 14.8 g | CB09 lotus (#226 follow-up) |
| N4 | design_match 2.70 on the Tripo form | bypass rebuild on the main path (#258, merged) |
| H2 | — **passes** | |
| H6 | — **passes** | |
| CB11 | design_match 2.70 (silhouette, proportions) | lattice dome (builder-b) |
| CB13 | design_match 3.50 (details of the carving) | signet / engraving |
| scrollband | — **passes** (castability WARN 0.86 mm under the relief valleys: #271) | |
| N2 | — **passes** | |

On every one of them the shank meets this issue's bar:
- the ID is within ±0.005 mm at US 5/7/9/12;
- one solid (or the bodies the piece came with);
- the split and the strands kept;
- with this branch, the head held rigid at every size where `detect_sectors` can see it.

The arm gauge is constant across sizes once #273 lands.

## 6. The section-fit floor: scrollband's thin wall (§4 item 4, PR #342)

**Cause.** `job.fit_section` compresses everything under the outer 0.8 mm skin by one core factor, measured to the
relief's **peaks**. Scrollband's Tripo band peaks at 2.9 mm and is fitted to the recommended 1.58. Two kinds of metal
sat in the compressed core, and both were squashed by about 0.38:
- the walls under the relief valleys;
- the scroll **ledges** that overhang the band's sides. Along those axial sections, a ray from the axis crosses air
  first, then a ~0.76 mm flange about 1.5 mm above the bore.

The result is castability's `solid shank 0.874 mm < 1.0`. H2 has the same warning (0.807 mm) on its thin bypass band.

**Fix (`engine/shank.py`; `engine/job.py` only delegates).**
- `layer_runs`: the band's radial metal runs per 2° bin, from manifold sections across the finger axis every 0.3 mm.
  The contours are combined even-odd, so the bore is not filled. Runs under 0.05 mm are edge grazes.
- `fit_kt_floor`: per bin, the least thickness ratio kt that, under the fit's own height map (`layered_heights`),
  keeps every run at min(its thickness, floor):
  - a run that reaches the bore is the wall, held to 1.0 mm (`FIT_FLOOR`, castability's shank warn);
  - relief standing off the bore is held to 0.3 mm (`FIT_ORNAMENT_FLOOR`, over castability's 0.25 plate / wire warn).
- `thin_wall_flag`: castability's own `solid shank` reading of the fitted ring.
- **`job.step_shank` applies the floor only where castability flags the fit** (founder, 2026-10-25: save the gold). It
  fits as before, asks `thin_wall_flag`, and only on a flag fits again with `fit_section(..., wall_floor=True)`. The
  report records the reason (`wall_floor`) and `layer_floor_bins`.

**Measured locally** (this cloud session, the gate's cached meshes; 0 Tripo credits, 0 Namespace minutes):
- The mesh `step_shank` receives comes from the job's own repair → canonicalise → symmetry.
- `step_shank` runs at the gate's US 7 on main (before) and on this branch (after).
- Then `castability.analyse` and 18k grams.

| design | flag on the plain fit | 18k g before → after | castability solid shank before → after | wall p5 / p50 before → after | ID error after |
|---|---|---|---|---|---|
| scrollband | solid shank 0.863 < 1.0 | 7.60 → **8.57** | **0.874 (WARN)** → 1.137 | 0.281 / 0.703 → 0.293 / 0.825 | −0.000 |
| H2 | solid shank 0.814 < 1.0 | 2.23 → **3.31** | **0.807 (WARN)** → not reported (no thin-metal reason) | 0.196 / 0.694 → 0.772 / 1.282 | −0.000 |
| H6 | — | 7.24 → 7.24 | 1.168 → 1.168 | unchanged | −0.003 |
| N2 | — | 9.88 → 9.88 | 1.699 → 1.699 | unchanged | −0.001 |
| CB13 | — | 17.18 → 17.18 | — → — | unchanged | +0.001 |
| rg230 | — | 1.16 → 1.16 | 1.064 → 1.064 | unchanged | −0.000 |

**Weight.**
- Scrollband: the designer's own file is 7.92 g of 18k at the order ID; part C allows 1.10 ×, i.e. 8.71 g. Scrollband
  is also well inside `verify`'s 6.6–35.5 g range on the gate.
- H2: within its gate range (1.2–6.2 g); it was delivered at 2.36 g on gate run 39561019480.
- The unflagged rings keep their gold exactly.

**What was tried and withdrawn.**
- **Holding every ring to the floor.** It cost gold with no warning to remove: H6 +1.1 to 1.4 g, N2 +2.0 g. Lower wall
  floors (0.9, 0.8) barely changed that: N2 is 12.10 g at both.
- **A floor in the height map itself**, keeping the metal under it in place. On a thin band it crushes the layer between
  the floor and the skin. H2 became castability **FAIL** (a 0.097 mm plate web), and N2's wall p5 went from 0.97 to 0.43.
- **A radial proxy instead of castability for the flag.** H6 and rg230 (clean) read the same as scrollband and H2
  (flagged): 0.91–0.93 mm.
- **Ignoring runs under 0.15 mm.** It let H2's 0.82 mm solid shank through.

**Scrollband floor sweep, every ring held to the floor** (before the castability gate). Wall / ornament floor → 18k g,
solid shank:

| wall / ornament floor | 18k g | solid shank |
|---|---|---|
| 1.15 / 0.6 | 10.76 | 1.48 |
| 1.0 / 0.4 | 9.22 | 1.49 |
| **1.0 / 0.3** | **8.57** | **1.14** |
| 1.0 / 0.25 | 7.86 | 1.36 |
| 0.9 / 0.3 | 8.30 | 1.07 |
| 0.8 / 0.25 | 8.12 | 1.02 |

The 1.0 / 0.25 and the first three rows were measured on the floor-in-the-map variant.

**Cost.** One extra `castability.analyse` per fitted ring: 25–110 s here on 4 vCPU, about 12 min on H6. One more fit on
a flagged ring. The shank step is otherwise unchanged.

**Self-checks.**
- `engine/test_shank.py` section 11:
  - a solid 2.9 mm band is fitted all the way to 1.58;
  - a 1.3 mm groove and a 0.4 mm ledge in the core hold the fit back to their floors;
  - every run is checked against the fit's own map;
  - the flag fires on a 0.8 mm band and not on a 1.6 mm one.
- `engine/test_fit_section.py`, `engine/test_job.py` and `engine/test_retry.py` pass.

### Still open: a closed ring's head grows with the ring size

`job.step_canonicalise` scales a **closed** ring uniformly to the order: the head, the stones' seats and the
shoulders with it. Only split, bypass and open shanks, and tall figures (#275's envelope), are scaled to the nominal
size and resized with their head rigid. So the same solitaire (H6, H1) ordered at US 12 has a head ×1.36 the size of
its US 5 head. The ID is still exact, and the gate (US 7 only) never sees it.

The fix would route closed rings through the nominal scale and `resize_exact` (already head-rigid). That is a change
to `step_canonicalise`'s policy for every closed ring, and with ledger #59 (full-CAD construction: the head is built
at its own size), the Tripo-fit path is being replaced. So it is reported here, not changed in this PR.

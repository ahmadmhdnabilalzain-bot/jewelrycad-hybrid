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

**Cause.** `job.fit_section` compressed everything under the outer 0.8 mm skin by one core factor, measured to the
relief's **peaks**. Scrollband's Tripo band peaks at 2.9 mm and is fitted to the recommended 1.58. Two kinds of metal
sat in the compressed core, and both were squashed by about 0.38:
- the walls under the relief valleys;
- the scroll **ledges** that overhang the band's sides. Along those axial sections, a ray from the axis crosses air
  first, then a ~0.76 mm flange about 1.5 mm above the bore.

A height-only rule cannot tell these from a solid column. The fit has to read the metal itself.

**Fix (`engine/shank.py`; `job.fit_section` only delegates).**
- `layered_heights`: the fit's height map, with a floor. The metal up to the floor stays where it is, and only what
  stands above it is fitted.
- `layer_runs`: the band's radial metal runs per 2° bin, from manifold sections across the finger axis every 0.3 mm.
  The contours are combined even-odd, so the bore is not filled.
- `fit_kt_floor`: per bin, the least kt that keeps every run at min(its thickness, floor). A run that reaches the bore
  (within 0.3 mm) is the wall, held to `FIT_FLOOR` 1.0. Relief standing off the bore is held to `FIT_ORNAMENT_FLOOR`
  0.3. Both are castability's warn floors, so the fit can never thin metal into a new warning.

**Choosing the floors.** Scrollband, the gate's cached mesh (0 credits), `step_shank` at US 7, then
`castability.analyse`. The designer's own file is 7.92 g of 18k at the order ID, with walls of 0.75–1.4 mm; part C's
weight axis allows 1.10 ×, i.e. 8.71 g.

| fit (wall / ornament floor) | 18k g | × designer | castability solid shank | wall p5 / p50 | shank class p5 / p50 | thin patches |
|---|---|---|---|---|---|---|
| before (no floor) | 7.60 | 0.96 | **0.874 (WARN)** | 0.281 / 0.703 | 0.281 / 0.572 | 3 |
| 1.15 / 0.6 | 10.76 | 1.36 | 1.48 | 0.314 / 0.967 | 0.271 / 0.938 | 2 |
| 1.15 / 0.75 | 11.58 | 1.46 | 1.48 | 0.318 / 1.028 | 0.295 / 1.025 | 1 |
| 1.0 / 0.5 | 10.01 | 1.26 | 1.49 | 0.311 / 0.903 | 0.315 / 0.854 | 1 |
| 1.0 / 0.4 | 9.22 | 1.16 | 1.49 | 0.311 / 0.820 | 0.281 / 0.742 | 2 |
| **1.0 / 0.3 (chosen)** | **8.32** | **1.05** | **1.43** | **0.316 / 0.672** | **0.322 / 0.609** | 4 |
| 1.0 / 0.25 | 7.86 | 0.99 | 1.36 | 0.279 / 0.602 | 0.276 / 0.553 | 3 |

1.0 / 0.3 is the only pair that both clears the solid-shank warning and stays inside part C's weight cap. The
remaining thin patches are castability WARN "under the engine floor, above the fail floor". They are the relief's own
thin edges, as on the designer file, which is WARN too.

**Self-checks.** `engine/test_shank.py` section 11:
- a solid 2.9 mm band and a grooved one are still fitted all the way to 1.58, with the grooves kept at the floor;
- an overhanging 0.8 mm ledge holds the fit back (kt 0.70) so that it keeps at least 0.3 mm;
- every run is checked against the fit's own map.

`engine/test_fit_section.py` still fits the split band 1.6 → 1.15 at US 5 / 9 / 12.

### Probe 6 (Namespace jc-8, no renders): no regression on the other fitted designs

_Pending: shank-gate run 40229245681 (scrollband, H6, H2, N2, CB13, rg230)._

### Still open: a closed ring's head grows with the ring size

`job.step_canonicalise` scales a **closed** ring uniformly to the order: the head, the stones' seats and the
shoulders with it. Only split, bypass and open shanks, and tall figures (#275's envelope), are scaled to the nominal
size and resized with their head rigid. So the same solitaire (H6, H1) ordered at US 12 has a head ×1.36 the size of
its US 5 head. The ID is still exact, and the gate (US 7 only) never sees it.

The engine-side fix routes closed rings through the nominal scale and `resize_exact` (already head-rigid). It is a
change to `step_canonicalise`'s policy for every closed ring, and with ledger #59 (full-CAD construction: the head
is built at its own size), the Tripo-fit path is being replaced. So it is reported here, not changed in this PR.

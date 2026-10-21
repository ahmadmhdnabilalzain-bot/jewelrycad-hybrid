# Shank building blocks on the launch gate: `shank.split` (#139) and `shank.resize` (#138)

**Status: in progress (draft PR #265).** Every number here is measured on the gate's own CACHED Tripo meshes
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

## 3. Findings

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

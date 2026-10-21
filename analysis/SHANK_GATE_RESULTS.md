# Shank building blocks on the launch gate: `shank.split` (#139) and `shank.resize` (#138)

**Status: in progress (draft PR #265).** Every number here is measured on the gate's own CACHED Tripo meshes
(releases `bench-complex-v1`, `gate-meshes`, `tripo-cache`): 0 Tripo calls, 0 credits. Workflow
`.github/workflows/shank-gate.yml` (Ubicloud standard-16, every action pinned by SHA), probe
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

## 2. Per design (to be completed as probes finish)

TBD.

## 3. Findings

TBD.

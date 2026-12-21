# Export integrity: the delivered STL is what the job reports (Phase 0 step 0.4)

**Answer.** 011's job reported a solid while its STL read back with 24 non-manifold edges and 677 degenerate faces
(analysis/designer_vs_ours). This is reproduced exactly; the cause is found and fixed, and the delivered file is
now re-checked after it is written.

## 1. Reproduction

011's hand intent (`analysis/designer_vs_ours/intents/011_hand.intent.json`) was rebuilt with `job.step_cad_build`
and delivered with the pre-fix `export.deliver` (script in the session scratchpad, 0 credits):

| | faces | non-manifold | degenerate | the claim |
|---|---|---|---|---|
| build in memory (welded the way trimesh welds) | 1,346,594 | 1,256 | 2,123 | `job.solid_ok`: True; cad_build `watertight`: True |
| delivered STL, read back | 1,169,584 | **24** | **677** | manifest `metal.watertight`: True |

The STL read back is the same as agent 15's file: 1,169,584 faces, 24 non-manifold edges, 677 degenerate faces.

## 2. Where the claim diverges from the file

Every claim was made on the in-memory mesh's **index** topology:

- `job.solid_ok` uses manifold3d;
- `export.metal_report` uses manifold3d and `trimesh.is_watertight` with `process=False`.

manifold3d accepts two coincident vertices with different indices. A file has no indices: a reader welds corners by position. Three things survive that weld:

1. **Builder pinches.** The build has 1,232 pinch vertices in 19 clusters:
   - the 10 inner cusps of the outline wire (r ≈ 14, z 21.75, every 36°);
   - the 4 diagonal posts, where they enter the band (x ≈ ±9, z ≈ 9–10) and along their length.

   `seal_pinches` found and sealed these (1,271 rods). Its detector welded in float32 only.
2. **Needles.** Zero-area triangles with three distinct, collinear corners. Nothing removed them. `export_stl` drops only *collapsed* faces (two corners welded together).
3. **Near-coincident corners.** Corners on the symmetry plane sit about 1e-9 mm apart: distinct in float32, but merged by a reader's tolerance weld (trimesh's process=True). The weld leaves them as non-manifold edges.

## 3. The fix (the cause, then the check)

- `export.clean_for_stl`:
  1. weld as a reader will: snap to `WELD_MM` = 1e-5 mm, coarser only where float32 cannot hold it;
  2. drop collapsed faces and zero-thickness double sheets;
  3. **flip needles**: needle (b, c, a) with b on c–a, plus its neighbour (a, c, d), become (b, c, d) and (b, d, a), the same surface with no face of zero area;
  4. if the welded mesh still pinches, seal the unwelded, index-manifold mesh and repeat.
- `export.pinch_edges` now welds at the reader's tolerance, so `seal_pinches` sees the pinches a reader will see.
- `export.deliver`:
  - cleans before anything is written;
  - reads the written STL back with `stl_topology` (weld at the reader's tolerance; count non-manifold and boundary edges, faces under 1e-12 mm², bodies);
  - writes `stl_integrity` into the manifest, and sets `metal.watertight` from the file.
- `job.step_export`:
  - its verdict is `fail` unless the file is one clean closed solid;
  - `report.output.solid` is that read-back, never the in-memory mesh;
  - `output.stl_integrity` is recorded.
- `verify`:
  - `undeliverable_steps` refuses a failed export;
  - `check_watertight` grades the file with `stl_topology` and **fails when the job's claim disagrees with the file**.

**The bar.** For our deliverables (`export.STL_INTEGRITY`): 0 non-manifold edges, 0 boundary edges, 1 body, and a degenerate-face share of 0. That share is calibrated as follows:

- the median designer file has 0 % degenerate faces (§4);
- every engine build cleaned so far reaches 0.

**Proof so far:**

- `engine/test_export.py`:
  - a closed box with one needle reads degenerate; `flip_needles` removes it with the volume unchanged;
  - a corner 3e-6 mm off its twin is invisible to a float32 weld, but a tolerance weld finds the non-manifold edge;
  - after cleaning it reads clean;
  - `deliver` writes `stl_integrity` equal to the file read back.
- The sealed 011 mesh, cleaned:
  - before: 69 non-manifold edges, 31 degenerate faces;
  - after: 3 rounds, 40 flips, 70 more rods; 0 non-manifold, 0 boundary, 0 degenerate, 1 body;
  - trimesh's own read-back is watertight; volume 429.99 vs 429.958 mm³.
- The full 011 rerun through the new `deliver` is in progress; the first attempt was killed for memory.

## 4. The 47 designer files (coordinator's rule, 2026-10-28)

`analysis/export_integrity/designer_topology.jsonl` (`designer_topology.py`):

- Only **9 of 47** read as one clean closed solid.
- 38 have non-manifold edges (up to 5,771 on GLBR-0013), or several bodies (GPD-0006: 9; GLBR-0031: 279).
- Degenerate faces: median share 0, maximum 0.107 % (50.stl).

**Rule (approved by the coordinator).** The clean-solid export bar applies to **our own deliverables only, checked against their own claim**. Designer files stay the floor for gauges and castability, not for mesh topology: on that we beat them (#65). A designer file carries no claim, so the integrity check grades nothing on it, and no designer file fails a new check.

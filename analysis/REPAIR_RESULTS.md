# Repair results: `engine/repair.py` on the 7 Phase 0 Tripo meshes (2026-10-20)

Run in a Claude Code cloud session (4 vCPU, 15 GB), not on a laptop:
`uv run python tools/repair_phase0.py <dir with H*.glb from release phase0-tripo>`.
Each design runs in its own process. Peak memory is about 4 GB per design.

Tripo GLBs are unitless (about 1 unit across), so each was scaled to a **nominal** max extent first:
22 mm for the rings, 65 mm for the bracelet, 100 mm for the necklace and 40 mm for the earrings. The volumes
are therefore indicative only. Real size comes from the ring size later.

## Tripo H1–H7

| ID | nominal mm | shells as delivered | shells welded | shells out | watertight | volume mm³ | faces in | faces out | path | pitch mm | open scraps dropped | floor sheet removed | time s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| H1 | 22 | 1551 | 17 | 2 | yes | 631.9 | 1,887,178 | 499,960 | voxel-remesh | 0.04 | 15 | no | 80 |
| H2 | 22 | 777 | 35 | 1 | yes | 164.9 | 1,939,036 | 499,998 | voxel-remesh | 0.04 | 0 | yes (separate shells dropped; fused, cut 8.7%) | 64 |
| H3 | 22 | 249 | 2 | 1 | yes | 147.9 | 1,967,781 | 499,946 | manifold-union | – | 1 | yes (fused, cut 3.8%) | 44 |
| H4 | 65 | 739 | 3 | 10 | yes | 841.6 | 1,997,078 | 1,432,720 | voxel-remesh | 0.0648 | 0 | yes (separate shells dropped; fused, cut 18.6%) | 99 |
| H5 | 100 | 711 | 3 | 3 | yes | 1302.5 | 1,941,634 | 345,792 | voxel-remesh | 0.1423 | 2 | yes (fused, cut 29.2%) | 70 |
| H6 | 22 | 269 | 2 | 1 | yes | 247.3 | 1,988,185 | 499,984 | voxel-remesh | 0.04 | 1 | no | 60 |
| H7 | 40 | 1461 | 5 | 4 | yes | 296.1 | 1,885,142 | 789,762 | voxel-remesh | 0.0557 | 0 | no | 90 |

How to read it:
- **Shells as delivered** match Phase 0 exactly: the GLB is split at UV seams. Welding coincident vertices
  leaves only 2–35 real shells, so most of the "250–1550 shells" were seams, not loose geometry.
- **Watertight** = manifold3d accepts the output as a closed 2-manifold and trimesh agrees. All 7 pass.
- **Path:** manifold3d rejects 6 of the 7 raw meshes because they have edges shared by more than 2 faces or
  inconsistent winding. Those meshes are rebuilt on a voxel grid: surface rasterised, ~1-voxel gaps closed,
  interior filled, marching cubes at the original surface. H3 was accepted as it was and only unioned.
- **Floor sheet:** H2, H3, H4 and H5 have the photo's reflective floor as a flat, two-sided sheet under the
  piece. H2/H5 were known from Phase 0; H3 and H4 were found here. In every case it is fused to the piece, so
  it is cut off the repaired solid with a capped plane just above the sheet. The % is the volume removed by
  that cut, **including the plate itself**, so it is not the piece's loss. The piece loses only the slice that
  sank into the floor: ≈ 0.2 mm on the 22 mm rings, more on the larger pieces because the sheet scales with
  them. H1, H6 and H7 have no floor (their photos were already clean).
- **Shells out > 1:** H1 is 2 (one part Tripo did not join to the ring). H4 is 10 (the bracelet's stations and links
  that Tripo did not join). H5 is 3 (chain parts). H7 is 4 (two earrings with separate parts). Separate cast
  parts are deliberately kept (CONVENTIONS §7.9). Whether they *should* be joined is a design question for
  later modules.
- **Faces out > 500k (H4, H7):** decimation is accepted only if it keeps the shell count and volume
  (± 0.5 %). Otherwise thin necks pinch off and parts detach. For H4 nothing passed. H7 stopped at
  790k faces with 0.016 mm tolerance.
- **Stones stay as metal blobs** (H6's princess block, H1's halo). Removing them belongs to another module.

Visual check (vertex scatter in 3 projections, before and after) on H2, H3, H4 and H5: the floor is gone and
the ring, bracelet and butterfly are intact.

## Designer STLs (sanity check, `--no-floor`)

Five files from `training-data-v1` that the analyses had already measured:

| file | analysis says | shells out | watertight | volume mm³ (analysis) | path | faces in → out | time s |
|---|---|---|---|---|---|---|---|
| 91 | 1 body, 150 non-manifold edges | 1 | yes | 3560.3 (3,560) | manifold-union | 200,004 → 199,560 | 2 |
| 1 KOCANLi | 1 body | 1 | yes | 265.5 | manifold-union | 192,000 → 192,000 | 2 |
| TAKIM 6 R | 1 body | 1 | yes | 306.9 | manifold-union | 314,884 → 314,878 | 3 |
| 20 | 3 shells (2 heads × 299.6 + link 83.0), 753 non-manifold edges | 3 | yes | 682.2 (682.2) | manifold-union | 966,830 → 956,088 | 115 |
| 50 | 6 bodies, 147 non-manifold edges | 6 | yes | 872.1 (872.1) | manifold-union | 647,500 → 645,920 | 19 |

The designer meshes with non-manifold edges are accepted by manifold3d as they are (CONVENTIONS §7.1).
Faces on those edges must **not** be deleted, because that opens a closed mesh. `decompose` then leaves
hundreds of zero-volume flaps (286 in 20.stl), and `repair` drops them. Decimation is skipped on 20 and 50:
even the gentlest simplify pinches off pavé beads, and designer files are castable as delivered.

## Decisions

1. **Volumes and booleans through manifold3d.** trimesh is used only for I/O, welding and splitting.
2. **Weld does not delete faces on non-manifold edges.** It only counts them. manifold3d either accepts the
   mesh (designer files) or the remesh absorbs them (Tripo).
3. **Floor detection = a two-sided flat sheet on a bounding-box extreme**: faces facing away from the piece
   and faces facing into it, each covering ≥ 5 % of that bbox face, within 3 % of the max extent. One-sided
   flat faces (a signet top, a flat bracelet's underside) never qualify. A piece that is itself flat
   (extent on that axis < 10 % of the max) is never cut, and no cut may remove > 40 % of the volume.
   A separate flat component covering ≥ 25 % of the bbox face is also dropped (single-surface floors).
4. **Debris = open scraps < 1 mm² and isolated closed shells < 0.3 mm³.** Small closed parts within 0.1 mm of
   a bigger part (beads, prongs) are kept.
5. **Remesh pitch** = max(0.04 mm, bbox volume / 150 M voxels)^⅓. The surface lands within 0.5 % of the
   true volume on test solids at 0.05 mm. Walls under ~2 pitches can break, so pieces > 60 mm get a coarser
   grid (H5: 0.14 mm).
6. **New dependency:** `scikit-image` (marching cubes).

## Open items

- Floor cut on large pieces: a sheet-thickness-only cut (rather than to the sheet's top face) would save
  more of the piece. This is worth revisiting once the Phase 0 re-run with background removal exists. With
  a clean photo there is no floor at all.
- Remesh at 0.04 mm still softens sub-0.3 mm detail. That is fine for Tripo (its pavé is already melted);
  code rebuilds seats and prongs anyway.

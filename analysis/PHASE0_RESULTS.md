# Phase 0 results: Tripo v3.1 (Ultra geometry) on the 7 sealed blind photos

Run 2026-10-20 on GitHub Actions:
- Generation: run 39370174267 (H1: run 39369781970)
- Scoring: run 39372022489

The target SHA-256s were verified before the reveal. The outputs are on release `phase0-tripo`:
`H*.glb`, `H*.task.json`, `scores_tripo/H*.json`, `H*_overlay.png`.

Settings: `v3.1-20260211`, `geometry_quality: detailed`, no texture. 40 credits and about 2 minutes per
design (H7: 4 min).

How the score works: the AI mesh is scaled to the target by RMS radius, then aligned by PCA, 24 axis flips
and ICP. The score is shape only; real size comes from the ring size. Sampling floor: identical shapes score
a chamfer of about 0.06 mm.

## Scores

| ID | piece | chamfer mm | F@0.2 | F@0.5 | F@1.0 | AI shells | AI watertight |
|---|---|---|---|---|---|---|---|
| H6 | princess solitaire | **0.48** | 0.35 | **0.68** | **0.90** | 269 | no |
| H1 | halo solitaire, pavé shank | **0.50** | 0.23 | 0.59 | **0.91** | 1551 | no |
| H3 | open bow ring, pavé | 0.69 | 0.20 | 0.41 | 0.75 | 249 | no |
| H2 | wave ring, pavé cluster | 0.72 | 0.16 | 0.38 | 0.69 | 777 | no |
| H7 | flower drop earrings | 0.98 | 0.09 | 0.25 | 0.50 | 1461 | no |
| H4 | bracelet with 3 halo stations | 1.81 | 0.09 | 0.19 | 0.33 | 739 | no |
| H5 | butterfly Y-necklace | 2.62 | 0.04 | 0.10 | 0.22 | 711 | no |

## What this means

1. **Rings: the overall form is right at about 1 mm (F@1 of 0.69–0.91), fine detail is not (F@0.2 of
   0.16–0.35).**
   - The shank, basket and prongs of the solitaires overlay the designer's closely.
   - Pavé, beads and small motifs come out melted or flattened.
   - This confirms the plan: Tripo provides the form, and code must make the seats, prongs, pavé and the
     exact shank.
2. **Tripo models stones as solid metal** (H6: the princess stone is a solid diamond-shaped block). The
   engine must detect each stone, remove it, cut a standard seat, and add stone solids only to the 3DM.
3. **Photo backgrounds leak into the mesh.** The reflective studio floor became a flat sheet (H2, H5).
   Fix: background removal and cropping before upload (and/or `enable_image_autofix`), plus a cleanup step
   that drops large flat sheets.
4. **The non-ring scores (H4, H5, H7) mostly measure a mismatch, not quality.** The photo shows the
   assembled piece (chain, ear hooks, the full bracelet), but the designer STL contains only the cast parts,
   laid out flat. These need part-level evaluation: crop the AI mesh to the cast parts, and give chains and
   findings standard parts, not AI geometry.
5. **No AI mesh is watertight; they have 250–1550 shells and about 1.9M triangles each.** The repair step
   (union, debris removal, remesh) is mandatory, as the plan assumed.

## Next experiments (cheap, all on GitHub Actions)

1. ~~Re-run with background removal and cropping, plus `enable_image_autofix`, then compare.~~ Done: see
   [`PHASE0B_RESULTS.md`](PHASE0B_RESULTS.md). The floor sheets are gone, mean ring chamfer is 0.60 → 0.39 mm, and the judge
   rates 4/4 rings MATCH. The default input is now `pre-autofix`.
2. Feature-level scoring: stone count and positions, shank width and thickness, head height. Each is
   measured on the AI mesh and on the designer STL, not just by surface distance.
3. Part-level scoring for non-rings: compare only the cast-part region.

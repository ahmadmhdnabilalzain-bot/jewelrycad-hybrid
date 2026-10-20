# Shank engine: real-data resize results (2026-10-20)

`engine/shank.py` was run on three training rings from release `training-data-v1`
(`training_originals.zip`):
- `Ring021.stl`
- `ADCAD-323.stl`, from the emerald-cut zip inside it
- `1 (154).stl`, saved as `rg154.stl`

Each ring was resized to **US 5, 7, 9 and 12**. The run was in a cloud session, not on a laptop. It
used `uv run python analysis/shank/real_check.py <rings_dir>`, and the raw numbers are in
`analysis/shank/results.json`.

## How the resize works (founder rule: never uniformly scale a stone-set ring)

1. **Finger hole.** ID = the max inscribed circle of the free region in the projection along the
   finger axis, i.e. over the full shank width (CONVENTIONS §2).
   - The axis comes from the world axes and the principal axes, then a small tilt search that
     maximises the hole.
   - All three IDs match the decodings: Ring021 19.810 (decoded 19.81), ADCAD 18.157 (18.15),
     rg154 17.284 (17.30 design size).
2. **Head sector.** Every 2° bin whose metal, within ±5°, rises above max(1.5 × T, T + 0.8) over the
   finger is head. Bins with no metal (open C ends) are head too.
   - The head direction is re-centred on that sector, then 2° of margin is added.
   - Cathedral shoulders and the open arch under them stay **shank**, so they bend with the size.
3. **Head is translated only, never scaled or rotated.** It moves along the head direction by
   `lift` = dr, or by more when a curved head underside would otherwise sit inside the new finger
   circle.
4. **Shank.** Every point keeps its height above the bore (r → r + dr), so the W × T section is
   unchanged. Angles are spread evenly from the bottom to the head's new attachment angle.
5. **Blend, 35° at each shoulder.**
   - At the sector boundary, each point lands exactly where the rigid head puts it.
   - That mismatch (angle and radius, as a function of height above the bore) decays to zero with
     a smoothstep.
   - Points are clamped outside the new bore.

## Results

The head Hausdorff is measured on the head-sector faces, outside the blend zone. The input head is
first shifted by the difference between the input and output area centroids, which is independent
of the lift the resizer reports. Distances are exact point-to-surface, both ways, on 20k samples.

**Bore relief** = lift − dr: how far the bore under the head's centre sits above the new finger
circle.

| ring | size | target ID | achieved ID | error | head Hausdorff | lift | dr | bore relief | bottom W / T | watertight | manifold3d |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Ring021 | US 5 | 15.694 | 15.694 | −0.0000 | 2.7e-13 | −2.058 | −2.058 | 0 | 3.388 / 2.082 | yes | yes |
| Ring021 | US 7 | 17.320 | 17.320 | −0.0000 | 3.3e-13 | −1.245 | −1.245 | 0 | 3.388 / 2.082 | yes | yes |
| Ring021 | US 9 | 18.945 | 18.945 | −0.0001 | 2.4e-13 | −0.432 | −0.432 | 0 | 3.388 / 2.082 | yes | yes |
| Ring021 | US 12 | 21.384 | 21.384 | +0.0000 | 2.9e-13 | 0.787 | 0.787 | 0 | 3.388 / 2.082 | yes | yes |
| ADCAD-323 | US 5 | 15.694 | 15.695 | +0.0010 | 3.1e-12 | −1.231 | −1.231 | 0 | 2.073 / 1.762 | as input | yes |
| ADCAD-323 | US 7 | 17.320 | 17.320 | +0.0008 | 4.0e-12 | −0.419 | −0.419 | 0 | 2.073 / 1.762 | as input | yes |
| ADCAD-323 | US 9 | 18.945 | 18.943 | −0.0020 | 4.8e-12 | 0.770 | 0.394 | **0.376** | 2.073 / 1.762 | as input | yes |
| ADCAD-323 | US 12 | 21.384 | 21.381 | −0.0026 | 4.9e-12 | 2.779 | 1.613 | **1.166** | 2.073 / 1.762 | as input | yes |
| rg154 | US 5 | 15.694 | 15.702 | +0.0081 | 3.5e-14 | −0.795 | −0.795 | 0 | 1.270 / 1.013 | as input | as input (no) |
| rg154 | US 7 | 17.320 | 17.320 | +0.0002 | 3.0e-14 | 0.019 | 0.018 | 0.001 | 1.270 / 1.013 | as input | as input (no) |
| rg154 | US 9 | 18.945 | 18.955 | +0.0101 | 5.6e-14 | 0.910 | 0.831 | 0.080 | 1.270 / 1.013 | as input | as input (no) |
| rg154 | US 12 | 21.384 | 21.391 | +0.0070 | 3.6e-14 | 2.224 | 2.050 | 0.174 | 1.270 / 1.013 | as input | as input (no) |

Inputs:

| ring | ID | US | faces | bottom W / T | head sector | watertight | manifold3d accepts every shell |
|---|---|---|---|---|---|---|---|
| Ring021 | 19.810 | 10.06 | 200,428 | 3.388 / 2.082 | ±22° | yes | yes |
| ADCAD-323 | 18.157 | 8.03 | 27,598 | 2.073 / 1.762 | ±62° (the 104° stone row plus the C ends) | no: 12 overlapping shells, never unioned | yes |
| rg154 | 17.284 | 6.96 | 74,786 | 1.270 / 1.013 (band A + beads) | ±26° | no | no: 1,051 sliver shells, open prong/cup meshes |

**Verdict against the targets:**
- **ID:** every case is within ±0.05 mm. The worst is +0.010 mm.
- **Head Hausdorff outside the blend:** ≤ 5e-12 mm everywhere (target ≤ 0.01). The head is moved by
  a pure translation, so stone seats, prongs and windows are bit-identical in shape.
- **Shank section:** bottom W and T are unchanged at every size.
- **Watertightness:** the resize never changes topology, so it neither breaks nor fixes a mesh.
  - Ring021 stays watertight.
  - ADCAD's 12 shells stay individually valid, and manifold3d unions them into one watertight
    casting body.
  - rg154 was already rejected by manifold3d before the resize. Its slivers and open prong meshes are
    the repair step's job (`engine/repair.py`, CONVENTIONS §7), not the shank's.

## Renders

Each `<ring>_render.png` shows the input, US 5 and US 12, looking down the finger axis and from a 3/4
view. Each `<ring>_overlay.png` overlays all four sizes in projection, with the head sector (solid red)
and the blend end (dotted red) marked.

![Ring021](shank/Ring021_render.png)
![Ring021 overlay](shank/Ring021_overlay.png)
![ADCAD-323](shank/ADCAD-323_render.png)
![ADCAD-323 overlay](shank/ADCAD-323_overlay.png)
![rg154](shank/rg154_render.png)
![rg154 overlay](shank/rg154_overlay.png)

## What the numbers do not show (limits, honestly)

1. **A long rigid row head cannot follow a new bore curvature.** ADCAD-323's six seats span 104° at
   r = 9.08.
   - **Going up 4 sizes (to US 12):** the row's ends touch the new circle, but its middle floats
     **1.17 mm** above it. That is a relief gap in the bore under the centre stones (0.38 mm at US 9).
   - **Going down to US 5:** the bore turns D-shaped, flatter under the row, and the shank pinches in
     the blend to meet it.
   - The ID is still exact in both cases, but a jeweller would not ship the US 12 version as is.
   - **Proposed next step** (a decision for the founder): treat each seat unit as its own rigid
     body and place the units along the new arc, keeping the pitch in mm at the girdle. Every
     seat stays exact and the row follows the finger. This is still "never scale a seat"; it only
     drops "the whole head is one rigid body".
2. **Features along the shank stretch with the arc.** rg154's 13 pavé holes run all round band A.
   Those inside the head sector are rigid; the others stretch tangentially by about ID_new / ID_old
   (−9 % at US 5, +24 % at US 12). The holes become slightly oval and the pitch changes. Regenerating
   the pavé at the new pitch belongs to `engine/seats.py`.
3. **The ID error on rg154 (≤ +0.010) is larger than on the others.** Its split shank touches the
   finger circle at only a few places, so after the angle remap the largest circle can shift slightly.
   That is still 5× inside the tolerance.
4. **The blend width (35°) is a fixed default.** Ring021 looks clean at 20°. ADCAD needed 35° to avoid
   an S-bend at US 5. A blend scaled to the boundary mismatch would be better.
5. **The "Hausdorff" check is close to tautological for a rigid move.** It proves that the
   implementation never touches head vertices, not that the head sector was chosen well. The head
   sector choice is checked visually in the overlays.

## Exact new shanks (`make_shank`, `engine/test_shank.py`)

The new shanks are a CadQuery multisection sweep with the bore vertices snapped to the exact
cylinder. Offline self-check, also run in CI:

| case | ID error | bottom W (input) | bottom T (input) | watertight |
|---|---|---|---|---|
| US 5 classic 2.5 × 1.8 → 3.4 × 2.2 | −0.0021 | 2.5001 (2.5) | 1.8000 (1.8) | yes |
| US 7 thin 1.43 × 1.0 → 0.9 | −0.0022 | 1.4300 (1.43) | 1.0000 (1.0) | yes |
| US 10 wide 5.0 × 1.58 → 9.0 × 1.7 | −0.0020 | 5.0004 (5.0) | 1.5800 (1.58) | yes |
| US 7 classic open C, 104° gap (ADCAD-style) | −0.0016 | 2.0705 (2.07) | 1.7600 (1.76) | yes |
| openwork sizing segment | arc 8.0 mm | | | yes |
| resize of shank + collet + claw (manifold3d union), US 7 → 5 / 12 | +0.0002 / −0.0012 | 2.500 | 1.801 | yes |

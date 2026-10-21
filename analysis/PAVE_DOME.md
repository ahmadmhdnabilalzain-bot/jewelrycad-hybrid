# Pavé tile dome (pavedome / a1): the designer's construction, rebuilt

Issues #231 (PR #236) and #247 (PR #248). Module `engine/pave_dome.py`, escalation region `pave_dome`
(`engine/escalate.py`).

## Why rebuild, not lighten
Tripo's `pavedome_1c` weighs 10.6 g at US 7 (18k). It is already skin over a tunnel, so `lighten` saves 0 %.
The designer's a1 (ID 16.56) weighs 6.4 g: 12 hollow inverted-U tiles on a 0.6 liner, vented by the slits.
The engine builds that construction from a1's measured law (`pave_dome.DESIGNER`).

## The law (from a1's sections, `analysis/pairs/pavedome.json`)
| Part | Value |
|---|---|
| Dome | 0.38 × ID high, 0.27 × ID wide, 207°, 12 tiles, slits 0.5 |
| Skin and liner | the karat wall floor: 0.6 / 0.75 / 0.85 |
| S-wave | the band sways ±0.085 × ID along the finger, one period per turn (a1: ±1.3–1.5) |
| Tile lean | x += 0.2 · z: each end face tilts about 11°, so its polished arch shows (the photo's "slanted tile edges") |
| Melee | sized to the read count, from the calibrated steps between the 0.8 floor (a1's own) and the recommendation (`size_for_count`) |
| Pavé | pitch stone + 0.05 (a1: 0.85), on the crowns and down the side walls; a seat plus a through-hole into the cavity per stone |

## Gate attempt (`tools/launch_gate.py run --id pavedome`, US 7, 18k, cz, 0 Tripo credits)
The retry ladder reaches `region_pave_dome` at attempt 05.

| Check | Tripo form (attempt 00) | #236: 1.0 melee | **#248: count-sized melee, wave, lean** |
|---|---|---|---|
| design_match | PARTIAL | PARTIAL (57 pits vs 200 read: pavé-seat veto) | **MATCH** (95 pits; a1 itself measures 69) |
| castability | FAIL (thickness) | WARN (flow) | **WARN** (thickness PASS, flow: 2 masses need a feeder) |
| weight | 10.60 g | 7.18 g | **7.06 g** (a1 scaled to US 7: 7.01–7.06 g) |
| stone_seats | pass | pass (124) | **pass (202 for 200 read)** |
| ring_id / watertight | pass | pass | **pass** (17.317 for 17.320; 455 mm³, 1 body) |
| render_quality | fail | fail | fail locally only: there is no Blender on the build box; CI renders with Cycles |

## Fresh vision judgment of the rebuilt ring
The gate's recorded judgment (`analysis/launch_gate/judgments.json`) scores the Tripo form. I scored the
rebuilt ring separately (builder-d Claude session, rubric v3), from a judge sheet
(`tools/bench_complex.judge_sheet`) of the US 7 rebuild against `pavedome_1c.input.png`.

| piece_type | silhouette | motif | stone_layout | proportions | details | legibility | signature | weighted | verdict |
|---|---|---|---|---|---|---|---|---|---|
| 4 | 3 | 3 | 3 | 3 | 3 | 4 | 3 | 3.00 | MATCH (`rubric_verdict`) |

- **Signature elements:** a segmented pavé dome with open slots; slanted (leaning) tile ends with polished
  arches; a plain tapering band.
- **Remaining differences:**
  - The photo's slits are wider and show more of the dark tunnel.
  - Its tiles curve more at their ends.
  - The judge sheet shows bead pins only, because the stones are set at render time.

Before the lean, the same ring scored details 2 (weighted 2.9, PARTIAL): the polished end arches were missing.

## Karat pavé rules (`engine_defaults.yaml` minimums_mm.pave_bead, `karat.pave_rules`)
| Rule | 18k / 14k | 21k | 22k |
|---|---|---|---|
| Bead Ø floor (`bead_d_for`, karat-scaled like recommend) | 0.43 | 0.50 | 0.55 |
| Smallest melee (`melee_floor`) | 0.8 (a1) | 0.8 | 1.0: no micro-pavé |
| Beads per stone | 3 | 3 | 4 |
| Measured at US 7: stones, beads per stone | 202, 3–4 | 190, 3–4 | 94, 4–7 |

- **Edge beads:** a bead that falls in a slit or past a leaned tile edge is pulled back onto the rim (the rim is wider than the bead's radius) instead of being dropped. Before this, 18 edge stones held only 2 beads.
- **Top-up:** a stone that is still short gets beads at the lattice's free triangle centres (pitch/√3). In 22k this keeps 94 stones instead of 30.
- **A stone the beads cannot hold is not set.**

## Re-run on the merged head (builder-d, 41d9bb3; `JOB_RENDER_PRESET=preview`, Blender 5.1 here)
**Outcome: `pass`, delivered at attempt 04 (`region_pave_dome`), nothing failing.**

| Check | Result |
|---|---|
| design_match | MATCH 3.00 (93 pits vs 200 read: pavé-seat partial, not a veto) |
| castability | WARN (thickness PASS; flow: 2 masses need a feeder) |
| weight | 7.29 g |
| ring_id | 17.317 for 17.320 |
| watertight | 470 mm³, 1 body |
| render_quality | 8/8 catalogue |

**Fresh look at the renders vs the photo:**
- **Reads:** the piece type, the segmented tiles and slits, the S-wave and the polished leaning arches.
- **Still short of a house finish:**
  - The bead pins stand tall and spiky over the 0.8 melee (`seats.RULES["bead_height"]` 0.75 is a ~1.2-stone value).
  - The pavé fields read sparser than the photo's dense glitter.
- Tracked as a follow-up.

## Finish (#260, builder-c): a1's low beads and full fields
**Measured on a1** (training-data-v1 `a1.stl`, radial height map): the Ø0.45 beads stand 0.31 over the polished crown
around 0.8 melee, and the stone rows run out to the tile's sides.

| Change | Before | After |
|---|---|---|
| Bead pin over the seat plane (`seats.pave_bead_height`) | the flat-pavé 0.75 (0.64 over the crown) | girdle top + 0.39 × d: 0.42 at 0.8 (a1's 0.31 over the crown) |
| Crown field | inside the walls (~1.1 bare each side) | over the walls to the bead rim; every through-hole still opens into the cavity |
| Lattice phase on the leaned tile | centred on the unleaned patch: 2 stones a row where 3 fit | slid to the phase that seats the most (pitch unchanged): crown 124 → 154 at US 7 |
| Melee for a 200 read (`size_for_count`) | counted on both walls | counted as the photo sees it (crown + one wall): a1's own 0.8 |
| STL safety | — | beads clipped onto one point fuse; pins at float32 pinch points dropped and re-cut |

At US 7, 0.8: 278 stones, every stone ≥ 3 beads, watertight STL, one body, no sealed void.

**Gate attempt** (local, `JOB_RENDER_PRESET=preview`, Blender 5.1, 0 credits, head `844f6e9`): **pass**, delivered at
attempt 04 `region_pave_dome`.

| Check | Result |
|---|---|
| design_match | MATCH 3.00 (recorded) |
| castability | WARN (thickness PASS; flow: 2 masses need a feeder) |
| weight | 6.93 g |
| ring_id | 17.317 for 17.320 |
| watertight | 446.9 mm³, 1 body |
| render_quality | 8/8 catalogue |

**Fresh vision judgment** (builder-c, rubric v3, the renders against `pavedome_1c.input.png`):

| piece_type | silhouette | motif | stone_layout | proportions | details | legibility | signature |
|---|---|---|---|---|---|---|---|
| 4 | 3 | 3 | 3 | 3 | **3** | 4 | 3 |

- **Verdict:** MATCH. Details went from 2 to 3: each tile's crown now carries 4–5 dense rows edge to edge, with low, even beads.
- **Before this change:** a triangular cluster of ~10 stones per tile with bare polished margins.
- **Still short of the photo:**
  - the side walls carry small clusters with bare strips between them;
  - the photo's walls read as continuous glitter.

**Re-check on the merged head** (local, preview preset, 0 credits, `2f43201` = main `47ebb90` merged in): **pass**,
delivered at attempt 3 `region_pave_dome`, with nothing failing:
- design_match MATCH 3.00
- castability WARN: thickness PASS, flow WARN only
- 6.93 g, ID 17.317 for 17.320
- watertight: 446.9 mm³, 1 body
- render_quality 8/8 catalogue

The CI partial runs on this branch were all cancelled while waiting for runners, so this local run is the record.

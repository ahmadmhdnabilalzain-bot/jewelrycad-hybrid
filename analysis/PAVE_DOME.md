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

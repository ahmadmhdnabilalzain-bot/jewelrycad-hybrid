# Stone settings (`engine/seats.py`): rules vs designer files

Run 2026-10-20 in a cloud session (not the laptop) on three files from release `training-data-v1`
(`training_originals.zip`):

- `1 (180).stl`: rose-gold 7-stone flower (cups, 12 shared prongs)
- `1 (154).stl`: rose-gold pavé row (13 stones) and a 3-prong centre stone
- Five-Stone Bar Ring: 5 blind seats with bead setting (inside the nested zip)

Method:
- The designer's settings were measured on the STL with `analysis/seats/compare_seats.py`.
- They were then regenerated from the rules alone, at the designer's stone positions and stone sizes.
- Ours were measured with the same code (same slicing planes, same ray maps).
- Raw numbers are in `analysis/seats/results.json`.

Reproduce with `uv run --with embreex python analysis/seats/compare_seats.py <dir> <out.json>`.

Stone sizes:
- rg180: 1.5, centre 1.6, from cup OD = stone.
- rg154: 0.9, from pitch − 0.05; centre 1.75 from the decode.
- Five-Stone: 1.5, from the Rhino report.

ADCAD-323 (emerald cuts) is not included: `seats.py` makes round settings only, so a shared-prong
emerald generator would be new work.

## Offline self-check (`engine/test_seats.py`)

The check builds a synthetic US 7 band (1.6 × 8) with:
- a 3-stone prong row (2.5 / 3.5 / 2.5),
- a 5 × 5 pavé patch of 1.0 stones over an open window,
- a Ø1.5 collet,
- a 7-stone shared-prong cluster.

Every dimension is measured back off the boolean result and must be within ±0.02 mm of the rule:
- holes 0.45 × D; cone rim 0.74 × D
- prong Ø 0.60 / 0.70, tips 0.80 above the seat, waist 0.89 ×, tapered tip 0.87 ×
- pavé pitch D + 0.05; plate 0.40; beads Ø0.50, 0.75 tall, 3 shared per stone
- collet: base OD D + 0.8, walls 0.50 → 0.25, bore open through the band
- cluster: 12 prongs, 3 per petal and 6 on the centre, at the triangle centroids

The result is one watertight body. Gem bodies (29 + cluster) are produced separately and never
unioned into the metal. It runs in about 25 s.

## rg180: 7-stone flower (cluster_head)

| Dimension | Designer | Ours (rules) | Δ | Rule |
|---|---|---|---|---|
| Stones / prongs | 7 / 12 | 7 / 12 | 0 | shared prongs at triangle centroids + 1 outer per petal |
| Prongs per stone | 3 (petals), 6 (centre) | 3, 6 | 0 | |
| Cup OD / D | 0.99 | 1.00 | +0.01 | OD = stone |
| Cup height | 1.22 | 1.20 | −0.02 | 1.0–1.36 |
| Bore / D | **0.41** | 0.45 | +0.04 (+0.06 mm) | 0.3–0.5, default 0.45 |
| Cone rim / D | 0.729 | 0.734 | +0.005 | 0.74 |
| Cone depth | 0.184 | 0.179 | −0.005 | 0.74 D → bore at 50° |
| Prong centre to stone centre | 0.843–0.861 | 0.842–0.853 | ≤ 0.01 | D/2 + Ø/6 (overlaps girdle by Ø/3) |
| Prong Ø at the base | 0.585 | 0.573 (0.555 on 1.5, 0.592 on 1.6) | −0.01 | 0.37 × D |
| Prong Ø above the rim | 0.533 | 0.558 waisted / **0.516 tapered** | +0.025 / −0.017 | |
| Prong tip above the rim | 0.86 | 0.80 | −0.06 | 0.6–1.0, default 0.8 |
| Watertight after union | n/a (13 overlapping shells) | yes, 1 body | | |

**Finding:** rg180's prongs are **tapered, not waisted**: Ø0.585 at the base to 0.511 at the tip,
measured in 0.15 mm slices. rg154's bead pins taper the same way (0.45 → 0.39, also 0.87).
`CONVENTIONS.md` §3 says prongs are "waisted (mid 0.51–0.55)", which comes from rg193. I added
`style="tapered"` (tip = 0.87 × base). With it, ours matches rg180 to 0.017 above the rim. The
default stays `waisted`, as CONVENTIONS says.

## rg154: pavé row on a 1.2 × 1.0 band (pave_field, rail layout, no plate)

Ours was measured on a clean replica of band A (same radius and section). It was also booleaned onto
the designer's own band A mesh: watertight, 1 body.

| Dimension | Designer | Ours (rules) | Δ | Rule |
|---|---|---|---|---|
| Stones | 13 | 13 | 0 | (count from the patch) |
| Pitch | 0.971 | 0.950 | −0.021 | stone + 0.05 |
| Hole Ø (through) | 0.399 (0.443 D) | 0.405 (0.45 D) | +0.006 | 0.45 × D |
| Cone Ø 0.05 below the surface | 0.559 | 0.547 | −0.012 | 0.74 D rim, 50° |
| Cone depth | 0.120 | 0.108 | −0.012 | |
| Beads | 28, 4 per stone | 28, 4 per stone | 0 | 2 per gap + end pairs |
| Bead offset from the stone line | 0.265 | 0.279 | +0.014 | 0.31 × D |
| Bead Ø (0.2 above the surface) | 0.413 (tapered 0.45 → 0.39) | 0.450 | +0.037 | 0.5 × D |
| Bead top above the band surface | **0.59** (pins 0.84 long, sunk) | **0.75** | **+0.16** | 0.65–0.86 "tall" |

Centre stone (1.75, 3 prongs, prong_head):

| Dimension | Designer | Ours | Δ |
|---|---|---|---|
| Prong Ø above the rim | 0.591 | 0.600 | +0.009 |
| Prong tip above the rim | **1.03** | 0.80 | −0.23 |
| Prong centre / D | 0.616 (r 1.08) | 0.557 (r 0.975) | −0.06 (ours grips 0.1 closer) |

## Five-Stone bar: blind bead-set seats (pave_field, rail, blind, designer pitch)

The bar is not flat: its seat line follows a circle of R ≈ 25 (it was fitted, then used as the
patch). Ours sets each blind cone's apex on the designer's pit bottom, so the metal floor under the
stones stays the same. Ours was measured on a replica bar. It was also booleaned onto the real
designer mesh: watertight, 1 body, 233.3 mm³ (the designer's is 235.1).

| Dimension | Designer | Ours (rules) | Δ | Rule |
|---|---|---|---|---|
| Pitch | 1.836 | 1.837 | 0 (passed in) | the **pavé rule would give 1.55**; the bar rule (GROUP_classic) is stone + 0.4 |
| Seat bottom below the bar/rail top | 0.79 (V-channel between rails + spot seat) | 0.47 (blind 50° cone, no rails) | −0.32 | blind cone, apex 0.466 below the seat plane |
| Beads | 12 (2 per gap + end pairs) | 12 | 0 | |
| Bead Ø (0.3 below the top) | **0.554 (0.37 D)** | 0.648 | +0.09 | 0.5 × D, clamped to 0.65 |
| Bead offset from the stone line | **0.32** | 0.465 | **+0.145** | 0.31 × D |
| Bead top above the seat bottom | 1.20 | 1.23 | +0.03 | |
| Bead top above the rail/bar top | 0.39 | 0.77 | +0.38 | 0.75 above the seat plane |

## What the comparison says

1. **Cups, cones, holes and cluster prongs match the designer within 0.01–0.06 mm**:
   - rg180: every dimension, the prong layout and the prong count.
   - rg154: holes and cones.

   These rules are ready.
2. **Bead height is ambiguous in CONVENTIONS.** The "0.65–0.86 tall" figure mixes two things:
   - the 50/51 pins measured above a 0.40 plate (0.67);
   - the rose-gold pin length, which includes about 0.3–0.4 sunk into the band.

   Above the surrounding metal, designers' beads stand 0.59 (rg154 band) and 0.39 (Five-Stone rail).
   Proposal for CONVENTIONS:
   - beads stand 0.65–0.75 above a pavé plate;
   - beads stand 0.4–0.6 above a band or bar surface.

   `pave_field` already takes `bead_height`; the range check would need widening to 0.4.
3. **Bead offset and Ø do not scale with the stone across designers.** Five-Stone uses beads 0.37 × D
   at ±0.32 (absolute, close to rg154's ±0.27). Our ×D rules from rg154 (0.9 stones) over-size beads
   on 1.5 stones by 0.09 and push them 0.145 further out. Proposal: an absolute offset ≈ 0.3 and
   bead Ø 0.37–0.5 × D, which needs one more measured file.
4. **Centre-stone prongs ride higher.** The centre stone's prongs rise 1.03 above the rim on rg154,
   0.86 on the rg180 cluster. The 0.6–1.0 range holds; the default 0.8 is low for larger single
   stones.
5. **Bar/channel seats are a different archetype.** Five-Stone seats a stone in a V-channel between
   rails, with a 0.2 spot seat and 1.9 pitch. `seats.py` makes the round blind seat and the beads;
   the channel and rails belong to the bar/head generator.
6. **Booleans on real meshes work.** Ours was booleaned onto the designer's own Five-Stone mesh and
   rg154 band: both results are watertight single bodies. The rg180/rg154 heads are separate,
   partly open shells, so a full-head regeneration there needs `engine/repair.py` first.
7. **Tapered prong style added** (see rg180). CONVENTIONS §3 should note that both prong forms
   exist: waisted (rg193) and tapered (rg180 prongs, rg154 beads).

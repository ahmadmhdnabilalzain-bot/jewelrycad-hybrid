# Textures and engraving (#141 `texture.surface`, #143 `engraving.groove`)

Code: `engine/texture.py` (+ `engine/test_texture.py`), bench `tools/texture_bench.py`, workflow `texture`
(Ubicloud standard-8, cached meshes only, 0 Tripo credits). Per-design JSON and the before | after renders:
`analysis/texture/bench/`, `analysis/texture/img/`.

## 1. Diagnosis: what the gate actually charged to these two blocks

The launch gate (`tools/launch_gate.py report`) lists a design under **every** building block it carries when the
design fails, whatever check failed. The latest report (engine `7ceb74c`, 2026-10-21 07:05Z) charged
`texture.surface` with 8 designs and `engraving.groove` with 6. Their real failing checks:

| Design | Blocks (of these two) | Gate outcome | Failing checks (final) | Cause |
|---|---|---|---|---|
| CB02 Serpenti Viper | texture | escalated | design_match (stone_layout), castability (thickness, flow) | sculpt / pavé; the "scales" are pavé tiles (construction, not a chased texture) |
| CB03 hedgehog | texture | escalated | design_match (stone_layout), weight 13.9 g | pavé, hollowing (#81 family) |
| CB04 double lion | texture | escalated | job: MemoryError (bore missed, #209/#212) | the job stops before any texture could run |
| CB05 tiger | engraving | escalated | job: "no finger hole found" | bore finder on sculpted rings (#209) |
| CB07 Buccellati | both | escalated | watertight | the delivered STL is not one closed solid (#209) |
| CB13 crest signet | engraving | escalated | design_match (details 3.5/4), watertight | lettering/motif (surface_detail) + watertight |
| CB14 lion signet | engraving | escalated | watertight | watertight (#209) |
| CB18 Hawaii earrings | texture | escalated | job: "Phase 3 jobs are rings" | no non-ring job path (#208) |
| CB20 Serpenti bangle | texture | not runnable in that run | — | mesh now on `gate-meshes`; non-ring path (#208) |
| CB22 snake bangle | engraving | escalated | job: "Phase 3 jobs are rings" | no non-ring job path (#208) |
| scrollband | both | escalated | ring_id −1.575 mm | shank resize of a wide relief band |
| N8 hammered cuff | texture | not runnable in that run | — | mesh now on `gate-meshes`; non-ring path (#208) |

**No design failed a texture or engraving check**: the gate has none, and `engine/job.py` never ran a texture or
engraving step at all (it does not import `surface_detail`). What the delivered files lacked, and what #141/#143 are
really about, is the layer itself: Tripo returns a hammered field, rigato rails or a scroll as soft noise, and the
house finish (#197) polishes that noise away, so a delivered piece had no texture and no crisp engraving.

So this PR builds that layer and a hook for the job; it cannot by itself turn these designs into gate passes, because
each one also fails a check owned by another block (bore finder, watertight, non-ring job path, pavé, shank resize).

## 2. What `engine/texture.py` does

- **Textures** as an exact height field cut along the clean surface's normal: hammered (overlapping spherical dimples
  on a jittered hex lattice, crisp ridges), florentine (crossed V graver lines), rigato, bark (wandering cracks,
  domed plates), diamond-cut (pyramidal facets), scale (stepped rims), fur (staggered chasing strokes). Every pitch is
  rounded so the pattern closes round a band without a seam.
- **Grooves**: V (graver) or flat-bottomed (enamel channel) along any polyline; a running scroll / acanthus generator
  for bands whose webs are checked (≥ 0.35) and which falls back to a vine when curls do not fit.
- **Signets** (`apply_signet`): an enamel channel (0.4 × 0.4) round the table and, for a scroll engraving, a scroll
  cut into it, through `surface_detail` (≥ 0.9 metal under every cut). The table is never flattened (it filled
  CB14's sunk panel, +2.8 g, print FAIL in run 3).
- **Finishes**: satin, brushed, sandblast (1.5–5 µm) are spec-sheet notes plus a per-face finish map, never geometry.
- **Castable by construction**: stroke ≥ 0.25, webs ≥ 0.35, depth ≤ width; the metal behind every cut ≥ 1.0 on a
  ring's shank half, 0.8 on its head, 0.6 on other pieces (an unknown wall near a rim takes the nearest measured
  one); the finger bore is never touched; displacement only (topology kept: watertight in, watertight out).
- **Placement**: figurative rings are textured on the figure (above the bore), never on the polished shank; Buccellati
  rigato on the band's edge rails.
- **Guard in the hook** (`step_texture`): castability is re-measured; a texture that makes it worse is retried at half
  depth, then dropped (the input is kept, with the reason).
- Self-check: `engine/test_texture.py` (plain asserts, ~80 s): every texture at gauge depth on a CAD band, bore exact,
  closed solid, the wall cap on a thin band, groove widths read back from the mesh, scroll webs, local refinement of
  an AI mesh, the plans from readings, the hook.

## 3. Bench (workflow `texture` run 39570680603, Ubicloud standard-8, 0 Tripo credits)

Each cached mesh → `analysis/finish/prep.prepare` (repair, ring frame, US 7) → `finish.apply` (#197) →
`texture.step_texture` planned from the design's recorded reading (nothing tuned per design) → castability, ring ID,
grams; Blender renders before | after (left | right) from the same views.

| Design | Plan from the reading | Applied | Castability before → after | Ring ID before → after (mm) | 18k g before → after | Cut depth max / capped by the wall | Renders |
|---|---|---|---|---|---|---|---|
| CB02 | — | no: no texture or band engraving in the design | fail (unchanged) | 17.304 | 13.26 | — | [hero](texture/img/CB02_hero.jpg), [zoom](texture/img/CB02_hero_zoom.jpg) |
| CB03 | — | no: no texture or band engraving in the design | warn (unchanged) | 17.3305 | 15.29 | — | [hero](texture/img/CB03_hero.jpg), [zoom](texture/img/CB03_hero_zoom.jpg) |
| CB04 | satin (head), fur (head) | yes | warn → warn | — | 8.34 → 8.31 | 0.2 / 32 % | [hero](texture/img/CB04_hero.jpg), [zoom](texture/img/CB04_hero_zoom.jpg) |
| CB05 | — | no: no texture or band engraving in the design | warn (unchanged) | 16.1104 | 96.58 | — | [hero](texture/img/CB05_hero.jpg), [zoom](texture/img/CB05_hero_zoom.jpg) |
| CB07 | satin (outer), rigato (rails) | yes | warn → warn | 17.3219 → 17.3216 | 10.87 → 10.84 | 0.12 / 47 % | [hero](texture/img/CB07_hero.jpg), [zoom](texture/img/CB07_hero_zoom.jpg) |
| CB13 | groove (table) | yes | warn → warn | 17.3179 → 17.3175 | 19.27 → 19.2 | 0.40 channel | [hero](texture/img/CB13_hero.jpg), [zoom](texture/img/CB13_hero_zoom.jpg) |
| CB14 | — | no: signet: the engraving is photo-traced (surface_detail), not planned here | warn (unchanged) | 17.2917 | 52.05 | — | [hero](texture/img/CB14_hero.jpg), [zoom](texture/img/CB14_hero_zoom.jpg) |
| CB18 | satin (outer), rigato (all) | yes | pass → pass | — | 0.63 → 0.63 | 0.12 / 99 % | [hero](texture/img/CB18_hero.jpg), [zoom](texture/img/CB18_hero_zoom.jpg) |
| CB20 | — | no: no texture or band engraving in the design | warn (unchanged) | 17.3174 | 3.53 | — | [hero](texture/img/CB20_hero.jpg), [zoom](texture/img/CB20_hero_zoom.jpg) |
| CB22 | satin (outer), scale (outer) | yes (half depth: full depth failed castability) | warn → warn | 17.3081 → 17.3081 | 2.33 → 2.19 | 0.15 / 5 % | [hero](texture/img/CB22_hero.jpg), [zoom](texture/img/CB22_hero_zoom.jpg) |
| N8 | hammered (outer) | yes | warn → warn | 17.3021 → 17.3063 | 15.08 → 14.49 | 0.15 / 14 % | [hero](texture/img/N8_hero.jpg), [zoom](texture/img/N8_hero_zoom.jpg) |
| scrollband | — | no: no texture or band engraving in the design | warn (unchanged) | 17.3028 | 12.66 | — | [hero](texture/img/scrollband_hero.jpg), [zoom](texture/img/scrollband_hero_zoom.jpg) |

### What the renders show (looked at, every changed design)

- **CB13**: the enamel channel reads as a crisp, even frame round the table (hero zoom). A real improvement.
- **CB07**: the rigato on the rails is barely visible. 47 % of the cut is capped because Tripo built the rails thinner
  than 0.92 mm; the real Buccellati rails are solid.
- **CB22**: the scales are faint (half depth after the castability guard) on a thin snake body.
- **CB04**: the fur on the lions is subtle; the shank stays polished (run 3 striped it).
- **N8**: the hammering reads as rough facets rather than an even hammered field, and it also covers the jade
  terminals: the reading gives no region for "body only". Run 4's clean pass also bulged a terminal; the clean cap is
  now 0.10 mm (after #197's polish only fine noise is left; not yet re-benched). As a bracelet, N8 used the bangle chart, whose axis was
  misread on this ring-framed mesh: the inside moved (ID +0.004 mm).
- **CB18**: 99 % capped: at this scale the wire is thinner than 0.72 mm, so nothing was cut.
- **CB14**: the planned scroll failed its web check on this table and was refused (no change).

## 4. Verdict

**Not done to the founder's bar.** The layer is castable and safe: no castability regression on any design, the bore
exact, a closed solid every time. But the texture only reaches house level where the surface under it is real metal
of real thickness (CB13's table). On the Tripo forms the cut is capped by thin AI walls, or lands where the reading
cannot say it belongs.

None of the 12 designs can pass the gate through this PR: each one also fails a check owned by another block (§1).
What would close the gap, in order:
1. Hook the layer into the job (the one line in the PR) **after** #194's clean-CAD rebuild, so rails, bands and
   tables have their true gauge (CB07's rails, N8's body).
2. Region from the reading: the understanding step names where a texture goes ("scale chasing on the necks",
   "hammered body", "fur on the lions"); a part segmentation (engine/parts.py) would give those regions.
3. A photo-traced motif on curved bands (`surface_detail` does it on planar tables only): CB05's champlevé stripes,
   CB14's acanthus, scrollband's veining.
4. Non-ring job path (#208) for CB18, CB20, CB22, N8; for bangles, the chart's axis from that path's frame.

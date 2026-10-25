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
- **Raised when the wall is thin**: a texture the wall would cap on more than 30 % of its area (Tripo's thin rails,
  wires, snake bodies) is raised instead (the lands proud by the gauge depth, the lines at the old surface), so no
  wall gets thinner. Engraving is always cut.
- **Chased by hand**: fur, scales, hammering and bark on a sculpted figure, or over a field the reading cannot bound
  away from the stones, become spec-sheet notes for the chaser (techniques.yaml engraving.hand: post_cast). Cut or
  raised on the AI's sculpt they read as grain (run 6: CB04, CB22, N8).
- **The bore and its edge chamfers** (within 0.5 mm of the bore, not facing outwards) are never moved: the
  inscribed-circle ring size reads them (run 6: CB07's ID −0.007 mm, fixed: run 9 exact).
- **Guard in the hook** (`step_texture`): castability is re-measured; a texture that makes it worse is retried at half
  depth, then dropped (the input is kept, with the reason).
- Self-check: `engine/test_texture.py` (plain asserts, ~100 s).

## 3. Bench (workflow `texture` run 39601677714, engine `f76111f`, Ubicloud standard-8, 0 Tripo credits)

Each cached mesh → `analysis/finish/prep.prepare` (repair, ring frame, US 7) → `finish.apply` (#197) →
`texture.step_texture` planned from the design's recorded reading (nothing tuned per design) → castability, ring ID,
grams; Blender renders before | after (left | right) from the same views. Runs 1–8 (39565527647 … 39597764376) are
the history of the fixes above.

| Design | Layers from the reading | Applied | Castability before → after | Ring ID before → after (mm) | 18k g before → after | Renders |
|---|---|---|---|---|---|---|
| CB02 | — | no: no texture or band engraving in the design | fail (unchanged) | 17.304 | 13.26 | [hero](texture/img/CB02_hero.jpg), [zoom](texture/img/CB02_hero_zoom.jpg) |
| CB03 | — | no: no texture or band engraving in the design | warn (unchanged) | 17.3305 | 15.29 | [hero](texture/img/CB03_hero.jpg), [zoom](texture/img/CB03_hero_zoom.jpg) |
| CB04 | hand_fur, satin | notes only (spec sheet) | warn (unchanged) | — | 8.34 | [hero](texture/img/CB04_hero.jpg), [zoom](texture/img/CB04_hero_zoom.jpg) |
| CB05 | — | no: no texture or band engraving in the design | warn (unchanged) | 16.1104 | 96.58 | [hero](texture/img/CB05_hero.jpg), [zoom](texture/img/CB05_hero_zoom.jpg) |
| CB07 | satin, rigato (raised) | geometry | warn → warn | 17.3219 → 17.3219 | 10.87 → 11.09 | [hero](texture/img/CB07_hero.jpg), [zoom](texture/img/CB07_hero_zoom.jpg) |
| CB13 | groove | geometry | warn → warn | 17.3179 → 17.3175 | 19.27 → 19.2 | [hero](texture/img/CB13_hero.jpg), [zoom](texture/img/CB13_hero_zoom.jpg) |
| CB14 | — | no: signet: the engraving is photo-traced (surface_detail), not planned here | warn (unchanged) | 17.2917 | 52.05 | [hero](texture/img/CB14_hero.jpg), [zoom](texture/img/CB14_hero_zoom.jpg) |
| CB18 | satin, rigato (raised) | no: input (castability pass → warn, failing []: the texture made the casting worse) | pass (unchanged) | — | 0.63 | [hero](texture/img/CB18_hero.jpg), [zoom](texture/img/CB18_hero_zoom.jpg) |
| CB20 | — | no: no texture or band engraving in the design | warn (unchanged) | 17.3174 | 3.53 | [hero](texture/img/CB20_hero.jpg), [zoom](texture/img/CB20_hero_zoom.jpg) |
| CB22 | hand_scale, satin | notes only (spec sheet) | warn (unchanged) | 17.3081 | 2.33 | [hero](texture/img/CB22_hero.jpg), [zoom](texture/img/CB22_hero_zoom.jpg) |
| N8 | hand_hammered | notes only (spec sheet) | warn (unchanged) | 17.3021 | 15.08 | [hero](texture/img/N8_hero.jpg), [zoom](texture/img/N8_hero_zoom.jpg) |
| scrollband | — | no: no texture or band engraving in the design | warn (unchanged) | 17.3028 | 12.66 | [hero](texture/img/scrollband_hero.jpg), [zoom](texture/img/scrollband_hero_zoom.jpg) |

### What the renders show (looked at)

- **CB07** (raised rigato on both rails): the rails now read as a crisp, even milled edge all round the band, in every
  view (hero, three-quarter). The ring ID is exact; +0.22 g; castability unchanged (WARN, nothing failing).
- **CB13** (enamel channel 0.4 × 0.4 round the table): a crisp, even frame in the hero view; the front view does not
  see the table.
- **CB04, CB22, N8**: no geometry; the spec sheet carries the hand-chasing notes (fur, scales, hammering). In runs
  3–6 the cut or raised versions read as grain on the AI sculpt, worse than the polished input.
- **CB18**: the raised rigato on the 0.9 mm wire made castability PASS → WARN, so the guard kept the input.
- **CB14**: the scroll for the signet failed its web check on this table and was refused; the AI's own panel stays.
- **CB02, CB03, CB05, CB20, scrollband**: their readings ask for no texture or band engraving the engine regenerates
  (pavé tiles, pyramid relief, champlevé from the photo, sculpted acanthus relief): unchanged.

## 4. Verdict

**Not done to the founder's bar; the PR stays a draft.** The layer is castable and safe on all 12 designs (castability
never worse, ring size exact, a closed solid every time) and is a clear improvement on CB07 and CB13. It is not house
level on the sculpted pieces, where a master chases the texture by hand, and none of the 12 designs can pass the gate
through this PR: each one also fails a check owned by another block (§1).

What would close the gap, in order:
1. Hook the layer into the job (the one line in the PR) after #194's clean-CAD rebuild, so rails, bands and tables
   have their true gauge.
2. Regions from the reading ("scales on the necks", "hammered body", "fur on the lions") through a part segmentation
   (engine/parts.py), so a texture can be cut on a rebuilt figure instead of becoming a note.
3. A photo-traced motif on curved bands (`surface_detail` does it on planar tables only): CB05's champlevé stripes,
   CB14's acanthus, scrollband's veining.
4. The non-ring job path (#208) for CB18, CB20, CB22, N8.

## 5. In the job (21 Oct, builder-c): gap 1 closed

`job.step_texture` now runs after the ring or non-ring geometry (shank, seats, gallery, region rebuilds) and before
`lighten`. It runs `texture.step_texture` with its castability guard. The metal within the girdle radius +
`job.SEAT_GUARD_MM` (0.8 mm) of every placed stone is protected. That zone is a function of position, so it stays exact
on the texture's refined mesh. The weight smoothing fades the texture at most 0.2 mm into the zone, so the metal
within 0.6 mm of the girdle is never cut (`engine/test_job_texture.py`).

**Bug found on the job path.** On CB07, the job input (after seats and gallery) carries one float32 pinch: an edge on
4 faces. manifold3d accepts the solid, but the hook required trimesh's `is_watertight`, so the job dropped the rails
the bench had cut. `texture.keeps_solid` now accepts a valid solid that opens no new broken edge.

Local job inputs: each design's gate job, run up to the texture step (recorded readings, 0 Tripo credits). The rows
below come from `job.step_texture` on those inputs.

| Design | Layers | Result | Castability | Volume |
|---|---|---|---|---|
| CB07 | rigato on the rails (1 stone guarded) + satin note | kept (was dropped: the pinch) | WARN → WARN | 491.0 → 504.7 mm³ (raised, +0.21 g at 18k) |
| CB13 | signet: enamel channel round the table | kept | WARN → WARN | 1109.1 → 1104.1 mm³ |
| CB14 | signet table detail | kept | WARN → WARN | 2256.1 → 2256.0 mm³ |
| scrollband | none in the reading | unchanged | — | — |

CB07's full local gate job, on the head before the pinch fix (texture kept the input), was **delivered** on attempt 1:
outcome pass, 2858 s on 4 cores. Partial gate run 14 (`only: CB07 CB13 CB14 scrollband CB18 CB22`) checks the full
job with the texture on Namespace.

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

(see the module docstring) — procedural displacement on the clean surface, seamless round a band, cut capped by the
wall, bore never touched; grooves, channels and running scrolls; signet channel + scroll via `surface_detail`;
satin / brushed / sandblast as finishes (notes + finish map), never geometry.

## 3. Bench results

_(filled from the workflow run below)_

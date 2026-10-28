# Designer vs ours: the training STLs over 100 MB

The founder asked: *"From the training folder with my designer STLs, have you checked the quality compared to what we
do? Focus on the ones above 100 MB."*

**Short answer: no, we are not close.** On the two big rings our engine's output is far worse. It is not a matter
of finish. The engine **cannot build these designs at all**. What it delivers instead is a plain band with one outline
wire on posts: about 1/8 to 1/3 of the designer's surface, none of the filigree, granulation, petals or lattice, and
heavier than the sunflower original. The facets on our surfaces are cleaner, so our numbers win on every
smoothness metric. They win because there is almost nothing there to tessellate. Our own quality gate passes our
output on every check. **That gate does not measure design content, so a "pass" from it says nothing about whether
we match a designer.**

This is evaluation only: no engine rule, floor or calibration was changed. 0 Tripo / Replicate credits were spent,
no workflow was dispatched, and no blind-holdout file was opened.

## Which files

| file in the release | size | what it is | photo in the training set? | our counterpart |
|---|---|---|---|---|
| `training_designer_stl.zip` → **011.stl** | 113.8 MB | 10-petal filigree flower cocktail ring, 41 mm across | no | hand-written intent → full CAD job |
| `training_originals.zip` → **1.stl** | 118.9 MB | sunflower filigree ring: granulated dome, rope-wire petals, lattice shank | yes, `f1.jpg` (analysis/pairs/sunflower.md) | full CAD job on `f1.jpg` (see below) |
| `training_originals.zip` → **rings-high-quality-…-pws102.zip** | 137 MB | a pack: `1.stl` + `2.obj` (325 MB) | — | **`1.stl` in the pack is byte-identical to `originals/1.stl`** (md5 `9fc7bb12…`), so it is the same sunflower. `2.obj` is the same mesh as OBJ (analysis/units/report.md). Not counted twice. |
| `training_originals.zip` → **3alola-earning1.zip** | 106 MB | crossed-rod (hyperboloid) pendant, `.stl` + `.3mf` + a "without" variant; STL 49.8 MB, in cm (×10) | yes, `present.png` (analysis/pairs/crossrod.md) | **none**: see below |

So there are **three distinct designs** over 100 MB. Two have a counterpart from us; one has none.

### How "ours" was produced, and why it is not a straight photo run

1. **Sunflower (1.stl).** I ran `engine.job.run_job(f1.jpg, {'id_mm': 18.93}, cad=True, spec_key='sunflower', render=False)`,
   with the default `session` judge and a Tripo hook that only accepts cache hits (`scripts/run_ours.py`).
   - **Tripo cache miss** (key `7ffaafb7…`): the sketch was never generated, so a real run would cost 40 credits.
     Stopped there under the 0-credit rule.
   - Then I tried the engine's own intent from the recorded reading, with no sketch (`tools/design_intent_run.py --key sunflower`).
     The job fails at `cad_build`: **`PlanGap: a figurative head needs the reference sketch`**. With or without a sketch,
     the CAD path has no builder for a filigree sunflower head. With a sketch, it would hand the head to `cad.sculpt`
     (a smoothed Tripo blob), not build filigree.
   - So I hand-wrote the closest design that the job's CAD builders can make (`intents/sunflower_hand.intent.json`).
     It keeps the engine's own shank (`shank.wire_bundle` 3.6 × 1.4) and its `ornament.rope`, and replaces the
     figurative head with `head.none_openwork`: a 12-lobed outline at the designer's head size (20.4 × 15.2 mm,
     7.75 mm above the finger). The job then ran end to end (`json/job_sunflower.json`).
   - A first try with 24 lobes (`json/job_sunflower_24lobe.json`) shrank to a 13.8 mm oval. The builder opens the
     outline by 1.3 mm (`MOTIF_OPEN_MM`), which deletes narrow petals. That is another limit of the builder.
2. **011.** There is no photo, so there is a hand-written intent (`intents/011_hand.intent.json`): a plain 3.34 × 1.40
   band, the designer's sizing-plate section, ID 20.0, plus `head.none_openwork` with a 10-lobed outline 40.8 mm across,
   12 mm above the finger, 0.5 mm wire. The job ran with `judge=None`, because there is no photo to compare with.
   The photo slot carried `f1.jpg` and the sunflower reading only as placeholders for the gate and recommend steps.
3. **3alola / crossrod.** The Tripo cache missed (`a70ad9a7…`). Pendants have **no CAD path**
   (`cad.intent.design_intent` covers rings only), and the non-ring mesh path needs a fresh Tripo sketch.
   **At 0 credits our engine produces nothing for this piece.** The designer side is measured below for the record.

`head.none_openwork` is the only head in `cad.plan` that builds metal openwork without stones. The library holds
richer pieces (`ornaments.filigree_panel`, `lattice_panel`, `flower`, `granules`), but **no job path builds a ring
head from them**. A hand-written intent therefore cannot reach them either.

## Method (identical calls on both sides)

`scripts/measure.py` runs the same calls on the designer STL and on our job's exported STL:

- topology: trimesh after a vertex merge (watertight, boundary and non-manifold edges, degenerate faces, edge-length
  p5 / p50 / p95 / max);
- `engine/detail_metrics.measure`, plus `printer_ready`, `floor_check` and, for ours, `not_worse` against the designer's numbers;
- `engine/castability.analyse(kind='ring'|'pendant', karat=18)`: verdict per check, bodies, local-thickness field
  (the **gauge** row uses its area-weighted p10 / p50 / p90), weight;
- `engine/cad/quality.gate(..., checks=('gauges','surface'))`, the track-G gate's finish and gauge checks.
  Our job also ran the full six-check gate itself (`json/job_*.json`, step `quality`).

For ID and bottom band section, I used 360-ray sections (A1's method). They are exact on our solid bands but
unreliable on the designer's open cages, because the y = 0 plane falls between the rails. For the designer rings I
quote castability's bore measurement and the earlier hand measurements (A1 notes, pairs/sunflower.md) instead.

For renders, `scripts/render_pair.py` uses the repo renderer (`engine/render.py`, Blender 5.1 bpy, CPU,
`preview` 48 samples, 18k yellow, metal only). Both meshes are posed with **one shared transform** and framed from
the **union** of their hulls, so every view has an identical camera and scale. Views are 1024 px. The 100 % crops
come from a 3000 px hero: each crop is the busiest 600 px window (edge energy) in one render, beside the same
window in the other render.

## 011: filigree flower cocktail ring (113.8 MB)

| | designer 011.stl | ours (hand intent, full CAD job) | verdict |
|---|---|---|---|
| file / triangles | 113.8 MB / 2,276,534 | 58.5 MB / 1,169,584 | ours half the size, but see the surface area row |
| metal surface area | **9,914 mm²** | **1,164 mm²** (12 %) | **ours carries ~1/8 of the design** |
| gauge, local thickness p10 / p50 / p90 (area-weighted) | **0.244 / 0.247 / 0.495 mm** (0.25 wire + 0.4–0.6 rails) | 0.499 / 1.407 / 1.423 mm | ours has no fine wire at all: 0.5 mm wire and a solid band |
| smallest feature (castability p1 / min) | 0.241 / 0.013 mm (4 thin tips) | 0.498 / 0.15 mm | ours is safer to cast; the designer ships 0.25 mm wire |
| facet turn p95 (surface) / chord p95 | 35.0° / 19.3 µm | 7.7° / 1.2 µm | ours smoother per facet |
| edge length p50 / p95 / max | 0.096 / 0.674 / 3.56 mm | 0.042 / 0.249 / 0.59 mm | ours denser and more even |
| detail edge p95 / resolvable feature | 0.262 / 0.79 mm | 0.043 / 0.13 mm | ours, on a far simpler shape |
| surface noise (finish) | 11.7 µm | 0.33 µm | ours |
| printer_ready (detail_metrics) | fail (chord, detail edge, turn) | fail (turn 7.7° > 5°) | both fail; the designer worse |
| watertight / bodies | no (20 non-manifold edges) / 1 body | **no (24 non-manifold edges, 677 degenerate faces in the exported STL)** / 1 body | neither is clean as a raw STL; ours should be, as an exact CAD solid |
| stones, seats, beads | none modelled | none | n/a |
| weight 18k yellow | **13.81 g** | **6.66 g** (job: 6.30 g) | ours is half the gold for a fraction of the piece |
| inner Ø | 20.0–20.1 mm (A1; castability bore 17.8, unreliable on the cage) | 20.00 mm | same (the intent copies it) |
| bottom band section | 3.34 × 1.40 sizing plate (A1), the rest an open cage | 3.34 × 1.40 solid all round | the plate copied; no cage, no rails |
| castability | WARN: 128 thin patches, 8 feeders, sub-0.20 mm print features | WARN: 10 feeders, 34 thick-to-thin steps | both castable with warnings |
| quality gate (gauges + surface) / job's full gate | pass | pass on all six checks | **the gate cannot tell these apart** |

![011 hero](img/011_hero_sbs.jpg)
![011 front](img/011_front_sbs.jpg)
![011 top](img/011_top_sbs.jpg)

100 % crops (3000 px hero, same camera):
![011 designer busiest](img/011_crop100_designer_busiest.jpg)
![011 ours busiest](img/011_crop100_ours_busiest.jpg)

**Verdict 011.** As a piece of jewellery, ours is not comparable. The designer built ten cupped petals, each an open
star-lattice of 0.25 mm wire inside 0.4–0.6 mm rails, a lattice hemisphere at the centre, and a caged shank with a
solid sizing plate. Ours is a flat band with one 0.5 mm wire outline floating 12 mm above it. That outline sits on
four ~20 mm diagonal posts, which `build_motif` puts at the outline points nearest y = 0, i.e. the outer petal tips.
No customer would recognise it as this design. Our better smoothness numbers are real but meaningless here.

## Sunflower: 1.stl (118.9 MB; also the 137 MB pack)

| | designer 1.stl | ours (f1.jpg + recorded reading; hand head, engine shank + rope) | verdict |
|---|---|---|---|
| file / triangles | 118.9 MB / 2,378,586 | 60.1 MB / 1,202,224 | |
| metal surface area | **2,968 mm²** | **973 mm²** (33 %) | ours carries ~1/3 of the surface, almost none of it detail |
| gauge p10 / p50 / p90 | **0.227 / 0.349 / 0.492 mm** | 0.620 / 1.409 / 1.463 mm | ours 3–4× coarser: no fine wire, no granules |
| smallest feature (p1 / min) | 0.153 / 0.003 mm (webs to 0.156–0.158) | 0.618 / 0.471 mm | ours far safer; the designer is below our 0.18 floor in places |
| facet turn p95 (surface) / chord p95 | 25.7° / 4.0 µm | 4.7° / 1.1 µm | ours smoother per facet |
| edge length p50 / p95 / max | 0.045 / 0.219 / 1.58 mm | 0.046 / 0.248 / 0.56 mm | about equal |
| detail edge p95 / resolvable feature | 0.090 / 0.27 mm | 0.049 / 0.15 mm | ours |
| surface noise (finish) | 19.3 µm | 0.28 µm | ours |
| printer_ready | fail (turn 25.7°) | pass | ours |
| watertight / bodies | no (705 non-manifold edges) / 1 | yes / 1 | ours |
| stones, seats, beads | none; granules Ø ≈ 0.6 mm are metal, by the hundred | none; no granules | the designer's granulation is entirely missing |
| weight 18k yellow | **4.21 g** | **6.22 g** (+48 %) | **ours is heavier for a third of the piece**: a solid 3.6 × 1.4 band where the designer has an open cage |
| inner Ø | 18.93 mm (pairs; castability bore 18.78) | 18.93 mm (castability 18.77) | same |
| bottom band section | 3.05 × 1.06 (pairs), open cage, edge rails only | 3.6 × 1.4 solid | ours bulkier |
| castability | WARN: webs 0.156–0.158 mm, 48 thin tips, 106 thick-to-thin steps | WARN: 5 feeders; 457 debris triangles dropped | ours cleaner to cast |
| quality gate / job's full gate | pass | pass on all six | **gate blind to the difference** |

![sunflower hero](img/sun_hero_sbs.jpg)
![sunflower front](img/sun_front_sbs.jpg)
![sunflower top](img/sun_top_sbs.jpg)

100 % crops:
![sun designer busiest](img/sun_crop100_designer_busiest.jpg)
![sun ours busiest](img/sun_crop100_ours_busiest.jpg)

**Verdict sunflower.** Worse on everything a customer sees. The designer's ring has a granulated dome of hundreds of
Ø 0.6 mm granules, two rings of rope-wire petals, granule-filled leaves, rosettes, a looped gallery and a lattice
shank. Ours has none of these. It is a plain band, a rope, and an empty wire outline on posts. The one ornament
we do build, the rope, **is visibly defective at 100 %**: lumpy strands with dark self-intersection pockets
(`img/sun_crop100_ours_busiest.jpg`). The finish metrics did not catch it (turn p95 4.7°, gate pass). Where we
are better: watertight, printer_ready, no sub-0.18 mm webs, and far less polish noise. Those are real advantages
of exact CAD, but only for the geometry we can build.

## 3alola-earning1: crossed-rod pendant (106 MB zip)

| | designer 3alola-earning1.stl (×10, cm → mm) | ours |
|---|---|---|
| file / triangles | 49.8 MB / 995,980 (zip also holds a 3MF and a "without" variant) | **none produced**: Tripo cache miss; no CAD path for pendants |
| surface area | 3,097 mm² | – |
| gauge p10 / p50 / p90 | 1.53 / 1.82 / 2.01 mm (Ø 2.0 rods) | – |
| smallest feature p1 | 0.48 mm | – |
| turn p95 (surface) / chord p95 / noise | 0.0° / 0.06 µm / 0.06 µm | – |
| printer_ready / watertight / bodies | pass / yes / 1 | – |
| weight 18k yellow | 21.32 g | – |
| castability / gate | WARN (59 thick-to-thin steps) / pass | – |

![3alola hero](img/3alola_hero.jpg)

**Verdict 3alola.** We have nothing to show. This is the simplest of the three designs: 15 straight Ø 2 mm rods in a
ruled hyperboloid, plus a bail. A CAD builder would reproduce it exactly with a few primitives. Today the engine
can only reach it through a 40-credit Tripo sketch and the mesh path. The designer file is also an example of what
clean geometry looks like: zero facet turn on the rods and printer-ready.

## Plain-language summary for the founder

- **Where we are as good or better:** per-facet smoothness (turn, chord, polish noise), watertightness on the
  sunflower, printer readiness, and minimum wall (≥ 0.5 mm against the designer's 0.15–0.25 mm, so it is safer to cast).
  Ring size and the bottom band section come out exact because we copy them.
- **Where we are worse, and by how much:**
  - **Design content.** We deliver 12 % (011) and 33 % (sunflower) of the designer's surface. None of the
    signature elements are built: 0.25 mm filigree wire, star lattices, granulation, cupped petals, rope petals,
    looped galleries, caged shanks.
  - **Gauge.** Our median wall is 1.41 mm against 0.25–0.35 mm, 4–6× heavier-looking metal. The weight does not
    follow the look: 011 comes out at half the designer's gold, and the sunflower at +48 %.
  - **Build quality of the little we add.** The rope ornament has visible defects at 100 %. On 011 the head is
    an outline on long diagonal stilts. The 011 export is not a clean manifold (24 non-manifold edges, 677
    degenerate faces) even though the job reports a solid.
  - **Coverage.** Sunflower: the CAD path refuses without a Tripo sketch (`PlanGap`), and even with one it would
    sculpt, not build filigree. Crossrod pendant: no CAD path at all.
- **The quality gate passes all of this.** It checks finish, gauges, stones, edges and provenance; it never checks
  whether the design was built. Any claim of "passes the quality gate" must not be read as "matches designer
  quality". Fidelity to the design is only graded by the photo-vs-CAD judge. That judge was a stub here
  (`compare_0: PENDING`) for the sunflower and not run for 011.
- **On these three files the honest gap is the builder library, not the finish.** To get close, the job path needs
  filigree / lattice / granule / petal builders wired into `cad.plan` (several exist in `cad.ornaments` but no
  intent routes to them), plus a pendant CAD path.

## Files

- `json/d_*.json`: designer measurements; `json/o_*.json`: ours (`not_worse_than_designer` inside);
  `json/job_*.json`: our job reports (j011, sunflower, the 24-lobe first try, the crossrod attempt that stopped at the cache miss).
- `intents/`: the engine-designed sunflower intent (the one that hits PlanGap) and the two hand-written intents.
- `scripts/`: `run_ours.py` (cache-only Tripo hook), `hand_intents.py`, `measure.py`, `render_pair.py` (shared pose and
  camera), `assemble.py` (side-by-sides and crops).
- `img/`: side-by-sides at 800 px per side and 600 px crops at 100 %.

Reproduce (the data comes from release `training-data-v1`; the scripts expect it unpacked in a scratch folder):
`python -I scripts/measure.py <stl> out.json --kind ring [--designer d.json]`, then
`python -I scripts/render_pair.py OUT --mesh A --shift x,y,z --mesh B --shift 0,0,0 --names designer,ours`.
Designer shifts used: 011 (0, 0, 7.85) to put the ring centre at the origin; 1.stl (0, 0, 0.02).

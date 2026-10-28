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

## Priority pieces under 100 MB (added at the founder's request): KOCANLi, TAKIM 6 R, 91

All three are in `training_designer_stl.zip`, and none has a training photo (they are not in analysis/pairs or
the recorded readings). **No job path can build any of them in CAD**: `cad.intent` covers rings only, the ring
`cad.plan` has no dome or relief head, and `bracelet.py` builds only stone line links, station bars and bangles.
So for each piece "ours" is a **hand assembly from the engine library**, i.e. the best case:
`scripts/build_kocanli.py`, `build_takim.py` and `build_91.py`, with reports in `json/build_*.json`. The
measurements and renders are the same as above. Where I copied a designer number into ours (gauges, ladder pitch,
ring size), the match is not to the engine's credit, and the tables say so.

### 1 KOCANLi: filigree leaf drop (9.6 MB)

Ours: `cad.ornaments.lattice_panel(pattern='hex', cell 2.0, wire 0.30, frame 0.65)` on a leaf outline, a 0.65
midrib with 5 veins a side, a 1.70 frame arc with 6 bars, and `pendant.make_pendant(bail='drop_eye')`.

| | designer | ours (library) | verdict |
|---|---|---|---|
| file / triangles | 9.6 MB / 192,000 | 145 MB / 2,905,480 | ours 15× the file |
| surface area | 1,350 mm² | 878 mm² (65 %) | |
| gauge p10 / p50 / p90 | 0.297 / 0.641 / 1.675 | 0.300 / 0.650 / 1.696 | the same, because I gave ours the designer's gauges |
| smallest feature | 0.293 mm | 0.300 mm | same |
| size | 24.4 × 45.4 × 8.1 (leaf bows 8 mm) | 21.4 × 41.2 × 1.7 (**flat**) | the library cannot bend a pendant |
| turn p95 / chord p95 | 33.9° / 20.4 µm | 7.0° / 0.28 µm | ours smoother per facet |
| printer_ready | fail (chord, edge, turn) | fail (turn) | |
| watertight / bodies | yes / 1 | yes / 1 | |
| weight 18k | 4.12 g | 2.75 g | |
| castability | WARN (6 feeders) | WARN (3 feeders, 1 thin tip, 1 thin-prong clearance) | |
| quality gate | pass | pass | |

![koc front](img/koc_front_sbs.jpg)
![koc crop](img/koc_crop100_designer_busiest.jpg)

**Verdict.** **Our engine cannot make an organic, irregular lattice.** The library has only regular patterns: hex,
diamond, grid, flower-of-life, scales, hatch and C-scroll filigree. The designer's lattice is a flowing vein
network: curved, tapering veins with cells of varying size, on a curved, asymmetric paisley leaf. Ours is a
regular honeycomb on a flat, symmetric leaf.

At 100 % our lattice also has build defects: broken hex cells, dangling stubs, and chains of solder beads where the
clipped wires overlap near the veins. The gauges, the bail and the overall layout are fine.

### TAKIM 6 R: oval filigree dome ring (15.7 MB; TAKIM 6.stl, 77 MB, is its set-mate cuff)

Ours (best case, on a clean CAD dome with no Tripo):
- the `cad.plan` shank, 4.0 × 1.25 → 5.7 × 1.46, ID 18.84 (designer numbers);
- an oval bombé plate 24 × 31 mm with a 0.6 mm skin;
- `engine/lattice.lattice('flower_of_life', infill 0.28, openwork)`, the mesh path's regeneration step;
- `cad.ornaments.flower`, 10 petals;
- `texture` 'hammered' on the outer region.

| | designer | ours (library on a clean dome) | verdict |
|---|---|---|---|
| file / triangles | 15.7 MB / 314,884 | 151 MB / 3,027,704 | |
| surface area | 2,908 mm² | 2,567 mm² | close |
| gauge p10 / p50 / p90 | 0.252 / 0.282 / 0.476 | 0.283 / 1.143 / 1.604 | ours 4× thicker at the median |
| smallest feature p1 / min | 0.239 / 0.077 | 0.157 / 0.004 | ours worse |
| turn p95 / chord p95 | 36.0° / 30.6 µm | 26.7° / 4.9 µm | both rough; both fail printer_ready |
| watertight / bodies | yes / 1 | **no: 2,070 non-manifold edges, 3,316 degenerate faces / 3 bodies** | **ours broken** |
| weight 18k | 4.76 g | **10.33 g (2.2×)** | |
| inner Ø / bottom band | 18.84 (A2; castability 18.31, openwork) / 3.98 × 1.25 | 18.84 / 4.22 × 1.42 | copied |
| castability | WARN (306 thin patches above the fail floor, 3 feeders) | **FAIL: 37 hot-spot feeders (more than any proven file), 4,326 thick-to-thin steps** | |
| quality gate | pass | **escalate** (gauges / flow) | the gate catches this one |

![tak top](img/tak_top_sbs.jpg)
![tak front](img/tak_front_sbs.jpg)
![tak crop](img/tak_crop100_ours_busiest.jpg)

**Verdict.** This is the closest look of any piece. From the top it reads as the right idea: a flower-of-life oval
dome with a centre flower. Elsewhere it falls short:
- The designer's head is a deep 3D saddle whose lattice flanks run down into the shank. Ours is a flat lid on a
  plain band.
- The designer's centre flower is ~15 mm of ribbed openwork petals. Ours is a small solid one.
- At 100 % our lattice wires are lumpy and pitted: the hammered layer's "outer" region took the dome wires too. The
  designer's strips are crisp, flat and bright-cut.
- Ours is uncastable, non-manifold, three bodies, and twice the gold.

The flower-of-life lattice exists only in the mesh path's region regeneration, not in the CAD ring path. There is
also no builder for an openwork 3D petal flower or for a saddle head flowing into the shank.

*Note on the brief:* I find no "pebbled" texture on the designer's ring. The sides under the plate are flower-of-life
lattice flanks, and the shank is plain.

### 91: flat bracelet strip (10 MB)

What it is: a chunky curb (Cuban) chain of hollow interlocking links (0.25 mm wall, 6.0 mm pitch), inside a
Ø 2.0 rail ladder with Ø 1.4 rungs (probably a casting-runner frame, A2), plus a small box clasp with tongue.

Ours:
- I **copied** the designer's rail ladder;
- a 3-strand `cad.ornaments.rope` (0.8 strand, the library maximum) in place of the links;
- `findings.box_clasp` sized for the 17.5 mm width.

| | designer | ours (library) | verdict |
|---|---|---|---|
| file / triangles | 10.0 MB / 200,004 | 222 MB / 4,449,344 | |
| surface area | 13,222 mm² | 8,522 mm² (64 %) | |
| gauge p10 / p50 / p90 | 0.267 / 0.534 / 1.973 | 0.655 / 1.399 / 2.000 | the designer's links are hollow, ours solid |
| length | 197.6 mm | 238.5 mm | the engine's box clasp is 27.8 × 15.8 × 4.7, against the designer's ~17 mm |
| turn p95 / chord p95 | 28.7° / 56.3 µm | 0° / 0.85 µm | ours |
| watertight | no (150 non-manifold edges, 183 mm slivers) | yes | ours |
| printer_ready | fail | pass | ours |
| weight 18k | 55.2 g | 53.6 g | similar |
| castability / gate | WARN / pass | WARN / pass | |

![91 hero](img/91_hero_stack.jpg)
![91 middle](img/91_crop100_middle.jpg)
![91 clasp](img/91_crop100_designer_clasp_end.jpg)

**Verdict.** It is not the same bracelet. The designer's piece is a bold curb chain; ours is an empty ladder with a
thread-thin rope and two plain slabs as the clasp. The engine can make a box clasp (oversized and plain) and straight
rails. It **cannot make curb, woven or hollow interlocking links**: there is no builder, and the rope tops out at a
0.8 mm strand.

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
- **The three priority pieces under 100 MB** (KOCANLi, TAKIM 6 R, 91) need library hand assemblies, because no
  job path builds them. Even then the results fall short: a regular hex in place of organic veins, and a flat leaf;
  an uncastable, non-manifold dome ring at 2.2× the gold; and an empty ladder in place of a curb chain.
- **The quality gate passes all of this** (TAKIM excepted: it escalates on flow). It checks finish, gauges, stones, edges and provenance; it never checks
  whether the design was built. Any claim of "passes the quality gate" must not be read as "matches designer
  quality". Fidelity to the design is only graded by the photo-vs-CAD judge. That judge was a stub here
  (`compare_0: PENDING`) for the sunflower and not run for 011.
- **On these three files the honest gap is the builder library, not the finish.** To get close, the job path needs
  filigree / lattice / granule / petal builders wired into `cad.plan` (several exist in `cad.ornaments` but no
  intent routes to them), plus a pendant CAD path.

## Files

- `json/build_*.json`: the library builds of the priority pieces; `scripts/build_kocanli.py`, `build_takim.py`,
  `build_91.py` and `assemble_strip.py` make them and their images.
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

## After track M (sculptural filigree, `engine/cad/filigree.py`)

Both rings are now built by the engine from a **reading**, through `cad.intent.design_intent` → `cad.plan.build` →
`plan.to_mesh`. No hand constants are involved, no Tripo sketch is needed (0 credits), and no intent is written by
hand (`tools/track_m_build.py --key 011|sunflower`):
- the sunflower uses its recorded photo reading (`analysis/understanding/readings.json`);
- 011 has no photo, so it uses a reading written from the designer file's construction, the way the photo reader
  writes one (`analysis/track_m/readings.json`).

`cad.filigree.is_filigree` routes any ring read as filigree / granulation / lattice, with no centre stone and a
figurative or openwork head, to the new builder. `reading_params` picks the construction from what the reading says:
- **lattice petals:** "lattice / star" said of the petals, or a lattice flower without granulation;
- **granulated dome:** granulation with seed beads;
- **rope petals:** twisted_wire.rope;
- **granule leaves:** a leaf motif;
- **loop gallery:** "wire-loop";
- **caged shank:** "lattice shank" or "caged"; it always gets a solid sizing plate.

Counts come from the notes ("Ten ... petals"). Every length comes from the designer exemplar's proportions, scaled
by the finger; gauges stay fixed. The old `PlanGap: a figurative head needs the reference sketch` is gone for these
readings. A recorded figurative intent with filigree techniques is routed to the same builder (`cad.filigree.route`).

Same tools as above: `scripts/measure.py` on our exported STL, and `scripts/render_pair.py` with the same pose and
camera (designer shifts as above, ours at 0, 0, 0).

### 011 (after)

| | designer 011.stl | before (README above) | **after** (reading → intent → plan) | bar |
|---|---|---|---|---|
| construction | 10 star-lattice petals, lattice dome, caged shank, sizing plate | band + one outline wire on posts | 10 cupped, curled, twisted asanoha-lattice petals (0.25 wire, 0.55 rim rail, inner echo rail, midrib, 0.25 polished rim strip) + 5 inner lattice cones, a geodesic lattice dome R 3.4, a hub ring on 6 posts, a caged shank (oval rails 0.6 × 0.94, 0.25 cross-wire grid), a solid 3.34 × 1.40 sizing plate over 40° | |
| triangles / STL | 2,276,534 / 113.8 MB | 1,169,584 | 3,605,156 / 180 MB | |
| metal surface area | 9,914 mm² | 1,164 mm² (12 %) | **8,729 mm² (88 %)** | M1 ≥ 85 %: **pass** |
| gauge p10 / p50 / p90 | 0.244 / **0.247** / 0.495 | 0.499 / 1.407 / 1.423 | 0.245 / **0.263** / 0.547 | M2 within 15 %: **pass** (+6.5 %) |
| weight 18k yellow | **13.81 g** | 6.66 g | **14.19 g** | M3 within 15 %: **pass** (+2.8 %) |
| bodies / castability / gate (gauges + surface) | 1 / WARN / pass | 1 / WARN / pass | **1 / WARN / pass** (thin 0.25 wire patches, 2 feeders, sub-0.20 print features: the designer's own warnings) | M4: **pass** |
| watertight | no (20 non-manifold edges) | no (24) | the build is one watertight manifold3d solid (plan.to_mesh). The float32 STL, re-welded by trimesh, shows 155 non-manifold edges where wires touch within a micron | M4: pass (job check) |
| chord p95 / turn p95 (surface) / detail edge p95 | 19.25 µm / 35.0° / 0.262 mm | 1.2 µm / 7.7° / 0.043 | **17.9 µm / 34.8° / 0.211 mm**; `not_worse_than_designer`: pass | M6: **pass** (narrow on turn) |
| surface noise (finish) | 11.7 µm | 0.33 µm | 5.4 µm | better |
| extents | 41.4 × 42.0 × 33.9 | | 40.8 × 40.6 × 34.9 | |

![011 hero after](img/after_011_hero_sbs.jpg)
![011 front after](img/after_011_front_sbs.jpg)
![011 top after](img/after_011_top_sbs.jpg)

100 % crops (3000 px hero, same camera):
![011 designer busiest after](img/after_011_crop100_designer_busiest.jpg)
![011 ours busiest after](img/after_011_crop100_ours_busiest.jpg)

**Written comparison, 011 (M5).** There is no photo, so the judge here is a careful side-by-side reading of the two
renders (self-judged, so per R2 it is `unverified-self`; it still needs an independent judge).
- **Same:**
  - ten overlapping, cupped petals in a pinwheel swirl, each an open star (asanoha) lattice of fine round wire in a
    heavier rim rail, with polished solid strips along the rims;
  - a lattice dome at the centre;
  - a caged shank of fine cross wires between side rails;
  - a plain sizing plate at the bottom;
  - the same footprint (41 mm) and height.
- **Different:**
  - the designer's petals roll into narrower funnels; ours open wider and read as cups;
  - the designer's star cells are about 2.2 mm, ours 1.55 mm (finer, to reach the surface area with the same petal
    count);
  - our five inner cones are not in the designer file (it fills the centre with the roots of the ten petals);
  - our dome is a geodesic triangle net where the designer's is a finer square-ish mesh.
- **Judgement:** the same design, built the same way. It is not yet a copy of the petal roll.

### Sunflower 1.stl (after)

| | designer 1.stl | before | **after** (f1.jpg's recorded reading → intent → plan) | bar |
|---|---|---|---|---|
| construction | granulated dome, crown of pointed petals, rope-wire loops, granule leaves, loop gallery, lattice shank | band + rope + outline on posts (and `PlanGap` from its own intent) | a granulated dome (≈ 250 Ø0.48 granules on a 0.25 shell, rope collar), 24 pointed wire petals with midribs in two staggered layers, 24 rope-wire loop petals, a mirrored pair of rope-edged granule leaves, a rope rim, a row of upright oval loops on each side down to the band (the wavy gallery), and a caged shank (oval edge rails, 2 rope wires, an outer 0.25 cross grid and an inner grid lifted 0.55 off the finger, 3.2 → 15.3 wide) with a solid 3.05 × 1.06 sizing plate | |
| triangles / STL | 2,378,586 / 118.9 MB | 1,202,224 | 2,370,056 / 118.5 MB | |
| metal surface area | 2,968 mm² | 973 mm² (33 %) | **2,910 mm² (98 %)** | M1: **pass** |
| gauge p10 / p50 / p90 | 0.227 / **0.349** / 0.492 | 0.620 / 1.409 / 1.463 | 0.246 / **0.324** / 0.472 | M2: **pass** (−7 %) |
| weight 18k yellow | **4.21 g** | 6.22 g | **4.59 g** | M3: **pass** (+9.0 %) |
| bodies / castability / gate | 1 / WARN / pass | 1 / WARN / pass | **1 / WARN / pass** (wire patches under the engine floor, 1 feeder) | M4: **pass** |
| chord p95 / turn p95 (surface) / detail edge p95 | 3.97 µm / 25.7° / 0.090 mm | 1.1 µm / 4.7° / 0.049 | **3.70 µm / 19.9° / 0.077 mm**; `not_worse_than_designer`: pass | M6: **pass** |
| surface noise (finish) | 19.3 µm | 0.28 µm | 5.7 µm | better |
| extents | 22.8 × 15.5 × 27.8 | | 25.0 × 17.1 × 28.3 | leaves 1 mm wider each side |

![sunflower hero after](img/after_sun_hero_sbs.jpg)
![sunflower front after](img/after_sun_front_sbs.jpg)
![sunflower top after](img/after_sun_top_sbs.jpg)

100 % crops:
![sun designer busiest after](img/after_sun_crop100_designer_busiest.jpg)
![sun ours busiest after](img/after_sun_crop100_ours_busiest.jpg)

**Sunflower M5 (the judge through the job): not run yet.** The founder paused the project (CHECKPOINT 28 Oct 14:45)
before this step. The job path is ready:
- `job.run_job(f1.jpg, {'id_mm': 18.93}, cad=True, spec_key='sunflower', judge='session')` skips the Tripo sketch
  for a filigree reading (`job._filigree`), builds from the reading and renders the compare sheet;
- the compare answers need the independent judge (R2), not this session.

What a reader can already see side by side:
- **The same:** a granulated dome in a crown of pointed petals, a ring of rope-wire loops, granulated leaves on the
  shoulders, an oval-loop gallery on the sides and a lattice shank widening to the head.
- **Missing:** the photo's small 8-petal rosettes (the reading does not mention them) and the granules on the rope
  petals.
- **Different:** our gallery loops are taller and straight where the photo's run along a wavy band.

### What changed in the engine

- `engine/cad/filigree.py` (new):
  - wires as tube meshes straight into manifold3d: thousands of bars in one batch union, about 10 s for 011's
    17.6 m of wire;
  - patterns: asanoha, grid, and any `lattice.PATTERNS` curve set, noded and clipped into rails, with collinear
    bars chained through nodes;
  - charts: petal, spherical cap, band;
  - builders: lattice sheet, granule field / dome, rope, wire / rope / granule petals, leaves, loop gallery,
    rosette, milgrain, caged shank with a sizing plate;
  - the reading → construction rules, `filigree_intent`, `build_from_intent` (with `connect`: loose pieces bridged)
    and `route`.
- `engine/cad/intent.py`: a filigree reading returns the filigree intent (head.filigree + shank.cage).
- `engine/cad/plan.py`: head.filigree builds through cad.filigree. A sketch-less figurative head read as filigree no
  longer hits PlanGap. `to_mesh` reads `asm.meta["max_edge_mm"]` (the same line as track J).
- `engine/job.py`: no Tripo sketch for a filigree reading (0 credits).
- Tests: `engine/cad/test_filigree.py` (25 s).

Not changed: no engine floor, rule or calibration; the quality gate and castability are untouched.

Open:
- the sunflower job + independent judge (M5);
- 011's petal roll (narrower funnels);
- the sunflower's rosettes and granulated rope petals;
- face counts are 1.6× the designer's on 011 (3.6 M vs 2.3 M): castability needs ≈ 13 GB on it, and two earlier
  builds were OOM-killed at 15 GB until the boolean slivers were collapsed (`SIMPLIFY_MM`).

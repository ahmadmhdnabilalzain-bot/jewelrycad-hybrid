# How professional jewelry CAD designers build pieces, as procedures our code can follow

Scope: Rhino with MatrixGold, RhinoGold, RhinoArtisan, Peacock and Grasshopper (JewelCAD Pro and 3Design are
covered only as far as public material allows). The professional workflow is translated into **ordered build
steps with parameters, defaults and sources**, each mapped to CadQuery, manifold3d, trimesh or rhino3dm.
Researched 2026-10-20.

| File | What it holds |
|---|---|
| [`recipes.yaml`](recipes.yaml) | Ordered build recipes per piece type: solitaire, halo, eternity band, pavé band, signet, cluster, tennis bracelet, pendant with bail, stud and drop earrings |
| [`tools.yaml`](tools.yaml) | Each pro tool/operation → its parameters, defaults and sources → our implementation (the tool→implementation map) |
| [`production.yaml`](production.yaml) | Resizing with a rigid head, casting prep (shrink, walls, union, export, orientation), 3DM delivery (layers, gem objects, naming) |
| [`sources.yaml`](sources.yaml) | Every source key used above: URL, kind, and whether it was read in full or from excerpts |
| [`check_recipes.py`](check_recipes.py) | Self-check: every source key resolves, every step's op exists, step order is a valid DAG, every value has a source and a basis, every named pair exists |
| [`probes/shank_sweep_probe.py`](probes/shank_sweep_probe.py) | Runnable proof that the shank mapping works: a CadQuery multisection sweep becomes a valid manifold3d solid |

**Every number has a `basis`:**
- `doc_default`: the vendor documents it as the tool's default
- `tutorial_example`: a value used in an official exercise, not a default
- `standard`: a casting house, Stuller or bench rule
- `measured`: from our designer STLs (`analysis/`)
- `engine`: our own choice where the sources are silent or disagree (§6)

**When `measured` and a pro `standard` disagree, the engine uses `measured`.** This follows the founder
decision that the designer files are production-proven floors. The pro value is kept under `pro:`.

---

## 1. The one pattern every pro tool follows

Every vendor teaches the same dependency order, whatever the piece type (MatrixGold Quick Start, MatrixGold
2019 Training Guide, RhinoGold 6 Training Guide):

```
size rail ─► gem (the root object) ─► setting built *around the gem*  ─► shank/body built *to the setting*
              (girdle frame)          (head/prongs/bezel/halo/pavé)        (profiles placed + swept)
                                         │
                                         └─► cutters generated *from each gem* ─► boolean: metal ∪ … − cutters
```

- **The gem is the root of the history graph.** RhinoGold states this directly: "the predominant object is the
  Gem… bezel, head, prongs, cutters… all know to which gem they belong". In MatrixGold, Head, Halo, Prong
  Placer and Gem Cutter all take a gem as input. **Our engine mirrors this:** every setting op takes a
  `GemSpec` and its frame (girdle centre, table normal); nothing is positioned in absolute space.
- **The shank is built last and goes to the setting**, not the other way round. MatrixGold Quick Start
  places the top profile "between the prongs", under the head's gallery.
- **Cutters come from the gems**, one per stone. All of them are subtracted in a single boolean at the end.
- **Settings are placed rigidly.** Patterns are flowed (`FlowAlongSrf`), but McNeel forum advice is to orient
  stones and prongs rigidly rather than flow them, or they deform.
- **Resizing is editing the root rail** (MatrixGold history), or scaling with a protected angle around the
  head (RhinoGold Scale Ring, RhinoArtisan Ring Resizer).

## 2. Build sequences per piece type (summary; full steps in `recipes.yaml`)

| Piece | Pro sequence (MatrixGold names) | Our ops, in order |
|---|---|---|
| Solitaire | Ring Rail → Gem on Ring Rail (Z ≈ 1.5) → Head (drag Overall Height to the rail) → Profile Placer top (mirrored) + bottom 0.5 (thinner) → Profile Sweep 1 → Boolean | `ring_rail, gem_on_rail, head_prong, gallery_rail, profile_place, shank_sweep, gem_cutter, boolean_union, check_geometry` |
| Halo | … Head → **Halo** on the centre gem (round/princess in 2019; cluster = a mode of Halo) → Prong Placer → Gem Cutter | `+ halo, gallery_rail (halo frame), prong_placer (single shared), gem_cutter` |
| Eternity | Ring Rail → band sweep → **Gems on Curve** on the girdle circle (Minimum Scaled) → Prong Placer (shared) → Gem Cutter. RhinoGold: one-shot Eternity Ring | `ring_rail, profile_place, shank_sweep, gem_on_curve (N = ⌊πD_girdle/(s+gap)⌋), prong_placer, gem_cutter` |
| Pavé band | band sweep → **Gem on Surface / Pavé Builder** (Offset Distance = half the spacing) → Prong Placer → Micro-prong / Gem Cutter. RhinoGold: Pave Automatic | `profile_place, shank_sweep, gem_on_surface, prong_placer, gem_cutter` |
| Signet | Advanced Signet Ring (auto/manual) or rail + profiles + loft to the table → Pull-Push recess → text/engraving | `profile_place, shank_sweep, signet_builder, flow_along_surface (face)` |
| Cluster | centre gem → Halo in cluster mode / gems on a dome → shared prongs → cutters → shank | `bezel (plate/cups), gem_on_surface (hex), prong_placer, gem_cutter, shank_sweep` |
| Tennis bracelet | model **one link** (gem + basket + hinge) → **Object on Curve** / linear array → box clasp from a link | `gem_object, head_prong (box link), hinge_link, gem_cutter, object_on_curve (N = round((L − clasp)/pitch))` |
| Pendant + bail | gem → Head/Bezel (+ gallery) → **Bail** (rail, internal W/H, top/bottom profiles, jump ring ID + wire) | `gem_object, head_prong, gallery_rail, gem_cutter, bail` |
| Stud earring | gem → Head/Bezel/Pearl Cup (**Add Post**) → mirror the pair | `head_prong, gallery_rail, ear_post (socket only, bought post), pair` |
| Drop earring | motif → settings → eye/loop → mirror the pair | `motif (AI or parametric), head_prong/bezel, gem_cutter, bail (eye), pair` |

## 3. Tool parameters and defaults (what the vendors actually publish)

**Honest finding: vendors document the parameter *names* but almost never their defaults.** In the MatrixGold
2019 Training Guide, every parameter of Head, Gem Cutter, Prong Placer and Halo is named, and none has a value.
The defaults we did find:

| Tool | Default | Source |
|---|---|---|
| RhinoArtisan Gems on Curve | gap **0.2**, Ø **1.5**, round | RA API docs |
| RhinoArtisan PaveApi.OnSurface | gem **1.3**, prong **0.8**, border **0.1**, variable size down to **0.9**, fill from border, cutters off | RA API docs |
| RhinoArtisan Eternity | gem **2.0**, band **2.25 × 1.5** | RA API docs |
| RhinoArtisan Cutter | girdle height **3 %**, drill **40 %** of the stone (reported, unverified) | RA docs excerpt |
| RhinoGold Pave Automatic (exercise) | gem 2.0, gap **0.10**, border 0.10, sizes 1.2–2.0, spacing range 0.10–1.0 | RG6 p.86–87 |
| MatrixGold Quick Start (exercise) | 6 mm round, Z offset **1.5**; top profile 2.4 high, bottom 1.7 ("taper") | MGQS |
| RhinoGold Shank | 3 profiles (top/middle/bottom); inside Solid / Comfort / Heavy Comfort | RG6 p.99 |
| Rhino document | mm, absolute tolerance 0.01 (help) / 0.001 (openNURBS) | McNeel |

Everything else in `tools.yaml` comes from manufacturing standards (Stuller, Cooksons, Materialise, Formlabs,
Morris & Watson) or bench craft (Ganoksin, JCK), or is measured from our designer files. Key parameters by
area:
- **Shank:** profiles at 0 (12 o'clock) / shoulders / 0.5 (6 o'clock); flat inside; taper factors w ×1–2.3, t ×1–1.6.
- **Head:**
  - prong Ø by stone-size band (0.37·s for melee … 1.0 for ≥ 7 mm); waisted.
  - height above girdle = max(0.6, 0.8 × crown height) (JCK).
  - gallery on the middle third of girdle→culet with 0.2–0.3 clearance under the pavilion (Ganoksin).
  - lower gallery 0.55 above the finger.
- **Pavé:** gap 0.05 (measured) to 0.10–0.25 (pro); beads Ø0.45–0.60 × 0.65–0.86 tall, 3–4 shared per stone; hole 0.40–0.50 × stone.
- **Cutters:**
  - girdle clearance 0 for pavé (the cup OD equals the stone; the setter opens it) and +0.02 for prong notches.
  - pavilion follows the stone (40.75° round); no tool uses a fixed 41–42°.
  - through-hole ≥ 0.4 mm.
- **Findings:**
  - bail per the MatrixGold Bail parameter set, with our measured V-bail and ring-bail numbers.
  - posts 0.76–0.90 × 9–11.1, bought and soldered after casting.
  - jump rings: wire 0.6–1.0, ID 1.0–2.1.

## 4. Resize with the head unchanged (`production.yaml#resize`)

Pros use one of three routes:
1. **MatrixGold:** change Finger Size on the root Ring Rail. History moves the gem and head up by ΔR and
   re-sweeps the profiles, without scaling the head.
2. **RhinoGold Scale Ring / RhinoArtisan Ring Resizer:** a protected angle around the head stays unscaled,
   and only the rest of the shank is scaled. Scale Ring can also output several sizes to layers or STL.
3. **Plain Scale:** for plain bands only, as in the Cooksons tutorial.

Our engine follows route 1 exactly:
1. ID from size.
2. Translate the head by +ΔR.
3. Rebuild the shank from the same profile table at the new radius.
4. Blend the last 8–10° into the head shoulders.
5. Verify the ID to ±0.05 by max inscribed circle, and head Hausdorff ≤ 0.01 (the PLAN Phase 1 exit test).

Full eternity rings re-run the stone count at each size, which is why RhinoGold offers "Multiple Sizes".

## 5. Casting prep and 3DM delivery (`production.yaml`)

- **Shrink compensation: ship at 1.00.** Reported factors range from ~1 % to 5 %, and many houses compensate
  themselves. We record the factor in the spec sheet and offer 1.02–1.05 only when a factory asks for it.
- **Walls:**
  - designer floors: structure 1.0, filigree 0.25, pavé plate 0.40, gaps 0.3.
  - pro numbers kept for reference: Cooksons/Materialise 0.8, Stuller prong/bezel 0.45, Formlabs 0.5.
  - warn when a feature is within the 0.1–0.2 finishing allowance of its floor.
- **Union:**
  - one closed shell per cast part; separate parts stay separate.
  - manifold3d `batch_boolean`; the level-set remesh is the ShrinkWrap-style fallback for dirty AI meshes.
- **Mesh export:** binary STL in mm, chord tolerance 0.005, ≤ 500k faces.
- **Orientation, supports and sprues:** the factory's job; we export in the canonical frame. Designer sprue
  rules are kept in CONVENTIONS §6.
- **3DM:**
  - mm, tolerance 0.001.
  - layers `Metal`, `Metal::Parametric`, `Gems::<cut>_<size>`, `Cutters`, `Findings_bought`, `Construction`.
  - one gem object per stone, named `gem_<cut>_<size>_<nnn>`, with UserText (cut, L/W/D, ct, material,
    setting, seat id, frame).
  - document metadata on a `design_info` point, because rhino3dm 8.35 has no document-user-text setter.
  - Metadata lives in layers and names as well as UserText, because UserText and plugin data are lost when a
    file is saved without plugin data (McNeel forum).
  - The snippet in `production.yaml` was run against rhino3dm 8.35.0: write, then re-read, round trip OK.

## 6. Conflicts between sources, and the engine's choice

| Topic | Values found | Engine choice | Why |
|---|---|---|---|
| Stone gap (pavé) | 0.10 RhinoGold tutorial · 0.15 Stuller / A-Set · 0.2 RhinoArtisan default · ≥ 0.25 RhinoArtisan blog · **0.05 measured** | **0.05**, what the engine builds (`bench_setting` `field_pave_gap`, at most 0.15 on a curve) | 0.05 is what designers ship, though below every pro rule; 0.10 is the tightest documented value |
| Prong Ø minimum | 0.45 Stuller · 0.5 Ganoksin forum / Formlabs / Cooksons · 0.6–0.7 Honho | size-band table (measured), floor **0.45** | measured waists 0.51–0.55 cast fine |
| Bezel wall | 0.45 Stuller · 0.8–1.0 Honho · **0.25 lip / 0.4–0.5 base measured** | measured | founder floors |
| Seat through-hole | ~75 % JCK bench · ~40 % RhinoArtisan · **0.40–0.50 measured** | **0.40–0.50**, ≥ 0.4 mm | measured and RhinoArtisan agree; JCK's 75 % is a drilling aid for hand setting |
| Girdle clearance | "0.05" often quoted, **no source found** · cup OD = stone measured | 0 (pavé), +0.02 notch (prongs) | unverified folklore is not used |
| Pavilion angle | fixed 41–42° (folklore) · follow the stone (RhinoArtisan %, Peacock) · bench bur 5–10° steeper (patent) | follow the stone | every tool scales from the gem |
| Shrinkage | 0 % · ~1 % · 2.5–5 % | 1.00, factory option | houses differ and often compensate themselves |
| Min wall | 0.5 Formlabs · 0.8 Cooksons / Materialise · 1.0 band (Materialise) · **1.0 / 0.25 measured** | measured | founder floors |
| Rhino tolerance | 0.01 (help) · 0.001 (openNURBS) | 0.001 | finer; harmless for meshes |
| Gap / opening min | 0.20 Morris & Watson · 0.4–0.5 Stuller · 0.3 measured | 0.3 | measured; between the two |

## 7. Tool → implementation map (summary of `tools.yaml#*.impl`)

| Pro tool / operation | Our implementation |
|---|---|
| Ring Rail / Gauge | analytic circle r = ID/2 in XZ (finger axis Y); `ID = 11.63 + 0.8128·US` |
| Profile Placer / Ring Wizard profiles | CadQuery 2D wire on a `cq.Plane` whose normal is the rail tangent and x-axis is Y, inner face on the rail |
| Profile Sweep / Sweep1/2 / shank builder | `cq.Solid.sweep_multi(wires, path)` (= `Workplane.sweep(multisection=True)`); mirror the half-shank; **weld vertices** (trimesh `merge_vertices`) before manifold3d, or it reports `NotManifold` (verified by the probe) |
| Gem / Gem Studio | faceted mesh from round-brilliant proportions + `GemSpec` record (frame = girdle centre, +Z table) |
| Gem on Ring Rail / Gems on Curve | numpy frames along the arc-length-parametrised curve; eternity count formula |
| Gem on Surface / Pavé Builder / Pave Automatic | UV sampling + hex / Poisson-disc packing at stone + gap; normals from `cq Face.normalAt` or `trimesh` |
| Head / Basket / Prong Studio | CadQuery tapered circle sweeps along 3-point splines + sphere tips; girdle notch subtract |
| Gallery Rail / Under Bezel / Halo frame | CadQuery closed sweep around the offset girdle outline |
| Bezel / tube | `cq` revolve of the bezel section (fancy: loft of offset outlines) |
| Prong Placer (shared beads) | Delaunay (scipy) on the gem layout → bead pins in the gaps; manifold3d batch union |
| Gem Cutter / Cutter Studio / Peacock Cutter | `cq` revolve of the cutter half-profile (crown cylinder, girdle band, pavilion cone, hole) → `Manifold.batch_boolean(Add)` → metal − cutters |
| Channel / micro-prong / scallop cutters | `cq` sweep / extruded prisms, subtracted |
| Object on Curve / ArrayCrv / Polar Array | `Manifold.transform` per frame (repeat, never scale) |
| FlowAlongSrf / Smart Flow / Surface Morph | build flat → `Manifold.refine_to_length` → `Manifold.warp` (cylinder or lofted-shank map); settings placed rigidly |
| Signet builder / Pull-Push | `cq` loft shank→table + back-cavity cut + extruded engraving subtract |
| Bail / jump ring | `cq` sweep of top/bottom profiles along a U spline, or `cq.Solid.makeTorus` |
| Scoop / Hollow Ring | `Manifold.minkowski_difference` or `level_set` inner offset ∩ open-back slab |
| BooleanUnion / ShrinkWrap | `Manifold.batch_boolean`; `Manifold.level_set` remesh as fallback |
| Check / ShowEdges / Distance | `Manifold.status()`, `trimesh.is_watertight`, ray/SDF thickness, `Manifold.min_gap` for clearances |
| STL export | `cq tessellate(0.005, 0.1)` → weld → union → trimesh binary STL |
| 3DM / Gem Report | `rhino3dm` layers + meshes + UserText (snippet verified); the gem report comes from the gem layers |

All the manifold3d calls named here exist in the installed manifold3d (checked with `dir(Manifold)`).

## 8. vs our decoded designer pairs

This section compares the pro recipes with the reverse-engineered photo→STL recipes in
`analysis/pairs/GROUP_*.md`.

### Agreements: the pros' workflow is visible in the designer STLs

| Pro practice | What our pairs show | Pairs |
|---|---|---|
| Rail first; the size is the root parameter | the ID is an exact cylinder from the size in every ring (circle fit rms ≤ 0.011); designers model at the customer's size | all 7 classic, 9 rose-gold, 6 figurative |
| Shank = profiles swept on the rail, constant or tapered toward the head | constant (Ring021, Five-Stone) or lofted 1.45–2.3× (ADCAD, R46, Stark); rose-gold 168/180 scale the section toward the head | GROUP_classic §1.4, GROUP_rosegold §2 |
| Mirrored half-shank (Profile Mirror, Dynamic Mirror) | stock half-shank mesh, mirrored at x = 0, reused in 4 of 9 files | rg173/190/193/230 |
| Head built around the gem, then the shank is fitted | heads are separate shells sitting on the shank; R46 head is a separate file; posts or cups are sunk into the shank top | r46, rose-gold family |
| Stones are gem objects, never cast | 0 stones in 47 STLs; only seats, prongs and beads | all |
| Shared prongs / beads (Prong Placer layouts 1–2) | 3–4 shared beads per stone; 2 per gap at ±0.28 in pavé rows; one U bar per joint (ADCAD) | pavedome, rg154, rg158, adcad323 |
| Halo = gems on the offset girdle curve + frame | halo disc 0.95, holes on r = (centre + halo)/2 + 0.05, one bead per gap | rg168 |
| Two gallery rails under a centre stone (Head Rail Count 2) | two frames 0.8–1.3; pendant head upper and lower galleries 1.0 apart | gpd0006, CONVENTIONS §3 |
| Object on Curve for links: repeat, never scale | identical links × N; the clasp carries stations | glbr0031, glbr0013 |
| Cutter = girdle band + pavilion cone + through-hole | cone opening 0.74 × stone over 0.2; hole 0.40–0.50 × stone (matches RhinoArtisan's ~40 % drill) | rose-gold, pavedome, mermaid |
| Signet built from the shank to a table, recessed face | table 0.55–0.60 ID; plate 1.25–1.4; engraving ≤ 0.5 deep (Cooksons' recess ≤ 0.5 agrees) | rg112, stark |
| Patterns made flat, then flowed or arrayed | scroll panels and sigils are 2D motifs embossed and arrayed; scale skin is a tiled texture | scrollband, dragon, sunflower |
| Findings are bought: posts soldered after casting, chains not modelled | no chains, hooks, posts or lobsters in any non-ring file | GROUP_nonring §0 |

### Gaps: where the designers differ from what the tools produce

| # | Gap | Pro tool behaviour | Designer files | Consequence for the engine |
|---|---|---|---|---|
| G1 | **No final boolean** | every tutorial ends with `gvBoolean` / BooleanUnion; Materialise wants one shell per part | primitives left as overlapping shells in 9/9 rose-gold, ADCAD (12 shells), Stark (26 crenels), GLBR | we always union (`boolean_union`); this is a repair step for designer inputs, not a style to copy |
| G2 | **Seat cutters often not run** | Gem Cutter is a standard step | rose-gold tubes have **no seat cut** (setter cuts it); cups OD = stone, with zero clearance | our `gem_cutter` cuts the seat the designer leaves to the setter (GROUP_rosegold §4.3); girdle clearance 0 for pavé |
| G3 | **Tighter pavé than any guide** | 0.10–0.25 gap | pitch = stone + 0.05 | the engine builds 0.05, as they do (§6) |
| G4 | **Blind seats** | cutters are through by default | Five-Stone: 1.2 floor, no hole; 50/51 pavé plates without holes | `gem_cutter.through` is a parameter; default true, false for bar/plate archetypes |
| G5 | **No comfort fit** | RhinoGold/RhinoArtisan offer Comfort / Heavy Comfort; MG 3.9 fixes Comfort Fit | flat inside in 16/16 classic + rose-gold; only the 9 mm scroll band has a 0.5 crown | default flat; comfort only for wide bands (≥ 6 mm) |
| G6 | **Uniform-scale resizing** | history resize or a protected-zone scale | Stark series is scaled uniformly (×1.2275), head included | follow the pros (rigid head) for stone-set rings; uniform scale only for signets within ±2 sizes |
| G7 | **Moving joints left for the bench** | (no tennis builder confirmed; tutorials model clearance) | tab bars stock length, eyes line-to-line, one jump ring 0.039 from fusing | we add ≥ 0.3 clearance whenever anything is cast assembled |
| G8 | **Walls thinner than casting-house rules** | Cooksons 0.8, Stuller 0.45, Formlabs 0.5 | filigree 0.22–0.30, bezel lip 0.25, fashion shank 1.0 | founder rule: designer floors win; flag, don't thicken |
| G9 | **Sacrificial casting geometry inside files** | sprues are the caster's job (Formlabs) | sprue buttons, runners, a strut spider (122, EE, 5 (7)) | export without sprues; exclude any found from size and weight |
| G10 | **Free-form figures** | no builder: sculpted (ZBrush / SubD / Clayoo) and then booleaned | panther, dragon and mermaid figures are separate sculpt shells | this is the only layer handed to Tripo; everything else uses the recipes above (GROUP_figurative §2) |
| G11 | **Prong height rule not in the data** | JCK 80 % of crown; Ganoksin ~1 mm above the girdle | tips 0.6–1.0 above the cup rim; 0.47 × stone above the upper gallery on the pendant | combined rule `max(0.6, 0.8·crown)`; check against more solitaire pairs (only ring021 (no stone) and r46 decoded) |
| G12 | **Gallery rule of thirds unverified on our files** | Ganoksin: gallery on the middle third of girdle→culet | Ring021's gallery sits 0.55 above the finger, but it has no stone | open: verify on the first stone-set solitaire pair added to training |

Recipes with no decoded pair: **stud earring** (no pair) and **eternity, full circle** (only half-eternity
ADCAD-323 and Five-Stone are decoded). Their parameters rest on pro sources only, which has lower confidence.

## 9. Method and confidence

- **Read in full:** three Gemvision PDFs (MatrixGold 2019 Training Guide, MatrixGold Quick Start, RhinoGold 6.0
  Training Guide). Every MatrixGold or RhinoGold parameter name in `tools.yaml` comes from these (`access:
  full`).
- **Read from search excerpts only:** the cloud proxy blocked direct fetches of rhinoartisan.com,
  docs.mcneel.com, discourse.mcneel.com, stuller.scene7.com, formlabs.com, cooksongold.com and
  help.tdmsolutions.com. Those sources are marked `access: excerpt` and are cited with full URLs, but the
  numbers are as reported by the excerpts.
- **Not found:**
  - JewelCAD Pro and 3Design parameter documentation (only 3Design's "finger size drives everything" and
    "ring scooping").
  - The MatrixGold "Earring/Tennis/Chain builder" names: no source confirms that these commands exist.
  - Any vendor's published layer names.
  - Any source for the "0.05 girdle clearance", "prong Ø = 10 % of stone" and "prong height 25–30 % of stone"
    rules of thumb. They are not used.
- **Verified by running code:**
  - the rhino3dm 3DM snippet (round trip).
  - the CadQuery multisection shank sweep into manifold3d (`probes/shank_sweep_probe.py`).
  - the manifold3d method names.

## 10. Checks

```bash
uv run --with pyyaml python knowledge/expert/cad_workflow/check_recipes.py
# ok: 71 sources, 28 ops, 10 recipes, 82 steps
```

CI currently runs only `tools/test_*.py` and `engine/test_*.py`. This folder is outside that scope (this
session may only touch `knowledge/expert/cad_workflow/`), so run the check by hand or have CI include it later.

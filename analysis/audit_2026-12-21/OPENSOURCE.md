# Open-source options for the Blender / CAD engine

Checked 2026-12-20/21 against the code at `pr334` (HEAD dab8b1e). Read-only: nothing was installed, run or benchmarked. "Unverified" means I could not confirm it on a primary page. Licence notes are my reading, not legal advice.

## 0. Verdict

- **Blender is not short of jewelry add-ons that we need.** We use it only to render. The jewelry add-ons on GitHub do what our CAD code already does (prongs, seats, pavé, weight), on meshes instead of exact solids.
- **The real Blender gaps are four:** it renders on CPU; stone fire is an approximation; oval, pear, marquise, cushion and heart stones render as step cuts instead of brilliants; the metal has no fine surface texture.
- **The larger gaps are outside Blender:** no per-stone/prong segmentation of the photo, no depth or normals from the photo, no network surfaces, and sculpt cages that are not pure quads.
- **30 minutes is not reachable by adding libraries alone.** Rendering is about 4.6 h per rendered attempt on 4 cores. Geometry is a separate 17 min (rg154) to 1.5 h (CB04). Both must fall.

## 1. What our Blender side does today

`bpy` is imported only in `render/scene.py`, run as a subprocess by `engine/render.py` (`find_blender`, ~:1161). **Render-only: confirmed.** Pin: `bpy==5.1.2` (`render/requirements.txt`).

| Area | Have | Missing |
|---|---|---|
| Metal | Physical conductor / F82, measured colour per karat (`scene.py:62`) | Micro-scratches, brushed/hammered maps, bevel shader, bump |
| Gems | Glass per RGB channel at its own IOR, volume absorption (`scene.py:120`); Abbe numbers already stored in `render/library.py` | Wavelength-sampled dispersion, birefringence. Metal seen through a stone is a grey stand-in (`_seat_shadow`, `scene.py:100`) |
| Gem cuts | 57-facet round (`render.py:374`), brilliant princess | `BRILLIANT_FANCY = ("princess",)` (`render.py:451`): **all other fancies use the step-cut `fancy_mesh`** (:424, chosen at :516) |
| Lighting | Painted tent (`scene.py:231`), sweep, cards; 4 Poly Haven HDRIs wired | HDRI layer is off (`HDRI_WEIGHT` 0, `render.py:929`) |
| Cameras | 6-8 views + alternates, DOF, shift | Turntable video (GIF only) |
| Compute | Adaptive sampling, OIDN denoise, caustics on (`scene.py:372-381`) | **GPU: `c.device = "CPU"` (`scene.py:368`)** |
| Modelling | None | Geometry nodes, sculpt, remesh, displacement, curves, pavé, print checks: all absent **in Blender** |

Already in our CAD code: prongs, bezels, halos, pavé, seat cutters (`engine/cad/heads.py`); rope, milgrain, scrolls, filigree, engraving (`ornaments.py`); swept shanks (`shanks.py`); sculpt cages (`sculpt.py`); thickness, flow and print gates (`engine/castability.py`, `cad/quality.py`).

## 2. What GPL means for us

Blender, bpy and JewelCraft are GPL-3.0-or-later (not AGPL).

- **Running it on our own server and selling the images or STLs: allowed, no source obligation.** The [GNU FAQ](https://www.gnu.org/licenses/gpl-faq.html) says a company running even a modified GPL program on a web site does not have to release it (`#UnreleasedMods`), and that program output is generally not covered (`#WhatCaseIsOutputGPL`). An AGPL tool would be different.
- **Copying GPL code into our public repo: that is distribution.** The combined code must then be offered under GPL-compatible terms. Do not paste JewelCraft code into `engine/`.
- **Our own `render/scene.py` imports bpy and is public.** Safest: mark `render/` GPL-3.0-or-later and keep `engine/` talking to it only by subprocess and files, as now. The FAQ treats that kind of separation as normally two programs, but says courts decide. The repo has no LICENSE file at its root today.
- **Shipping a Docker image containing Blender to someone else is also distribution.**

## 3. Top picks, ranked

Impact: **a** fidelity to photo, **b** castable detail, **c** wall time, **d** render realism.

| # | Pick | Licence / latest | Compatible / headless | Gap closed (file) | Impact | Effort | Main risk |
|---|---|---|---|---|---|---|---|
| 1 | **Cycles on GPU** (already in Blender). Enable pattern: [text-to-cad render skill](https://github.com/earthtojake/text-to-cad/blob/main/skills/render/references/scene-script.md) | Blender GPL-3.0; pattern MIT | Headless. That skill does it with bpy 5.2.3; on our 5.1.2 wheel **unverified** | `render/scene.py:368` | **c** | S code, M hosting | Needs an NVIDIA host; our speed-up is unmeasured |
| 2 | **Correct brilliant facets for fancy cuts** (our own code; [JewelCraft](https://github.com/mrachinskiy/jewelcraft) gems as visual reference only) | Ours; JewelCraft GPL-3.0-or-later, 3.0.1, commit 2026-12-10, Blender ≥4.5 | Ours: yes. JewelCraft headless: unverified, UI-operator style | `engine/render.py:424,451` | **d**, a | S-M | Facets must stay inside the seat cutter's cone |
| 3 | **[SAM 3 / 3.1](https://github.com/facebookresearch/sam3)**: text prompt to one mask per stone, prong or motif | SAM License: commercial use allowed, military/ITAR use banned; commit 2026-12-18 | Python ≥3.12, torch ≥2.7, CUDA; headless; weights gated | `engine/cad/fit.py:1291` (colour-only mask that returns None for white on white), `stone_count.py`, `cad/compare.py` | **a** | M | Accuracy on tiny pavé unmeasured |
| 4 | **[ocp-gordon](https://github.com/gongfan99/ocp_gordon)**: surface through a network of curves (Rhino NetworkSrf / MatrixGold style) | Apache-2.0. **Use 0.2.1 (2026-07-15), not 0.4.0** | 0.2.x needs OCP ≥7.9,<8 and we lock 7.9.3.1.1; 0.4.0 moved to nanocct 8. Headless | `cad/shanks.py`, `heads.py` cathedral, `ornaments.py` petals | **b**, a | M | Author says surfaces can drift from the curves at edges: measure every result |
| 5 | **Blender 5.3 native dispersion** ([notes](https://developer.blender.org/docs/release_notes/5.3/cycles/), [bpy 5.3.1](https://pypi.org/project/bpy/)) | GPL-3.0; 2026-12-08 | Python 3.13; headless; Cycles only | `gem_material` `scene.py:120`: feed our stored Abbe numbers | **d** | S-M | Noisier; every render baseline shifts; 5.3 is not LTS |
| 6 | **Quad remesh**: [AutoRemesher](https://github.com/huxingyi/autoremesher) 1.2.0, or [pyinstantmeshes](https://github.com/greenbrettmichael/pyinstantmeshes) 1.0.0 | MIT (2026-08-23) / BSD-3 (2025-12-16) | CLI on Linux / Python ≥3.11 wheels, `pure_quad` and `deterministic` options | `cad/sculpt.py:493` greedy pairing leaves triangles in the cage | **b** | M | Thin or sharp detail may be lost; AutoRemesher's acknowledgements file still lists GPL text (CoMISo), check before bundling |
| 7 | **[Pixal3D](https://github.com/TencentARC/Pixal3D)**: mesh aligned to the photo's view, as reference sketch in place of paid Tripo | MIT code and weights; released 2026-05, multi-view 2026-09 | CUDA GPU; headless script; VRAM and speed not stated | Tripo reference used by `cad/fit.py` | **a**, c | L | Needs licence clean-up (below); [ComfyUI's own post](https://blog.comfy.org/p/trellis2-and-pixal3d-are-now-native) says closed Tripo is still better |
| 8 | **Normals/depth from the photo**: [Lotus](https://github.com/EnVision-Research/Lotus) normals, [Depth Anything 3](https://github.com/ByteDance-Seed/Depth-Anything-3) **Mono-Large** | Apache-2.0 both; DA3 commit 2026-07-27; Lotus normal weights 2025-03-31 | Python, GPU; headless | Relief zones: `surface_detail.py`, `fine_detail.py`, `cad/sculpt.py` | **a**, b | M | Shiny metal and gems are the hard case; quality unmeasured. Guide only, never final geometry |
| 9 | **[BiRefNet](https://github.com/ZhengPeng7/BiRefNet) HR / dynamic** cut-out weights | MIT; 2026-12-19 | Python; ONNX export for our CPU path unverified | `engine/preprocess.py:144` | a | S | Small gain |

**Order:** 1 and 2 first; then 3 and 4; then 5. Trial 6-8 on known pieces and keep them only if the measured score improves.

**Pixal3D clean-up needed for commercial use** (read from its `inference.py` and `pipeline.json`):
- Skip the default MoGe-2 camera step (weights now non-commercial) by using its manual field-of-view option.
- Skip RMBG-2.0 (non-commercial) by passing an image with our own transparent cut-out.
- Avoid nvdiffrast/nvdiffrec (non-commercial). TRELLIS.2's GLB export imports nvdiffrast. The ComfyUI native port says it has no non-commercial dependencies.
- Its Hugging Face metadata blocks EU access: check this if we serve or host in the EU.
- Fallback: [Hi3DGen](https://github.com/Stable-X/Hi3DGen), MIT, which removed those libraries for commercial use, but is older (last commit 2025-07).

## 4. The 30-minute target

`analysis/LAUNCH_GATE.md` (~:108): 16 renders (2 options × 8 views) at 4000 px, about 1,040 s each on 4 cores, about **4.6 h**.

[Blender Open Data](https://opendata.blender.org/) medians (queried for 5.1.0): RTX 4090 11,679; RTX 5090 16,292; RTX 4000 Ada 4,643 (2 samples); Ryzen 5 5600X 6-core 170. On that benchmark a 4090 is about 69× a 6-core desktop CPU. **Our gem scenes were not tested**, so these are scenarios:

| Assumed speed-up on our scene | 16 views at 4000 px |
|---|---|
| none (today) | 4.6 h |
| 20× | ~14 min |
| 40× | ~7 min |

- **Cheapest cut:** render only the views needed for approval, and make the metal-only set later. 2048 px has 3.8× fewer pixels, but the render check requires 3000 px, so that rule would have to change for previews.
- **The STL does not depend on renders.** Deliver the verified STL first; let renders finish in parallel.
- **Geometry still needs its own work.** 17 min leaves little margin and 1.5 h misses; the pavé `step_seats` on the old mesh path takes about 65 min.
- **RunPod or similar** helps picks 1, 3, 7 and 8 because they need an NVIDIA GPU. It will not speed up single-threaded CAD solids. Cost and cold-start were not checked.

## 5. Where Blender is the wrong tool

| Job | Use instead | Why |
|---|---|---|
| Prongs, seats, bezels, pavé, sizing | CadQuery (`engine/cad/`) | Exact dimensions and tolerances |
| Filigree, milgrain, rope | `ornaments.py`, `lattice.py` | Wire gauges are enforced |
| Thickness, casting, print checks | `castability.py`, `quality.py` | Stronger than 3D-Print Toolbox |
| 3DM/STEP hand-off | CAD solids | Blender produces meshes, not NURBS solids |
| Relief from photo | `surface_detail.py` with gauge checks | Raw displacement has no minimum wall |

Blender is right for rendering, and possibly QuadriFlow remeshing in its separate process.

## 6. Rejected

**Licence**
- MoGe-2 weights: CC BY-NC-SA.
- Depth-Anything-V2-Large, DA3-Large, DA3-Nested-Giant, MapAnything: CC BY-NC.
- RMBG-2.0, DSINE, HyDen-MoGe, NVIDIA PartPacker, nvdiffrast, nvdiffrec: non-commercial.
- Apple Depth Pro weights: research licence.
- Hunyuan3D 2.x: licence excludes the EU, UK and South Korea.
- Stable Fast 3D / SPAR3D: conditional community licence.
- quadmesh: PolyForm Noncommercial.
- BiNI, PyMeshLab, pymeshfix, Sverchok: GPL; separate process only, and no gap that needs them.

**No real gain**
- JewelCraft as an engine dependency: UI-oriented, and duplicates our CAD. The rpserge fork is older still.
- [3D-Print Toolbox](https://extensions.blender.org/add-ons/print3d-toolbox/) 1.5.0 (GPL): weaker than our gates.
- Blender MCP servers ([MCP for Blender](https://github.com/ahujasid/blender-mcp), GPL-3.0-or-later, 2.7.0; also one from Blender Lab, licence unverified): let an assistant drive Blender; they add no capability to our scripts.
- [text-to-cad](https://github.com/earthtojake/text-to-cad) skills (MIT): good reading, not worth installing (telemetry on by default). I found no jewelry-specific agent skill on GitHub.
- build123d 0.15 / bd-warehouse (Apache-2.0): good, but no jewelry parts, and now on a different OCCT binding from ours.
- Mitsuba 3, LuxCoreRender: switching renderer costs more than Blender 5.3's dispersion.
- povgems (2,265 gem designs): the original designers' rights are unclear.
- Caustify, diamond-webgl: browser demos.
- Lotus-2: needs 40 GB GPU memory; weights licence unverified.
- BlingForge, Jewelry Generator, GemGen, Ring Nodes: paid. I found no free geometry-nodes filigree or pavé kit.
- Image-to-CAD research models: prismatic parts, not jewelry.

**Already have:** Poly Haven HDRIs ([CC0](https://polyhaven.com/license); its website API has separate terms). Switching the layer on is a cheap test for **d**.

## 7. Not verified

- Any speed or quality figure on our own pieces, for every pick.
- GPU support inside the exact `bpy==5.1.2` wheel.
- SAM 3 and Pixal3D memory use and speed.
- Segmentation, depth and normals on polished metal, melee and pavé.
- Tripo's official API price and terms (sources conflict).
- LuxCoreRender's and Mitsuba's current feature fit (only searched).

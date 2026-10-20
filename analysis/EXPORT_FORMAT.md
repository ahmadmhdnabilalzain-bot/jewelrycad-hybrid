# Export format: what a factory receives

Code: `engine/export.py` (self-check: `engine/test_export.py`). Example package from the training five-stone bar
ring: release **`export-examples-v1`**. It is made by `analysis/export/fivestone_example.py` and published by the
Ubicloud workflow `.github/workflows/export-examples.yml`, which re-runs whenever the export code changes.

`deliver(job_dir, metal_mesh, stones, meta, findings=(), brep_parts=())` writes one folder:

| File | What it is |
|---|---|
| `<style>_<part>_US<size>_<karat><colour>_v<rev>_mm.stl` | The cast part, e.g. `JC1042_ring_US7_22Y_v1_mm.stl` (`export.naming` in `engine_defaults.yaml`). Binary STL in mm, true size (scale 1.000), the metal mesh passed in (decimated to 300k faces only above the 1M-face / 50 MB cap). No stones, no sprues, no supports. With `meta['shrink_factor']` (on request, e.g. 1.02) this file only is scaled and the name gets `_shrink1.020`. |
| `…_light_mm.stl` | The same part at ≤ 100k faces, for upload forms of about 5 MB (S4 3D, web bureaus). |
| `<stem>.3dm` | Rhino 7/8 file (written as version 8): the metal plus gem solids in their seats, on layers. |
| `<stem>_spec.pdf` | A one-page A4 factory spec sheet. |
| `previews/{top,front,side,iso}.png` | Simple flat-shaded orthographic previews, 600 px. The Blender renders replace these later. |
| `<stem>_manifest.json` | Machine-readable copy of everything on the sheet, plus each stone's placement. |
| `<stem>.3dm` sidecars `<stem>_<part>.step` | Only when exact CadQuery parts are given (see below). |

Coordinate convention (same as the training STLs): mm, finger axis = **Y**, head towards **+Z**.

## 3DM

- **Units:** `ModelUnitSystem = Millimeters`, absolute tolerance 0.001 mm.
- **Layers** (top level, in this order):

  | Layer | Contents | Geometry |
  |---|---|---|
  | `Metal` | 1 object: the metal, named `metal <alloy>` | Mesh (the same triangles as the STL) |
  | `Metal::Exact parts` | Only when `brep_parts` is given: the CadQuery parts, meshed at 0.005 mm. **Hidden by default**, because they are already unioned into the metal mesh | Mesh |
  | `Stones` | 1 object per stone, named by shape and size (`round 1.50 mm`, `oval 6.00x4.00 mm`) | Round: exact NURBS **Brep** solid. Fancy shapes: closed mesh |
  | `Findings` | Bought/attached findings passed in (jump rings, posts…), one object each, named by the caller | Mesh |
  | `Reference` | Empty for now; reserved for construction aids (axes, seat markers) | – |

- **User text** (Rhino *Properties → Attribute User Text*):
  - Metal object, and the same keys as **document user text**: `design`, `units`, `metal`, `volume_mm3`,
    `watertight`, `stamp`, `scale_applied`, `scale_note`, `ring_size_us`, `ring_size_eu`,
    `ring_size_inner_diameter_mm`, and `weight_g_<metal>` for the ordered metal plus 22k/21k/18k/14k yellow.
  - Each stone: `shape`, `size_mm`, `setting`, `material`, `carat_est`, `index`.
  - Each exact part: `source` and, when written, `exact_step` (the sidecar filename).

### Gem solids
- Each stone is placed by its girdle centre (`position`), table normal (`direction`, pointing out of the
  seat) and, for fancy shapes, a length direction (`x_axis`).
- Proportions, as a fraction of the girdle width:

  | Cut | Table | Crown | Girdle | Pavilion |
  |---|---|---|---|---|
  | round | 0.57 | 0.162 | 0.03 | 0.431 |
  | oval / pear / marquise | 0.55 | 0.14 | 0.03 | 0.43 |
  | cushion | 0.60 | 0.15 | 0.03 | 0.50 |
  | princess | 0.70 | 0.10 | 0.03 | 0.60 |
  | emerald | 0.65 | 0.12 | 0.03 | 0.45 |
  | baguette | 0.65 | 0.10 | 0.03 | 0.45 |

- Round stones are a profile (table → crown → girdle → pavilion → culet) revolved with
  `rhino3dm.RevSurface` into a closed `Brep` (`IsSolid` is true). Other shapes are closed faceted meshes built
  from their girdle outline. These are **placement solids** for setting and rendering, not cutting diagrams.
- A 1.5 mm round comes out at 0.0129 ct. The designer's Rhino report for the five-stone ring gives 0.06 ct for
  5 stones; ours is 0.065.

### Exact (B-Rep) parts: which path and why
`rhino3dm` (8.35) cannot import STEP/OCP shapes. In Python it can only make B-Reps from its own primitives
(box, sphere, cylinder, cone, surface of revolution, a single untrimmed surface). It has no API to build trimmed
faces or loops, so a general CadQuery solid (a filleted shank, a seat cutter after booleans) **cannot** become
a Rhino B-Rep through rhino3dm.

So each CadQuery part is exported two ways:
1. **Meshed** with the OCP tessellator (`Shape.tessellate(0.005, 0.1)`) and put on `Metal::Exact parts`
   inside the 3DM. Every factory sees it without extra files.
2. **Exact B-Rep** as a STEP sidecar (`Shape.exportStep`) next to the 3DM. Rhino imports STEP as NURBS
   polysurfaces, so a designer who wants to edit the shank opens that file.

This was checked with CadQuery 2.x on Python 3.13 (a filleted shank tessellates watertight, and the STEP
file is written). CadQuery is **not** a dependency of `export.py`: any object with `tessellate()` (and
optionally `exportStep()`) works, which keeps this module's install light.

The AI-made visible surfaces are mesh in every case (PLAN §2).

## Spec sheet (PDF, one page)

| Section | Contents |
|---|---|
| Header | Design name, units/axes, date, what each file is |
| Summary | Ring size as **US / EU / ID mm**, metal, overall X×Y×Z, metal volume, minimum wall, watertight, body count |
| Weights | Estimated grams for every alloy; the ordered metal is in bold |
| Stones to buy and set | Grouped by shape + size + setting: count, material, estimated ct each and in total |
| Previews | 4 views (top, front = along the finger axis, side, iso) |
| Notes | `meta['notes']`, then the estimate caveats |

`KeepInFrame(mode='shrink')` keeps it to one page however long the stone list gets.

## How the numbers are made

- **Ring size:** from `meta['ring_size_us']` or `meta['inner_diameter_mm']`, using
  ID = 11.63 + 0.8128 × US. EU size = inner circumference in mm (π × ID). These are the same formulas as
  `tools/measure_stl.py`.
- **Volume and watertight:** `manifold3d.Manifold` built from the mesh. Watertight means the manifold status is
  `NoError` and trimesh agrees. If it is not watertight, the sheet says so and the volume falls back to the
  trimesh signed volume.
- **Weight:** volume × density, with no casting loss or sprues:

  Densities are read from `knowledge/expert/gold_production/engine_defaults.yaml` (`metals:`), never copied
  (founder rule #38: always gold). The order defaults to `gold_18k_yellow` when `meta['metal']` is missing. The
  sheet, 3DM and manifest show the ordered metal (bold) plus 22k, 21k, 18k and 14k yellow, to 0.01 g, with the
  stamp (`21K 875`):

  | Key | Stamp | g/cm³ |
  |---|---|---|
  | `gold_22k_yellow` | 22K 916 | 17.8 |
  | `gold_21k_yellow` | 21K 875 | 17.06 |
  | `gold_18k_yellow` (default) | 18K 750 | 15.5 |
  | `gold_18k_rose` / `gold_18k_white_pd` / `gold_18k_white_ni` | 18K 750 | 15.18 / 16.0 / 14.64 |
  | `gold_14k_yellow` / `gold_14k_rose` / `gold_14k_white_ni` / `gold_14k_white_pd` | 14K 585 | 13.07 / 13.26 / 12.61 / 14.5 |
  | `silver_925`, `platinum_950` (on request only, `metals_casting/alloys.csv`) | 925 / PT950 | 10.36 / 20.7 |

- **Spec-sheet fields** (`spec_sheet_fields`): style and revision; ring size with the system named (US/Canada,
  EU = ISO 8653 circumference) and the inner diameter; karat, fineness and colour; finish (rhodium for white);
  stamp request plus the mark-area patch; units and scale; part list; stones with **set in wax yes/no**
  (`Stone.extra['cast_in_place']`).
- **Casting and hallmark notes:** "True size, no shrink compensation applied (scale 1.000)" (or the requested
  factor); "all findings and solder at the ordered karat; alloy at or above the mark (no negative tolerance)";
  a warning when 21k ships to the EU/UK/India (`meta['destination']`), where 875 is not a legal grade; the Pd-white
  pour temperature; and any `meta['warnings']` (e.g. SOFT_KARAT from castability).

- **Minimum wall:** `meta['min_wall_mm']` from the checks step when one is given. Otherwise it is estimated
  like this:
  - Take 3000 area-weighted surface samples and cast an inward ray from each.
  - Keep a ray only when the face it hits points back (normals within ~45° of anti-parallel), so rays that
    cross a fillet or run into a neighbouring face at a concave corner don't count.
  - Report the 1st percentile.

  On the five-stone ring this gives 0.53 mm, which matches its 0.55 mm beads. The single thinnest samples
  (0.24 mm) are the seat-rim lips. Plain ray or shrinking-ball estimates gave 0.01–0.1 mm, because of the
  0.1 mm edge rounds and sharp concave creases, so they were rejected.
- **Carats:** gem-solid volume × 3.52 g/cm³ (diamond) / 0.2 g.

## Example: five-stone bar ring (`export-examples-v1`)

- **Input:** the designer STL from `training-data-v1`, unchanged. It is 235.07 mm³ and watertight, with ID 17.35.
- **Stone placement:** stones were placed by seat detection: the 5 deepest local minima of the top surface
  along y = 0.
  - Seats at x = −3.51, −1.72, 0.16, 1.99, 3.83 (pitch 1.79–1.88).
  - Each girdle sits one pavilion depth above its seat bottom.
  - Gem/metal overlap is 0.5–3 % of the stone volume: the girdle bites into the cup and beads, as a bead
    setting does.
- **Results:**
  - 14k yellow: 3.08 g. The designer's report gives 2.97 g for 14k white at 12.6 g/cm³, which is the same
    volume.
  - Stones: 5 × round 1.50 mm, 0.065 ct.

## Optional printer profile and STEP/IGES (issue #35)

**The default does not change.** With no `meta['printer']` and no `meta['extra_formats']`, the metal STL, the light
STL and the manifest are byte-identical to the export before this feature (verified on a synthetic US 7 band: the
same SHA-256 before and after). The 3DM differs between any two runs anyway (object ids), as it did before.

- **Profiles:** `knowledge/expert/gold_production/printer_profiles.yaml`, loaded by `engine/printers.py`. Each
  profile has `xy_um`, `layer_um`, `formats`, `max_upload_mb` and the `printers.csv` rows it comes from:

  | profile | XY µm | layer µm | a 2× pixel floor prints features down to |
  |---|---|---|---|
  | generic_dlp_50um (default) | 50 | 50 | 0.10 mm |
  | asiga_max_x27 | 27 | 25 | 0.054 mm |
  | asiga_pro4k | 62 | 50 | 0.124 mm |
  | formlabs_form4 | 50 | 25 | 0.10 mm |
  | formlabs_form3 | 85 | 25 | 0.17 mm |
  | dws_xfab | 10 | 10 | 0.02 mm |
  | phrozen_mini8k | 22 | 10 | 0.044 mm |
  | solidscape_s300 | 5 | 6.35 | 0.01 mm |
  | mjp_2500w | 21 | 16 | 0.042 mm |

  All `printers.csv` values are search excerpts, so they are approximate.
- **Pixel check:** the spec sheet always has a "Printer resolution" row: the finest feature (`meta['min_feature_mm']`,
  else the minimum wall) and "needs a printer with XY ≤ feature/2". With a profile set, a feature under 2× that
  printer's pixel adds a WARNING to the spec sheet and `manifest.printer.pixel_check`. It is never a failure: the
  designer floors stand and no castability verdict changes.
- **Light STL:** the ≤ 100k-face upload copy is always written (as before). With a profile, the manifest records the
  main STL size and whether it is over the profile's `max_upload_mb` (default 5 MB, the S4 3D upload limit).
- **STEP / IGES on request** (`meta['extra_formats'] = ['step', 'iges']`, for JewelCAD shops in Hong Kong, Panyu and
  Surat, and CNC wax milling): `<stl name>.step` (AP214, mm) and `.iges` (5.3, mm, B-Rep faces) at the same scale as the
  metal STL. They are **mesh-based solids**: one planar face per triangle with shared edges, so the solid is closed
  exactly when the mesh is (volume equal to the mesh volume). AI-made areas stay faceted; they are not NURBS. To keep
  the files usable, the mesh is decimated to ≤ 20k triangles first (about 2.5 kB of STEP per triangle: 20k ≈ 50 MB,
  ~10 s). Exact CadQuery parts keep their own exact STEP sidecars (see "Exact (B-Rep) parts" above).
- **No supports, orientation or sprues** for any printer: the factory's slicer does that (`export.supports_sprues`).

## Rhino3dm on Linux / Python 3.13
`rhino3dm==8.35.0` ships a `cp313` manylinux x86_64 wheel. It installs with `uv add rhino3dm` and needs no
build step. The PDF uses `reportlab` (pure Python).

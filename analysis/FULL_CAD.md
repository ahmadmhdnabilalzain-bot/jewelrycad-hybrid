# Full-CAD construction (founder ledger #59, 2026-10-21)

The founder's verdict on the first never-seen internet sample (W2, release `demo-web-v1`): "the quality in general
is horrible. its not only the design mistakes". Cause: the job used the Tripo mesh as the ring, so its lumpy surface,
soft edges and stones melted into metal reached the customer. Smoothing a Tripo mesh never reaches Matrix Gold / Rhino
quality, because designers build every element from exact curves and surfaces.

**Decision:** every piece is BUILT in CAD. Tripo (and the photo) are only a REFERENCE: proportions, silhouette,
placement, like a designer's sketch. Nothing of the Tripo surface is delivered, except inside the sculpt track (D),
which rebuilds organic figures as clean surfaces and never ships the raw mesh.

The bar (ledger #50–#58): Van Cleef–level finish, production detail at printer resolution (#57), renders at Matrix Gold /
Rhino quality (#58), no customer-facing failure (#50).

## Pipeline

```
photo ─► photo_gate ─► understand (DesignSpec) ─► Tripo reference mesh (cached)
                                │                        │
                                ▼                        ▼
                         cad.plan  ◄───────────── cad.fit  (measure the reference: silhouette curves,
                    (which components,                    element positions, sizes, paths)
                     how they connect)
                                │
                                ▼
          cad.components  (heads, settings, shanks, ornaments: exact CadQuery/OCC solids)
          cad.sculpt      (organic figures only: clean subdivision surfaces fit to the reference)
                                │
                                ▼
          cad.assembly  ─► metal solid + stone placements (every stone in a real seat)
                                │
                                ▼
          quality gate (finish_metrics, detail, castability, judge) ─► fail = escalate, never deliver
                                │
                                ▼
          export (STL at chord ≤ 0.005 mm, 3DM as NURBS/BREP where possible) + renders (two options)
```

## Shared contract (all tracks build against this; package `engine/cad/`)

- `engine/cad/types.py` (track A writes it first, within the first hour; others import it):
  - `Ref`: the reference: `mesh` (trimesh, canonical ring frame: finger axis = Z, ID centred), `photo` path, `spec`
    (DesignSpec), `id_mm`.
  - `Part`: `name`, `role` (`head|setting|shank|gallery|ornament|figure|finding|connector`), `shape` (CadQuery
    `Workplane` / OCC solid), `stones: list[StonePlacement]` (shape, size_mm, position, direction, setting).
  - `Component` protocol: `fit(ref, region) -> params` (measure) and `build(params) -> list[Part]` (construct). Pure
    functions, deterministic, no Tripo calls.
  - `Assembly`: `parts`, `union() -> solid`, `stones()`, `to_mesh(chord=0.005, angle_deg=5)`.
- Units mm. Every component respects the CONVENTIONS gauges (designer minimums are floors) and the karat rules.
- Every component ships `engine/cad/test_<name>.py` with plain asserts and builds a synthetic example without
  network or Tripo.

## Tracks (one owner each; no two tracks edit the same file)

| Track | Owner | Files | Scope |
|---|---|---|---|
| **A. Orchestrator + types + job integration** | #194 agent | `engine/cad/types.py`, `plan.py`, `assembly.py`, `engine/job.py` | the contract; plan components from the DesignSpec; assemble; replace the Tripo-as-ring path in `job.py`; two-option renders at Matrix/Rhino quality (#58) |
| **B. Heads and settings** | stone-seats agent | `engine/cad/heads.py` (may wrap `seats.py`) | prong/claw (round, oval, cushion, pear, marquise, emerald), bezel, halo (any outline), cluster (packed ovals/rounds with shared claws), basket, gallery rails, cathedral, pavé fields with beads; every stone a real seat |
| **C. Shanks and bands** | shank agent | `engine/cad/shanks.py` (may wrap `shank.py`) | all styles (plain, split, bypass, crossover, wrap/spiral, multi-row, cuff), profiles (D, flat, knife, comfort), taper, pavé shanks, shoulders; sized exactly |
| **D. Sculpt for organic figures** | new agent | `engine/cad/sculpt.py` | mermaid/panther/dragon/animals/flowers: quad remesh + subdivision fit to the reference, crisp feature curves, detail (scales, hair, feathers) as procedural relief; never ships raw Tripo |
| **E. Ornaments** | texture agent | `engine/cad/ornaments.py` | rope / twisted / wheat wire, milgrain, beads/granulation, scrolls/filigree, petals/leaves/flowers, lattice, engraving, textures as exact sweeps and procedural geometry |
| **F. Reference fitting** | new agent | `engine/cad/fit.py` | from the Tripo mesh + photo: silhouette and path curves, element positions/sizes, symmetry planes, stone centres and sizes (including stones Tripo melted into metal) |
| **G. Quality gate** | hourly builders | `engine/cad/quality.py`, `render_judge.py` | reject lumpy surfaces, soft edges, fake or floating stones, missing seats, below-floor gauges, detail below the designer (#57), renders below Matrix/Rhino references (#58) |

## Order of delivery (by product volume)

1. Rings: solitaire, halo, cluster, band/eternity, pavé, split/bypass/wrap (H1–H6 and W1–W3 as the first proofs).
2. Rings with organic figures (mermaid, panther, dragon) via track D.
3. Pendants, earrings, bracelets (findings already exist; same components).

Proof for each step: before/after sheets beside the photo and the designer's file, both render options, detail crops
at 100%, the per-axis comparison of launch-gate part C, and the founder's eye.

## Rules

FOUNDER_INSTRUCTIONS.md applies in full. The cost guard (ledger #56): smallest Namespace profile that works, subset
runs, no full-gate reruns. Tripo: cached meshes only (0 credits) unless a brief says otherwise.

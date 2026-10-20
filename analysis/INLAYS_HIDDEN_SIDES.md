# Set stones, colour inlays (#69) and hidden sides (#75) on complex pieces

Agent `gap-inlays-hidden`. Cloud only: Ubicloud workflow `inlays-hidden` and this cloud session. The blind
holdout was never touched.

<!-- RESULTS -->

## How it works

### 1. Photo ↔ mesh (`engine/photo_map.py`)
Both issues need to know where on the AI mesh a photo pixel lands, and which parts the photo never showed.
- **Starting pose:** the judge's (`judge.canonical_frame` + the `judge.silhouette_match` bank).
- **Roll range:** extended to ±90°, because customer photos are not always upright.
- **Refinement:** a coarse step at the descriptor resolution, then a fine step at the photo's own resolution.
- **Mirror ambiguity:** a near-symmetric outline cannot tell a pose from its mirror image. Among the distinct
  silhouette matches that fit about as well, the one whose interior edges agree best with the photo's edges
  wins (`edge_score`).
- **Pixel map:** pixels map to the surface exactly the way the judge normalises the two outlines (each bounding
  box centred and scaled by its longer side). A z-buffer at 0.1 mm keeps only the faces the camera sees.

### 2. Stones and inlays (`engine/inlays.py`, #69)
**Detect.** Inside the object mask, the pixels that are not gold are split into black, green, blue, red, pink
and purple. The DesignSpec says what to look for:
- **Coloured stone groups** (eyes, cabochons, coloured accents) take their `count` most compact blobs of
  their colour. Facet fragments are merged first. The two eyes of a pair must be apart by more than their size
  and closer than a third of the piece.
- **Inlays:** enamel techniques, plus black links or plaques (onyx), take the remaining regions of their
  colour. A region counts only if it is a band or a panel (not a facet, letter or speck) and not a shadow along
  the outline.

**Place.** Each region is mapped onto the visible faces.
- **Snap to the lump.** A stone's centre moves onto the AI lump (Tripo models the stone as a bump), using a
  quadric fitted to the surrounding surface. This happens only when the lump is about the stone's size and in
  the stone's place.
- **Size.** The stone is snapped to a calibrated size (`knowledge/expert/gems_settings/calibrated_sizes.csv`;
  `seats.snap_stone` for faceted rounds).
- **Missing partner.** When the DesignSpec says the figure is mirror-symmetric, a pair the photo shows only one
  of is mirrored across the ring's own plane (finger axis + head direction). This is dropped when the photo
  shows plain metal at that spot.

**Build** (`seats.Setting`s, applied by `seats.apply_settings` via `surface_pave.apply`, which also drops
floating chips):

| Holder | Geometry | Source |
|---|---|---|
| Cabochon / eye in a bezel | The lump cut back to the surrounding level. A pocket of the stone outline. A bezel wall `stone_policy` `bezel_wall_base` (≥ 0.5) standing 0.2 proud. ⅓ of a cabochon's height inside the bezel. A light hole ≥ 0.4. | BZ-015, BZ-007/009, CIP-034 |
| Pear / marquise / oval in prongs | A shaped seat and pavilion pocket over a cup. Waisted prongs (`seats.prong`) at the points and shoulders. | PR-002, BZ-061 |
| Round faceted in prongs | `seats.prong_head` itself | seats |
| Cast in place | Only when `stone_policy.construction_rules` says so (never a bezel). The seat is then the stone body + 0.03, cut after the prongs. | CIP-031/037, ST-E04/E06 |
| Enamel / lacquer cell | A recess 0.5 deep with walls ≥ 0.45 to every other cell (champlevé `cad_default`, range 0.5–0.7). Flat floors that follow the plane of the surrounding metal, in flat pieces along a curved stripe. Key pits Ø0.5 × 0.25 at 1.5 mm pitch. The AI's raised ridge is levelled within 0.5 mm of the cell. Slivers thinner than the wall are widened. | `knowledge/expert/design_vocabulary/techniques.yaml` |
| Onyx plaque cell | The same, 0.8 deep (a ≥ 0.8 sawn plaque sits flush) | ENGINEERING |

**Deliver.**
- The 3DM has the gem solids on **Stones**, including the new cabochon dome body (`export.cabochon_mesh`).
- The enamel/onyx fill solids go on a new **Inlays** layer (`export.export_3dm(..., inlays=)`), each named with
  its material, area and volume.
- The spec sheet and the manifest list each inlay material's cells, area, depth and wall (`export.inlay_table`,
  `export.inlay_lines`).
- The cast STL stays metal only.

### 3. Hidden sides (`engine/hidden_sides.py`, #75)
- **Coverage map.** Rings are split into the head sector and the shank (`shank.find_finger_hole` +
  `shank.detect_head`); other pieces into front and back. For each part the map gives the visible,
  foreshortened and hidden shares, plus **the share of the shank's arc the photo shows at all**.
- **Hidden shank → convention shank** (closed shanks only; a bypass, split or coil shank is the design, and the
  AI's prior is kept).
  - When the photo shows < 35 % of the shank's arc (< 50 % for a top view), the head sector of the AI mesh is
    kept. The shank is replaced by the family's at the measured ID (`shank.make_shank`):
    - signets: `wide` 4.0 × 1.6 at the bottom (CONVENTIONS §2: 4.0–6.1 × 1.4–1.75), tapering to the face width
      × 2.4 (GROUP_figurative §4 rule 1)
    - others: `classic`
  - The bore is a true cylinder.
  - When the AI mesh has no finger hole at all (a face over an invented scoop), the hole is estimated from the
    face:
    - the head points to the camera
    - the finger axis is the direction the face does not bend along
    - ID = face width ÷ 1.0 (signet) or ÷ 0.7 (figure), clamped to US 3–10.5; head height 0.25 × ID (signet)
      or 0.40 × ID (figure) (GROUP_figurative §4 rules 2–3)
    - the order's size then sets the ID exactly (`shank.resize_exact`)
- **Bilateral figures** (`symmetry: mirror`). The head is rebuilt from each half plus its mirror image. A rebuilt
  head replaces the AI head in one of two cases:
  - it fills the photo's outline better (a lost part that the photo shows)
  - it fits the outline as well as the AI head and gives back ≥ 0.5 % volume (a lost part behind the head)
- **Second views without a second photo** (`fuse_views`). The multiview route's mesh, aligned to the
  single-image mesh, gives the parts the single route lost. Each is kept only if it fills more of the photo's
  outline. The visible side stays the single route's, which the multiview study found better
  (`analysis/multiview/MULTIVIEW_RESULTS.md`).
- Every completed part is reported as **inferred**, with its rule and numbers.

## Reproduce
Actions → `inlays-hidden` → stage:
- `generate`: pays nothing again; every output is cached.
- `evaluate`: no credits.

Each push that changes `analysis/inlays_hidden/run.json` runs its stage.

Outputs:
- Release `inlays-hidden-v1`: GLBs, views, the evaluation zip.
- Branch `data/inlays-hidden`: small JSON and sheets for the judging session. Never merged.

Self-checks (CI):
- `engine/test_inlays.py`
- `engine/test_hidden_sides.py`
- `tools/test_inlays_hidden.py`

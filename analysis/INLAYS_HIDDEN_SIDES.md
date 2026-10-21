# Set stones, colour inlays (#69) and hidden sides (#75) on complex pieces

Agent `gap-inlays-hidden`. Cloud only: Ubicloud workflow `inlays-hidden` and this cloud session. The blind
holdout was never touched.

## Answer

### #69: stones and inlays
**Holders are now cut from the photo and the DesignSpec.** Bezel cups for the eyes and cabochons, shaped prong
seats for pear eyes, and recessed champlevé cells for the enamel.

| Bench pieces with eyes, cabochons or inlays (8) | Result |
|---|---|
| CB01, CB04, CB05, CB13, CB16 | **Correct holders / cells** (CB13 since the closed-groove fit, below) |
| CB03, CB21 | Partly correct: the first eye is right |
| CB17 | Not correct |

**The exit is not met on three pieces:**
- CB03: second eye and nose misplaced (**fixed in #193**: both eyes and the nose, `analysis/INLAY_RESIDUALS.md`)
- CB17: a fused pair defeats the pose (open, #193 part 2)
- CB21: nose missing (no nose is visible in the photo, so none is right; the far eye is now inferred from the
  head's own plane, #193)

**Castability never regresses.** All 15 design/route runs go WARN → WARN, and every output is watertight.

### #75: hidden sides
**The off-angle photos give complete pieces.** Of the 5 off-angle photos, the judge rates 4 MATCH: CB04, CB05,
CB08, CB09. CB06 is PARTIAL: melted pavé, and its shank is the AI's own.

**CB08 is the clear case for the convention.** The AI's invented scoop became a closed D-section signet shank
under the face, marked inferred.

**Two bench failures were artefacts of the old judge sheet**, not of the mesh. The sheet's photo-matched view
came from a ±40° roll bank, and in it CB05's tiger head read as a rosette and CB09's left leaf looked lost. Seen
from `photo_map`'s pose, the single-image meshes already have a tiger profile and both leaves.

**Single image versus multiview.** On CB05 and CB09 multiview fits the photo slightly worse (photo IoU 0.947 vs
0.954 on CB05, 0.947 vs 0.953 on CB09) and adds a leaf the photo does not show (CB09). So single image stays
the route, as `analysis/multiview/MULTIVIEW_RESULTS.md` found. `fuse_views` found no part worth taking from the
multiview meshes (0 kept on both).

### Credits
**180 of the 200 allowed, in 6 paid tasks, all cached.**
- CB04 and CB06 single image: 40 each
- CB05 and CB09 multiview: 10 + 40 each

The record is in `ledger.json` on release `inlays-hidden-v1`.

## Synthetic acceptance (#69, #75)

| Check | Target | Result |
|---|---|---|
| Dome with 2 planted Ø3 cabochon eyes (lumps), seen at a 3/4 angle: seat position error | ≤ 0.2 mm | **0.047 / 0.048 mm**. Snapped to 3.0 mm; bezel wall 0.517 (emerald: fragile ×1.15); never cast in place (bezel) |
| Black stripes (raised ridges, two planted 0.3 apart): floor depth below the surrounding level | 0.3–0.5 (KB 0.5–0.7) | **0.50 mm on all 36 cell pieces** |
| Wall between cells | ≥ 0.45 (KB `cell_wall`) | **≥ 1.13 mm**. The 0.3 gap is widened, never left as a sliver |
| One watertight body; 3DM layers | – | ✅. Gems on **Stones**, 4 enamel fills on **Inlays** (23 mm², 11.1 mm³) |
| Castability (synthetic piece, `tools/inlays_hidden.py evaluate`) | no regression | WARN (flow) → WARN (flow); thickness passes |
| Signet from the top over a thin invented shank | convention shank, ID kept | `wide` **4.01 × 1.60** at the bottom, ID **17.30**, one body |
| Signet face over an open scoop (no finger hole, like CB08) | a shank is inferred | Closed shank under the face. Axis chosen by the photo; ID from the face proportions |
| Bilateral head, far ear lost | ear restored | **1.38 → 0.00 mm** |
| Ring whose shank the photo shows | left alone | unchanged (arc seen 1.0) |

## Bench results (workflow run 39484098885, cached meshes, no credits)

Notes on the table:
- **Details and verdict:** bench-complex-v1 judgment (rubric v2) → this run's judgment (rubric v3; the engine's
  rubric verdict in brackets). Judgments are in `analysis/inlays_hidden/judgments.json`.
- **Castability:** `engine/castability.py`, before → after.
- **Grams:** 18k yellow at the nominal scale.
- **Photo IoU:** the outline at `photo_map`'s pose.

| Run | View | Holders | Inlay cells | Inferred | Details | Verdict | Castability | g 18k | Photo IoU |
|---|---|---|---|---|---|---|---|---|---|
| CB01-single | three_quarter | eye marquise 1.6×1.3 bezel; accent cabochon 4.0×2.0 bezel; eye marquise 1.6×1.3 bezel (mirrored) | – | – | 2 → 3 | partial → match (match) | WARN → WARN | 13.8 → 13.6 | 0.9749 → 0.9749 |
| CB03-single | three_quarter | eye round 0.9×0.9 bezel; eye round 0.8×0.8 bezel; accent round 0.8×0.8 bezel | – | – | 3 → 3 | match → partial (match) | WARN → WARN | 8.89 → 8.88 | 0.9695 → 0.9675 |
| CB04-single | front | eye round 1.4×1.4 bezel; eye round 1.3×1.3 bezel; eye round 0.8×0.8 bezel | – | – | – → 3 | – → match (match) | WARN → WARN | 10.82 → 10.78 | 0.9488 → 0.9492 |
| CB05-fused | side | centre cabochon 3.0×3.0 bezel; eye round 1.0×1.0 bezel | enamel 17 cells, 18.2 mm², 0.5 deep | – | – → – | – → – (–) | WARN → WARN | 17.06 → 16.74 | 0.9539 → 0.9466 |
| CB05-multiview | side | centre cabochon 3.0×3.0 bezel; eye round 1.0×1.0 bezel | enamel 19 cells, 24.9 mm², 0.5 deep | – | – → 3 | – → match (match) | WARN → WARN | 18.28 → 17.81 | 0.9466 → 0.9423 |
| CB05-single | side | centre cabochon 3.0×3.0 bezel; eye round 1.0×1.0 bezel | enamel 14 cells, 15.5 mm², 0.5 deep | – | 2 → 3 | partial → match (match) | WARN → WARN | 17.06 → 16.76 | 0.9539 → 0.9466 |
| CB06-single | top | – | – | – | – → 2 | – → partial (partial) | WARN → WARN | 20.82 → 20.82 | 0.9476 → 0.9476 |
| CB08-single | top | – | – | face without a shank → convention shank under it (ID 20.0, d) | 3 → 3 | match → match (match) | WARN → WARN | 13.88 → 21.82 | 0.9418 → 0.9291 |
| CB09-fused | front | – | – | – | – → – | – → – (–) | WARN → WARN | 11.57 → 11.57 | 0.9526 → 0.9527 |
| CB09-multiview | front | – | – | – | – → 3 | – → match (match) | WARN → WARN | 8.91 → 8.91 | 0.9473 → 0.9473 |
| CB09-single | front | – | – | – | 2 → 3 | partial → match (match) | WARN → WARN | 11.57 → 11.57 | 0.9526 → 0.9526 |
| CB13-single | three_quarter | – | enamel 7 cells, 11.0 mm², 0.5 deep | – | 2 → 2 | partial → partial (partial) | WARN → WARN | 13.85 → 13.66 | 0.9481 → 0.9482 |
| CB13-single (groove fit, 2026-10-21) | three_quarter | – | enamel **1 continuous groove cell**, 22.0 mm², 0.6 wide, 0.5–0.78 deep | – | 2 → **3** | partial → partial (partial: legibility gate) | WARN → WARN, thickness **PASS** (was WARN) | 13.85 → 13.79 | 0.9481 → 0.9485 |
| CB16-single | front | eye pear 3.2×3.0 prong; eye pear 3.1×1.2 prong | – | – | 1 → 3 | different → match (match) | WARN → WARN | 62.33 → 62.12 | 0.9407 → 0.9407 |
| CB17-single | three_quarter | eye pear 0.9×0.6 bezel | onyx 3 cells, 1.6 mm², 0.8 deep | – | 1 → 1 | different → different (different) | WARN → WARN | 18.64 → 18.61 | 0.3923 → 0.3919 |
| CB21-single | three_quarter | eye pear 1.0×1.0 bezel | – | – | 2 → 3 | match → partial (match) | WARN → WARN | 57.81 → 57.8 | 0.8983 → 0.8985 |

### What each piece shows (close-ups, `*_detail.jpg` on branch `data/inlays-hidden`)

**#69**

| Piece | Expected (reading) | What was built | Status |
|---|---|---|---|
| CB01 | 2 marquise eyes, onyx nose cabochon | Both eye bezels (the far one mirrored across the ring's plane, as the photo also shows) and the nose bezel | ✅ |
| CB03 | 2 sapphire eyes, black nose | The visible eye's bezel is right. The second "eye" and the nose landed on a glint and a dark facet of the spikes | ❌ misplaced |
| CB04 | 4 emerald eyes (two lions) | 3 eye bezels; the 4th eye is hidden | ✅ |
| CB05 | emerald cabochon in a collet, 2 eyes, enamel stripes | Cabochon cup (3.0, undersized vs ≈ 5), the visible eye's bezel, 14–19 recessed stripe cells 0.5 deep. The far eye is hidden (reading symmetry none); the diamond halo is #67's | ✅ (cabochon size ↓) |
| CB13 | enamel groove around the table | Round 1: 7 cells, 11 mm², in fragments, some in the shoulder shadows. **Now one continuous channel along the table edge** (closed-groove fit, below); nothing on the shoulders | ✅ (lettering is #76's) |
| CB16 | 2 pear emerald eyes in prongs | Both, in shaped seats with prongs at the points and shoulders | ✅ |
| CB17 | pear eyes, onyx/lacquer links (pair) | The pair is fused into one object (pose IoU 0.39): one eye, lacquer misread | ❌ needs the pair split first |
| CB21 | 2 pear eyes, onyx nose | The visible eye's bezel; the nose was not found | ❌ nose missing |

**#75**

| Piece | Hidden | What the engine did | Judge |
|---|---|---|---|
| CB04 (near vertical) | bypass shank | The AI's bypass is kept: an open shank is the design, not a convention | MATCH |
| CB05 (side) | far side | Nothing to infer: the body-as-shank is visible (the photo arc test). The tiger profile is in the single-image mesh | MATCH |
| CB06 (top) | shank | No finger hole could be fitted without cutting the figure: the AI's thin loop shank is kept | PARTIAL (pavé, shank not convention) |
| CB08 (top) | shank | Face without a shank → closed `wide` D-section shank (4.0 × 1.6 → face width × 2.4) under it. ID from the face (20, clamped; the order sets it); +7.9 g, back not hollowed | MATCH |
| CB09 (front) | leaf, back petals | Both leaves already in the single-image mesh; multiview adds a third. Single kept | MATCH |

## Limits and follow-ups

- **Small dark features on textured metal:** spikes and pavé facets are still read as stones sometimes (CB03
  nose). On a framed piece the groove fit drops the shoulder reflections (CB13). The colour classes need a texture/shadow test, or the
  vision reading's stone positions.
- ~~**Continuous thin grooves** (CB13) come out fragmented.~~ Fixed by the closed-groove fit (next section).
- **Pairs fused into one object** (CB17) defeat the pose. They need the pair split (#71/#78) before stones and
  inlays.
- **Cabochon size** comes from the AI lump; on CB05 the lump is the rosette's top, so the cup is undersized.
- **The CB08 shank adds 7.9 g.** CONVENTIONS hollows signets from the back; that is the lightening module's
  job (#41).
- **The judge's own photo-matched view** (`tools/bench_complex.judge_sheet`, `judge.silhouette_match`) limits
  roll to ±40°. Side and top photos then show a misleading view; `photo_map` searches ±90° and refines at the
  photo's resolution. Moving the judge sheet to `photo_map`'s pose is a small follow-up for the judge.


## Closed grooves (CB13, 2026-10-21, builder-a)

A groove framing a signet table is one closed band, but the photo shows it in pieces: where the polished rim
mirrors the light the groove reads gold, and the dark mirror reflections on the shoulders read as black blobs beside
it. Cut blob by blob, CB13 got 7 fragments (11 mm²) and cells on the shoulders, and castability thickness went
PASS → WARN. Now (`engine/inlays.py`):

1. **Photo: one loop** (`fit_loop`, used when the reading names a groove/border or the head is a signet table).
   RANSAC fits one ellipse to the centre lines of the long dark arcs (≥ 25 % of the piece long). It is accepted
   only if ≥ 60 % of its perimeter lies on dark pixels, it lies on the piece, and its semi-minor axis is ≥ 10 % of
   the piece. The band is the ellipse ± the measured half width. Dark blobs outside the frame are mirror
   reflections and are dropped; inside it they are engraving when the reading has an engraving technique.
   CB13: one band, 79 % of the loop dark (the right side is glare), no shoulder cells.
2. **Mesh: the table edge** (`groove_cell`). The pose puts the photo band on the mesh only to a few tenths of a
   mm, and a band cut there straddles the table edge and leaves slivers (tried: thickness WARN, p5 0.27 mm). So
   180 radial profiles across the band find the table edge on the AI mesh: the first drop of ≥ 0.5 mm within
   0.4 mm from the table outwards (engraving is ≤ 0.3 deep; the piece's outer edge comes later). One ellipse
   through those edges (outliers > 0.15 mm dropped) is the groove's inner wall. CB13: 180/180 edges, median
   0.044 mm off the ellipse.
3. **One cell**: the annulus from that wall outwards, as wide as the photo shows (≥ 0.6 mm, so the cell keeps a
   floor), with one flat floor 0.5 below the lower of the table and rim levels at its shallowest point (0.5–0.78
   deep round the loop; KB champlevé 0.5–0.7). The fill solid goes on the 3DM Inlays layer as one enamel cell.
   When the mesh shows no clear edge, the band falls back to the per-piece cells, with the reason recorded.

| CB13 | Round 1 (per blob) | Groove fit |
|---|---|---|
| Cells | 7 fragments, 11.0 mm², some on the shoulders | **1 continuous cell, 22.0 mm²** |
| Castability (after) | WARN; thickness WARN | WARN (flow, as before); **thickness PASS**, p5 0.89 mm |
| Judge details | 2 | **3** (verdict PARTIAL: the legibility gate, lettering is #76's pass) |

Self-check: `engine/test_inlays_groove.py`. A synthetic tilted signet photo with a groove broken twice by glare,
two shoulder reflections and engraved strokes. Result: one groove region, the centre line within 0.26 px,
100 % of the planted groove covered at 1.1× its area, no shoulder or stroke cells, and no loop invented for a
reading without a groove.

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

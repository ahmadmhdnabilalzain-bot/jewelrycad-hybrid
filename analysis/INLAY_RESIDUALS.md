# Inlay residuals from #69 (issue #193): CB03, CB21 (CB05 too) and CB17 done

Builder C. Only cached meshes were used (release `bench-complex-v1`, repaired STLs), and 0 Tripo credits were
spent. The blind holdout was never touched. The vision judge (this Claude session, ledger #35) read the
detection overlays and the close-up sheets of `tools/evaluate_inlays_hidden.py`.

## Answer

| Piece | Before (#116) | Now | Castability |
|---|---|---|---|
| CB03 hedgehog | eye 1 right; "eye 2" on a facet sliver; nose on a black facet shadow on the body | **both sapphire eye bezels and the black-diamond nose seat on the face** (eyes z ≈ ±1.0 across the face plane, nose on the plane ahead of them) | WARN → WARN |
| CB21 panther cuff | one eye (reading symmetry `none`, so no mirror) | **two eye bezels, the far one inferred** (`source: mirror`) from the head's own plane; no nose holder, which is right (the snout tip is pavé at this angle) | WARN → WARN |
| CB05 tiger (side view) | one eye | **the hidden far eye inferred** in its socket, from the head's own plane | WARN → WARN |
| CB17 pair | one fused pose (photo IoU 0.41); one eye; 3 onyx cells, 1.6 mm²; red lacquer read as black | **split into its two earrings**, each with its own pose (photo IoU 0.80 / 0.76). **Both eyes on each head**: copy 1's far eye from its head's own plane, copy 2's borrowed from copy 1 (`source: pair`). **Onyx and lacquer cells on both copies** (onyx 2 + 2, 4.8 mm²; lacquer 1 + 1, 2.7 mm²) | WARN → WARN; thin area 0.70 → 0.67 mm², tips 1 → 1 |

On the other bench photos, `inlays.detect` returns the same regions as before. That covers CB01, CB04, CB05, CB06,
CB08, CB09, CB13, CB16, CB17 and CB21, compared region by region against the #116 code.

## 1. CB03: why the facets won, and the fix (`inlays.detect`)

The strict colour classes do not see either real stone:
- **The far eye** is a navy sapphire seen edge-on. It reads S ≈ 0.22, below the 0.28 blue floor.
- **The nose** is a black diamond that mirrors the white metal. It reads V ≈ 0.37, above the 0.30 black cap.

So the group took the best of what was left: a facet reflection (blue, S 0.35, 5.5 : 1) and a black facet shadow
1,100 px down the body. A colour threshold alone cannot fix this, because the sliver is more saturated than the real
eye. Shape and the face layout decide instead:

- **Sliver test per cut** (`MAX_ASPECT`). A round stone is at most 3.5 : 1, even foreshortened at about 72° with its
  bezel shadow. Long cuts are allowed more (pear 4.5, marquise 5.5, baguette 8).
- **Weaker colour, only to complete a group** (`stone_colour_relaxed`: S > 0.2 for chromatic stones; for black,
  V < 0.45 and below 0.55 × the median). It is used only when the strict pass leaves the group short, under these
  conditions:
  - the strict picks are kept;
  - a pair is accepted only as a pair that passes the pair test;
  - a weak blob within one stone diameter of a stone already found is rejected. That blob is the stone's own
    reflection in its collet: CB05's emerald throws one just under the cabochon.
- **A nose sits with the eyes of its face** (`_face_ok`, `_is_nose` from the reading's role or setting detail). It
  must be 0.3–1.8 eye spacings from the eyes' midpoint and not past either eye along the eye line; the candidate
  nearest 1 spacing wins. On CB03 the nose is 1.31 spacings away and the facet shadows are 2 or more. When the photo
  shows no nose (CB21), no holder is placed.

## 3. CB21: a bilateral head on a piece that is not symmetric (`inlays.local_mirror_plane`, `_mirror_head`)

The cuff as a whole has no mirror plane, so the reading says `symmetry: none` and `_mirror_missing` never ran. The
head has its own plane, and it is fitted from the head's surface:

- **Search.** The plane is fitted inside balls of 3, 4.5 and 6 × the eye size (5–14 mm) around the seen eye. Each
  ball is re-centred on the eye's foot on the current plane, so it moves onto the head. Each pass:
  - tries 300 normals with 5 offsets;
  - refines the 4 best directions, alternating the offset and the normal;
  - keeps the eye ≥ 0.75 × its size off the plane, because it is one of a pair. Without this rule a smooth skull
    has many near-symmetries.
- **Score.** Each candidate is scored by the mean of the best 75 % of the mirror distances, capped at 0.25 × the
  ball radius. The trimmed mean keeps the body the ball takes in from deciding the plane. Each ball's plane is then
  scored again on one common set (the surface within the middle ball), and the best one is kept. A small ball can
  lock onto a near-symmetry of the skull alone, and a big one onto a fit to the body.
- **Guards:**
  - the plane's error must be ≤ 4.5 % of the ball and ≤ 0.45 of a typical plane's;
  - the surface around the seen eye (1.5 × its size) must mirror onto matching surface, within 2.5 × the sample
    spacing there;
  - then `_mirror_missing`'s own guards apply: metal must be within 1 mm, and the photo must not show plain metal
    at the spot.
- **Snap.** The inferred stone is centred on the AI's own eye lump when one of the stone's size is there.

`_mirror_head` runs for figurative readings (`style.figurative*` or `relief.figurative`) with an eye pair, one eye
found, and no global plane. Rings marked `mirror` keep `hidden_sides.mirror_plane`.

| Head | Plane fit | Gain | Around the eye (× spacing) | Result |
|---|---|---|---|---|
| synthetic bilateral head on a bent body, arbitrary rotation | 0.05 mm (0.13° off the true plane) | 0.12 | 1.5 | far eye **0.105 mm** from the planted one, snapped to its lump |
| synthetic one-eyed profile head (skewed skull, one ear, offset snout) | 0.09 mm | 0.18 | **5.4** | rejected: no eye invented |
| CB21 (Tripo mesh, 68 mm cuff) | 0.05 mm | 0.13 | 1.3 | far eye at z −2.69 mirroring +2.64 (head plane = the cuff's mid-plane) |
| CB05 (Tripo mesh, ring) | 0.05 mm | 0.12 | 1.1 | far eye at x −3.05 mirroring +3.11 |

The local test is measured in units of the sample spacing because the raw millimetres depend on the piece's size.
300 k samples are about 0.1 mm apart on a cuff and 0.05 mm apart on a small piece. In mm, CB21's real bilateral head
(0.06) read the same as the synthetic one-eyed head (0.09 at half the spacing).

## 2. CB17: a photo of a pair (`inlays.run_copies`)

Tripo modelled the pair as **two separate bodies**, and the photo mask has two objects. One pose cannot fit both
(photo IoU 0.41). So when the reading says `view.copies` ≥ 2:

- **Split.** `split_copies` takes the photo objects and mesh bodies of at least 25 % of the largest. It needs n of
  each, otherwise it returns None and the whole piece runs as before. Smaller bodies join the nearest copy.
- **Assign.** A pose is fitted for every body × photo object (`fit_pose(..., mask=)`). The assignment with the best
  total outline IoU wins, except that **a mirrored pair ties on outline**: body A turned round has body B's outline.
  On the synthetic pair both assignments score 1.908. So among assignments within 0.03 IoU per copy, the one whose
  interior edges agree (`edge_score`) wins: 0.479 against 0.339 on the synthetic pair.
- **Per copy.** `detect`, `place` and `build` run per copy with `per_copy(spec)`. The reading's counts describe the
  whole photo (6 drops = 3 per earring), so they are shared out; a face keeps its 2 eyes. The meshes, stones, inlay
  solids and reports are merged, and each row carries its `copy`.
- **Colour of polished plaques.** Polished onyx mirrors the studio: CB17's bars read V 0.29–0.35 at S 0.24–0.28
  (blue-grey), and one of them is classed *blue* by the strict classes. The red lacquer reads S ≈ 0.5, under the 0.55
  red floor. Inlays of a polished material (`POLISHED`: onyx, lacquer) now also take the relaxed colour evidence;
  enamel is unchanged. A link group's `setting_detail` that names a colour with lacquer ("onyx / red lacquer bars")
  makes that colour a lacquer inlay. Across the 12 bench photos, only CB17's regions change.
- **A rim to the face's edge.** Cells kept their wall from other cells only. On CB17's thin links, a cell running to
  the side of a link left a knife rim: castability counted 8 tips and 5.41 mm² under the fail floor. A cell now
  also keeps `wall` from where the surface turns down past the level within the cell's depth and tilts more than
  37° from the cell (`SIDE_COS` 0.8: a link's side, steep or rounded). On a synthetic 3 mm link, a full-width onyx
  region leaves a 0.56 mm rim (before: −0.07, cut through the side). A 60° test still left 4 tips (2.16 mm²) where
  CB17's links round off; at 37° castability is back to the uncut piece's numbers. On the test dome the tilt within
  the depth window stays under 25°, and its cells are unchanged (51.55 → 51.42 mm²).

| CB17 | Pose (photo IoU) | Eyes | Inlays | Thin (mm² under fail, tips) |
|---|---|---|---|---|
| whole (#116) | 0.41 | 1 | onyx 3 cells, 1.6 mm² | 0.7 → 0.7, 1 → 1 |
| per copy, no rim | 0.80 / 0.76 | 2 + 1 | onyx 3 + 3, 14.6 mm²; lacquer 1 + 1, 3.3 mm² | 0.7 → 5.41, 1 → 8 |
| per copy, rim at 60° | 0.80 / 0.76 | 2 + 1 | onyx 3 + 3, 6.5 mm²; lacquer 0 | 0.7 → 2.16, 1 → 4 |
| per copy, rim at 37° (this PR) | 0.80 / 0.76 | 2 + 1 | onyx 2 + 2, 4.8 mm²; lacquer 0 | 0.7 → 0.69, 1 → 1 |

CB13's groove cell is unchanged with the rim (one cell, 21.96 mm², thickness 0 mm² under the fail floor). Copy 1's
close-up shows both eye bezels on the head, one each side of the nose ridge.

### Copy 2's far eye: borrowed from its partner (`inlays._lend_pair`)

Copy 2's own head mirrors at 3.0 × the sample spacing around the eye, against `EYE_LOCAL` 2.5. Real bilateral heads
read 1.1–1.9 and a one-eyed profile head 5.4, so the threshold stays. But a pair is one design twice, so copy 1 (which
has both eyes) lends its pair:
- **One design?** `pair_map` registers copy 1 onto copy 2 as is and mirrored (principal axes × 24 turns, then ICP),
  and the trimmed mean distance must be ≤ `PAIR_ERR` (2 % of the size). CB17 reads 0.016; a plain block in copy 1's
  place reads 0.065; the synthetic mirrored pair reads 0.002.
- **The head, not the body, places the eye.** The two AI earrings agree only to about 0.8 mm overall, and the global
  map put the borrowed eye 6.5 mm from copy 2's seen eye (the pair's eyes are 3.8 mm apart). `_head_map` refits on
  the head: copy 1's surface within 3 × the eye size of each of its eyes, moved so that eye sits on copy 2's seen eye,
  ICP onto copy 2's head, measured in units of the sample spacing (as `EYE_LOCAL`). On CB17 the mirrored fit reads
  1.5 × the spacing and the unmirrored one 8–18 ×, so the pair is mirror images, as earrings are.
- **Guards.** The fit must be ≤ `EYE_LOCAL`, copy 1's matching eye must land within one eye size of the seen eye
  (1.09 mm on CB17), and the borrowed stone keeps `_mirror_missing`'s metal and photo checks. Those checks are now
  one path, `_set_mapped`, for mirror planes and pair maps alike.
- **A latent bug, fixed.** The photo check unpacked `pose.project` wrongly and raised whenever the mapped position
  was in view. Every earlier mirrored eye was hidden, so it never ran.

### The red lacquer bars: one plaque read as two materials (`inlays._merge_plaques`)

The lacquer was not lost to the links' width. On copy 2, the top middle bar's red edge became a lacquer region and its
mirror-dark centre an onyx region: 69 % of the onyx samples lie within 0.3 mm of the lacquer's. Each cell kept `wall`
from the other, and neither survived (3.5 mm² of lacquer → 0). Copy 1 has the same thing (70 %). A polished plaque
mirrors black but cannot show a hue it does not have, so when two polished regions of different materials lie on one
face (`PLAQUE_SHARE` ≥ 50 % within `PLAQUE_D` 0.3 mm), the black one joins the coloured one. Plaques with metal
between them stay apart (the synthetic onyx plaque 1.5 mm away does). Only CB17 has two polished materials among the
bench readings, so nothing else changes.

| CB17 | Eyes | Inlays | Thin (mm² under fail, tips) |
|---|---|---|---|
| per copy, rim at 37° (04:46 run) | 2 + 1 | onyx 2 + 2, 4.8 mm²; lacquer 0 | 0.70 → 0.69, 1 → 1 |
| **+ eye from the pair, one plaque (this run)** | **2 + 2** | **onyx 2 + 2, 4.8 mm²; lacquer 1 + 1, 2.7 mm²** | **0.70 → 0.67, 1 → 1** |

The delivered mesh is watertight (1,181 mm³). The curved left bar's lacquer still splits into flat pieces under
`MIN_CELL_AREA` along the AI's narrow, twisted link. A rebuilt link (#194) would give it a full plaque.

## Self-checks
- `engine/test_inlays_face.py` plants the CB03 traps and checks that the detector takes both eyes and the nose,
  never the sliver or a facet. It also checks that a hidden nose gives no holder, that the strict path is
  unchanged, and that CB05's collet reflection is never a second eye.
- `engine/test_inlays_pair.py` also covers the pair loan: with one eye of copy 2 removed, the borrowed eye lands
  0.007 mm from it, and a block in copy 1's place lends nothing. Its one-plaque case is a polished plaque read red
  at its edge and black in the centre: it gives one lacquer cell of 22.9 mm², where the two regions gave none, and an
  onyx plaque 1.5 mm away stays onyx.
- `engine/test_inlays_pair.py` uses the dome of `test_inlays.py` and its mirror image as two bodies in one photo.
  Each copy's eyes land within 0.05 mm, both copies get stripe cells, the counts are shared out, and neither one body
  nor a touching photo is split. Its link-rim case (a full-width onyx region on a flat link keeps `wall` to the sides)
  fails without the rim.
- `engine/test_inlays_head.py` uses a bilateral head on an asymmetric body at an arbitrary rotation (plane, far
  eye, snap to the lump), plus a one-eyed profile head that gets none.
- `engine/test_inlays.py`, `test_inlays_groove.py`, `test_hidden_sides.py` and `tools/test_inlays_hidden.py` are
  unchanged and pass.

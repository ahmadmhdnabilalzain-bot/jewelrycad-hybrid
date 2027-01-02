# Pieces in parts: what the split sign-off says, piece by piece

Branch `claude/night-parts`. Code: `engine/bench/split.py`, wired into `checklist.sign_off`. Test: `engine/bench/test_split.py`.

## Findings per piece

"Declared" means castings added by a script for the check; no builder's `build.py` was changed for it.

| Piece | Split answer | Full sign-off with castings | What a builder has to do |
|---|---|---|---|
| N7 | must be split (feeding, stones) | run: not castable. Feeding (also part `bangle_top` alone), 4 seats cut for casting in place, hinge not in `model.Piece.hinges` | nobody assigned |
| rehearsal_r6 | must be split | run: not castable, 129 failures: thin plume walls and webs, stones not seated or held, jump rings standing in gold, wall, small hole, size, links | "pieces 5" |
| rehearsal_r7 | must be split | run: not castable, 66 failures: setter access (38), 2 stones below seat, wall 0.416 mm, no `Order.length_mm`, links | "pieces 5" |
| rehearsal_r4, rehearsal_r5 | already in parts | not run | "pieces 5" |
| rehearsal_r3 | one casting (split check only) | not run | "pieces 5" |
| rehearsal_r2 | must be split | not run | declare castings |
| rehearsal_r1 | refused undeclared (gap 0.150 mm), passes declared | run as `as built`: PART 1 and 2 of 2 (46.68 + 45.72 g) and the picture written, nothing refused for split, delivery or joints; not castable for a nick 0.03 mm deep in `casting_01` | `castings='as built'` |
| met451447 | refused undeclared (gap 0.281 mm, drain), passes declared | not run | declare castings |
| glbr0031 (`claude/night-piece-4` 1da75aef) | with its own castings: bare, refused by shape (box and two links, their wire bars left out); with the grooves named, all 30 bodies matched; a tongue at 1.02 refused | not run | name the grooves as the 4th element of the `clasp_box` and `links` castings |
| H5, met446732 | already in parts | not run | declare castings if they ship more than one STL |

The N7, r6 and r7 runs were made before the wrapped-cell fix. Their counts include false "stone row not on the sheet"
lines (20 of r7's 66, 1 of r6's 129). None of the three was refused for split, delivery or joints.

## For the web step (web/ untouched on this branch)

1. A piece in parts signs into `<design> PART n OF m ... .stl` files, a `... JOINED - NOT FOR CASTING` stl and 3dm, a picture
   `<design> PARTS APART.png` and the pdf; `sign_off`'s `files` names the parts `stl_<casting>` and the picture `parts_picture`.
2. `web/lib/types.ts` `deliverables` needs a list of part files beside stl, 3dm and pdf (or one zip of parts, list and picture).
3. `web/lib/jobs.ts` `publicFiles` and `productionNames` must serve them after payment; `engineReports.ts` must require them.
4. `engine/contract.py` `build_result` must then pass them on, and the refusal in `engine/handed_over.py` comes out.
5. Until then `handed_over` refuses to sell a piece in parts; the sign-off itself does not refuse.

## Weak, and not done

- The app sells one stl, 3dm and pdf (`web/lib/jobs.ts`). A piece in parts is now stopped at `handed_over` with that reason,
  rather than sold as its joined file. Selling the part files needs `web/`, which this branch does not touch.
- `tools/proof_score_check.py` reads a parts folder by its JOINED file. It checks the lighter version with the standard
  castings, so a lighter delivery in parts is refused there by shape.
- Polishing access at a joint is not measured; the sheet says so.
- How well a seam can be JOINED (contact area, locating, strength) is not yet judged: the lead's seam rule is next.
- The shape rule's 0.05 mm is our judgement (`split.SHAPE_MM`), as is the 0.4 mm "taken to move" distance (the lead's rule).
- The parts picture is a flat-shaded drawing, not a render, and has no dimensions (none asked for).

## Seams (lead's rule, 12:03Z)

- Done: each soldered or welded seam says its contact within 0.05 mm; a remark where the two can still slide or turn on
  each other (first order, at the contact); stones marked set before a part ask for laser or a heat shield. Planted:
  flat butt (remark), keyed peg (none), round peg (remark).
- Not done: the strength figure (needs a sourced solder or weld strength of gold and a load; table first).
- Weak: located is read from small motions only, so a shallow chamfer or a loose fit over 0.05 mm is not judged; declared
  castings that are laid apart for casting have no contact to measure; the rule has not been run over the stored pieces.
- Threaded: the sign-off follows `split.threaded` (can the two be slid apart). `joints.check._threaded` asks only whether
  one passes through an opening, to set how far that gate searches. They differ for a rod that slides out of an eye.

## Parts 2 (branch `claude/night-parts-2`)

- A remark's 'joint' counts only where two cast bodies lie within 0.05 mm and no link, hinge or closure moves one of the
  two (`split._faces_to_join`). Closest distance only: two bodies touching at one point count. Stored pieces not rebuilt.
- The light hinged bangle's `split` refusal was false: the fit slid `bangle_bottom` along its own curve (0.005 mm off as
  it lay, called 0.16). `_differs` now judges the pose as it lies first. The standard castings against the light bodies
  are still refused for `bangle_top`.
- The light bangle is still refused: nick 0.028 mm deep in `bangle_top` at [29.8, 1.3, 6.0]. Not examined.

## Weights count the bought parts (judge's find on rehearsal_r2)

The sign-off weighed the STL alone. Chains, jump rings and pins are declared as `findings` (3DM only), so they were in
no weight and no quoted price. Now: `split.bought_mm3` (what the casting does not already hold); `sign_off.json`
`bought_g`; `weight.bought_g/gold_g/total_g`; the sheet says castings, parts and total apart; the light version's saving
and `handed_over`'s grams include them. `grams`/`cast_g`/`melt_g` stay the castings.

Recomputed 18k grams (old = the committed sign_off on claude/night-piece-4 at 7dde29ee; new = old + parts weighed from
today's builder with a blank photo). Not re-signed: the committed files still say the old numbers.

| piece | old g | new g |
|---|---|---|
| H5 | 2.693 | 4.332 |
| N5 | 0.909 | 1.008 |
| N6 | 1.697 | 1.902 |
| N7 | 44.528 | 44.604 (its signed file lists no parts: sign again) |
| glbr0031 | 28.214 | 28.251 (builder has changed since it was signed) |
| met446732 | 53.399 | 53.852 |
| met447021 | 10.353 | 10.734 |
| rehearsal_r1 | 92.395 | 92.602 |
| rehearsal_r2 | 17.667 | 18.577 |
| rehearsal_r3 | 14.626 | 14.829 |
| rehearsal_r5 | 71.57 | 89.97 |

Not recomputed: neck10010 (its chain is read off the photo); CB05, CB17, CB23 (parts in the signed file, no builder in git).

A part is the order's gold unless its mesh says otherwise (`mesh.metadata['metal']`: a key of export.METALS, or `steel`
at 7.85, the handbook value); another metal gets its own line and stays out of the gold weight and the price.
A loose part of `assembly.hardware` that the casting, `findings` and fills do not hold is a remark by name, "not in the
weight" (`split.not_weighed`, by place only: by size a twin ring would hide a missing one). Run on rehearsal_r2, r5, N7,
met446732, glbr0031: only the parrot's six cement fills are named. met238030 has no committed weight; its pin stem is 0.41 g.

The declared metal crosses `jeweller/handover.py` pack/unpack (`metals`); an unknown metal is refused there.

Weak: no builder declares a metal yet. A part worn somewhere else than its finding lies would be named wrongly.

## Seam strength: the numbers, before any rule (lead's (c))

Floor used: 350 MPa for a soldered joint (EN ISO 9333) and the same for a laser weld (DIN 13972-2), both as cited by
Knosp, Holliday and Corti, Gold Bulletin 36/3, 2003, "Gold in Dentistry" (link.springer.com/content/pdf/10.1007/bf03215496.pdf).
Dental standards: taking them for jewellery is our judgement. Load compared with: 49 N (a 5 kg snag), our judgement.

| piece | joint | seam | contact mm2 | located | N if the whole face is fused |
|---|---|---|---|---|---|
| rg154 | laser welded | ring to flower | 1.85 | yes | about 650 |

The only stored soldered or welded seam (N7, rehearsal_r6, rehearsal_r7 name no such joint). Read with care: a laser
weld fuses spots round the edge, not the whole face, so 650 N is a ceiling, not the weld's strength; a fused area under
0.14 mm2 would fall below 49 N. Built with a stand-in photo. The judge measured three faces of 0.9 mm2 in all on an
earlier rg154; this measure (faces within 0.05) gives 1.85. The sheet says for every soldered or welded seam: contact within 0.05, located yes/no, what fuses (solder: the whole
face; laser: within 0.3 mm, our figure, of the mouth a straight beam reaches) and about how many N, RISKY under 49 N,
"dental standard, estimate, not tested". No refusal.

rg154 checked on both written STLs built from its own photo (gate-meshes rg154.input.png): within 0.05 = 1.87 mm2 from
the ring (2.15 from the flower; plane slicing 1.6 to 1.9); on flat facets 0.6; truly touching (<= 0.002) 0.30. 1.14 of
the 1.87 sits at a gap of 0.02 to 0.03: the peg walls and the keyed face, which solder fills and a laser does not reach.
Laser estimate: 1.23 mm2 from the ring (about 430 N), 1.7 from the flower. The table's 1.85 was on a stand-in photo.

# Stones: set before or after casting

Owner of the rules: `engine/stone_policy.py` (rows in `knowledge/expert/stone_types/rules.csv`). A finished piece is
checked by `engine/bench/stone_plan.py`, which `checklist.sign_off` runs from the order:

    Order('ring', '18k', 'rose', inner_diameter_mm=17.35, stone='cz', before_casting=False)
    rep['stone_plan']   # rows (per stone kind: way, why, tool, seat allowance, heat, shrinkage), steps, notes, problems

## Which way
- **After casting (the default).** The setter cuts the bearings. Works for every stone, size and setting. Seats are
  `seats.*` with `cast_in_place=False`: nominal cone rim 0.74 x D, through-hole, straight prongs left long.
- **Before casting** (pressed into the printed resin): only heat-safe stones, up to the size limit (CZ 8 mm, moissanite
  6, lab corundum and spinel 5, diamond, ruby, sapphire and garnet 3; ST-E05), never bezel, collet, tension or
  invisible (CIP-037, CIP-031), never large or expensive stones (CIP-038). Never: emerald, opal, tanzanite, topaz,
  amethyst, peridot, aquamarine, tourmaline, and black or blue diamond.
- **Rose gold cast in place is high risk** (the early quench it wants cracks stones, CIP-050). Choose after.

## Tool and allowance at the bench (after casting)
| Setting | Tool | Seat allowance in the file |
|---|---|---|
| Prong, shared-prong cluster | 90 degree bearing bur, about 0.4 x stone, a third into each prong (SPB-015/017/002) | none: nominal seat |
| Pave, bead | setting bur of the stone size or slightly under (PV012, PV-036) | none |
| Bezel | setting bur, then the lip is pushed over (BZ-023) | none |

Shrinkage: about 1 % for gold (alloy.shrink.allowance.morris). Files are true size; `shrink_factor` scales on request.

## Cubic zirconia cast in place, worked through
| What | Value | Row |
|---|---|---|
| Seat | the stone's own shape, girdle + 0.03 mm, cut after the prongs (they are notched by it) | CD-070, CIP-035 |
| Prongs | modelled closed over the stone, nobody sets them later: `seats.*(cast_in_place=True)` stands each tip in its set position (`bench_setting/engine_defaults.yaml` `set_over_girdle`). 0.12 mm over the girdle is only the least overlap any retainer may have (a pavé bead is held to that one), not a prong height to model | ST-E06 |
| Girdles | 0.10 mm apart, never touching | CIP-029/030 |
| Under the stone | open through-hole, 0.4 mm or more, never blind | CIP-031/032/034 |
| Resin | its maker's low-temperature schedule; the standard 740-750 °C burnout destroys stones | CIP-024 |
| Investment | stone-in-place gypsum, **no boric acid** (dulls CZ), not phosphate-bonded | CIP-023 |
| Burnout | 630 °C at most | ST-E07 |
| Flask at the pour | 600 °C at most; raise the metal temperature, not the flask, to fill | CIP-014 |
| Quench | none: cool in the flask 60 min or more, knock out cold | CIP-016/017 |
| Coloured CZ | can darken in a reducing atmosphere: heat-resistant grades | CIP-062-064 |
| Plating | not in the knowledge. Decided: plate after casting and polishing, as for any piece; inspect every stone first | |

After casting, inspect every stone (cracks, clouding, frosting), tighten prongs, polish.

## Diamond and others
| Stone | Before casting | Flask max | Boric acid |
|---|---|---|---|
| Diamond (natural, lab) | with care, 3 mm, clean stones | 530 °C | yes |
| Moissanite | yes, 6 mm | 600 °C | yes |
| Sapphire, ruby | with care, 3 mm | 600 °C | yes |
| Lab corundum / lab spinel | yes, 5 mm / with care, 5 mm | 600 °C | yes |
| Garnet | with care, 3 mm | 600 °C | yes |

## What the check measures on the delivered mesh
Before casting: stone volume inside metal (a printed seat must take the stone), a free way under the culet, metal over
the crown, girdle gaps. After casting: a seat already closed over the crown is refused. Limit of the check: it reads the
geometry, not the stones the factory bought; buy them before printing and test-fit a printed seat (ST-E04).

## Pave on sculpted skin
Tool: `bench.pave` (its first page shows the run). For every coat of stones on clay: animal, cheek, snout, petal, dome.
Flat plates, bands and straight rows on a band stay with `seats.pave_field` and `cad/rows.py`.

    coat = pave.Field('coat', (clay.patch(form, cam, OUTLINE),), (1.5, 1.4, 1.3, 1.2, 1.1, 1.0, .9, .8), lay='centres',
                      at=clay.pick(form, cam, clicks), seen_mm=diameters)
    form = pave.iron(form, [coat], free=(eye_plate, nose), mirror=plane)       # before any line is carved
    laid = pave.pave(form, [coat], order, free=(eye_plate, nose), mirror=plane, metal=metal, bead_over_mm=.25)
    laid.report['problems']        # must be empty; then laid.metal and laid.stones go into the Piece

1. **Region and free places** are parts of the clay. A `Patch` takes only the skin the camera sees; a `Ball` or `Box` also
   takes the back of a thin wall, so keep its far side out. Skin that meets metal within 9 mm in front of it is left out by
   itself: no setter reaches it. With a mirror give everything on the half the photo shows.
2. **The lay is read off the photo**, not chosen: `honeycomb` (`along` = direction of its rows), `rows` (one
   `clay.trace_line` per row), `centres` (stones clicked one by one, each with its diameter; the only lay for mixed sizes).
   One `Field` per area with a size or lay of its own; all fields are settled together.
3. **Sizes** are calibrated (`seats.MELEE_MM`), the photo's first, then the fillers: `pave.fillers(1.2)` gives 1.2, 1.15, 1.1.
   A clicked stone gives way `gives_mm` at most (0.15; 0.05 for an eye, 0.3 for a coat clicked by hand), fillers do the
   rest and take the ground between. Girdles stand 0.10 mm apart.
4. **`metal`**: the solid with its inlays, engraving and finger hole. Left out, the clay is finished here.
5. **Beads**: 0.35 to 0.45 mm, shared, three or more over every girdle. Their height is `seats.pave_bead_height`; on a photo
   with flush beads that looks like bristles: `bead_over_mm=.25`, and `.15` where the outline must stay smooth (still holds). `bright_cut_mm=.3` draws the bright line round the field
   when the photo shows one. `grains=True` sets a raised grain (0.25 to 0.40 mm) on every bare spot left between the
   stones, when the photo's ground is all beaded; a 0.25 mm grain is under a wax printer's wire, fine for resin.
   **Stones small and lost among beads** (what judges say first): `gap_mm=.07` (0.05 to 0.15; 0.10 is the default) and no
   `'round'`. Rows take one size, the largest that fits between their lines.
   `grains='round'` goes further: small grains ring every stone and bite its edge. Take it when the photo shows no bare
   gold in the field and the coloured stones' outlines look nibbled (look at the eye of an animal: eight bites, not four).
   **A coloured stone in the coat** (a sapphire eye): a field of its own over the same region, `lay='centres'`, one click,
   `click_materials=('sapphire',)`. It shares the coat's beads, and its material goes to `export.Stone` on both halves.
6. **Report**: `cover` (stone area / region area; 0.5 to 0.65 on tight curves), `clicked_over_the_outline` (these are pushed inwards and the row
   behind them loses a stone: widen the outline there by `over_mm`), `left_out_no_room` (stones of the lay
   that met a neighbour or the outline: move the click or the outline), `left_out_unheld` (three beads had no room),
   `smaller_for_metal` and `left_out_thin` (under 0.35 mm of metal behind the seat: which stone took a smaller size or went; to
   keep it, `pave.thicken` before any line is carved),
   `grains`, `open_holes` and `blind_holes` (a hole stays blind where it would come within 0.35 mm of another hole or skin), `crevices_elsewhere` (under 0.13 mm, outside the field: widen that engraving yourself; it is among the `problems` too).

It refuses, with field and place: a field with under 0.35 mm of metal behind every seat, a `free` part that covers no skin,
clicks off the skin, sizes not in the table. Crevices under 0.13 mm in the field are closed.
- **Exact CAD forms with thin roofs and raised frames** (scales, tiles): pass `normal_mm=0.45` (the seat is squared to
  the skin close to it, not tilted by the frame's step) and `leave_out=True` (a stone short of beads
  on the finished metal is left out and counted in the report, never set). `scales.pave_faces` does both.

### When a full coat still fails
- **Too many stones** (`stones.count`): fillers also go on ground no lens sees. Rank the stones by the area the photo's camera
  sees (rays from points on each crown against the metal), take out the least seen until the count is inside the reading's
  error, and put the field's own metal back in their seats, cut free of the neighbours. Refilling 20 of 145 this way changed
  0.2 % of the picture's pixels. Never change the reading instead. Cast the rays a few stones at a time: all in one call
  took 10 GB.
- **Judge a pavé recipe on the whole piece at the sheet's size.** One petal, large and alone, favoured bigger stones with bare
  ground between; on the whole flower the same recipe lost the full look and was thrown away.
- **Larger clicked sizes do not give more cover**: stones that meet shrink again, and at a quarter over the photo's size the
  cover fell. Stay at the photo's sizes.
- **Grey stones in the sheet** are mostly its light: `render/bench_look.py` shows a stone the same soft room as the gold. Do not
  answer that with geometry.
- **The centre gets lost in a coat** unless its girdle stands over the pavé and its claws are few; measure its width
  against its cups on the photo.

## Is the pave the photo's?
Tools: `bench.stones_on_photo` finds the stones of the photo, `bench.stones_compare` lays ours beside them (first page of each
shows the run). One element, as a reader would name it, in as many outlines as it has parts: a leaf split by its rib is two.
Trace round the stones; bright metal inside the outline makes false stones. The build's stones are projected from the model.

| Number | Pass band | True copies (9) | Petals graded WEAK (2 rounds) | Leaves, 1 of 3 readers WRONG (2 rounds, 2 leaves) |
|---|---|---|---|---|
| stones, and so stones per mm2, build / photo | 0.75 to 1.4 | 0.85 to 1.14 | 1.38, 1.22 | 0.83 to 1.04 |
| cover, build / photo | 0.65 to 1.3 | 0.66 to 0.92 | 1.04, 1.01 | 0.69 to 0.75 |
| median size, build / photo | 0.75 to 1.25 | 0.78 to 0.92 | 0.90, 0.90 | 0.82 to 0.89 |
| size spread (log), build - photo | -0.15 to 0.2 | 0.02 to 0.09 | 0.17, 0.09 | 0.00 to 0.07 |
| pitch spread, build - photo | -0.2 to 0.1 | -0.08 to 0.06 | -0.01, -0.02 | 0.00 to 0.06 |
| widest bare circle, build / photo | up to 1.7 | 0.65 to 1.68 | 0.79, 0.96 | 1.06 to 1.62 |
| rows turned | up to 10 degrees | no rows | no rows | no rows |
| result | | 9 of 9 pass | 2 of 2 pass | **4 of 4 pass** |

A true copy is the photo's own stones as a person marked them, against the finder's: the finder's error alone. It draws
stones wider than a person does, so cover and size sit under 1 for a perfect copy.

**What it fails**, on 6 of those elements with 15 stones or more, damaged on purpose (made up, no reader saw them):

| Damage | How often it fails |
|---|---|
| 10, 20, 30 % of the stones gone, here and there | 77 %, 98 %, 100 % |
| the same, all in one patch | 88 %, 100 %, 100 % |
| every stone 10, 20, 30 % smaller | 67 %, 100 %, 100 % |
| every stone 20, 40 % larger | 0 %, 67 % |
| 30, 60 % more stones, each smaller, same ground | 94 %, 100 % |
| sizes mixed by 0.15, 0.3 (log) | 12 %, 72 % |
| stones moved by 0.1, 0.2, 0.3 of their diameter | 11 %, 47 %, 91 % |

**What it does not see.** The leaves one reader refused pass, the left one of the last round only just (cover 0.69, bare 1.62).
Against stones clicked by hand their cover is 0.98 to 1.09. The build's own notes name bare gold beside the ribs and beads too
large: beads and ground are not measured. No pave was graded WRONG by a majority, so every failing end of a band rests on
the damaged copies, and the row bands on drawn fields alone. In one round the back petals alone fail (1.52 times the stones)
while the petals as a whole pass: compare the element a reader would name.

### How far to trust the stone finder (`bench.stones_on_photo`)
Scored against a hand count by eye on three real photos (the photos and the clicks stay out of the repo). A find counts when
its middle is within half a stone of a counted one.

| Field | Counted | Found | False |
|---|---|---|---|
| petal 1 | 8 | 7 | 0 |
| petal 2 | 8 | 8 | 0 |
| leaf | 23 | 23 | 3 |
| coat on a cheek | 21 | 20 | 0 |
| coat on a narrow ridge | 6 | 6 | 0 |
| coat at a grazing angle | 17 | 16 | 4 |
| white on white, washed out (two fields) | 5 + 6 | refused | - |

94 stones, 80 found, 7 false; without the two refused fields 80 of 83. It needs 15 px a stone.

## A drilled pearl on its peg (`bench.pearls`)
`p = drilled_pearl(size, at, axis, baroque=0)`: `axis` runs from the metal into the pearl. Cut `p.seat()` from the mount,
then add `p.peg`; give `p.pearl` as a fill (`fills=(('pearl', p.pearl),)`): it is bought, so it is in the 3DM and the
pictures and never in the STL. Read the pearl's three sizes on the photo; `seed` picks which way a baroque one swells,
it does not copy the photo's outline. A pearl that hangs on a bought pin and touches no cast metal cannot be said in
`Piece`. Test: `engine/bench/test_pearls.py`.

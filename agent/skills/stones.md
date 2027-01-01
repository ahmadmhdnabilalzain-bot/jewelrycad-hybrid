# Stones: set before or after casting

Owner of the rules: `engine/stone_policy.py` (rows in `knowledge/expert/stone_types/rules.csv`). A finished piece is
checked by `engine/bench/stone_plan.py`, which `checklist.sign_off` runs from the order:

    Order('ring', '18k', 'rose', inner_diameter_mm=17.35, stone='cz', before_casting=False)
    rep['stone_plan']   # rows (per stone kind: way, why, tool, seat allowance, heat, shrinkage), steps, notes, problems

## Which way
- **After casting (the default).** The setter cuts the bearings, 40 to 50 % into the prong at the bench (GIA, PR-002; a
  seat modelled in the CAD file is at most 25 %, Stuller, PR-022; we model none). Works for every stone, size and setting. Seats are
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

**Reading a bezel-set stone off a photo.** What shows inside the rim is the opening of the FINISHED rim, after the lip
was pushed over: the stone is that opening plus the gold's cover on both sides (0.10 to 0.15 mm a side on the pieces we
draw set; no source). Drawing the stone at the opening makes it too small: 1.48 shown is a stone of about 1.7, not 1.4.

**A bezel or tray needs gold over the stone's edge** (`bench.held`, on the delivered file; the sign-off refuses). The lip
stands over the top of the stone's upright side: 0.15 mm for a flat-backed stone; for a faceted one the lip
`seats.collet_lip` draws (0.11 over the girdle at 1.3 mm, 0.16 at 2.5). At that height it is 0.12 mm thick or more.
Refused: more than 90 degrees without it in one stretch, or under 60 % of the way round. An open bezel in the photo
(half, bar) says `extra['open_bezel']`: two opposite ends, more than half the round between them. All ours, no source.

Shrinkage: about 1 % for gold (alloy.shrink.allowance.morris). Files are true size; `shrink_factor` scales on request.

Stock left above a stone's table is normal in a casting: the setter trims it. In the designers' practice files uncut bead
posts stand 0.67 to 1.27 mm over the table (2 files, 13 seats, stones about 1.1 mm; table taken as seat mouth + 0.17 x
stone). Claw heights were not measured.

## A fancy cut's seat in a plate or a sculpted form
`seats.fancy_seat(shape, L, W, frame, depth)` cuts it for every cut the 3DM draws (`export.CUTS`): oval, pear, marquise,
cushion, wedge, princess, emerald, radiant, asscher, heart, baguette, lozenge, trillion (a point at +x of `frame`). It
cuts the seat only; the claws or bezel come from `cad/heads.py`. Calibrated trillion sides: 4 to 16 mm
(`calibrated_sizes.csv` COL-088 to 098); its depth is `cut_proportions.csv` tr_depth_kd. No seat yet for kite or
briolette: no proportions for them in `knowledge/`.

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

## A full shared-prong eternity (`cad.eternity`)
`eternity.build(stone_d, id_mm)` is the whole ring: rounds 1.5 to 3.5 mm, 0.1 mm apart, all round an inside of 14 to
22 mm, on a band no wider than the stones, two claws with flat tips out at the edges of every joint, the side walls
cut out in a U under every stone, seats open to the finger. A stone is trimmed 0.1 mm at most to close the circle, else
the gap widens: print the asset's "said" line when it is there. It cannot be resized after: order the finger's size. Print "not compared with a photo of a real
piece". A half row across the top is `head.shared_prong` (`cad.row_head.ring`).

## Fancy-cut pave (`cad.fancy_pave`)
`fancy_pave.build(shape, L, W, id_mm, rows=2, arc_deg=120)`: princess, radiant, asscher or emerald stones (sides 1.3
to 3 mm, L round the finger) in 1 to 4 rows over 30 to 200 deg of the top, small beads at the corners (0.45 mm up to
2 mm stones, 0.6 at 3), shared where one bead reaches all its stones. The band it returns is as wide as the rows need,
with a thin raised bright-cut edge on both sides. Print "not compared with a photo of a real piece". Baguettes go in a
channel; rounds in `heads.pave_band`.

## A channel along any line (`cad.channel_path`)
Trace the middle of the channel in 3D at the wall top and give the surface's outward normal at each point:
`channel_path.build(points, up, 'round', 2.0)`; `count=` for the photo's number, `closed=True` for an eternity,
`along=` for a baguette, `drill_mm=` the host's thickness under the channel so the light holes open. Rounds and
straight-sided cuts 1.3-5 mm. Union the part with its host (`Assembly`), then `cad.setting_proof.problems(assembly)`
must be empty. A refusal says whether to open a bend, lengthen the path or widen the wall.

## A row of large stones across a ring (`cad.row_head`)
Three-stone, five-stone and the like, on a finger. Two constructions: `RH.SHARED` (claws shared between neighbours,
the stones follow the finger) and `RH.BAR` (stones level on a straight block with a rim each side and a bead pair in
every gap; its end stones must stay over the finger). Give the photo's count and each stone's size along the row,
then across it. From `engine/`:

    from cad import plan as P, quality as Q, row_head as RH

    lay = RH.fitted(RH.SHARED, 'round', 3, 5.5, 5.5, id_mm=17.32)     # cut, count, mm along, mm across
    asm = RH.ring(lay, band_w=2.1, band_t=1.7, karat=18)              # plain half-round band + the row
    metal = P.union(asm)
    report = Q.stone_checks(metal, asm.stones(), expected=3)          # report['pass'], report['problems']
    mesh = P.to_mesh(asm)                                             # Piece.metal
    stones = [s.to_export() for s in asm.stones()]                    # Piece.stones
    if lay.note:
        print(lay.note)                                               # smaller than asked: say so in the notes

`fitted` keeps the count. Stones that would run too far round the finger step down, and `lay.note` says from what to
what. A row nothing can fit raises `PlanGap`. On a band of your own, make its path with `RH.carry` and pass it to
`RH.build`. Small stones round a band are pave (`seats.pave_field`), not this.

A half or full eternity in a channel (two walls, the table flush with them) is `engine/channel_band.py`:

    import channel_band
    metal, stones, report = channel_band.build(17.32, 'round', 2.0, 2.0, 9, False, karat=18)   # True: all round
    assert report['solid']                             # report['stones'] and report['wall_mm'] say what was made

## Pave on sculpted skin
Tool: `bench.pave` (its first page shows the run). For every coat of stones on clay: animal, cheek, snout, petal, dome.
Flat plates, bands and straight rows on a band stay with `seats.pave_field` and `cad/rows.py`.

    coat = pave.Field('coat', (clay.patch(form, cam, OUTLINE),), (1.5, 1.4, 1.3, 1.2, 1.1, 1.0, .9, .8), lay='centres',
                      at=clay.pick(form, cam, clicks), seen_mm=diameters)
    form = pave.iron(form, [coat], free=(eye_plate, nose), mirror=plane)       # before any line is carved
    laid = pave.pave(form, [coat], order, free=(eye_plate, nose), mirror=plane, metal=metal, bead_over_mm=.25, fill=False)
    laid.report['problems']        # must be empty; then laid.metal and laid.stones go into the Piece

1. **Region and free places** are parts of the clay. A `Patch` takes only the skin the camera sees; a `Ball` or `Box` also
   takes the back of a thin wall, so keep its far side out. Skin that meets metal within 9 mm in front of it is left out by
   itself: no setter reaches it. With a mirror give everything on the half the photo shows.
2. **The lay is read off the photo**, not chosen: `honeycomb` (`along` = direction of its rows), `rows` (one
   `clay.trace_line` per row), `centres` (stones clicked one by one, each with its diameter; the only lay for mixed sizes).
   One `Field` per area with a size or lay of its own; all fields are settled together.
   **Rows seen on the photo need no traced lines:** marked stones into `centres` keep every row, size and spacing. `rows`
   is for a line of stones that was not marked one by one.
3. **Sizes** are calibrated (`seats.MELEE_MM`), the photo's first, then the fillers: `pave.fillers(1.2)` gives 1.2, 1.15, 1.1.
   A clicked stone seen more than one size outside `sizes` is refused: graded stones need all their sizes listed.
   A clicked stone gives way `gives_mm` at most (0.15; 0.05 for an eye, 0.3 for a coat clicked by hand), fillers do the
   rest and take the ground between. Girdles stand 0.10 mm apart. Clicked stones read too large for their places take the
   next size of the field down (`resized` in the report), so give `sizes` under the seen one (`fillers`). A clicked stone
   that is still lost or past `gives_mm` is in `problems`, and travels on the stones: the sign-off fails the piece.
   **Every stone of the photo clicked or marked: `fill=False`.** The default sets fillers in every open
   place, stones the photo may not show. The report names every stone that was not clicked in `added` (place, size, field,
   why) and counts them in `added_count`: look at each against the photo, or lay with `fill=False`.
4. **`metal`**: the solid with its inlays, engraving and finger hole. Left out, the clay is finished here.
5. **Beads** on a curved skin: 0.35 to 0.45 mm (flat fields and rows: 0.43 to 0.65, CONVENTIONS §3; `pave_field(bead_d=)` sets a photo's finer bead, 0.35 at least), shared, three or more over every girdle. Their height is `seats.pave_bead_height`; on a photo
   with flush beads that looks like bristles: `bead_over_mm=.25`, and `.15` where the outline must stay smooth (still holds). `bright_cut_mm=.3` draws the bright line round the field
   when the photo shows one. `grains=True` sets a raised grain (0.25 to 0.40 mm) on every bare spot left between the
   stones, when the photo's ground is all beaded; a 0.25 mm grain is under a wax printer's wire, fine for resin.
   No grain stands more than 0.35 mm from a stone: readers name it as a bead that lost its stone.
   **Stones small and lost among beads** (what judges say first): `gap_mm=.07` (0.05 to 0.15; 0.10 is the default **on a sculpted skin**; flat rows are laid at 0.05) and no
   `'round'`. Rows take one size, the largest that fits between their lines.
   `grains='round'` goes further: small grains ring every stone and bite its edge. Take it when the photo shows no bare
   gold in the field and the coloured stones' outlines look nibbled (look at the eye of an animal: eight bites, not four).
   **A coloured stone in the coat** (a sapphire eye): a field of its own over the same region, `lay='centres'`, one click,
   `click_materials=('sapphire',)`. It shares the coat's beads, and its material goes to `export.Stone` on both halves.
6. **Report**: `cover` (stone area / region area; 0.5 to 0.65 on tight curves), `clicked_over_the_outline` (these are pushed inwards and the row
   behind them loses a stone: widen the outline there by `over_mm`), `left_out_no_room` (stones of the lay
   that met a neighbour or the outline: move the click or the outline), `resized` (clicked stones set a size down to stay on their places), `left_out_unheld` (three beads had no room in six plans;
   a stone that fell short chooses first in the next plan),
   `smaller_for_metal` and `left_out_thin` (under 0.35 mm of metal behind the seat: which stone took a smaller size or went; to
   keep it, `pave.thicken` before any line is carved),
   `grains`, `open_holes` and `blind_holes` (a hole stays blind where it would come within 0.35 mm of another hole or skin), `crevices_elsewhere` (under 0.13 mm, outside the field: widen that engraving yourself; it is among the `problems` too).

It refuses, with field and place: a field with under 0.35 mm of metal behind every seat, a `free` part that covers no skin,
clicks off the skin, sizes not in the table. Crevices under 0.13 mm in the field are closed.
- **Exact CAD forms with thin roofs and raised frames** (scales, tiles): pass `normal_mm=0.45` (the seat is squared to
  the skin close to it, not tilted by the frame's step) and `leave_out=True` (a stone short of beads
  on the finished metal is left out and counted in the report, never set). `scales.pave_faces` does both.

### When a full coat still fails
- **Open ring**: a region written as angles or boxes can reach across the gap, and a filler lands on the other end, inside the
  finger hole (`ring.size` and `band.thickness` fail together there). Print the fillers' places, and end the region at the gap.
- **A stone's hole near a thin end** can cut that end through although the stone has its metal: compare `final_check.measure_band`
  on the bare form and on the coat, angle by angle; leave that one place free.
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
Tools: `bench.stones_on_photo` holds the stones marked on the photo, `bench.stones_compare` lays ours beside them, `bench.stones_ground`
measures the metal between them (first page of each shows the run). One element, as a reader would name it, in as many
outlines as it has parts: a leaf split by its rib is two. Trace round the stones; bright metal inside the outline makes false
stones (plain gold round rows of stones no longer does). The build's side is read from the model through the photo's camera, not from a render.

- **A FAIL means look, not that a reader would refuse it**: fields that readers passed fail too (below).
- **A PASS speaks only of the numbers in its line.** `NOT READ` in the line names what the photo could not tell. Light, bead
  shape and order are never measured.
- **It means something only when the photo's side is right**: stones marked by hand with care and looked at with
  `over_photo`. Under 15 px a stone it says nothing; do not feed it a detector's stones.

| Number | Pass band | True copies (9) | Petals graded WEAK (2 rounds) | Leaves, 1 of 3 readers WRONG (2 rounds, 2 leaves) |
|---|---|---|---|---|
| stones, and so stones per mm2, build / photo | 0.75 to 1.4 | 0.85 to 1.14 | 1.38, 1.22 | 0.83 to 1.04 |
| cover, build / photo | 0.65 to 1.3 | 0.66 to 0.92 | 1.04, 1.01 | 0.69 to 0.75 |
| median size, build / photo | 0.75 to 1.25 | 0.78 to 0.92 | 0.90, 0.90 | 0.82 to 0.89 |
| size spread (log), build - photo | -0.15 to 0.2 | 0.02 to 0.09 | 0.17, 0.09 | 0.00 to 0.07 |
| pitch spread, build - photo | -0.2 to 0.1 | -0.08 to 0.06 | -0.01, -0.02 | 0.00 to 0.06 |
| widest bare circle, build / photo | up to 1.7 | 0.65 to 1.68 | 0.79, 0.96 | 1.06 to 1.62 |
| rows turned | up to 10 degrees | no rows | no rows | no rows |
| bare metal, share of the outline, build - photo | -0.175 to 0.175 | -0.01 to 0.15 | 0.07, 0.09 | **0.22, 0.22, 0.23, 0.22** |
| median bead width, build / photo | 0.7 to 1.4 | not measured | 0.83, 0.83 | 0.90, 0.84, 0.89, 0.84 |
| result | | 9 of 9 pass | 2 of 2 pass | **4 of 4 fail**, on bare metal alone |

A true copy is the photo's own stones as a person marked them, against the finder's: the finder's error alone. It draws
stones wider than a person does, so cover and size sit under 1 for a perfect copy. Bare metal of a copy is the photo's own, with
the stones marked by hand less with the stones found.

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

(These rates are of the layout numbers alone, measured before bare metal was added.)

**Bare metal.** On the photo a place is bare where the light inside a circle of 0.25 mm changes by less than 0.65 of what it
changes inside the field's own stones. On the build it is metal within 25 degrees of the skin the stone sits in. Checked on a
render of one build, both rules agree over 14 outlines: 0.01 apart on the mean, 0.07 at most.

- The photo shows 6 to 13 % bare, our petals 20 and 22 %, our leaves 28 to 33 %.
- With hand-marked stones on the photo the four leaf fields still fail, by less: 0.20 to 0.21.
- With the 0.65 set anywhere from 0.55 to 0.75 the leaves of the last round stay at 0.20 to 0.27 and the petals at 0.04 to 0.14.
  The copies do not: at 0.75 the worst is 0.19 to 0.20, as high as the leaves.
- The band is thin and was set on the fields it separates: halfway between the worst copy (0.15, with a guessed scale) and the
  least leaf (0.20), one piece, one reader of three. A second piece with a judged field has yet to test it. No field with too
  LITTLE bare metal was judged: the low end mirrors the high one.
- Nothing comes back under 6 px a bead (24 px per mm), where the stones have no contrast (two washed-out white fields) or
  where over a quarter of the ground is burnt out. A hole or shadow as wide as a bead counts as bare.

**Beads.** The photo does not give their size: the disc finder answers the same for every size from 0.2 to 0.45 mm, and the
texture of the photo comes out finer than that of our render although its beads measure wider, because a bead mirrors a dark
spot in a light ring. So measure 6 or more on the photo, rim to rim, and pass them as `beads_px`; without them the line says
NOT READ. Ours come from the solid. **The reader's "beads too large" is not borne out**: the photo's beads measure 0.32 to 0.35 mm (6 to 10 beads
an element, each to about 1 px in 12, by the one who built the measure), ours 0.28 to 0.29.
Ours stand alone on smooth metal, the photo's are packed. No reader stands behind the bead band.

**Fields of other pieces that readers judged** (layout numbers only, as their builders reported them; FAIL marked *):

| Field | Readers | Photo side | count | cover | size | size spread | pitch spread | bare circle |
|---|---|---|---|---|---|---|---|---|
| CB04 upper plate | 3 of 3 WRONG | by hand, the builder | 0.57* | 0.61* | 1.05 | 0.14 | 0.26* | 1.37 |
| CB04 lower plate | 3 of 3 WRONG | by hand, the builder | 1.33 | 0.80 | 0.64* | 0.21* | 0.08 | 1.12 |
| CB02 head | 3 of 3 WRONG | finder | 0.17* | 0.47* | 1.76* | -0.07 | 0.02 | 2.36* |
| CB02 lower scales | 3 of 3 WRONG | finder | 0.27* | 0.79 | 1.85* | 0.00 | -0.02 | 1.43 |
| CB22 collar and point, round 2 | 3 of 3 WRONG | by hand | 0.86 | 1.99* | 1.47* | -0.04 | 0.03 | 1.16 |
| CB22 collar and point, round 3 | piece passed 2 of 3; stones WEAK | by hand | 1.81* | 3.92* | 1.50* | 0.02 | 0.08 | 0.68 |
| CB06 side wall | 2 WRONG | by hand | 1.36 | 1.18 | | -0.28* | | |
| CB06 coil at the mouth | SAME x3 | finder | 0.76 | | 1.30* | | | |
| CB06 coil at the brow | WEAK, SAME, SAME | by hand | | | fails | fails | | |
| CB06 forehead | WEAK | finder (passes with hand marks added) | 1.48* | | | | | |
| CB06 cheeks | WEAK | finder, by hand | FAIL both ways, numbers not given | | | | | |
| CB06 coil, upper left | WEAK, a bare band | by hand | | fails | fails | fails | | fails |

**Read only the count against hand marks.** CB22's marks were one width per stone typed by eye, and the finder draws
stones 4 to 29 % wider than a person does, so its size and cover ratios are inflated; set no band from them. That is why
round 2 read as larger stones while its readers saw smaller ones. Its counts agree with the readers both times: fewer
in round 2 (0.86, inside the band), much denser in round 3 (1.81). Bare metal in round 3: +0.15, inside the band.

So the failing ends of count, cover, size, both spreads and bare circle now rest on fields that readers refused. They refuse too
much as well: the last five CB06 fields were passed or graded WEAK. The bands were not widened for them. The CB06
side wall was refused for bare metal and small stones and fails on size spread alone: a field to try the bare metal measure on,
not done. CB21 was passed by readers and failed, with stones from another detector: not counted.

**CB06 gives the bare metal measure no second piece.** Its photo has 4.8 px a bead where 6 are needed, so every field reads
NOT READ, the side wall among them. The band still rests on one piece. Bead width there, from beads 3.5 to 6.5 px wide
(about 25 % uncertain), failed the forehead at 1.41 although its readers passed it: do not judge beads from under 6 px.

**CB16 adds no band evidence.** The finder found none of its stones, and hand clicks give only a lower bound on the photo's
count. Against them the muzzle and cheeks read 0.30 stones per mm2 where round 2 (refused) built 0.88 and round 3 (passed,
WEAK) 0.79: both FAIL, so a lower-bound photo side cannot tell the two apart. Do not run the comparison on such a side.

**What else it does not see.** The row bands rest on drawn fields alone. In one round the back petals alone fail (1.52 times
the stones) while the petals as a whole pass: compare the element a reader would name.

### Mark every stone by eye (`bench.stones_on_photo`)
**Do not use `find_stones`.** On rendered white stones it found 1 of 32 (2 false) and 0 of 43 on two library pieces, so
nobody may rely on it; `bench.start` no longer calls it. Mark:

    stones_on_photo.enlarged(rgba, outline).save('big.png')          # look: the grid is labelled in photo pixels
    found = stones_on_photo.marked(rgba, outline, [[(x1, y1), (x2, y2)], ...])     # the two ends of each long axis
    stones_on_photo.over_photo(rgba, found, outline).save('over.png')  # look: every stone ringed, on its girdle

`found` gives `seen_mm` and goes into `bench.stones_compare`. Mark the girdle, not the seat or a white rim round
it; where claws hide it, take the widest arc that shows. Marks on one stone, or outside the outline, are refused.

**A size is shown only where its error has been measured; otherwise ask, never guess.** Give `marked` the camera's
`px_per_mm` and `setting=` (`prong`, `shared_prong`, `bead`, `pave` or `bezel`; `setting:` in elements.yaml). `range_px`
holds a narrow range only for stones 100 px across or more, with their two facing inner claw tips given (two points,
never a list of every tip), in a steady setting, as a share of the mark: `prong` 0.91 to
1.06, `shared_prong` 0.93 to 1.05 (renders only; on a later blind set every range shown
held, 75 of 232 stones; without the claw measure 158 were shown and lone prongs held 23 of 26, under 95). Every other stone has no
measured range. In a bezel the girdle is under the lip, so a mark on the
opening reads small (0.23 to 0.37 mm on one row).

Second measures guard the mark: `places=` (where the stones' middles sit, from `clay.pick` or the camera's rays onto
their plane), and per stone `table=` (two ends of the table facet) and `claws=` (inner tips of two facing claws). Where
one disagrees there is no range; where all agree a melee size within 0.075 mm replaces the mark. The mark is never
overruled. `bench.start` passes `marked`, `table`, `claws` and `setting`, and puts the doubt into `start.md` as a question
for the customer and into the spec sheet (`Piece.remarks`); a `build.py` of your own must do so.

**A photo is never turned away and nothing waits for a size.** The ring or piece size sets the scale. The customer gets
one question: "Do you already have the stones? If so, which sizes?" With their own stones, their sizes rule. Otherwise we
choose: flagged stones alike on the photo take the sold size nearest their marks, count and places as marked, and `buy`
lists "stones to buy: n x size mm, chosen by us, read from the photo, range a to b mm" for the spec sheet. Never write a
size as measured. Lay `over_photo` beside the photo: the same stones at the same places. If the customer offers another
photo, `stones_on_photo.closer(across_px, px_per_mm, width_px)` says how close it must be.
Without a measured range it is 0.78 to 1.22 of the mark (223 of 229 blind marks on renders; the worst was 1.7 times
short). On a later blind set it held 224 of 232, but only 23 of 30 bezel-row stones: one
row of 1.29 mm stones at 99 px read 1.37 times short. Distrust it for small stones in a bezel.

A bezel stone's size is not proven: its mark lands on the lip's inner edge and reads small, by the lip's width each
side. The sheet line says "about x mm, not proven; measure or confirm before buying".

**The order's stone size wins** over anything read off a photo; without one, compare with the seat or cup round the
stone. All of the above comes from renders; no real photo with known stone sizes has been tried.
On a later blind set of 68 phone-like stones a range was shown for 16 (two halos) and all 16 held; 52 were not readable.

Do not size a row from its length and count: the size is no better known than the gap between the stones (0.1 to 0.25 mm
in touching rows, 0.8 mm in a spaced one).

## A drilled pearl on its peg (`bench.pearls`)
`p = drilled_pearl(size, at, axis, baroque=0)`: `axis` runs from the metal into the pearl. Cut `p.seat()` from the mount,
then add `p.peg`; give `p.pearl` as a fill (`fills=(('pearl', p.pearl),)`): it is bought, so it is in the 3DM and the
pictures and never in the STL. Read the pearl's three sizes on the photo; `seed` picks which way a baroque one swells,
it does not copy the photo's outline. A pearl that hangs on a bought pin and touches no cast metal cannot be said in
`Piece`. Test: `engine/bench/test_pearls.py`.

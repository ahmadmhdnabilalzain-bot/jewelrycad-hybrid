# Skill: sculpted parts from clay (animal, figure, petal, drapery)

Tool: `bench.clay` (its first page shows the whole run in ten lines). Clay is a generated form. It gives the volume, never
the piece: its stones are melted, its eyes are dents, its edges are round. Seats, finger hole, hinges and lettering are
exact CAD, cut after `finish`.

1. **Look at the clay** before anything: `look_from` and `picture` from the front, the sides and the back. Find the ring's
   finger direction, what is good, what is melted, and which half is better.
2. **Fit it to the photo.** The camera comes first (`bench.camera`). `pick` 5 to 8 places on the clay's picture and give the
   same places on the photo: tips, corners of eyes, end of the shank. Spread them over the whole piece and over its depth,
   not all on the face. A ring or bangle also gives its finger hole (`find_hole`), which fixes scale and axis. Then lay
   `picture(clay, cam, box)` beside `trace.zoom(photo, box)`: same box, same pixel numbers.
   A generated finger hole is oval by tenths of a mm and off centre: `true_hole` makes it round before `model`, or the exact
   cut only grazes one side. No camera from the band (open, flared or hidden shank)? Clay that is true to the photo gives it: `stand` (from the finger
   hole), `find_camera` (7 clicks or more), `tune_camera` (onto the outline). One part leans the wrong way: `bend` it.
   No clicks yet, or to check what you clicked: `bench.fit_photo`. `auto_camera(sketch.mesh, camera.photo_mask(cut_out))`
   finds the turn, size and place from the outline alone (about a minute). With under 6 marks it refuses below 0.95
   overlap; with 6 or more it judges by the marks (METHOD.md, step 2). `accept_low=True` to look or to `stretch`. `miss(cam, mesh, mask)` gives the error in mm in nine regions of the picture, `refuse(.., limit_mm)` raises on
   it, `stretch` puts the width and height of a form right (never the depth). One outline can look the same from two
   sides: give `marks=[(place, pixel), ..]`, two or three points well inside the outline (eye, nostril), and look. mm are read through the camera, so size it from a hard dimension first.
3. **Choose the step.** 0.05 mm draws a 0.15 mm line. A piece too large for one grid: `box` round the sculpted part.
4. **Iron, then mirror, then carve.** `smooth` takes melted stones off (0.1 to 0.2 mm; it rounds edges too, so it never
   comes after carving). After carving it is `polish`: points and ridges are worn round, metal only comes off, valleys stay
   sharp (0.10 mm; 0.17 for points as worn as a coat hook). A face with its own outline is a `patch`: iron it alone, `spare` it, or `press` it in or out. Where
   the photo's lines will replace a melted detail, iron that detail away first: an old edge 0.1 mm beside the new one reads
   as damage. `find_mirror` on a ball that holds the head and no neck; `mirror` keeps the half the photo shows.
   A **decided edge** comes from `carve` (`step`, `v`, `flat`), `raise_` (`v`, `flat`), `sharpen` or `plane`. `smooth`,
   `polish` and `locks.on(even=)` leave the edges of the first three as cut, so their own bumps stay there too: iron
   first. A `plane`'s rim or an imported edge is not remembered: pass its line in `spare`. A `round` cut or ridge, a
   lock or a mass is smeared by the same passes. `clay.finish`, `locks.finish` and the STL take nothing off an edge.
5. **Trace each line on the enlarged photo** and carve it:

   | In the photo | Tool |
   |---|---|
   | Nothing to correct: the clay's own line lies on the photo's | none: `spare` it while ironing round it. The clay's crisp eyelid beats a traced one |
   | Groove: mouth, eyelid fold, claw parting, hair | `carve`, `round` or `v` |
   | One surface lying over another: lid over eye, lip, petal over petal, scale | `carve`, `step`: the line is the crisp edge, `lower` says which side sinks |
   | Whisker, vein, brow, rim | `raise_` |
   | An edge that is there but melted: nose ridge, ear rim, petal rim | `sharpen`; a polished band with two edges: `raise_`, `flat` |
   | Many flat faces with melted edges: spikes, pyramids, crocodile scales, rock, cut planes | `crisp`: all its edges, tips and valleys at once |

   `crisp` lays one plane through every flat. `reach` is the width of the melted edges (0.3 mm on a hedgehog's 2 mm spikes),
   and under half of the smallest flat; larger loses the small facets. Always `spare` the face, the paws and the plain shank:
   round forms come out faceted. Look at every tip afterwards. Then `smooth` the same part by 0.075 mm: real facets were
   polished, and an edge without that small round looks like a computer drew it. Spikes under 1 mm: `smooth` 0.1, no `crisp`.

   Dozens of small spikes or pyramids in rows, melted beyond sharpening: rebuild them with `bench.units` ([page](units.md)).

   A line that belongs to a mirror pair is carved twice: `line` and `line.mirrored(plane)`.
6. **Into the shank.** A plain generated shank wobbles: `morph` it into an exact band with no seam (a `Box` whose `soft` is
   the run-over, 2 mm). Or `trim` the clay's own shank off and `join` the exact one with a fillet. `finish` cuts the finger hole.
7. **Fur, mane, hatching**: dozens of short cuts are not traced by hand. `bench.chase.dark_lines(photo,
   chase.gold_mask(photo))` reads them off the photo's grooves; look at `chase.overlay` first, leave stones (white ones on white metal by hand)
   and eyes out, then `chase.on_clay(clay, cam, paths)` and `engrave` them (0.28 wide, 0.18 deep). Single lines that
   carry the face (brow, lip, eyelid) stay hand-traced. Many cuts 0.3 mm or wider go into the clay instead (`carve`,
   'v'): cut into the solid they failed the sign-off's facet-turn bar (31 degrees against 5 on CB04; 2.6 in the clay).
   Do not `simplify` the finished mesh by microns either: facets over 0.1 mm are refused.
   Hollowing by a voxel distance leaves terraces that fail the plain-metal wobble bar: smooth the distance first.
8. **On the finished solid**, never in the clay: lines under 0.15 mm (lashes, hatching) with `engrave`; an eye, nose or
   enamel field with its own outline with `inlay`, which also returns the stone cut to fit; then the stone seats. Pave on
   a figure: iron the melted stones flat first (0.35 to 0.4 mm, everything polished `spare`d), then seat one stone per
   stone clicked on the photo (`pick`), mirrored; give every stone 3 beads or more spread round it, or leave it out.
   Seat depth: `seats.girdle_level(shape, d) + 0.02`, so the girdle lies level with the skin, with beads of
   `seats.pave_bead_height(d)`; stones that stand higher on tall beads look like bristles. Then
   `bench.crevices.close(metal, stones, order, limit_mm=.13)` fills the chance slits between beads, seats and walls.
9. **Look again** with `picture`, then `look.render`, from the photo's camera and from the free side. Judge a hollow
   interior as matt metal (`look.raking`, `views=('under',)`): a jagged patch in the polished picture can be only a reflection.

Numbers: a cut or ridge no deeper than it is wide (CD-039); 0.6 mm of metal stays under a cut; polishing takes about 0.1 mm
(CD-050), so a line the customer must see is deeper than that.

## Form first, metal last

A passed `locks.finish` and sign-off say nothing about the form: a head passed both and an independent judge refused it
(9 of 14 elements wrong, not sellable).

1. Trace the photo: every crest, the outlines, the landmarks.
2. Masses in matt clay.
3. Compare with the photo's lines, in mm: `said, picture = locks.compare(photo, cam, traced, base, seen, ls, cam, form=form)`.
   `traced`: {name: [pixels]}, a name beginning `outline` is held against the form's edge. Look at `picture`; mend every
   line that is off, and every lock in `untraced_locks` (a strand the photo does not have). A build without locks:
   `locks.compare(photo, cam, traced, None, None, [], None, form=form)`, any grid form and any camera with `rays`,
   `project` and `px_per_mm`; name grooves `valley ...`. A line at 1.5 mm means no edge there bends on a radius under
   1 mm: a soft swell where the photo has a firm step.
   Line distances do not see volume. A head with 53 traced lines at 0.10 mm (median) was still refused for its nose,
   both horns, palmette, eye, rear beads and mouth hollow; the lines showed only the nose. A good figure is no pass.
4. A fresh judge who has not seen the work.
5. Only then the detail.
6. The judge again.
7. ONLY then metal (`locks.finish`) and sign-off.

Faults by name, seen on refused heads: even thin strands where the photo has a few broad folds; a lobe laid on like a
dish; an eye that is a human almond; bare flats between parts; square stubs at lock ends; pits instead of scales.

## Lock, mass or stroke

A sculpted head is **forms that overlap**, not lines on a smooth body. Locks for what flows (hair, mane, feathers,
folds), masses for what is broad (cheek, brow, body); build those first, then cut lines.

- **Hair, mane, folds, a lobe that curls: `bench.locks`**, never `masses`.
  `field = lay(base, seen, field, [Lock(crest_px, back, lead, high, ...), ...], cam)`, lowest first, then `on(form, field)`.
  The line is the crest, root to tip; `back` and `lead` are the mm to the edge that lies under and the one that lies over;
  `back`, `lead`, `high` take one number or several along the lock. `tip`/`heel`: mm over which an end closes to a point.
  `base`: the plain form the heights are read on; `seen`: the form at crest height, on which pixels are read.
  `base = ground(form)` first, `on(base, field, even=1.0)` last, then
  `metal = locks.finish(form)[0]`: it works a coarse grid finer (so build at .06 to .08),
  evens the triangles (their zigzag showed on polished gold),
  mends the valleys and refuses saw teeth; bore, seats and prongs are cut after it. Name a rosette's cuts in
  `wanted=[(place, mm)]`, or their rims are rounded.
  While placing: `lay(..., keep=kept)` works out only the lock you changed, and `clay.sheet(photos, {'old': a, 'new': b},
  cams, box)` puts photo and clays side by side in seconds.
- An eye: `locks.eye(base, seen, field, cam, ball_px, lower_px, upper_px, half=1.5)`, each lid's crest drawn corner to
  corner, the upper's ends beyond the lower's. A mane or a run of leaves: curved parallel locks, each drawn. A cut leaf: two or
  three short locks rooted inside a big one, lower than it. `ridge=.55` sharpens a fold's crest.
- A thin wall or a tooth `locks.finish` names by place: `locks.which(base, seen, ls, cam, places)` says which lock makes it.
- Gold is planes meeting in firm edges, not swells: `form = clay.plane(form, points, radius=.1)` cuts what stands proud
  of three or more skin points (`clay.pick(form, cam, pixels)`) to one facet; `bend=12` domes it; radius .05 to .3 is
  the edge. A second plane beside it meets it in that edge. It only cuts, and refuses a facet running past `reach`.
  Planes where the light breaks, domes where it rolls: a wide soft highlight on the photo is a dome, one that breaks in a
  line is an edge, the break's width its radius. More plane is not better (a soft forehead became a board). Look for it
  by eye: no tool finds it (brightness alone takes a dome's mirror highlight and tool marks for edges).
  `facets.planes(metal)` says how faceted a skin is, not whether that is right.
- A matt ground: `clay.punch(form, own)`, `own` the form of the lock to be matted alone (`lay` on a field of 10s,
  `mirrored` as the form is).
  Seen on the kada head: the eye is as the sculptor's.
- `masses(clay, cam, [Mass(outline_px, height, crest=px, flank='full'|'flat', open_at=(i, j)), ...])`: a domed body from
  a closed traced outline, listed **from the lowest to the highest**: the later lies over, the earlier falls to the skin
  along its edge, so they meet in a crisp valley. Trace neighbours so that they overlap. `open_at`: the run of outline
  points with no edge in the photo, where it runs out softly. About 1 to 6 mm wide.
- `raise_` / `carve`: what is a line in the metal (a vein, a lid, a lip, a hair cut, a punched dot). A wide `raise_` reads
  as a hose laid on the body.
- Widths are read across the line of sight: a face turned far from the camera comes out wider.

## A head of locks: draw the crests, not the outlines

Tried on one region in three ways (`analysis/opus_sculptor/`): even bars read as sausages; bars mended with `masses`,
`raise_` and `carve` read as scars; **locks drawn by their crest won**, and made the whole head. Tool: `bench.locks`
(`bench.clay` for tool marks). Proven on one head, the Met's 15.95.33.

1. **Ground.** Take the plain form (the head with no detail) twice: `seen`, at the height of the crests, on which pixels
   are read; and `base`, sunk under it and evened by 0.4 mm, on which locks stand. One form for both: outer pixels miss.
2. **Order, lowest first:** collar, fan, crown and nose, lips, leaves, folds from the muzzle back to the eye, eyeball,
   lower lid, upper lid, rim, claws, lobe. What lies over in the photo comes later.
3. **Each lock is its crest line**, 5 to 10 pixels from root to tip, where the highlight runs. The last two or three points turn
   the tip. Give at every point: `back` (mm to the edge that dives under), `lead` (to the edge that lies over), `high`.
4. **Widths swell and taper**: largest at 1/4 to 1/2 of the length, a quarter of that at the tip. Neighbours' `back` + `lead`
   exceed the distance of their crests by 10 to 20 %; by 50 % the valley is gone. Less than the distance: a deep dark
   valley. Vary it from fold to fold as the photo does; `ridge=.55` gives a fold a narrow crest, 0 a round one (lobes).
5. **What the photo loses round the edge** (`run_on=True`) runs on over the skin to the mirror plane.
6. **Eye** (`locks.eye`): a ball (half 1.5, high 1.0), a lower lid (high 1.0), then the upper lid higher (1.4) with a long outer slope
   (`back` 1.15) and its `lead` (0.65) over the ball; both lids sink to 0.5 at the corners, and the upper passes both. Even lids are rings.
7. **A split end** (claws): two or three short locks whose roots lie inside the big one, lower than it, tips past its end.
8. **Broad low forms** (crown, nose) are locks too: `back` = `lead`, `hollow=0`, low (0.7), edges under the rims.
9. **Look from every photo at once.** A head right from one side was a row of sausages from the other. Step 0.1 mm to
   place, 0.06 to judge. Compare places in pixels, not by feeling: the fan was 2.5 mm off.

| Number | Value |
|---|---|
| Crest over the base | folds 1.0 to 1.6 mm, lobe 2.1, collar 0.9 |
| Folds' `back` / `lead` | 1.2 to 1.7 / 0.7 to 1.1 mm |
| Blend at the root, then `crisp` | 0.5 mm, then 0.18; at 0.07 a 0.06 grid gives saw teeth that look like dirt in the polish, at 0.25 folds go dull |
| Tip narrows and sinks over | 0.8 to 2.4 mm |
| Last evening of the field | 1 cell (`locks.on(form, field, even=1.0)`), then `locks.finish` |

10. **Tool marks last, on the joined and evened field**: matting is even punching (`clay.punch`: 0.33 mm apart, 0.30 wide,
    0.03 deep, 0.45 mm clear of what lies over it), a rosette's strokes are short grooves (by hand, no tool yet: 0.36 wide, 0.13 deep).

11. **Fetch the original photo before the first crest.** A 527 px copy gave the folds rightly and the nose, lobe end and matting wrongly.
12. **Size last, with one number**: bring the head to the source's depth by scaling across it (by hand: no tool yet), blended out before the collar, and
    smooth that blend: read in steps it left ribs in the polish.
13. **Section the metal yourself where another part runs into the head** (hoop bore, clasp, pin). `clay.sleeve` thickens the form round the bore. Behind the collar the lighter head was 0.38 mm and
    both the head's own wall table and the first look missed it. And ask what a thin reading is before mending it: 0.58 "wall" was the metal beside a pierced opening.
    A slimmer head also moves its hollow against the clasp: look for new wedges there.

Did not work: random noise to matt the crown (reads as corrosion), dimples right up to the rim (they bite it), a bead that stands as high
as it is wide (reads as a pin), cutting the bars of an old build.

## When the judges say "not the same piece": rebuild what reads first

A figural ring with paved forehead plates and gem eyes (CB04) failed three blind judgements while the chasing was being
improved, and passed the next one 3 of 3 after its **stones** were rebuilt. Judges named the stone fields and the eyes
first; fragmented hair and a flattened shoulder were named too but did not decide the verdict.

- A plate the photo shows packed with stones is a `bench.pave` field, not a few drilled stones on a raised rim:
  `pave.Field(lay='centres', at=clicked stones, seen_mm=, sizes=clicked + fillers)` over the plate's outline, on a plate
  ironed with `pave.IRON_MM`, then `pave.pave(..., grains=True, bead_over_mm=.22)`.
- A round dome-shaped eye is a cabochon in a collar (`seats.stone_rim('cabochon', ...)` + `seats.cabochon_seat`), with
  no carved lid ring round it. A faceted stone there reads as a different jewel.
- Eyes and plates changed in the same round, so which of the two turned the verdict is not known.
- Every reading goes by the card and the rule of `agent/JUDGE.md` (`bench.judging.pack`, then `tally`): no own question, no
  earlier verdicts, nobody told how many must agree. The elements graded WEAK are the list for the next round.

## A thick body (body as the shank, a head with no open back)

A generated form is solid. The casting-flow check then finds dozens of heavy places that freeze last. In this order, all on
the clay, after the carving and before `finish`:

1. `photo_cells.beads` for rows of dots along a traced line (whiskers, millegrain); a `carve` alone reads as a scratch.
2. `tidy.no_slivers`: a cell cut across the clay's own groove leaves fins and slits that no caster fills.
3. `hollow.shell(clay, wall=1.1, bore_mm=..., keep=seats)`: one even section under every surface, drained from inside the
   finger hole. What the customer sees does not move. Keep solid only round stone seats that CAD cuts later. 1.1 is for a thick body that must feed (38 mm piece below); a small hollow head (about 25 mm) ships at 0.45–0.6, never under 0.3 (analysis/CONVENTIONS.md, Hollow shells).
4. `tidy.clear_loose`: lumps the cuts set free. Read what it took and say it in the notes.
5. Behind a large centre stone and its halo, cut an azure down into the cavity: the CAD pedestal is a solid lump too.

Which wall for a figure: a shell whose back is open or barred takes the designers' 0.45 to 0.6
(`analysis/CONVENTIONS.md`, Hollow shells); a closed body drained from the finger hole takes the 1.1 above, so the
casting-flow check passes.

The flow check accepts a neck down to 1/1.3 of the section it feeds (`castability.FEED_RATIO`). A groove or cell of depth d
in a shell of wall w leaves ridges (w + d) / w thick beside it, so keep d under 0.3 w. On the first piece (38 mm tall):
solid 41 hot spots (fail), open back 41, shell 0.9 with 0.5 cells 20, shell 1.1 with 0.35 cells 13 (pass). 0.35 mm is
shallower than the 0.5 to 0.7 of `techniques.yaml` for champleve: tell the enameller, or thicken the wall and check again.

The sign-off says `turn p95 .. deg > 5`: `bench.facets.report(metal)` names the places and tells the three causes apart
(cut edges, thinned too hard, a rough skin). Do that before any smoothing. On finely carved
heads the grid itself is the cause: the double lion (CB04) read 16 degrees at a clay step of 0.08 mm and 3.3 at 0.06.

Two traps found on the same piece: keep enamel cells off an exact liner (a cell cut into it leaves too little to read as
band), and deliver the mesh at `clay.SIMPLIFY_MM`; more merging makes facets over 0.1 mm, which the sign-off refuses.

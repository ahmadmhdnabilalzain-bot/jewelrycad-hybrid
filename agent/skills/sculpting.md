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
   finds the turn, size and place from the outline alone (about a minute; `.overlap` under 0.9 means the clay is not this
   shape). `miss(cam, mesh, mask)` gives the error in mm in nine regions of the picture, `refuse(.., limit_mm)` raises on
   it, `stretch` puts the width and height of a form right (never the depth). One outline can look the same from two
   sides: give `marks=[(place, pixel), ..]`, two or three points well inside the outline (eye, nostril), and look. mm are read through the camera, so size it from a hard dimension first.
3. **Choose the step.** 0.05 mm draws a 0.15 mm line. A piece too large for one grid: `box` round the sculpted part.
4. **Iron, then mirror, then carve.** `smooth` takes melted stones off (0.1 to 0.2 mm; it rounds edges too, so it never
   comes after carving). After carving it is `polish`: points and ridges are worn round, metal only comes off, valleys stay
   sharp (0.10 mm; 0.17 for points as worn as a coat hook). A face with its own outline is a `patch`: iron it alone, `spare` it, or `press` it in or out. Where
   the photo's lines will replace a melted detail, iron that detail away first: an old edge 0.1 mm beside the new one reads
   as damage. `find_mirror` on a ball that holds the head and no neck; `mirror` keeps the half the photo shows.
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

## Lock, mass or stroke

A sculpted head is **forms that overlap**, not lines on a smooth body. Locks for what flows (hair, mane, feathers,
folds), masses for what is broad (cheek, brow, body); build those first, then cut lines.

- **Hair, mane, folds, a lobe that curls: `bench.locks`**, never `masses`.
  `field = lay(base, seen, field, [Lock(crest_px, back, lead, high, ...), ...], cam)`, lowest first, then `on(form, field)`.
  The line is the crest, root to tip; `back` and `lead` are the mm to the edge that lies under and the one that lies over;
  `back`, `lead`, `high` take one number or several along the lock. `tip`/`heel`: mm over which an end closes to a point.
  `base`: the plain form the heights are read on; `seen`: the form at crest height, on which pixels are read.
  `base = ground(form)` first, `on(base, field, even=1.0)` last, then
  `metal = locks.finish(form)[0]`: it mends the valleys and refuses saw teeth; bore, seats and prongs are cut after it. Name a rosette's cuts in
  `wanted=[(place, mm)]`, or their rims are rounded.
  While placing: `lay(..., keep=kept)` works out only the lock you changed, and `clay.sheet(photos, {'old': a, 'new': b},
  cams, box)` puts photo and clays side by side in seconds.
- An eye: `locks.eye(base, seen, field, cam, ball_px, lower_px, upper_px, half=1.5)`, each lid's crest drawn corner to
  corner, the upper's ends beyond the lower's. A mane or a run of leaves: curved parallel locks, each drawn. A cut leaf: two or
  three short locks rooted inside a big one, lower than it. `ridge=.55` sharpens a fold's crest.
- Two photos: `locks.overlay(photo_2, cam_2, base, seen, ls, cam_1)` draws every crest, numbered, over the other one;
  lay a lock seen better there with its own camera. A thin wall or a tooth: `locks.which(base, seen, ls, cam, places)`
  names the lock. A pixel to a share of the form's own axis: `locks.share_at(cam, axis, px)`.
- A matt ground: `clay.punch(form, own)`, `own` the form of the lock to be matted alone (`lay` on a field of 10s,
  `mirrored` as the form is); a rosette of cuts: `clay.rays(clay, cam, centre_px, inner, outer, n)`.
  Seen on the kada head: the eye is as the sculptor's. Rays not yet seen on a piece.
- `masses(clay, cam, [Mass(outline_px, height, crest=px, flank='full'|'flat', open_at=(i, j)), ...])`: a domed body from
  a closed traced outline, listed **from the lowest to the highest**: the later lies over, the earlier falls to the skin
  along its edge, so they meet in a crisp valley. Trace neighbours so that they overlap. `open_at`: the run of outline
  points with no edge in the photo, where it runs out softly. About 1 to 6 mm wide.
- `raise_` / `carve`: what is a line in the metal (a vein, a lid, a lip, a hair cut, a punched dot). A wide `raise_` reads
  as a hose laid on the body.
- Widths are read across the line of sight: a face turned far from the camera comes out wider.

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
   finger hole. What the customer sees does not move. Keep solid only round stone seats that CAD cuts later.
4. `tidy.clear_loose`: lumps the cuts set free. Read what it took and say it in the notes.
5. Behind a large centre stone and its halo, cut an azure down into the cavity: the CAD pedestal is a solid lump too.

The flow check accepts a neck down to 1/1.3 of the section it feeds (`castability.FEED_RATIO`). A groove or cell of depth d
in a shell of wall w leaves ridges (w + d) / w thick beside it, so keep d under 0.3 w. On the first piece (38 mm tall):
solid 41 hot spots (fail), open back 41, shell 0.9 with 0.5 cells 20, shell 1.1 with 0.35 cells 13 (pass). 0.35 mm is
shallower than the 0.5 to 0.7 of `techniques.yaml` for champleve: tell the enameller, or thicken the wall and check again.

The sign-off says `turn p95 .. deg > 5`: `bench.facets.report(metal)` names the places and tells the three causes apart
(cut edges, thinned too hard, a rough skin). Do that before any smoothing. On finely carved
heads the grid itself is the cause: the double lion (CB04) read 16 degrees at a clay step of 0.08 mm and 3.3 at 0.06.

Two traps found on the same piece: keep enamel cells off an exact liner (a cell cut into it leaves too little to read as
band), and deliver the mesh at `clay.SIMPLIFY_MM`; more merging makes facets over 0.1 mm, which the sign-off refuses.

# Skill: necklaces, stations, chains and charms from a photo

Tools: `bench.camera.facing`, `bench.trace.zoom`, `cad.chains`, `cad.heads`. Worked examples: `pieces/N5` (solitaire
between two chain ends), `pieces/H5` (Y-necklace of pavé butterflies).

1. **Split the piece first: cast or bought.** Heads, charms, station bars and their eyes are cast. A machine chain (wire
   under about 0.5 mm, hundreds of equal links) and the clasp are bought; they go on the spec sheet and into the picture,
   never into the STL.
2. **Scale.** A chain photo has no finger to fix the scale. Take the ordered carat or charm size, say it is the order's
   decision, and check the chain that follows from it against the trade (wire, link width).
3. **Camera.** `camera.facing`; a box seen a little from below shows its bottom faces: tilt until their depth matches.
4. **Every place where the chain ends needs a soldered eye** on the casting: hole 0.6 mm or more, wire 0.55 or more.
5. **Charms** (butterfly, heart, leaf): trace the outer edge of each lobe on the enlarged photo. One casting each.
6. **Pavé inside a traced outline:** plate, round rim as ONE swept surface (section: flat foot, side wall, half round),
   then seats, beads, and the stone bodies cut out of the beads.

Mistakes already made: a rim wire unioned on a wall of the same width left skins (the detail gate read 21 deg); a path
spaced 0.095 mm round a 0.26 mm turn facets at 20 deg, space it 0.02 mm; a rim of 0.55 left no room for stones on a
2 mm wing (0.32 there).

7. **Bought chain in the picture:** `chains.drape('cable', path, wire, width, length)`. A photo's blur makes the wire read
   thick; above about width / 3.5 the links no longer pass each other. On a short drop, trim the link length so whole
   links run from ring middle to ring middle, or a gap shows.
8. **Claws:** the photo's domed tips are smooth; a hull of a few balls gives flat facets that a judge reads as studs or
   pyramids, and a squashed sphere reads as beads. N5 still fails on this: model claws as a swept rounded section.
9. **Two-tone pieces** (white-plated pavé field on rose or yellow): the renderer draws one metal, so write the plating in
   the notes and expect the judge to see it missing.

## A figure-eight link (`bench.links.figure_eight`)
`link, eyes = figure_eight(length, width, wire, turn=90, upper=.5)`: along Y, waist at `at`; `eyes` are where the
neighbours pass. Cast wire 0.6 mm or more; a finer bought link takes `floor=` and goes into `Piece.findings`. The function
does not place or check the neighbour. Test: `engine/bench/test_links.py`.

## Does it hang right
`bench.hanging`: ask it of every finished piece with a part that moves by its own weight: pendant, drop, earring on a post. Worked
examples: `pieces/neck10010/worn.py` (pendant), `pieces/rehearsal_r3/worn.py` (earrings), `pieces/met446732/worn.py` (bangle).

- A part is `Free(name, solid, pivot)`: the solid with what is soldered to it, the pivot where it bears on its holder;
  `on=` another part for a drop; `swing_deg=hanging.SWING_DEG` for one that must swing; `density=` for a part of another
  weight than the metal (a pearl 2.7 against 18k gold 15.5). A cast bail: `from_bail`.
- **Count the rings.** The chain runs across the wearer and each ring through a ring is a quarter turn: a bail opening
  front to back needs one jump ring, or the pendant hangs edge on.
- Roll over 5 degrees or nod over 10 is reported as failing. The 10 and the 20 degrees of swing are our own choice, no
  source: a warning to look at, never a reason to call a piece not castable. Nod: move the bail or the post towards the centre of mass in depth (a post
  higher or a longer drop also lowers the angle). The body behind the piece and friction backs are not modelled.
- The pivot and which hinges are free are your reading of the joint: say them.


## Links that must not turn over, several rows, sliders
- A link rolls about the line through its two joints. Join the neighbours in the front half of its thickness, so its
  weight hangs on the body side of that line, and make it wider than it is thick (geometry, our reading; no source).
- A narrow link or a small centre pendant on a fine chain has nothing to stop a twist: give it two points of hang, one at
  each side (one forum jeweller, UNCONFIRMED, [Orchid](https://orchid.ganoksin.com/t/necklace-engineering/36529)).
  Rigid runs soldered out of one plane set off a flip; more joints follow the neck better
  (UNCONFIRMED: [Orchid](https://orchid.ganoksin.com/t/necklace-that-flips/44160)). End links that turn up: try the joint
  lower or more weight low (UNCONFIRMED: [Orchid](https://orchid.ganoksin.com/t/necklace-links-flipping/58008)).
- **Several rows:** end bars with one ring for each row and a single ring to the clasp
  ([stringing guide](https://blog.landofodds.com/2023/02/18/basics-of-bead-stringing-and-attaching-clasps-how-to-design-take-measurements-forand-finish-off-multi-strand-pieces/),
  UNCONFIRMED: search preview). Each row longer than the one above; no standard step, read it off the photo (judgement).
- **Slider** (a pendant that runs on the chain): its tube passes the chain but not the clasp end only if the clasp is
  fitted after; say which. One that must stay where it is put needs a bought slider with a grip insert (judgement).
- **Chain order, on the spec sheet:** pattern, wire and width, length with or without the clasp, karat and colour, clasp
  type, end rings, how many pieces. It is bought: never in the STL.

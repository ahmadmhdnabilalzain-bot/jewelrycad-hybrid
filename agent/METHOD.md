# Method

One rule above all: **the photo is the order.** Measure it, build it, put the build back over it. Never build from a
description of the photo, and never from another ring that looks like it.

## The hour

One finished piece in 60 minutes: the pace to keep. There is no time limit (#114): the customer pays by the minute, so none is spent that the piece does not need. A step that hangs has its own limit, the money ($25) and the turns (400) still end a job, and a job that stops moving comes to us with its work kept. Look at the clock at each mark and write the minute in `log.md`
([where the minutes went](../analysis/proof_plan/runs/rehearsal_minutes.md)).

**Look after every change**, many small looks and not a few big ones: the live bench ([page](skills/live_bench.md), as the
agent `bench_look`) puts the piece beside the photo in seconds. Change one thing, look, keep it or take it back. Name the
parts of `build.py` from the first element on, so that only the changed one is built again.

| By minute | Must be true | Looks by then | If it is not |
|---|---|---|---|
| 10 | photo read, the per-element questions answered, brief read, camera saved, every element with its tool | 5: the first parts, `over` | decide hidden sides and open questions yourself, write the decisions, start building |
| 18 | a coarse build (step 0.07) of every element, each a named part, and the coarse look at it by one fresh reader (below) | 30: each element after each change, its `box`, one free view | an element without a tool gets its nearest plain form, named in the notes; write no tool now |
| 30 | what the coarse look named is changed in the construction and shown to a new fresh reader (the same look, once more); only then fine detail and casting fixes | 60: `matt` for every depth, `side` and `under` | keep the worst two changes, name the rest |
| 35 | first sign-off running, and the three readers packed from the same build | 70 | no new detail; finish what is in the build |
| 45 | readings in; only the worst difference and the failing checks fixed; final sign-off running | 100: after each fix, in its `box` | hand over that build with its differences and failures named |

**The first step** (seconds a run): `python -m bench.start <job>` (from `engine/`) writes a first `build.py` on the photo's
outline and a page of what was read ([how](skills/start.md)).

**The coarse look** (about 1.5 minutes): `python -m bench.coarse_look <piece>/build.py photo.jpg out/` (from `engine/`)
draws one sheet and prints the text for one reader who has not built the piece. (As the agent: the `coarse_look` tool does both.) It asks for shape, count, place and depth
only. It is **not** the verdict: the rule of `agent/JUDGE.md` with its three readers is unchanged. Do no casting work
before it: a wrong shape found later costs a rebuild. **Look again after casting fixes**: a floor, a smoothing or a
widened slit can erase what passed, so draw the sheet again and hold what the fix touched against the photo.
([what first rounds found](../analysis/proof_plan/runs/first_round_misses.md))

While a sign-off or the readers run, keep working: the other weight, the notes, `lessons.yaml`. Both weights are part of
the order. When late, drop in this order: texture finer than the readers see, a third judge round, a tool that could be
written after the hand-over. Never drop: the sign-off of what is delivered, the readers, saying what is not done.

## 1. Look (before any geometry)

Open the photo, then enlarge every part of it (`trace.zoom`). Write down:

1. The kind of piece, and how it is worn.
2. Every element, each with a count: stones (cut, setting, how many), wires, leaves, links, texture, findings.
3. How the elements meet: what lies over what, what grows out of what, where light comes through.
4. What the photo hides (back, inside, far shoulder), and what a jeweller puts there. Say that it is a decision. For each
   element: seen, inferred or guessed; a highlight is not an edge (`design_craft.yaml#reading_a_photo_honestly`).
5. Is the photo good enough? Blurred, cut off or no jewelry in it: ask for a better photo. Do not guess.
6. Could every part be real? A picture may be made by AI and show a clasp that cannot open, merged links or a floating
   stone. Go through [`skills/impossible_details.md`](skills/impossible_details.md), mend only what cannot be, and list each
   mend under `corrections` in the reading.

## 1b. Ask for the brief

Write what you saw as `reading.yaml` (kind, how worn, metal, size, `writing: yes | no | cannot tell` — any letters, name or mark on the piece — every element with its count, technique and role, and
for each what it is made of, its relief against its width, and what it lies over; format: [`engine/bench/reading.py`](../engine/bench/reading.py)) and get the brief: `python -m bench.brief reading.yaml`
(as the agent: the `brief` tool). It quotes, with file and line, the standards of this kind of piece, the rule, skill page
and tool of each element, the finished pieces most like it and what went wrong there, and lists what the repository does
not know. Read it before any geometry; a gap is yours to decide on the safe side and to write in the notes. `Piece.built`
repeats the elements you made: the checker refuses a piece that is not what its reading says. `Piece.element_metal` carries
(name, closed mesh) for each copy of each element, its own metal or what an engraving or a hammered skin cut away; an
element whose solid is not in the finished file is refused by name ([`engine/bench/in_solid.py`](../engine/bench/in_solid.py)).

## 2. Find the camera

- A ring or bangle: `camera.fit_ring` with the ordered finger size. Take the first reading, check `overlap` >= 0.95 and
  `head_lean_deg` small. The better outline score is NOT always the right reading; the way the head stands decides.
- A flat piece (pendant, earring, brooch): `camera.facing`, or `bench.flat_camera` when it was taken at a slant; scale from a known stone, chain or ordered size.
- The hand-over refuses a camera solved from fewer than 6 marks or missing them by over .065 (it measures that again), and any other camera with no recorded score. It never believes that score: it measures the mean outline distance itself and over 1.3 % of the piece's size re-fits the camera: `OPEN: camera not proven` where a turn closes the gap, `OPEN: the build differs from the photo` where none does. It sees about 3 degrees on a ring, 5 on a bracelet, never a flat pendant leaning to the lens, never a part 5 % too big. Either line holds the piece for a person. `camera.facing` states none: record it, `dataclasses.replace(cam, overlap=look.outline(photo, cam, metal)['overlap'])`. The sheet says `angle about the piece's x axis not proven` where a 5 degree turn barely moves the outline, with the error that puts on a length read off the photo (`OPEN:` over 2 %); three marks on stones, holes, the head or the bail that agree within 1.5 % and would not after the turn remove the line.
- With several photos, mark points seen from both sides, keep two or more out of the fit, and run `bench.several_cameras.check`.
- A flexible piece (bracelet, chain): one camera per link you can see well; build the link, repeat it to the length.
- No camera yet and a generated form (`bench.fit_photo.auto_camera`): **you** mark 6 or more places, the customer is
  never asked. Look at two views of the form (`clay.picture`), take places you can name on both (rim corners and tips,
  where the head meets the band, the band's far left, bottom and far right), over the whole piece and its depth, `clay.pick`
  them and pass `marks=[(place, photo pixel), ..]`. About 1 to 2 minutes (7 marks on one ring took 1). With the marks it
  refuses on their miss, not on the outline, which an unfinished form cannot fill; without them it needs 0.95 overlap.
- Save the camera. Every later comparison uses the same one.

## 3. Read the sizes

Measure stones, wires, walls and heights in mm through the camera (`bench.measure`; `bench.snap` pulls a line you
clicked onto the wire's real middle). Then hold each against the trade: calibrated stone
sizes (`knowledge/expert/gems_settings`), designers' gauges (`analysis/CONVENTIONS.md`), casting floors
(`engine/castability.py`). Where the photo asks for less metal than casts, use the floor and write it in the notes. Where
it asks for more, build what the photo shows.

A field of small stones (pave): mark every stone by eye with `stones_on_photo.marked` (do not use its automatic finder),
and look at `over_photo` before you use them. They are the `at` and `seen_mm` of `pave.Field` ([page](skills/stones.md));
with every stone given, `pave.pave(.., fill=False)`. Never turn a photo away for its stone size: build the sold size
nearest the marks, ask only "Do you already have the stones?", and list the stones to buy on the sheet ([page](skills/stones.md)).

## 4. Choose the construction for each element

First, before any of it: **one casting or parts?** ([page](skills/assembly.md)). Parts are modelled as parts.

| It looks like | Build it with |
|---|---|
| Scrolls, vines, openwork, wire heads, plain bands | `bench.wires`: trace the middle lines, one filleted solid |
| Prongs, bezels, pavé, halos | `engine/seats.py`, `engine/cad/heads.py`: exact CAD, never traced |
| A row of large stones on a ring (shared claws, bar) | `engine/cad/row_head.py` ([page](skills/stones.md)) |
| A channel eternity, full or half (two walls) | `engine/channel_band.py` ([page](skills/stones.md)) |
| Two heads on the ends of a bypass band (toi et moi) | `engine/cad/end_heads.py` ([page](skills/heads.md)) |
| Shanks with a profile, signets, cathedral shoulders | `engine/cad/shanks.py` |
| A shank whose section or line changes freely round the finger | `bench.rail` ([page](skills/free_shank.md)) |
| Leaves, petals, animals, faces, drapery | sculpted surface: `bench.clay` on a rough form ([page](skills/sculpting.md)); by your own strokes, `bench.forms` and `bench.figure` ([page](skills/figures.md)); a plain leaf or petal: `engine/cad/sculpt.py`; crisp petals that carry pavé inside a polished rim: `bench.trays` ([page](skills/petals.md)); a beast head at a bangle or bracelet end: `bench.heads` ([page](skills/animal_heads.md)) |
| A closed sculpted form that must land on the photo and on known sizes (beast head, face, paw, bud), crisp where the metal is | `bench.cage`: a subdivision cage along the form, fitted to the traced outline and lines, mm per part ([page](skills/cage.md)). No trace can hold it, build it by strokes: `bench.forms`. Flat-backed layers over one another: `bench.foliage` |
| A chunky sculpted solid you already hold as a rough 3D form | `bench.general`: the form posed by `clay.fit`, one castable body out ([page](skills/general_body.md)) |
| Curl, twist or taper a part; a surface into a wall; a part laid on a curved skin; a cord of changing section; relief from a picture; draped folds | `bench.blender` ([page](skills/blender.md)) |
| A smooth surface through edge and ridge lines traced on the photo, or flowing from one part into another (shoulder into head) | `bench.surface` ([page](skills/network_surface.md)) |
| Flat-backed leaves, feathers or scrolls lying over one another, traced by their edges | `bench.foliage` ([page](skills/foliage.md)) |
| Stones set before or after casting | after, unless the order says before: [page](skills/stones.md); the sign-off refuses seats cut for the other way |
| A name or a word, any script, raised or engraved, read back from the solid | `bench.words` ([page](skills/relief.md)) |
| Writing already on the piece, no text given: traced from the photo, and the finished metal checked against it stroke by stroke | `bench.traced` ([page](skills/lettering.md)) |
| The edges of a traced cut (engraving, seal, pierced outline) come out lumpy every 0.2 to 0.4 mm: the pixel's grain | `bench.graver`: `fair` (clean curves, sharp corners), `dot`, `ripple` ([page](skills/lettering.md)) |
| Signs, monograms drawn by hand, crossed strokes, rim, trench and medallion; dished discs (`relief.dished`) | `bench.relief` ([page](skills/relief.md)) |
| A museum piece seen from several sides; a traced sheet with openings | `bench.views`, `bench.prism` ([page](skills/museum_views.md)) |
| Plumage, scales or locks in rows, raised, with enamel cells | `bench.feathering` (`rows` lays them on the photo's outline, `chase` raises and fills) |
| Engraved lines, hatching, small motifs, milgrain to be read off the photo | `bench.detail` ([page](skills/surface.md)) |
| Hammered, bark and other textures; engraving on a face | `texture.apply_layers` ([page](skills/surface.md)) |
| Repeating relief | `engine/cad/ornaments.py`, `engine/cad/relief.py`, `surface_detail.py` |
| Links, hinges, clasps, bails, posts | `engine/findings.py`, `parts.py`, `joints/`, `cad/pendant_hang.py` |
| Enamel, onyx, mother-of-pearl laid in; white or black plated fields; coloured stones | cut the cell in the metal, then `Piece.fills`, `Piece.plated`, `Stone(material='emerald_cz')` (`_cz`: zirconia in that colour; without it the stone is planned and weighed as a natural one): `bench.finish` draws them and tells the factory |
| Raised leaves or petals wrapped round a turned form: a collar, a bangle's side, a bail | `bench.wrapped_leaf.leaf(place, Leaf(...))`: midrib, grooves and rim, facets already under the detail bar |
| Round bars free in space: prong baskets, galleries, cages, hooks, posts | `bench.rods` |
| Seeing the piece beside the photo after every change, part by part | `bench.live` ([page](skills/live_bench.md)) |
| A `detail` reject, or before the sign-off: which casting is coarse, in which measure, and where | `python -m bench.detail_report piece.stl`, or `detail_report.text(detail_report.report(metal))` |

Not in this table, or not sure which: ask the knowledge ([KNOWLEDGE.md](KNOWLEDGE.md)), first the recipe, then the tool.

Rules of construction: the finger hole, stone seats and moving parts are always exact CAD, cut or added last. Settings
are placed whole, never scaled or bent. All metal is added before anything is cut. Stones are never in the cast STL.

**Old path, not for the workbench.** These `engine/cad` modules serve the old automatic reading-to-ring path. Some heads
in them are one training piece at its own size: do not take them for your piece.

| Module | What it is fixed to |
|---|---|
| `motif_heads` | star, loop, scroll and ginkgo heads at the sizes of rg154, rg190, rg230, rg193 |
| `eye_head`, `eye_halo` | ring008's eye head, rg168's eye halo |
| `dome`, `rosette` | TAKIM 6R's oval dome and rosette |
| `reading_heads`, `clusters`, `side_stones`, `band_field`, `blend` | parts `plan.build` calls from a reading |
| `intent`, `plan`, `fit`, `coverage`, `content`, `compare`, `categories`, `isolate` | the path itself; of `plan` take only `union` and `to_mesh` |
| `rows` | where stones of a row sit; it builds no metal |

**Backs and shanks** are a design step like any other: [`skills/back.md`](skills/back.md) (no honeycomb on the finger
side; what is hollowed, what stays solid, wall gauges). A back left solid under a tall head needs its reason written at
the hand-over.

## 5. Build in layers and look after each one

The pictures need Blender, which `uv sync` does not bring: run `bash render/setup.sh` once, before the first look.

Coarse first (step 0.07 mm, seconds), in this order: band or base, main shape, setting, secondary shapes, detail. After
each layer:

1. `look.wires_over`: do the red edges run on the wire's real edges in the photo?
2. `look.outline` and `bench.edges.compare` (lines of the photo missing from the build, and lines too many): red is missing metal, blue is too much. Find the cause of each patch larger than a wire's width.
   Rows of domes or beads: `repeats.compare` (mark each row on the photo; it names a row missing, broken, packed or of
   another size before a reader does).
   A hoop, a link or any pierced piece: `openings.compare`. The outline can be right while the see-through hole is a third as
   wide (the section along the sight line decides it); change the section until no problem is left. It needs the photo cut
   out (`bench.cutout`).
3. `look.render` from the photo's camera, beside the photo: what lies over what? The numbers do not see a scroll that has
   sunk into the band. That mistake passed every gate on the first ring. `room='tent'` when the photo is bright all round
   (`look.photo_room` tells): in dark studio light the same good surface looks harder and rougher than the photo's. Look in
   both: 'studio' shows every bump, 'tent' shows the likeness.
4. The free views: does every wire end where a jeweller would end it? Does anything float, or cross through?
5. Every element of small stones: `stones_compare.compare` lays the built stones beside the photo's inside the same outline
   (count, cover, size, spacing, rows, widest bare place) and measures the metal between them: how much is bare, and the size
   of the beads when you give 6 measured on the photo (`beads_px`). `beside` draws it. A FAIL means look, and go back to the lay
   or the beads when you see it too. A PASS speaks only of the numbers in its line: read what it says is NOT READ, and hold the
   picture beside the photo for that, for light and for the shape of the beads.

Correct the trace or the construction, never the picture. Stop looking for more only when two rounds change nothing.

## 6. Finish

Build fine (step 0.04 mm or finer), cut the finger hole and seats, run `python -m bench.detail_report` (seconds; it names a
coarse casting and the place), then `checklist.sign_off`. `versions.two_versions(piece, out, photo=photo)` does both weights and
fails a drill that breaks through where the photo shows closed metal (`bench.break_through`).
Balls and capsules made with manifold (beads, granules, a disc's edge) need their segments given: the detail bar is 5 degrees
between facets wider than 0.1 mm, so 48 round a 2 mm edge and 80 round a 0.7 mm bead; the default 20 fails it. A failure goes back to the
step that caused it: a wall that is too thin is a gauge or a layout decision, not something to patch on the mesh.
Every note that stays is explained in words the caster understands.
**Closing slits (`bench.crevices`) is not a routine step**: it costs minutes per casting. Sign off without it first. Run it
only when the sign-off's `machines:` line (no route: nobody can make the piece) names a slit, and then only at the places it
names: `close_solid(..., ours=lambda at: <at is one of those places>)`. A slit that only loses some printers is no reason.
Between sign-offs run `python -m bench.quick_check <piece>/build.py photo.jpg` (from `engine/`): thin metal, stray bodies,
overlaps, fills, coarse turns, nicks and stones closer than 0.05 mm (`bench.stone_gap`) at the sign-off's own limits, each with its place. What it refuses the sign-off refuses;
a pass is not a sign-off, and it lists what it left out.
**The lighter version is the same design, only with less gold behind it.** Lay the stones and beads once, on the standard, and
reuse that layout: a pave laid again on the thinner wall came out with 199 stones for 211 (CB16) and 168 for 157 (CB17), another
piece. `versions` refuses other stones; that it looks the same from the photo's camera is yours to look at.
**Plan it from the start: every piece is delivered in two weights, small ones too.** `versions` alone only hollows thick backs, and
"no lighter safe option" means that it found no thick back, not that nothing can come out. Let the script take the wall and
section as arguments: `build(photo)` with the standard's, `build(photo, light=True)` with the casting floor's (`ask` "minimum
wall 18k"); the checker calls both, a script of your own `two_versions(piece, out, lighter=build(photo, light=True))`. Thin what nobody sees: the inside of a hollow body, the back of a
plate, the underside of a band.

## 7. Hand over

The workshop's `hand_over` is refused, and says what is missing, until: `brief` was called for this `reading.yaml` and the
skill pages it names were opened; `knows` was called for it and `applied.yaml` names, for every search with answers, one
answer you opened and what you apply from it (`python -m bench.searches reading.yaml` outside the workshop); `sizes.yaml` holds the deciding sizes with their sources and `build.py` takes them
(`bench.sizes`); and there are both weights.

**One size changes, all follows** ([page](skills/resize.md)): the ordered `finger`, `length` and `stone` rows are apart from
the rows the photo was read at (`photo finger`, `photo stone`), and every other length is worked out from them, never
typed. A chain's or bracelet's pitch is worked out from the ordered length, never typed. Before you hand over, once:
`python -m bench.follow build.py photo.png out/`. A size it says does not follow is built anew for that order, never
scaled; the spec sheet says which.

Write `lessons.yaml` first, passed or not (format: [`agent/lessons/`](lessons/README.md)): what went wrong, how it was
seen, the cause, the cure, the measurement that proves it, the element it belongs to.

STL, 3DM, spec sheet, the side-by-side sheet, and a short page: what was built, what was decided for hidden sides, what
was changed for casting and why. Someone who did not build the piece compares it with the photo.
Claws and beads of stones set after casting are handed over open (`bench.claws`, `Piece.as_set` keeps the closed look).

**Castable is half of it.** Three readers who did not build the piece grade it by the card of `agent/JUDGE.md`
(`bench.judging.pack` makes their pictures and text, `tally` applies the rule); at least two read it and no remark stays open (`judging.settle` closes one). Until then the piece is not finished: take their worst difference first, change the construction (not the
picture), sign off again. Give up only after two rounds that brought no gain, and hand over with the difference named.

**Stop and report, never deliver,** when: a check fails that the design itself causes, two elements of the photo cannot be
told apart, a stone has no safe seat, or the time is nearly used. Say which, with the picture.

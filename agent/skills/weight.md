# Skill: weight before design, heavy and hollow work: grams of a ring, band, bangle or plate before modelling, too heavy, too light, walls and drain holes of a large hollow piece, wide men's bands

Grades A, B, C: [hang](hang.md). Densities and grams: `engine/weight.py`, `knowledge/reference/metal_densities.csv`.

## Estimate grams first
- **When:** the order names a weight or a price, or a piece is large (cuff, bangle, medallion, wide band, box).
- **Do:** `python -m bench.grams band 20 8 2` (hole, width, thickness), `tube` (hoop, tube across, wall), `plate` (face
  area mm2, thickness, `--open` share pierced). A dome or ball shell is a plate of its surface area. Add stones, heads,
  findings, then quote the mesh's figure.
- **Number (18k yellow, flat section, finger hole 20 mm, computed, A):**

| Width | 1.6 thick | 2.0 thick | 2.4 thick |
|---|---|---|---|
| 4 mm | 6.7 g | 8.6 g | 10.5 g |
| 6 mm | 10.1 g | 12.9 g | 15.7 g |
| 8 mm | 13.5 g | 17.1 g | 20.9 g |
| 10 mm | 16.8 g | 21.4 g | 26.2 g |

  A half-round or oval section is 0.79 of these. 14k: times 0.84; 22k: times 1.15 (density ratio, A).
- **Check on the STL:** `weights_g` of the sign-off (union volume, `analysis/CONVENTIONS.md#8. Weight sanity table (18k yellow, union volume)`
  gives what real files of ours weigh, A).
- **Wrong:** summing overlapping shells (5 to 20 % high, `analysis/CONVENTIONS.md` 7): union first.

## Targets: two weights for every piece
- **When:** every order, before modelling: weight decides the metal bill and the price.
- **Do:** quote **recommended** and **lightest**, and name the move that gets from one to the other with its grams. Take
  targets from measured pieces only, never from a shop listing.
- **Number (18k, A unless marked):**

| Piece | Recommended g | Lightest g | Move, and grams it saves |
|---|---|---|---|
| Plain or thin fashion ring | 1.3 to 2.2 (our files) | 1.4 for a 1.0 x 1.1 wire, US 8.5 | nothing worth taking |
| Band 4 mm, size 7 (hole 17.3) | 5.9 at 1.6 thick | 4.3 at 1.2 | 0.4 g per 0.1 thinner |
| Man's band 8 mm, size 10 (19.8) | 17.0 at 2.0 | 9.8 at 1.2 (12.4 at 1.5) | 0.9 g per 0.1 thinner; 2.1 g per mm narrower |
| Signet (two files) | 7.2 and 15.5, back already hollow | thinner plate, only by measuring | the hollow back saved about 1.3 and 2.2 (computed from its size) |
| Small pendant: solitaire, key, drop | 1.1 to 1.7 | the same | nothing |
| Rod or wire sculpture (15 rods of 2.0) | 21.9 solid | 16.4 as 0.5 wall tube | tube rods, 5.5 g |
| Tube bangle 57 inside | 31 (6 mm tube, 0.6 wall) | 25 (5 mm tube) or 26.5 (0.5 wall) | 4.7 g per 0.1 of wall; about 6 g per mm of tube; solid is 87 |
| Line or station bracelet | 10 to 31 | station type 3.6 | stones further apart on chain |
| Heavy link bracelet, cuff | 37 to 55; cuff 17.9 | measure | pierce the inside |

  A bought design with its own look: what lightening really gave on our finished pieces (standard to lightweight, g,
  `HANDOVER.md`): signets 10.4 to 8.5 and 26.7 to 21.5; cuffs 28.6 to 26.8 and 37.7 to 32.1; a kada 53.4 to 42.5; an owl
  brooch 26.7 to 22.0; an earring 14.9 to 13.4; an earring pair 14.6 to 10.0; a swivel ring 92.4 to 44.6. So expect **5 to
  20 %** from hollowing the backs; more only by rebuilding walls by hand. Museum weighings for comparison: a silver toe
  ring 25 g, another 11 g, a pocket watch 57 g, brooches 20 and 100 g, a silver snuff box 72 g
  ([V&A](https://collections.vam.ac.uk/item/O1345989/), O1346138, O140636, O112577, O111113, O103569); a gold signet
  about 4.7 g and an ancient gold ring of 15 mm bore 5.4 g ([BM](https://www.britishmuseum.org/collection/object/H_AF-845),
  G 1896,0201.189; search excerpts, C).
- **Check on the STL:** grams of the unioned mesh against both figures; give the customer both.
- **Wrong:** drawing first and finding 40 g on a 15 g budget; promising a lighter version that was never built.

## Too heavy
- **When:** the estimate or mesh is over the order, or the lightweight version is drawn: how to remove gold safely.
- **Do, in this order:** 1 hollow from behind (`bench.hollow`, `lighten`); 2 pierce the hidden back; 3 narrow or thin
  where it does not show; 4 walls down to the floor of the metal ([metal](metal_choice.md)); 5 lower the karat only with
  the customer's yes. Never from claws, shank bottom, hinge knuckles or bail. [C judgement]
- **Grams:** see the moves in the table above. Each hollow wall keeps the floor of `metal_choice`; a lighter version that
  shows its hollow is wrong.
- **Check on the STL:** thinnest wall (`bench.machines.table` measures), front look unchanged (`bench.versions`).

## Too light or flimsy
- **When:** under the ordered weight, or it flexes, dents or spins.
- **Do:** thicken the shank at the palm side, deepen the gallery, close openwork backs, more claw metal; a hollow ball or
  bangle goes solid before it gets a thinner wall. Keep the face.
- **Check on the STL:** minimum wall and shank thickness; grams.

## A large hollow piece: walls, outlets
- **When to hollow:** a section over about 4 mm (it casts porous, and resin patterns that thick crack the mould; B
  `metals_casting/README.md`), a dome, ball, bangle, animal or medallion body, or grams over the order. Not under a
  claw, a seat, a hinge or the palm side of a shank.
- **Declare the wall:** write the wall you built on the spec sheet, measure the thinnest wall of the delivered file, and
  print both. Under 0.5 on a worn face, warn the customer. No tool compares the two yet: read them yourself. The limits
  themselves are `engine/castability.py` and `casting_rules.csv` (`cast.wall.*`, `cast.hollow.escape`); ask the caster.
- **Do:** even wall; **two** outlets, far apart, at the lowest and least seen places (inside of a bangle, back of a dome,
  inside the finger hole), so investment flows through and the core is held; close by a cast plug or the part over them;
  never a sealed void. `bench.hollow.shell(..., vent=2.0)`: its own default 1.6 is under `cast.hollow.escape`.
- **Measured (A, practice files):** hollowed signet backs are 1.6 deep under a plate of 1.1 to 1.4 with side walls 0.9 to
  1.5 (2 files); tall pavé is 0.6 tiles on a 0.6 liner, open through slits and seat holes (1 file); under a small stone the
  hole is 0.3 to 0.5 of the stone. None of the designs seals a hollow on purpose. Two files carry inside-out shells (1 and
  8), which a printer reads as voids: look for them.
- **What fails first (C judgement):** the core shifts and one side of the wall goes to nothing; the polisher breaks
  through where up to 0.2 comes off; investment stays in a pocket behind one hole; a face dents in wear.
- **Check on the STL:** `parts = mesh.split(only_watertight=False)`; any part with `volume < 0` is a sealed void. Wall by
  `machines.table` `measures`; section it at the thinnest place.
- **Wrong:** one pin hole in a large core; heating a sealed hollow ([assembly](assembly.md)).

## Wide men's bands
- **When:** a band 6 mm or wider.
- **Do:** domed inside (comfort fit) with a flat or shaped outside; hollow the inside only if the wall stays 0.8 and the
  edges stay solid. [C]
- **Number:** size by a gauge of the **same width**: a flat wide band feels tighter (advice, row `wide_band_size`: a quarter size from 6 mm, half from 8),
  and shops disagree on comfort fit (half a size down, or none). [C
  [whiteflash](https://www.whiteflash.com/blog/comfort-fit-vs-standard-fit-wedding-bands/),
  [quince](https://www.quince.com/ring-size-guide)]; a 7 mm comfort gauge set is sold [B Esslinger]. Ask.
- **Check on the STL:** inner diameter at the middle of the width (the narrowest), edge radius 0.3 or more [C], grams
  from the table above.
- **Wrong:** measuring a domed bore at the edge: the ring comes out small.

## Worked example: a 16 g budget for a man's 8 mm band, size US 10 (hole 19.8)
1. **Grams first:** `python -m bench.grams band 19.8 8 2.0` = 17 g: over by 1 g. Recommended 16 g, lightest 12.4 g
   (1.5 thick).
2. **Change:** thickness 1.85 (16 g) keeps the look; or groove the face (less metal where it shows as design).
3. **Size:** ask the wide-band gauge size; inside domed 0.3 mm.
4. **Check:** mesh union weight, narrowest bore equals the ordered size, edges rounded.
5. **Hand over:** STL, size, expected grams, "finishing takes up to 0.2 mm" (`metal_choice`).

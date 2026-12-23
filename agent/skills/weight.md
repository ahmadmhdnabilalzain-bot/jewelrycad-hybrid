# Skill: weight before design, heavy and hollow work: grams of a ring, band, bangle or plate before modelling, too heavy, too light, walls and drain holes of a large hollow piece, wide men's bands

Grades A, B, C: [hang](hang.md). Densities and grams: `engine/weight.py`, `knowledge/reference/metal_densities.csv`.

## Estimate grams first
- **When:** the order names a weight or a price, or a piece is large (cuff, bangle, medallion, wide band, box).
- **Do:** `python -m bench.estimate band 20 8 2` (hole, width, thickness), `tube` (hoop, tube across, wall), `plate` (face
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

## Targets that real pieces meet
- **When:** no weight is ordered and the piece must feel right.
- **Do:** start from our files' weights (CONVENTIONS 8), the earring limits ([wearing](wearing.md)) and shop listings
  (`design_craft.yaml#pendant_and_bangle_weight`, C); a tube bangle 57 mm across inside, 6 mm tube, 0.6 wall is 31 g; the
  same solid 87 g (computed, A).
- **Check on the STL:** grams against the order; say both numbers when they differ.
- **Wrong:** drawing first and finding 40 g on a 15 g budget.

## Too heavy
- **When:** the estimate or mesh is over the order.
- **Do, in this order:** 1 hollow from behind (`bench.hollow`, `lighten`); 2 pierce the hidden back; 3 narrow or thin
  where it does not show; 4 walls down to the floor of the metal ([metal](metal_choice.md)); 5 lower the karat only with
  the customer's yes. Never from claws, shank bottom, hinge knuckles or bail. [C judgement]
- **Number:** each hollow wall keeps the floor of `metal_choice`; a lighter version that shows its hollow is wrong.
- **Check on the STL:** thinnest wall (`bench.machines.table` measures), front look unchanged (`bench.versions`).

## Too light or flimsy
- **When:** under the ordered weight, or it flexes, dents or spins.
- **Do:** thicken the shank at the palm side, deepen the gallery, close openwork backs, more claw metal; a hollow ball or
  bangle goes solid before it gets a thinner wall. Keep the face.
- **Check on the STL:** minimum wall and shank thickness; grams.

## A large hollow piece: walls, outlets
- **When:** a dome, ball, hollow bangle, thick animal or medallion back (over about 3 mm solid, resin must be shelled).
  [B [Formlabs](https://formlabs.com/white-papers/introduction-to-casting-for-3d-printed-jewelry-patterns/)]
- **Do:** even wall; **two** openings so investment fills and the core is held (`casting_rules` `cast.hollow.escape`);
  close them by a cast plug or a part over them; never a sealed void.
- **Number:** wall 0.6 to 0.8 mm cast gold [B: Materialise 0.6 natural, 0.8 plated brass; Formlabs 0.7 wall resin];
  ring band walls 1 mm [B Materialise]; openings 1.5 mm or more, 2 mm better [B [Formlabs forum](https://forum.formlabs.com/t/recommended-minimum-drain-hole-and-vent-hole-sizes-by-material/16829)].
  **Ask the caster.**
- **Check on the STL:** `parts = mesh.split(only_watertight=False)`; any part with `volume < 0` is a sealed void. Holes at
  opposite ends; wall by `machines.table` `measures`.
- **Wrong:** one pin hole in a large core (it shifts, the wall goes to nothing); heating a sealed hollow
  ([assembly](assembly.md)).

## Wide men's bands
- **When:** a band 6 mm or wider.
- **Do:** domed inside (comfort fit) with a flat or shaped outside; hollow the inside only if the wall stays 0.8 and the
  edges stay solid. [C]
- **Number:** size by a gauge of the **same width**: a flat wide band feels tighter (shops say up half a size from 5 to 6 mm),
  and shops disagree on comfort fit (half a size down, or none). [C
  [whiteflash](https://www.whiteflash.com/blog/comfort-fit-vs-standard-fit-wedding-bands/),
  [quince](https://www.quince.com/ring-size-guide)]; a 7 mm comfort gauge set is sold [B Esslinger]. Ask.
- **Check on the STL:** inner diameter at the middle of the width (the narrowest), edge radius 0.3 or more [C], grams
  from the table above.
- **Wrong:** measuring a domed bore at the edge: the ring comes out small.

## Worked example: a 16 g budget for a man's 8 mm band, size US 10 (hole 19.8)
1. **Grams first:** `python -m bench.estimate band 19.8 8 2.0` = 17 g: over by 1 g.
2. **Change:** thickness 1.85 (16 g) keeps the look; or groove the face (less metal where it shows as design).
3. **Size:** ask the wide-band gauge size; inside domed 0.3 mm.
4. **Check:** mesh union weight, narrowest bore equals the ordered size, edges rounded.
5. **Hand over:** STL, size, expected grams, "finishing takes up to 0.2 mm" (`metal_choice`).

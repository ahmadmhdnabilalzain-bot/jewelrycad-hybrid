# Skill: wear, repair and service: what breaks and wears out on each part, how to design against it, resizing and repair

Grades A, B, C: [hang](hang.md). Shop inspections most often find wear in: claws, then the palm side of a shank, chain contact
points and clasps. [C [Jewelers Mutual](https://www.jewelersmutual.com/the-jewelry-box/guide-to-jewelry-inspections)]

## Part by part
How fast is given only where a source measured it. "No figure known" means: design for it, promise no number of years.

| Part | What wears or breaks | How fast | What the jeweller builds |
|---|---|---|---|
| Claws | tips rub flat and catch; the stone leaves | no figure known | metal over the stone to wear away and to retip; see Claws |
| Shank, palm side | gets thin, then cracks | 6.15 mg in one year on one 18k ring (A, one wearer, below) | the thickest section, plain |
| Chain and links | each link saws the next at the contact | no figure known | full section at every loop, joints soldered or welded shut |
| Jump rings | open, then drop the piece | no figure known | soldered; a split ring only where the customer changes it |
| Clasp and safety | spring tires, tongue cracks, catch deforms | no figure known | a bought or wrought clasp on a soldered ring, plus a second catch |
| Hinge, catch of a bangle | knuckles get slack, pin walks | no figure known | long knuckle line, pin that can be driven out and replaced |
| Brooch pin and catch | pin bends, catch opens | no figure known | wrought stem, riveted so it can be changed; a locking catch |
| Earring post, wire, back | post bends at the root, back loosens | no figure known | wrought post or wire (not cast), a back that is bought and replaceable |
| Pavé and channel setting | beads and walls wear, stones drop | no figure known | stones below the surface that rubs; none on the palm side |
| Bezel | the thin lip wears through at the outer edge | no figure known | lip at the floor of the metal or more, edge rounded, not knife thin |
| Rhodium and plating | wears off at the edges and the back of a ring | no figure known | say so on the sheet: replating is service, not a fault |
| Glued pearl, enamel | glue lets go; enamel chips at a knock | no figure known | a pin under a pearl; enamel sunk inside a metal rim |

## Claws
- **When:** any set stone.
- **Do:** claw tip with metal to be retipped and to wear: GIA benchmarks (round brilliant, angled claws): finished claw
  height 75 to 85 % of the table height, contact 33 to 50 % of the crown, bearing removes 40 to 50 % of the claw.
  [A [GIA](https://www.gia.edu/bench-tip-avoid-stone-loss-with-quality-assurance-benchmarks)]
- **Number:** diameters by karat: `gold_production` floors.
- **Check on the STL:** claw diameter at the bearing after the seat is cut; tip height over the girdle.
- **Wrong:** a thin needle claw that reaches just over the girdle: no metal to wear.

## The shank at the palm side
- **When:** every ring worn daily.
- **Do:** thickest at the bottom half, plain back; more for hands that work.
- **Number:** one 18k ring lost 6.15 mg (0.39 mm3) in a year, most on a beach holiday
  ([Gold Bulletin](https://link.springer.com/article/10.1007/BF03215623), A, one wearer). One ring in one life is not a
  rate to multiply: build above the floor of the karat and more for rough use.
- **Check on the STL:** `z` section at the bottom of the shank against the floor of its karat.
- **Wrong:** a thin knife edge at the bottom; a pattern cut into the palm side that wears away.

- **Measured on designers' rings (A, 8 files, `analysis/pairs/GROUP_classic.md`):** bottom thickness 1.10 to 2.09,
  0.08 to 0.11 of the inside diameter, about 1.7 on women's rings; bottom width 1.0 (a wire ring) to 5.0 (a signet). The
  one file that thins to 0.89 beside a bar is noted there as to be kept at 1.0 or more.

## Chains and links
- **When:** any chain or linked line.
- **Do:** wear is at the contact points: the loop where one link passes another gets the most section; every jump ring
  soldered or welded shut; end links heaviest. [C]
- **Number:** section at the contact at least that of the rest of the link; never under `casting_rules` wire floor.
- **Check on the STL:** thinnest section at each loop.
- **Wrong:** open jump rings; a thin loop on a heavy link.

## Clasps, hinges, pins, posts
- **When:** every moving or sprung part.
- **Do:** make wear parts replaceable: bought clasp on a soldered ring, hinge pin that can be pushed out, brooch stem
  riveted, screw or push post. Cast gold is a poor spring: clasp tongues are wrought sheet (`findings.csv#FCW-068`). [C]
- **Check on the STL:** a way to get each pin out; hinge walls at the floor or over.
- **Wrong:** a riveted pin with no knockout; a cast spring in 21k or 22k.

## Resizing and future repair
- **When:** a ring that may change size, or a customer's heirloom piece.
- **Do:** leave a plain arc at the back with no stones or pattern; say when it cannot be resized (full eternity, tension,
  two-finger, enamel all round). [C] Stones limit the heat a repair may use: `stone_types`.
- **Number (A, 20 designs of the practice files, `tools/measure_practice.py`):** the unbroken plain arc at the palm (width
  and thickness within 10 %) runs from 20 to 310 degrees, median about 110; 9 designs leave less than a quarter (90). So
  designers do not promise resizing by default. A customer who expects it gets 90 degrees or more [C]; under 60, say the
  ornament will be cut into.
- **Check on the STL:** which part of the bore has pattern or seats; length of plain arc.
- **Wrong:** stones set round a band that the customer expects to resize.

## What the workshop must be told
- **Do:** on the spec sheet: karat and solder, rhodium, claws to be looked at on a regular service [C], no bleach for gold
  alloys or pearls [C].

## Worked example: a daily ring with a centre stone
1. **Look:** round 6.5 mm, four claws, plain band 2.2 x 1.7.
2. **Change:** palm side 1.9 thick; claws 4 or 6 at the floor or over, tips rounded, height 80 % of the table height.
3. **Check:** section at the bottom; claw waist after the seat; plain arc at back 60 % of the band.
4. **Hand over:** note: how many sizes the plain arc allows is the repairer's call; check claws at each service.

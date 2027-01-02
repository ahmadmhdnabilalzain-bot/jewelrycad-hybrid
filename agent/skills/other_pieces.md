# Skill: pieces that are not ring, pendant, earring, bracelet, necklace or brooch: tiara, diadem, forehead ornament, hair comb, hairpin, hand chain, belt, buckle, garment ornament, armlet, anklet, toe ring, watch bezel or bracelet, two-finger ring, box and other objects

**Must be known before building:** without that answer the piece is not signed off, only delivered on a stated
assumption. Ask of each: **what holds it on, what keeps it stiff, what touches skin, hair or cloth, what it weighs.** Grades A, B, C:
[hang](hang.md). Museum sizes below are of real pieces, catalogued at <https://collections.vam.ac.uk/> under the number
given (V&A, A); they are what has been made, not a standard: measure the wearer or ask. Weight before design:
[weight](weight.md). No casting machine takes a piece bigger than its flask: split it ([machines](machines.md),
[assembly](assembly.md)).

## Head: tiara, diadem, crown
- **When:** a band with a raised front worn on the head.
- **Must be known before building:** the head measurement round where the band sits (forehead hairline to behind the ears). Guessed: the band pinches or slides off.
- **Do:** the plan view follows the head (an open oval), the front leans back a little, the ends carry loops for hairpins
  or take a comb; hollow and pierce everything, stiffen with a continuous base rail.
- **Number:** whole tiaras 139 to 235 wide, 45 to 190 deep, 53 to 91 high mm (V&A O115162, O72800, O153154, O152938, A);
  closed diadem 175 to 178 across inside (O375890, O123114, A). Base rail 2 to 3 mm, loops 3 to 4 mm inside, 1 mm wire. [C]
- **Check on the STL:** `extents`; the base rail lies on one smooth curve; rail section at least the number; loops open.
- **Wrong:** a flat rail that rocks on the head: curve it; a heavy front that tips forward: lighter front, longer sides.

## Hair: comb and hairpin
- **When:** teeth or a long stem that goes into the hair.
- **Must be known before building:** how thick the lock of hair is that must hold it (finger and thumb round it, across in mm). Guessed: the pin falls out, or will not go in.
- **Do:** stem and teeth are work-hardened wire or sheet, **not** cast soft gold: cast the head, solder or screw bought
  teeth; round every tip. Where teeth are cast none the less and the photo leaves their size open, draw about 1.5 mm
  at the root tapering to 1.0 near the rounded tip (our choice; 1.0 is the free wire floor, `wax_printed_minimums`, C).
  Where the photo shows them finer, keep the photo: the sheet says it. A 33 mm tooth of 1.0 x 1.5 mm in cast 18k takes
  a set under about 2 N at the tip, with a 1.5 mm root about 4 N (plain bending sum, `engine/test_kinds_edge.py`).
- **Number:** combs 92 to 121 wide, 35 to 117 high (V&A O77769, O77572, O156667); hairpins 70 to 165 long (O1484420, O1360678,
  O41066, A). Stem 1.2 to 2 mm, tips rounded to half its width; teeth 1.5 to 2.5 mm apart. [C]
- **Check on the STL:** tip radius; the head's centre of mass close to the stem's root, or the pin turns in the hair.
- **Wrong:** cast thin teeth that bend or snap; a heavy head on one smooth pin: two tines, or a waved stem.

## Forehead ornament (tikka, mang tikka, head chain)
- **When:** a pendant on the forehead held by a chain to the hair.
- **Must be known before building:** the length from the hairline, where the hook holds, to where the drop should sit between the brows. Guessed: the drop sits on the nose or in the hair.
- **Do:** light, hollow, smooth domed back against skin, hook or comb at the chain's end
  (`design_craft.yaml#tikka_and_head_ornaments`).
- **Number:** centre drops 26 x 43 mm (V&A O120557); bands across the brow 180 to 280 wide, to 90 high (O79567, O120560, A).
- **Check on the STL:** weight ([weight](weight.md)), target under 15 g for the drop [C]; no edge on the back.
- **Wrong:** heavy solid centre that swings and hits the nose.

## Hand: hand chain (hathphool), hand ornament
- **When:** a bracelet joined by chains to one or more finger rings.
- **Must be known before building:** the distance from the wrist crease to the base of the ringed finger, hand flat. Guessed: the chains pull the ring off, or hang slack.
- **Do:** ring and wrist are adjustable; chains carry slack for a fist; plates on the back of the hand are small and
  linked, never one stiff plate.
- **Number:** a hand ornament 190 long (V&A O1316498, A); wrist to ring measured on the wearer; 15 to 20 mm extender. [C]
- **Check on the STL:** every unit has two eyes; no unit longer than 30 mm on the back of the hand. [C]
- **Wrong:** fixed length: the ring pulls off when the hand closes.

## Belt and belt buckle
- **When:** a buckle for a strap, or a belt of linked plates.
- **Must be known before building:** the strap width and thickness (for a plate belt: the waist where it is worn). Guessed: the strap does not pass the slot, or the buckle sags on it.
- **Do:** buckle = frame, a bar for the strap, a tongue (prong) or hook on its own pin, a keeper. Cast frame and plates; the
  tongue pin is drawn wire. A plate belt: units with hinges like a bracelet, adjustable at the closure.
- **Number:** buckles from 27 x 28 to 173 x 67 mm, 3 to 19 deep (V&A O382427, O90621, A); belts 440 to 900 long, 31 to 63
  wide (O1139453, O1374364, O1295637, A). Strap slot = strap width + 1 and strap thickness + 1; frame bar 3 mm or more in gold. [C]
- **Check on the STL:** slot size; section of the bar that takes the pull; no sharp back edge on the strap or shirt.
- **Wrong:** a hollow or thin bar that bends at first pull; a buckle too heavy for the strap, sagging.

## Garment: bodice ornament, clothing clasp, button
- **When:** sewn or pinned to cloth.
- **Must be known before building:** the cloth it goes on (thin silk, wool, leather): it decides pin, loops and grams. Guessed: the cloth tears or the piece flops.
- **Do:** flat back, sewing loops or a brooch pin in the top third ([findings](findings.md)); large pieces in hinged
  sections so they follow the body.
- **Number:** bodice ornaments 70 x 88 to 274 x 41 mm, about 10 to 22 deep (V&A O147412, O73212, O112121, A). Sewing loop
  2 mm inside, 0.9 mm wire, one each 30 to 40 mm. [C]
- **Check on the STL:** loops open and behind, centre of mass near the upper loops.
- **Wrong:** one pin for a long piece: it flops forward.

## Arm: armlet, upper-arm cuff
- **When:** a band above the elbow.
- **Must be known before building:** the arm's circumference where it sits. Guessed: the armlet slides to the elbow or cannot go on.
- **Do:** open cuff with sprung ends, or hinged; the gap or hinge passes the arm; inside smooth; oval, not round.
- **Number:** ancient and 18th century armlets 84 to 124 high, 61 to 117 wide (V&A O120214, O111701, O69624, O140678, A).
  **Measure the arm where it sits**; a wrist figure is far too small. [C] Spring ends need hardened gold, wall per
  [metal](metal_choice.md).
- **Check on the STL:** inner oval against the measured arm; gap; thickness at the back that bends.
- **Wrong:** a soft thin cuff that stays open: thicker back, hinge instead.

## Ankle: anklet, ankle bangle; toe ring
- **When:** worn at the ankle or on a toe.
- **Must be known before building:** the circumference of the ankle, or of the toe. Guessed: it falls off over the heel, or cuts in.
- **Do:** anklet chain: `other_sizes.csv#anklet_rio_len`; rigid anklets hinged, as a bangle. It hits shoes: low, rounded,
  no drops that catch. Toe ring open behind, so it fits.
- **Number:** rigid anklets 98 to 116 across (V&A O144718, O79370), child or slim 63 (O142405, A); toe rings, ceremonial,
  to 45 x 32 (O119517, O1345989, A).
- **Check on the STL:** inner size; nothing stands more than 6 mm off the ankle. [C]
- **Wrong:** a bangle opening copied from the wrist.

## Watch parts: bezel, case, lugs, watch bracelet
- **When:** a piece around or beside a bought movement or case.
- **Must be known before building:** the watch's lug width or the movement's reference. Guessed: the bracelet or bezel does not fit the watch at all.
- **Do:** **ask for the movement, crystal, or case drawing**; never invent them. Lugs hold a spring bar; bezel seats the
  crystal; a bracelet is links with removable screws or pins.
- **Number:** spring bar 1.5 to 1.8 mm, its length = lug width (common 18, 20, 22); [C] a gold watch bracelet 161 long x 25
  wide x 9 high weighs 57 g with its watch (V&A O140636, A). Press-fit and bar holes: the watchmaker's figures.
- **Check on the STL:** lug inner width equals the bar length; holes left as pilot holes to drill.
- **Wrong:** a cast bezel to a guessed crystal size.

## Two-finger (double) ring, knuckle ring
- **When:** one piece on two or more fingers.
- **Must be known before building:** the size of each of the two fingers, taken with the fingers side by side. Guessed: it stops at a knuckle, and cannot be resized.
- **Do:** two finger holes measured **separately** (each finger's size), axes spaced by the two half outer widths plus
  their natural gap, bridge only above; comfort-fit inside; it cannot be resized later.
- **Number:** measure the hand closed and open: centre distance about 18 to 22 mm [C]; inner wall between holes 1.2 or more
  [C]; a mid-finger ring sits 1 to 2 sizes under the base size. [C]
- **Check on the STL:** distance of the two bore axes; both bores clean; edges between fingers rounded
  (`design_craft.yaml#comfort_between_fingers`).
- **Wrong:** two equal holes, no room to bend the fingers.

## Objects: box, case, thimble, small vessel
- **When:** not worn: snuff or pill box, amulet case, thimble, frame.
- **Must be known before building:** what it must hold, its length, width and height inside. Guessed: the thing it is for does not go in.
- **Do:** separate lid on a hinge with 3 or more knuckles ([moving parts](moving_parts.md)), a lip so the lid seats; walls
  stiff by ribs or a dome; the base flat on three points.
- **Number:** boxes 66 x 40 x 15 to 100 x 80 x 30 mm, one silver box 72 g (V&A O58352, O103569, A); thimble 17 high x 12
  across (O361500, A). Wall 0.8 to 1.2 mm for 30 to 80 mm panels. [C]
- **Check on the STL:** lid closes on the lip, gap 0.1 to 0.2 after fitting [C], hinge axis straight.
- **Wrong:** a large flat lid that warps in casting: dome it or rib it.

## Stiffness of any large thin piece
- **When:** a sheet, frame or band longer than 40 mm.
- **Do:** a rim or rib stiffens more than more thickness: bending stiffness grows with the cube of the height. [A]
- **Number:** rim at least twice the sheet's thickness; openwork struts per the floors. [C]
- **Check on the STL:** section through the longest span: is there a rib or curve? **Wrong:** a flat 1 mm plate 80 mm long.

## Worked example: a bridal hair comb with a floral head, one photo
1. **Look:** flower spray 90 x 45 mm on a comb; ask the hair: where does it sit, how thick. Head of 18k, teeth bought.
2. **Grams first:** `python -m bench.grams plate 2400 0.8 --open .5` = 15 g; with leaves and stones plan 20 to 25 g.
3. **Build:** pierced head, a rail 2.5 x 1.5 mm along the foot with a slot for a bought or drawn comb, 5 teeth, 2 mm apart.
4. **Check:** head's mass over the rail; tips round; no point sticks out to catch a veil.
5. **Hand over:** STL of head; order line for the comb (width, teeth, gold); note: solder comb before setting.

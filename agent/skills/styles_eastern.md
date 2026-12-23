# Skill: style: Gulf bridal, Khaleeji, Emirati, Ottoman, Turkish, kundan, meenakari, Indian temple jewellery

How each style is **built**. The photo is the order: use this to name what it shows and to decide what it hides.
Lines marked (judgement) have no source. No size here is a build size: take sizes from the photo and the floors.

## Gulf bridal

- **Know it:** worn in layers of yellow gold: a close choker of hinged square elements (murtaʿasha) with rows of small
  flat stamped pieces streaming from them, longer necklaces (a large crescent centre; a coin chain), a head disc with
  hanging chains, a belt of square or round links with bells or tassels, a hand ornament chaining rings to a bracelet,
  spiked bangles ([Bakker and McKeown](https://www.academia.edu/121008484/From_Cradle_to_Grave_A_Life_Story_in_Jewelry)).
  A modern wedding set is a matched necklace, bracelet, ring and earrings (same).
- **Layout** (judgement): one centre, mirrored halves, each tier wider and longer than the one above; one repeated unit
  carries the whole set, so every piece is recognisably the same family.
- **Build:** the repeated unit once, then its copies; hinge or ring every unit (`bench.links`, `engine/joints/rings.py`);
  fringes are separate flat pieces (`bench.flat_plate`) that swing; hang it and check it (`bench.hanging`).
- **Back** (judgement): plain, smooth, the joints in one plane so the piece lies flat on skin and cloth.
- **Wrong when:** the fringe is one stiff plate; units differ by accident; the set's pieces share no unit; the piece is so
  solid that it cannot be worn at its weight.

## Ottoman and Turkish

- **Know it:** floral ornament in gold set with turquoise and red cabochons or glass, favoured for brides
  ([Met, late 18th century pendant](https://www.metmuseum.org/art/collection/search/881757)); wirework (telkari) of
  thin twisted silver from Mardin and Midyat ([shop page, weak](https://www.nadirum.gold/blog/gerdanlik-ottoman-choker-necklace)).
- **Layout** (judgement): a rosette or blossom centre, sprays or a crescent around it, drops below.
- **Build:** a frame wire first, then the infill one gauge thinner (`bench.patterns`, `bench.strands`, gauge ladder in
  `analysis/CONVENTIONS.md`); cabochons in collets; the blossom domed, not flat.
- **Back** (judgement): filigree shows its own back, so every wire is finished; a solid dome is hollowed.
- **Wrong when:** filigree read as a flat lace of one gauge; wires that only touch; faceted stones where the photo has domes.

## Kundan and meenakari

- **Know it:** large uncut or flat stones with no claws, each framed by a soft band of pure gold, often on foil
  ([V&A](https://www.vam.ac.uk/articles/traditional-indian-jewellery-making), [Wikipedia](https://en.wikipedia.org/wiki/Kundan));
  coloured enamel on the **back and inner faces**, seen only by the wearer (V&A, the Mughal combination).
- **Layout** (judgement): stones edge to edge in rows and flowers, a border of small drops or pearls, symmetry.
- **Build:** one flat collet per stone, following that stone's own irregular outline (trace it; never a catalogue round);
  neighbouring collets share their wall; the back is an enamel field in cells (`bench.photo_cells.cut_cells` for cells read
  from a back photo, [colour and finish](colour_and_finish.md)).
- **Back:** the second face of the piece: a floral or leaf enamel drawing in cells with gold walls. No back photo: say the
  drawing is a decision.
- **Wrong when:** prongs; brilliant-cut sparkle; gaps of bare metal between stones; a blank back.

## Indian temple jewellery

- **Know it:** yellow gold first made to adorn temple idols, set with red and green stones
  ([Nagercoil](https://en.wikipedia.org/wiki/Temple_Jewellery_of_Nagercoil)). Tamil forms: coin chains, mango
  (paisley) link chains, armlets with a cobra ([Wikipedia](https://en.wikipedia.org/wiki/Jewellery_of_Tamil_Nadu)).
- **Layout** (judgement): a deity, bird or flower medallion as leader; repeated small units; a fringe of beads or drops.
- **Build:** the figure as a relief raised from sheet, hollow behind ([relief](relief.md), [human figure](human_figure.md));
  stones in closed collets along the outlines; beads as separate balls (`bench.strands.granules`).
- **Back** (judgement): hollow and smooth, following the front; loops for cord or links.
- **Wrong when:** the figure is flat line engraving; outlines lose their stone rows; the drops cannot move.

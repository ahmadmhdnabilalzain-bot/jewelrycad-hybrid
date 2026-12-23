# Skill: style: Gulf bridal, Khaleeji, Emirati, Ottoman, Turkish, kundan, meenakari, Indian temple jewellery

How each style is **built**. The photo is the order: use this to name what it shows and to decide what it hides.
Lines marked (judgement) have no source. No size here is a build size: take sizes from the photo and the floors.

## Gulf bridal

- **Know it:** yellow gold worn in layers: a choker of small squares side by side with strings hanging from them
  (murtaʿasha), longer necklaces, a forehead or head ornament, belt, hand ornament, spiked cuffs (bu shouk)
  ([Bakker and McKeown](https://www.academia.edu/121008484/From_Cradle_to_Grave_A_Life_Story_in_Jewelry),
  [UAE Ministry of Culture](https://moc.gov.ae/en/%D8%A7%D9%84%D8%B3%D8%AC%D9%84-%D8%A7%D9%84%D9%88%D8%B7%D9%86%D9%8A/al-murtaisha/)).
- **Shared by the neck pieces below:** 4 of 4 are a row of units that move on each other, never one rigid collar;
  3 of the 3 with a description hang things from the row (chains, pendants, bells); pearls or beads in 3 of 3.
- **Layout:** repeated units either side of the neck, the larger or set unit at the centre (murtaʿasha: stones on the
  central squares), hanging rows below; pendants end in pearls, small crescents or almonds (UAE).
- **Build:** one unit, then copies; a ring or hinge between every two (`bench.links`, `engine/joints/rings.py`); each
  hanging element free on its own ring, a flat piece from `bench.flat_plate` or a bead; prove it hangs
  (`bench.hanging`). Plaques are openwork (Qatar): pierce them, then weigh.
- **Gold bead:** hollow, from sheet and wire, with granulation; on Saudi work turquoise set in it (Met 452961).
- **Back:** not shown by any record found: keep it smooth and the joints in one plane (judgement). Closure on the Qatar
  necklace: hook and loop on a thick chain, on large conical links added later.
- **Wrong when:** the fringe is one stiff plate; units differ by accident; the set's pieces share no unit.

## Gulf reference pieces

Read through search results; open the record before quoting more. No Bahraini record and no gold Omani one was found:
the British Museum's Omani necklaces found are silver with amulet cases.

| Piece, date | What it is | Size as recorded |
|---|---|---|
| [Qatar, Merta'asha necklace, 20th c.](https://artsandculture.google.com/asset/gold-necklace-unkown/AgFdFFJFJ3OGVA) | bridal: jewelled openwork plaques joined by seven chains, seed pearls | 65 x 27 cm (units as listed) |
| [Qatar, marriya QNM.2012.237.1](https://collections.qm.org.qa/en/objects/marriya-qnm20122371) | gold necklace | 463 x 145 x 13 mm |
| [Qatar, mariyya misbah](https://collections.qm.org.qa/en/objects/marriat-misbah-qnm20115921) | everyday necklace: small oval gold beads, granulated ends | bead 44.5 x 21.2 x 10.6 mm as listed |
| [UAE, murtaʿisha](https://moc.gov.ae/en/%D8%A7%D9%84%D8%B3%D8%AC%D9%84-%D8%A7%D9%84%D9%88%D8%B7%D9%86%D9%8A/al-murtaisha/) | squares side by side, circles on short chains below | ornament up to 15 cm wide |
| [Saudi, kaffa forehead ornament, 19th to early 20th c.](https://www.metmuseum.org/art/collection/search/453252) | gold, turquoise, garnets, pearls (Najd) | 12 x 9.8 x 1.5 cm |
| [Saudi, hollow bead, 19th to early 20th c.](https://www.metmuseum.org/art/collection/search/452961) | sheet, wire, granulation, turquoise; strung with coral and turquoise | 4.1 cm high, 2 cm across |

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

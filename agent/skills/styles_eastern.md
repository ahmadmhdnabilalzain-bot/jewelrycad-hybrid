# Skill: style: Gulf bridal, Khaleeji, Ottoman, kundan, meenakari, Mughal, Indian temple, Maghreb, African, Yemeni, Levantine, Persian, Central Asian, Nepali, Tibetan

How each style is **built**. The photo is the order: use this to name what it shows and to decide what it hides.
Lines marked (judgement) have no source. No size here is a build size: take sizes from the photo and the floors.

## Gulf bridal

- **Know it:** yellow gold worn in layers: a choker of small squares side by side with strings hanging from them
  (murtaʿasha), longer necklaces, a forehead or head ornament, belt, hand ornament, spiked cuffs (bu shouk)
  ([Bakker and McKeown](https://www.academia.edu/121008484/From_Cradle_to_Grave_A_Life_Story_in_Jewelry),
  [UAE Ministry of Culture](https://moc.gov.ae/en/%D8%A7%D9%84%D8%B3%D8%AC%D9%84-%D8%A7%D9%84%D9%88%D8%B7%D9%86%D9%8A/al-murtaisha/)).
- **Gaps:** no record was read for **Bahrain**, and no **gold** piece from **Oman**: nothing below speaks for either,
  so build theirs from the photo alone and say so.
- **Shared by the neck pieces below (Qatar and UAE):** 4 of 4 are a row of units that move on each other, never one rigid collar;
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

Read through search results; open the record before quoting more.

### Qatar

| Piece, date | What it is | Size as recorded |
|---|---|---|
| [Merta'asha necklace, 20th c.](https://artsandculture.google.com/asset/gold-necklace-unkown/AgFdFFJFJ3OGVA) | bridal: jewelled openwork plaques joined by seven chains, seed pearls | 65 x 27 cm (units as listed) |
| [marriya QNM.2012.237.1](https://collections.qm.org.qa/en/objects/marriya-qnm20122371) | gold necklace | 463 x 145 x 13 mm |
| [mariyya misbah](https://collections.qm.org.qa/en/objects/marriat-misbah-qnm20115921) | everyday necklace: small oval gold beads, granulated ends | bead 44.5 x 21.2 x 10.6 mm as listed |

### UAE

| Piece, date | What it is | Size as recorded |
|---|---|---|
| [murtaʿisha](https://moc.gov.ae/en/%D8%A7%D9%84%D8%B3%D8%AC%D9%84-%D8%A7%D9%84%D9%88%D8%B7%D9%86%D9%8A/al-murtaisha/) | squares side by side, circles on short chains below | ornament up to 15 cm wide |

### Saudi

| Piece, date | What it is | Size as recorded |
|---|---|---|
| [kaffa forehead ornament, 19th to early 20th c.](https://www.metmuseum.org/art/collection/search/453252) | gold, turquoise, garnets, pearls (Najd) | 12 x 9.8 x 1.5 cm |
| [hollow bead, 19th to early 20th c.](https://www.metmuseum.org/art/collection/search/452961) | sheet, wire, granulation, turquoise; strung with coral and turquoise | 4.1 cm high, 2 cm across |

### Bahrain

Gap: no record read.

### Oman

Gap for gold: the British Museum necklaces found are silver with amulet cases.

## Ottoman and Turkish

Two different things: the old court and bridal work, and today's Turkish 22 k work. Say which the photo shows.

- **Know it, old:** gold flowers and leaf tendrils set with coloured stones: turquoise on 3 of 3 Met records below, rubies
  on the 2 court objects; rose-cut diamonds round a large foiled stone on an aigrette; grounds of green enamel.
- **Know it, modern:** *Trabzon hasırı*, a fabric-like woven band; *burma*, a bangle of twisted doubled wire; *telkari*,
  fine twisted wire bent into small motifs and soldered together (Mardin, Midyat; also silver).
- **Layout** (judgement): old work has one rosette or blossom leading, sprays or a crescent round it, drops below; a
  girdle clasp is wide and low (12.1 x 4.4 cm, Met 881755). Modern bands repeat without a centre.
- **Build, flowers:** domed blossoms and separate leaves over one another (`bench.foliage`);
  cabochons in collets, never faceted stones where the photo has domes.
- **Build, filigree:** a frame wire, then the infill one gauge thinner (`bench.patterns`, `bench.strands`, gauge ladder in
  `analysis/CONVENTIONS.md`); every wire soldered to its neighbour along a length.
- **Build, hasır:** the real wire is 31 to 32 microns, far below any casting: model the band solid-backed with the weave
  as surface rows, 1 to 1.5 mm a row, an odd number of rows from 5 to 19
  ([TÜRKPATENT no. 94](https://ci.turkpatent.gov.tr/Files/GeographicalSigns/ae18fe14-323c-463c-b264-b8a04c2562e5.pdf):
  22 k, an average bracelet 80 to 120 g). Tell the customer a cast copy does not flex.
- **Build, burma:** two strands twisted together (the Erzurum registration: 22 to 28 twists,
  [TÜRKPATENT no. 1681](https://ci.turkpatent.gov.tr/cografi-isaretler/8323));
  count the twists on the photo.
- **Back** (judgement): filigree shows its own back, so every wire is finished; a solid dome is hollowed.
- **Wrong when:** filigree read as flat lace of one gauge; wires that only touch; the weave as a smooth band.
- **Not built yet:** nobody has built this recipe; treat its numbers as a start and check them on the piece.

## Ottoman and Turkish reference pieces

Met rows with a number were opened through its data service; the others were read as search excerpts.

| Piece, date | What it is |
|---|---|
| [Girdle clasp, late 18th c., Turkey or Iraq](https://www.metmuseum.org/art/collection/search/881755) | 2022.463.1: gold inlaid with stones and glass; 4.4 x 12.1 x 1.1 cm |
| [Pendant, late 18th c.](https://www.metmuseum.org/art/collection/search/881757) | 2022.463.2: gold, stones and glass; 4.8 x 4.8 x 1.4 cm |
| [Coin pendant of a pair, late 18th c.](https://www.metmuseum.org/art/collection/search/881765) | 2022.463.10: gold, stones and glass; 1.6 x 7.9 x 1.0 cm |
| Girdle clasp, Met 91.1.1104a, attributed to Turkey | gold, coral, turquoise, pearl; date very broad |
| [Aigrette holders, court](https://islamicart.museumwnf.org/database_item.php?id=object%3BISL%3Btr%3BMus01%3B28%3Ben) (UNCONFIRMED: search preview) | gold, a moulded flower with gold leaves, diamonds, rubies, green enamel ground |
| [Belts, court](https://islamicart.museumwnf.org/database_item.php?id=object%3BISL%3Btr%3BMus01%3B31%3Ben) (UNCONFIRMED: search preview) | layered; gold flowers with ruby and turquoise centres on leaf tendrils |
| [Aigrette, 18th c. (auction record)](https://www.sothebys.com/en/auctions/ecatalogue/2016/arts-islamic-world-l16220/lot.162.html) (UNCONFIRMED: search preview) | rose-cut diamonds, emeralds, rubies, large foiled emerald; gold and silver |
| [Earring, 1860-67](https://collections.vam.ac.uk/item/O79278/earring-earring-unknown/) | silver-gilt, red and green pastes; Turkey or the Balkans |

## Kundan and meenakari

- **Know it:** flat or uncut stones (*polki*) with no claws, each framed by a soft band of pure gold over foil; stones
  edge to edge over flat or curved ground ([V&A](https://www.vam.ac.uk/articles/traditional-indian-jewellery-making),
  [Met](https://www.metmuseum.org/art/collection/search/452103)). *Jadau* pieces are the whole work: gold, stones, enamel.
- **Shared by the pieces below:** coloured enamel on the back on 3 of the 3 records that describe the back (white
  ground with red and green; or white, red, green, gold); diamonds with rubies on 3; hollow gold filled with lac.
- **Order of making** ([V&A turban jewel](https://collections.vam.ac.uk/item/O73932/turban-jewel-unknown/),
  [GIA on Jaipur](https://www.gia.edu/gems-gemology/winter-2016-jaipur-india)): frame, enamel, lac filling, stone on
  silver foil bedded in the lac, pure gold foil pressed in cold round the stone.
- **Layout** (judgement): stones in rows and flowers, a border of small drops or pearls, symmetry about one axis.
- **Build:** one flat collet per stone following that stone's own irregular outline (trace it; never a catalogue round);
  neighbours share their wall; the back is an enamel field in cells (`bench.photo_cells.cut_cells` from a back photo,
  [colour and finish](colour_and_finish.md)). A lac-filled original becomes hollow gold with drain holes: say so.
- **Back:** the second face, a floral or leaf drawing in enamel cells with gold walls. No back photo: say the drawing is
  a decision.
- **Wrong when:** prongs; brilliant-cut sparkle; bare metal between stones; a blank back.

## Kundan reference pieces

| Piece | What it is |
|---|---|
| [Armband, 19th c., Punjab or Rajasthan](https://www.metmuseum.org/art/collection/search/446739) | kundan over foil, enamelled back; 5.7 x 9.3 cm |
| [Necklace, Jaipur, 18th-19th c.](https://www.metmuseum.org/art/collection/search/446763) | gold, pearls, stones; back enamelled red and green on white |
| [Forehead ornament, 18th c.](https://collections.vam.ac.uk/item/O120557/forehead-ornament-unknown/) | IS.1-1976, opened: flat diamonds, rubies, pearl drops, enamelled back; 4.3 x 2.6 cm |
| [Armlet, Jaipur, c. 1850](https://collections.vam.ac.uk/item/O68455/jewellery-unknown/) | 08668(IS), opened: gold, enamel, rubies, diamonds; 8.2 x 7.8 cm |
| [Turban jewel, Jaipur, c. 1750](https://collections.vam.ac.uk/item/O73932/turban-jewel-unknown/) | IM.47-1922, opened: the back half alone; hollow, lac-filled, enamel first, then kundan setting; 17.3 x 5 cm |

## Indian temple jewellery

- **Know it:** South Indian yellow gold first made to adorn temple idols, set with red and green stones
  ([Nagercoil](https://en.wikipedia.org/wiki/Temple_Jewellery_of_Nagercoil)). Forms: coin chains, mango link chains,
  armlets with a cobra ([Wikipedia](https://en.wikipedia.org/wiki/Jewellery_of_Tamil_Nadu)), bud and claw necklaces,
  marriage pendants with deities.
- **Shared by the pieces below:** 2 of 2 that record their making are a string of separate units or a pendant on cords,
  not one rigid piece; rubies on all 2 that list stones.
- **Layout** (judgement): a deity, bird or flower medallion as leader; repeated small units; a fringe of beads or drops.
- **Build:** the figure as a relief raised from sheet (repoussé) and pierced, hollow behind ([relief](relief.md),
  [human figure](human_figure.md)); stones in closed collets along the outlines; beads as separate balls
  (`bench.strands.granules`).
- **Sections and back:** pierced repoussé sheet over a matching back plate, so the back is closed: red foil between them
  shows through the piercings, lac fills the hollow ([necklace](https://collections.vam.ac.uk/item/O1313450/necklace/),
  [braid ornament](https://collections.vam.ac.uk/item/O1313494/braid-ornament/), gold fused on silver backs; both 20th century, the necklace 351 g, 42 cm,
  the braid ornament 17 units on threaded chains, 52 cm). A thin flat necklet also exists
  ([Met 15.95.51](https://www.metmuseum.org/art/collection/search/454098), 10 x 9.5 x 0.1 cm). Cast translation: hollow from behind, drain holes, no lac; say so.
  Loops for cord.
- **How units stack** (judgement): back plate, foil, pierced relief, stones in collets proud of the relief, drops below.
- **Wrong when:** the figure is flat line engraving; outlines lose their stone rows; the drops cannot move.
- **Not built yet:** nobody has built this recipe; treat its numbers as a start and check them on the piece.

## Temple reference pieces

Met and V&A rows were opened through their data services.

| Piece | What it is |
|---|---|
| [Jasmine bud necklace, 19th c.](https://www.metmuseum.org/art/collection/search/39408) | 1991.32.2: gold and rubies on black thread; 69.9 cm long, each bud unit 10.2 cm |
| [Tiger-claw necklace, 19th c., Tamil Nadu](https://www.metmuseum.org/art/collection/search/784629) | 2018.197: gold, gold beads, rubies, emeralds, diamonds, claws; 39.1 cm, 137.2 g |
| [Marriage necklace, Chettiar](https://collections.vam.ac.uk/item/O94164/marriage-necklace-kazhutthuru-necklace-unknown/) | IS.90-1987: repoussé, pierced over red foil, pendant filled with lac; pendant 12.5 x 6.4 cm |
| [Marriage necklace (thali), Chettiar, late 19th c.](https://www.metmuseum.org/art/collection/search/39409) | 1991.32.3: gold on black thread; 84.5 cm |
| [Plait ornament, 18th-19th c.](https://www.metmuseum.org/art/collection/search/453427) | 19.111.4: gold, rock crystal, rubies, emeralds, amethysts; 60 x 8 cm |
| [Bangle of a pair, 19th c.](https://www.metmuseum.org/art/collection/search/446738) | 15.95.39: gold and rubies; 7.8 x 8 x 2.2 cm |

## Maghreb (Morocco)

- **Know it:** gold with red and green stones and pearls, deep ear and head ornaments; large silver fibulae in pairs
  joined by a chain.
- **Shared by the five gold pieces below:** green stones on 5 of 5, pearls on 4.
- **Backs:** a Fez bridal necklace hangs hollow angular pendants with plain flat backs, on fluted hollow beads
  ([M.97-1909](https://collections.vam.ac.uk/item/O79766/necklace-unknown/), silver-gilt, 49 cm). For the gold pieces no record opened says: judgement,
  ask for a photo.
- **Layout** (judgement): a symmetrical openwork or plate body, pendants below.
- **Silver:** urban gold and gilt work differs from rural silver: a bangle with fitted hollow lozenges, 7.2 cm
  ([301-1904](https://collections.vam.ac.uk/item/O79363/bangle-unknown/)); Algerian Kabyle silver with enamelled filigree and coral
  ([487-1865](https://collections.vam.ac.uk/item/O133490/head-dress-unknown/)); a pierced fibula 11.5 x 7 cm
  ([671-1893](https://collections.vam.ac.uk/item/O133494/fibula-unknown/)).
- **Build:** stones in collets or closed beds (the [earring](https://www.metmuseum.org/art/collection/search/453039) adds champlevé enamel); pearls bought and
  pinned; give a 4 to 5 cm deep ornament real hollow depth, then weigh it ([wearing](wearing.md)).
- **Wrong:** drawn flat; Gulf or Ottoman motifs mixed in.

| Met record, opened | What it is |
|---|---|
| [65.265.1, 18th to mid-20th c.](https://www.metmuseum.org/art/collection/search/451812) | ear ornament, gold, rubies, emeralds, pearls; 9.5 x 8.7 x 4.8 cm |
| [65.265.2](https://www.metmuseum.org/art/collection/search/451813) | ear ornament, gold, rubies, green beryl, glass, pearls; 8.7 x 9.2 x 5.1 cm |
| [1981.5.16](https://www.metmuseum.org/art/collection/search/453039) | earring, gold, emerald, ruby, enamel, pearl; 8 x 2.5 cm |
| [1981.5.19, 18th c.](https://www.metmuseum.org/art/collection/search/453042) | bead, gold, emeralds, rubies or garnets; 2.6 cm long, 5.3 cm across |
| [65.265.6](https://www.metmuseum.org/art/collection/search/451817) | head ornament, gold, topaz, green beryl, glass, pearls; 6.4 x 4.9 x 1.3 cm |
| [1981.5.2](https://www.metmuseum.org/art/collection/search/453026) | silver and enamelled glass fibulae; chain 118 cm, pendant 19.5 cm wide |
- **Not built yet:** nobody has built this recipe; treat its numbers as a start and check them on the piece.

## Arabian amulet cases (hirz): Oman and Yemen

Devotional work: a case that holds a written text, worn on a necklace. The records are silver; a gold order is a
translation, say so (judgement).

- **Know it:** a tube or flat box lying crosswise, repeated danglers hung evenly below it.
- **Layout and sections:** case [35 mm high, 110 wide, die-stamped front, spiral wirework and grains on the back, 14
  danglers, 435 g](https://islamicworld.britishmuseum.org/collection/RRM41253) (UNCONFIRMED: search preview); a rectangular case
  [opening at one side, 9 crescent danglers](https://www.britishmuseum.org/collection/object/W_2009-6023-238) (UNCONFIRMED: search preview); a framed
  central rosette, [15 fixed loops above and 8 pairs of bells](https://www.britishmuseum.org/collection/object/W_2012-6010-352) (UNCONFIRMED: search preview);
  a Yemeni [case 130 mm](https://www.imj.org.il/en/collections/375701-0) (UNCONFIRMED: search preview).
- **Technique:** [twisted-wire filigree and grains](https://yemeni.ch/hirz-en.html) (UNCONFIRMED: search preview).
- **Yemen, opened records (1850-1900, silver):** filigree applied on plain sheet, or open filigree beads, with
  pyramids of grains; the amulet case is cylindrical and often does not open, the shape being enough
  ([M.98-1909](https://collections.vam.ac.uk/item/O79319/necklace-unknown/), 32.5 cm wide; [M.101-1909](https://collections.vam.ac.uk/item/O79309/necklace-unknown/), 35 x 10 cm;
  [M.100-1909](https://collections.vam.ac.uk/item/O79839/necklace-unknown/), ten open beads and one case, 30 cm).
- **Order of design:** case, its end caps, hanging loops, the front field (frame, centre rosette, rows), danglers, back.
- **Build:** a case with a real wall and a real opening or an honestly closed one; danglers as separate linked parts.
- **Wrong:** a solid bar for a case; danglers cast touching each other; lettering invented on the front. Holy words: copy
  only what the customer gives, and have it proofread.
- **Not built yet:** nobody has built this recipe; treat its numbers as a start and check them on the piece.

## Yemeni silver (and Jewish Yemeni filigree)

- **Know it (A):** necklaces of small bead rows with spacers and terminals of plain sheet carrying applied filigree, and
  hanging cylindrical amulet cases (*lazem*); Jewish goldsmiths made most of the silver until the 1950s and were worn by
  Muslim and Jewish women alike ([M.98-1909](https://collections.vam.ac.uk/item/O79319/)).
- **Sizes (A):** necklaces 245 to 325 wide and 80 to 115 high
  ([357-1904](https://collections.vam.ac.uk/item/O79323/), [M.302-1910](https://collections.vam.ac.uk/item/O79322/), [M.298-1910](https://collections.vam.ac.uk/item/O79307/)).
- **Cast:** the sheet as a plate 0.7 with filigree wire 0.4 standing on it, beads separate, cases hollow
  ([filigree](filigree.md)). **Measure:** wire proud of the plate at least 0.3. **False when:** openwork where the
  original has a backing sheet, or a gold translation not named as one (C).
- **Build one:** a necklace front (C): one crosswise cylinder case 60 x 12, wall 0.8, two 2.0 drain holes, a loop at each end, 5 rows of filigree scrolls in wire 0.4 on its front, 11 drops of 6 beads 3.0 on separate rings, spacing even. Reads false: a solid bar, drops cast together, lettering made up. **Built and castable, form not judged** (plain form, 60 x 36 x 12, twelve castings mm, 43 g in 18k; walls, gaps and print pass, flow asks for extra feeders). Size: no case opened with a recorded size (C); heavy: hollow the beads for wear.

## Levant: Syria, Lebanon, Palestine

- **Sizes and making (A, 1860s):** a strap of woven silver-gilt wire with filigree ends, 160 long
  ([Syria, 89-1873](https://collections.vam.ac.uk/item/O79631/)); gilded silver filigree bracelets
  ([Lebanon, 92-1873](https://collections.vam.ac.uk/item/O79675/), [78-1873](https://collections.vam.ac.uk/item/O79671/));
  hollow repoussé anklets 115 across with loose pieces inside that rattle, worn in pairs
  ([Syria, 1538&A-1873](https://collections.vam.ac.uk/item/O79639/)).
- **Know it (C):** plaited and woven wire, filigree ends, hollow forms, coins and hanging discs.
- **Cast:** a woven strap flexes: cast it in jointed sections and say so; hollow anklet with two drain holes, rattling
  balls only if ordered. Name the town or people only when the order or the photo's record does.
- **Build one:** a strap bracelet (C): 7 sections 22 x 14 of three-strand plait in wire 1.0 between two edge wires 1.2, hinged on 1.0 pins, a filigree terminal 18 long each end, box clasp; inside length from the wrist. Reads false: one rigid cuff with engraved plait, no terminals. **Built and castable, form not judged** (plain form, one section and terminal, 46 x 14 x 2.5 mm, 4.4 g in 18k; walls, gaps and print pass, flow asks for extra feeders). Size: the whole strap not built; the recorded strap is 160 long.

## Persia and Central Asia

- **Sizes and making (A):** Qajar earrings of painted enamel, hemisphere and hexagonal drop with pearl and leaf pendants,
  75 to 120 long ([M.90A-1969](https://collections.vam.ac.uk/item/O75540/), [515&A-1874](https://collections.vam.ac.uk/item/O75531/));
  12th century sheet-gold bracelet with granulation and twisted wires ([Met 1980.541.2](https://www.metmuseum.org/art/collection/search/453007));
  Turkmen (Teke) pectoral ornaments of fire-gilded silver with table-cut carnelians and chains, 283 x 165
  ([Met 2021.39.4](https://www.metmuseum.org/art/collection/search/455444)), stamped beads imitating granules
  ([2021.39.5](https://www.metmuseum.org/art/collection/search/455358)).
- **Know it (C):** flower-and-bird enamel on domes; Turkmen work is broad flat plates with flat carnelians and many drops.
- **Cast:** dome hollow with a smooth field for enamel (0.4 raised walls only if the photo shows cells; painted enamel
  has none); carnelians in flat collets; drops linked. **False when:** enamel read as raised wire cells.
- **Build one:** a drop earring 52 long (C), ten separate castings: top dome 14 across, wall 0.6, smooth for enamel; hollow hexagonal prism drop 10 x 16 below on a ring; a fringe of 7 pearls 3.0 and leaf plates 6 x 3, 0.5 thick, each on its own loop. Reads false: flat discs for domes, fringe fused. **Built and castable, form not judged** (plain form, 52 x 21 x 11 mm, 9.1 g in 18k; walls, gaps and print pass, flow asks for extra feeders). Size: the recorded drops above are 75 to 120: lengthen with links, and it is already heavy.

## Africa beyond the Maghreb

- **Asante (Ghana), cast gold (A):** rings made by lost wax, e.g. three plain oval plaques with beaded edges parted by
  billets cut with diagonals, 22 across, 12 wide ([V&A M.256-1921](https://collections.vam.ac.uk/item/O116893/)); court
  ornaments in cast gold and repoussé discs 146 across ([369-1874](https://collections.vam.ac.uk/item/O116883/), [372-1874](https://collections.vam.ac.uk/item/O116886/));
  rings with a modelled creature 45 x 35 x 54 ([Met 1979.206.152](https://www.metmuseum.org/art/collection/search/312367)).
  Many motifs carry proverbs: ask what it must say, invent none.
- **Ethiopia:** silver gilt hair pins 210 long ([V&A M.444-1936](https://collections.vam.ac.uk/item/O75431/)); crosses of the
  Orthodox church are devotional: copy the given form exactly, never improvise its lattice.
- **Amazigh (Berber):** fibulae 145 to 185 high, 5 thick, silver with enamel and coral
  ([Met 67.145.10](https://www.metmuseum.org/art/collection/search/451920), [1981.5.3](https://www.metmuseum.org/art/collection/search/453027));
  see Maghreb above and [types](old_types.md).
- **Cast:** Asante work is already a casting: keep crisp beaded edges (bead 0.6), surfaces not polished flat. **False
  when:** "tribal" zigzags added (C).

## Mughal and court India, beyond kundan

- **Sizes (A):** jade archer's thumb rings 41 to 43 long, 31 to 32 wide, 15 to 25 high, of which one is set with rubies and
  emeralds by kundan ([V&A 02522(IS)](https://collections.vam.ac.uk/item/O94134/), [IS.36-1956](https://collections.vam.ac.uk/item/O403403/));
  bracelet with enamel, pearls and stones 171 x 32 x 13 ([Met 64.18](https://www.metmuseum.org/art/collection/search/451738));
  a ring with a foiled emerald enamelled on the back, 19 x 22 ([Met 41.100.119](https://www.metmuseum.org/art/collection/search/450397)).
- **Cast:** a thumb ring is one solid form with a tongue; a jade body is carved by a lapidary, not cast in gold: offer
  the gold mounts and say so (C). Kundan rules above; enamel is fired before stones are set.
- **Measure:** thumb ring length / width about 1.3.
- **Build one:** an enamel-back ring (C): flat octagon head 19 x 22, one foiled stone 9 x 11 in a kundan-style seat flush with 0.5 metal borders, 16 small flat stones round it, back and shoulders carved with a flower sunk 0.3 for enamel, shank 3 to 5 wide. Reads false: claw head, blank back, brilliant cuts. **Built and castable, form not judged** (plain form, head 19 x 22 mm, 15.1 g in 18k; walls, gaps and print pass, flow asks for extra feeders). Size: the head as the recorded ring, 19 x 22 ([Met 41.100.119](https://www.metmuseum.org/art/collection/search/450397)) (A).

## Nepal and Tibet

- **Know it (A):** amulet boxes (*ga'u*; a Newar *jantar*) worn to hold prayers or relics: embossed silver, or silver gilt
  with filigree and turquoise; Newar *jarao* work sets cut stones in cells among filigree
  ([IM.91-1911](https://collections.vam.ac.uk/item/O92307/), [IM.170-1910](https://collections.vam.ac.uk/item/O120187/)); Ladakhi necklaces of coral
  and paired cylinder cases ([03070(IS)](https://collections.vam.ac.uk/item/O93789/)).
- **Sizes (A):** boxes 60 x 60 to 95 x 95, 15 deep ([03055(IS)](https://collections.vam.ac.uk/item/O93698/)); Lhasa gold and
  turquoise earrings 95 x 32 ([Met 15.95.89](https://www.metmuseum.org/art/collection/search/39455)); Kathmandu earrings for
  a deity 89 x 67 ([15.95.87](https://www.metmuseum.org/art/collection/search/39456)).
- **Cast:** box with a real lid and back, walls 0.8; turquoise flat-topped in closed cells, tight mosaic with 0.4 walls.
- **False when (C):** a solid slab for a box; mantras or deities invented: use only what the customer supplies.

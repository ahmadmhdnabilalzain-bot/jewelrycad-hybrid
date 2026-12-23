# Skill: the back of a piece: gallery that suits the style, undersides of wings, leaves and links, matching finish

The back is part of the design and the front photo does not show it. Say in the notes that what you build there is a
decision; a back photo or the order beats this page. Lines marked (judgement) have no source.

## Decide it in this order

1. **Is a back photo there?** Build what it shows.
2. **What holds the piece and what touches skin:** finger, lobe, chest. Those faces are smooth, without points or edges
   that scratch (`agent/CHECKLIST.md`, Worn).
3. **What the stones need:** an opening under each stone for light and cleaning (`agent/CHECKLIST.md`, Stones).
4. **What the style does** (next section). 5. **Weight:** hollow what nobody sees (`bench.hollow`, `heightmap.under`);
   keep the wall at the floors.

## Gallery by style

| Style | Back or gallery | Source |
|---|---|---|
| Kundan | enamel drawing on the back and inner faces | [V&A](https://www.vam.ac.uk/articles/traditional-indian-jewellery-making) |
| Victorian and earlier | often closed, foil behind the stone | vocabulary `style.georgian`; judgement for Victorian |
| Art Nouveau | open where the enamel lets light through; organic pierced shapes | judgement |
| Art Deco | straight bars, arches, pierced geometry | judgement |
| Invisible setting | a fine lattice seen only from behind | [Lang](https://www.langantiques.com/university/retro-era-jewelry/) |
| Modern | a regular pattern of openings, one per stone or per cell | judgement |
| Sculpted figure or head | hollowed, following the front, edge rounded | [pendants](pendants.md) |

## Under a tall head, and the plain shank (measured on designer ring files)

- **No honeycomb on the finger side.** Hollow only a tall head: one open channel from the finger side
  (`engine/lighten.py open_back`), the sizing segment left solid (about 95 to 220 degrees), at least 1.2 kept over the
  channel. Seen on 3 files, heads 4.6 to 7.2 over the finger. Sections up to 2.1 are solid; 2.1 to 4.6: nothing is known.
- Openwork all round (2 files) is a pierced design, not a hidden hollow. A back left solid under a tall head needs its
  reason written at the hand-over.
- **Plain shank, wall at mid-width:** width 1.0 to 1.8: wall 0.8 to 1.1 (median 1.0, 11 files); width 2.1 to 4.4: wall
  1.4 to 2.1 (4 files). Finger face flat on all 15; comfort fit only on a wide band, as the jeweller's choice.

## Eight backs to copy

Measured from designer files (the reading is in `analysis/pairs/<name>.md`) and from our own CB15. Sizes are those
pieces' own, in mm; finish of the back is not recorded for the designer files.

| Piece | What is behind | Wall, depth, openings | Use it for |
|---|---|---|---|
| `panther` | open channel along the finger under a solid figure, about 205° | 1.5 to 2.0 deep, rails 1.0 to 1.6, bottom 110° solid | figure on a band |
| `mermaid` | solid sizing segment, two edge rails, open-backed scale lattice, open U under the head and stone | rails 0.8 to 1.0, recessed 0.2 to 0.5 | pavé figure ring |
| `rg112`, `stark` | signet hollowed from the finger side | hollow 1.6 to 1.65 deep, plate 1.25 to 1.4 | signet, wide crown |
| `pavedome` | tall tiles are open-topped boxes on a liner, vented by the slits and seat holes | skin 0.5 to 0.6, liner 0.6, slits 0.4 to 0.6 | tall pavé dome |
| `neck10010` | rim ring and front openwork, back left open | rim 0.6, lattice 0.5 to 1.2 | openwork pendant head |
| `adcad323` | a window under every stone, open band ends | windows about 1.1 to 2.2 mm² | stones in a row |
| `gpd0006` | two square gallery rings, the bail fused to their back and hidden behind the stone | rings 1.2 and 1.0 thick, 1.0 apart | solitaire pendant |
| `agent/pieces/CB15` | hollowed, pierced as the front, rim, pale enamel, hook pin | wall 0.6, rim 0.65 to 1.0 | pendant copied from a back photo |

## Undersides of wings, leaves, petals and links (judgement)

- A wing or leaf that stands free is seen from below: hollow it and keep the midrib and the main feathers or veins in
  shallow relief (`bench.foliage`, `bench.feathering` with `back=`). A flat slab reads as cast in a mould.
- Each link has a finished back face, the hinge hidden under the neighbour, nothing that catches hair or cloth.
- Undercuts a tool and a polishing brush cannot reach are filled or opened, not left as rough pockets.

## Matching finish

- One finish logic front and back: same edge radius, rims polished where the front's rims are polished; a hidden field may
  be left matte on purpose (judgement).
- **Check:** render the back and the side (`bench.look`), matt and raking; every face there was chosen. A raw boolean cut,
  a step, a blank plate under an ornate front, or a knife edge means it is not done (judgement).

## What the masters do with the back and side

- **The side is seen:** in three-quarter view the depth steps, gallery and hinge show. Give the side a designed profile (a taper, a moulding, pierced arches), not a straight extrusion wall; check a 45 degree render (judgement).
- **Schools differ:** kundan work draws the back in enamel as a second front ([styles eastern](styles_eastern.md)); backless enamel is finished on both faces ([V&A](https://www.vam.ac.uk/articles/objects-of-beauty-art-nouveau-glass-and-jewellery)); sheet and antique gold work closes the back plain; volume schools hollow it smooth and round the rim; engraved schools carry the texture to the edge and stop with a plain field (judgement). Pick the one the front belongs to.
- **Hinges and joints as ornament:** where a joint must show, make it a designed column or knuckle row, as the beaded hinge of the Byzantine bracelet (Met 468419).

## One front photo and no back: read the hints, then choose

Grades: **A** measured on designers' training files or plain geometry, **C** our judgement.

### Read the hints

- **When:** before modelling anything the camera does not see.
- **Do:** write one line for each: (1) **through the holes**: background colour = open; bright reflection or a pattern =
  a second layer or plate behind; flat dark = deep, closed or foiled; (2) **stone height**: a girdle high over the metal
  with daylight under it = claws on an open basket; girdle level with the surface = seat in a plate or mass, azure
  behind; (3) **edge**: any side face in view gives the real thickness, and its moulding runs on behind; (4) **drop
  shadow**: touching the surface all round = flat back; a gap = domed or hollow; (5) **joints**: where a part hangs or
  bends, something behind carries the ring or pin. [C]
- **Number:** a cut that looks open may be blind: a training ring's teardrops read as holes and are 0.5 deep pockets
  over 1.0 of shank (1 file) [A]. Open it only if the background shows.
- **Check on the STL:** each hint has its place in the mesh, or a note why not.
- **Wrong:** guessing the back from the piece's kind while the photo already shows it.

### No hint: what a senior designer chooses

- **When:** the photo says nothing about that face.
- **Do / Number:**

| Piece or setting | Choose | From |
|---|---|---|
| pave or halo on a disc or cluster plate | plate closed but for one azure under each stone ([openwork](openwork.md)) | A, 3 training rings |
| head raised off the shank (cluster, cup, flower) | open gallery or bars under it, joined to the shank; no solid pedestal | A, training rings |
| single stone, pendant or drop | two rails or rings of a basket, open between; the bail fused to the back of the rail, hidden by the stone | A, 1 training pendant |
| pierced disc pendant | back open, rim the full depth | A, 1 training pendant |
| stones edge to edge, bracelet | open box under each stone, a second frame below, hinge in the side walls | A, 1 training bracelet |
| line of stones in a band | a window under every stone | A, training rings |
| hollow end or head that mounts on a stem, cord or hoop | a shell, open and unworked only where the mount covers it | A, 1 museum piece |
| figure or head pendant seen all round | every free part finished all round; the hanging loop built into the ornament behind, not added as a ring | A, 1 museum piece |
| plain or signet shank, tall head | the measured rules above (file counts there) | A |
| sculpted figure, leaf, wing | hollow behind, follow the front, keep the wall | C |
| brooch | flat open frame; pin low enough not to show, above the middle ([wearing](wearing.md)) | C |
| stud or drop | flat quiet back where the post or ring sits, nothing that scratches the neck | C |

- **Check on the STL:** weigh with `weight.weight_g`; see that the worn face is smooth and every stone has its opening.
- **Wrong:** a solid lump (heavy, shrinks in casting, dark stones); a sealed hollow; an ornate invented back that costs
  weight the customer never asked for.

The two museum pieces, each photographed from all sides: a griffin head in sheet gold, hollow, its neck end open and
rough inside ([Met 324171](https://www.metmuseum.org/art/collection/search/324171)); a ram's head amulet whose loop is
the coil of the serpent behind the horns, the horns ridged on every side
([Met 547771](https://www.metmuseum.org/art/collection/search/547771)).

### Tell the customer

- **When:** every hand-over built from one view.
- **Do:** say in three short lines what was **assumed**: back (open, pierced, closed), depth in mm, weight; and ask for
  a back or side photo if they want it matched. Never present an assumed back as copied.
- **Check:** the spec sheet names each assumption (`rep['notes']`).
- **Wrong:** silence, then a customer who finds an open back where theirs was closed.

# met238030: owl-head brooch, after Castellani (built by hand from one front photo)

"Brooch in the form of an owl head", Firm of Castellani, about 1860, gold and agate. The Metropolitan Museum of Art,
New York, 2014.713.10. Credit line: **Gift of Judith H. Siegel, 2014**. https://www.metmuseum.org/art/collection/search/238030
The record says `isPublicDomain: true` (read 2026-12-22). Photos used: DP-12990-011.jpg (front), SF2014_713_10_img2.jpg (back).

- **Castable: yes, both versions**, nothing failing. Standard 27.32 g, lightweight 22.63 g (shell 0.80 / 0.55 mm), 18k yellow,
  41.35 x 35.23 x 10.95 mm with hinge and catch. The museum: 41.3 x 34.9 x 11.2 mm.
- Casting machines: all 10, both versions. Printers, standard: 5 of 10 (Asiga Max X27, DWS XFAB, Solidscape S300, MJP 2500W,
  FlashForge WJ530); lightweight: 4 (not the Max X27). The others refuse slits and details of 0.03-0.12 mm between ropes.
  The slits are **not** cleared: an earlier state of this round had 395 under 0.17 mm, spread over the whole head, and
  `bench.crevices.close` was not run on them.
- About 1.35 million faces. The sign-off peaks at 8.2 GB (standard) and 8.6 GB (lightweight) and takes 11-13 min per version;
  the model itself takes about 30 s, the pictures 5 min and 1.9 GB. The peak is the wall-thickness sampling, not the faces.

**Colour, so that like is compared with like.** The museum's piece carries 160 years of patina. The recesses (round the ropes,
between the grains, in the nostrils, behind the petals) are therefore drawn as 'oxidised' plating, and the workshop sheet
asks for it. The agate's bands are colour in the picture only: the engine has no agate, the files say `onyx`.

Against the photo, worst first:
1. Surface: mirror-polished pale gold with hard black recesses; the original is satin, deep yellow, with soft brown and iridescent patina.
2. The ears: the grains read smaller and further apart than the photo's, with bare dark floor along the head.
3. The beak: broad mirror planes and a V-shaped tip; the original is rounder, and its ridge wire bends over the tip.
4. Bare gold above and between the eyes and along the chin, where the photo's feathers run closer to the rings and the rim.
5. The dark centre of the eyes is flat; the agate goes softly from dark to lighter brown.
6. Feathers near the rim end in small cut corners, and the tufts have a black edge outside their rope.

Decided, not seen: the depth of the dome and beak (only the total is known); shell thickness; the rise of a feather over the next
(0.16 mm); nostrils as 1.2 mm pockets; 5.2 mm holes under the stones for the setter (the original is closed); 8.0 mm stones; thin
wires 0.43 mm where the photo has 0.30-0.35, so that wax fills.
The back photo shows a hollow shell with a hinge, a tube catch and a small loop. Position is from it; sizes are decided, and
an open C hook replaces the tube catch. The pin stem is a separate finding (3DM only). The maker's mark is left out on purpose.

    .venv/bin/python agent/pieces/met238030/build.py DP-12990-011.jpg out/

Independent judge, first round: NOT the same piece (beak; ear granulation also wrong).
Second round: beak, ears, feathers, setting and ropes rebuilt; not judged yet.

Independent judge, second round: NOT the same piece (beak); outline, ear shape and eye stones judged same.

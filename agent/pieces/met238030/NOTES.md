# met238030: owl-head brooch, after Castellani (built by hand from one front photo)

"Brooch in the form of an owl head", Firm of Castellani, about 1860, gold and agate. The Metropolitan Museum of Art,
New York, 2014.713.10. Credit line: **Gift of Judith H. Siegel, 2014**. https://www.metmuseum.org/art/collection/search/238030
The record says `isPublicDomain: true` (read 2026-12-22). Photos used: DP-12990-011.jpg (front), SF2014_713_10_img2.jpg (back).

- **The sign-off says not castable, on one item only**, both versions: "the seat is cut for casting in place, a setter
  cannot put the stone in". It is a false alarm of the engine: `export._outline` has no case for `cabochon` and returns an
  8 x 8 mm square, so a round bezel outside the stone counts as closed over it. Nearest metal: radius 4.03 mm; stone: 4.00.
  With a round outline (tried outside the repo) the check finds nothing. The engine was not changed; the verdict stands.
- Standard 26.10 g, lightweight 21.39 g (shell 0.80 / 0.55 mm), 18k yellow, 41.3 x 35.2 x 11.5 mm with hinge and catch.
  The museum: 41.3 x 34.9 x 11.2 mm.
- Casting machines: all 10, both versions. Printers, standard: 5 of 10 (Asiga Max X27, DWS XFAB, the three wax machines);
  lightweight: 4 (not the Max X27). The others refuse slits of 0.04-0.10 mm between neighbouring ropes. Not tried:
  `bench.crevices.close` (up to six measuring rounds, each about 5 min and 10 GB on this mesh).
- About 11 min and 8-10 GB per version, nearly all in the sign-off; the model itself takes about 15 s.

Against the photo, worst first:
1. The ears: the granulation is sparser and flatter, with bare gold along the head.
2. The feathers are smoother and flatter; the photo's dark recesses are patina, which is not modelled.
3. The beak is a smooth bulb with a visible step round its brow; the original flows into the forehead, its ridge bends at the tip.
4. The scalloped setting reads as small teeth, not as folded petals; the agate's outer brown and white bands hide in it.
5. Bare gold above and between the eyes, where the photo's feathers run closer to the rings.

Decided, not seen: the depth of the dome and beak (only the total is known); shell thickness; a low row of chin feathers;
nostrils as 0.95 mm pockets; 5.2 mm holes under the stones for the setter (the original is closed); 8.0 mm stones; thin wires
0.43 mm where the photo has 0.30-0.35, so that wax fills. The agates are `onyx` in the files: the engine has no agate.
The back photo shows a hollow shell with a hinge, a tube catch and a small loop. Position is from it; sizes are decided, and
an open C hook replaces the tube catch. The pin stem is a separate finding (3DM only). The maker's mark is left out on purpose.

    .venv/bin/python agent/pieces/met238030/build.py DP-12990-011.jpg out/

Independent judge, first round: NOT the same piece (beak; ear granulation also wrong).

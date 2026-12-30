# Gold kada, met446732

1. The Metropolitan Museum of Art, "Bracelet (Kada), One of a Pair", 19th century, 15.95.33. Credit line: John Stewart Kennedy Fund, 1915. Public domain. https://www.metmuseum.org/art/collection/search/446732
2. SIGNED_LINE
3. Rebuilt on 2026-12-30 from the photos. The build judged before (3 of 3 readers) had 10 openings round its tube; the photo has 9. That verdict does not hold for this shape; fresh readers have to grade it.
4. Counted on the photo: 9 openings round the tube, 3.42 mm from row to row, each half fitted by itself (their rows climb and fall a little, as in the photo). Two heads, two roundels, one split by the hinge. No stones, no enamel.
5. Heads: every fold, lobe and bead is its own body (`ROLLS`), laid along lines clicked on views 1 and 2 over a sunk ground, then struck with the tools' marks. Depth 12.3 mm, read on view 2 (it was 10.7).
6. Hinge: riveted pin across the hoop just under the skin; the split bows 0.6 mm as the hand-cut one does; the skin beside the barrels is cut back square, for it ran out to 0.06 mm. Clasp: a tube with three knuckles between the heads, 0.75 mm under the hoop's middle, its recess 1.5 mm deep; a pin with a button at one end and a ball that screws on at the other. It goes in from either side: view 1 shows it one way, view 2 the other, and the sheet shows it as each photo does.
7. Proof of wear: `opens.py` turns the long half about the hinge pin in steps of 1 to 5 degrees and measures the metal that meets: OPEN_LINE `worn.py` lets it hang on a wrist.
8. Decisions, not seen: the hollow inside, the walls (0.8 hoop, 1.0 heads), solid muzzle ends, how the clasp's knuckles divide, the ball's thread, both sides of each head alike.
9. Still different: metal between the openings wider and smoother than the worn original (0.38 mm at least, so that it casts), folds cleaner and unworn; see `sheet.jpg`. OUTLINE_LINE
10. Light version: `build(photo, light=True)` thins hidden walls only (hoop 0.8 to 0.62, heads 1.0 to 0.70; full wall behind the roundels, at the hinge and round the clasp). Harder to cast.
11. Commands, from the repository's root. Both weights and the sheet: `python agent/pieces/met446732/build.py view1.jpg out/`. The record: `python tools/sign_record.py sign met446732=view1.jpg` (about 25 minutes, 8.5 GB). Pictures: `python agent/pieces/met446732/pictures.py view1.jpg view2.jpg out/standard/*.stl out/pictures`. The museum's picture host answers with a redirect: fetch with `curl -L`.

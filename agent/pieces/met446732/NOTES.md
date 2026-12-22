# Gold kada, met446732

1. The Metropolitan Museum of Art, "Bracelet (Kada), One of a Pair", 19th century, 15.95.33. Credit line: John Stewart Kennedy Fund, 1915. Public domain. https://www.metmuseum.org/art/collection/search/446732
2. NOT SIGNED OFF. The full sign-off of this geometry was cut off by a 25 minute timeout before its report, so there is no `sign_off.json`.
3. Known instead: links and closed bodies pass; a quicker casting run (900,000 points) has warnings, no fail: 9 masses to feed, 2 of them severe.
4. The detail bar passes only for the whole piece (turn 4.7 of 5.0 degrees on a test mesh); the hoop alone reads about 15. Not solved.
5. Counted: no stones, no enamel. Two heads, 11 openings round the tube (a reading), two roundels, one split by the hinge.
6. Decisions, not seen: the hollow inside, the wall (0.8 hoop, 1.0 heads), how the clasp's knuckles divide, a ball that unscrews.
7. The roundels' lines are traced from view 3 as shapes; no reading of them is claimed.
8. Size: 70.0 x 66.8 x 11.3 mm (museum: 70 x 70 x 10). 158.9 mm round the opening, read in view 1 with the contact shadow left out.
9. Not the same piece: folds read as wires on a smooth head, the crown's lobes and frill are weak, no hammered skin; see `sheet.jpg`.
10. Build: `python agent/pieces/met446732/build.py view1.jpg out/` (allow 35 minutes; 1.6 million faces).

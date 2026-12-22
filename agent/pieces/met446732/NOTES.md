# Gold kada, met446732

1. The Metropolitan Museum of Art, "Bracelet (Kada), One of a Pair", 19th century, 15.95.33. Credit line: John Stewart Kennedy Fund, 1915. Public domain. https://www.metmuseum.org/art/collection/search/446732
2. Signed off castable, nothing failing (`sign_off.json`). Printers: 5 of 10 yes (formlabs_form4, dws_xfab, solidscape_s300, mjp_2500w, flashforge_wj530); asiga_max_x27 is too small, the other four find two marks under two of their pixels: a 0.11 mm crease behind a head and a 0.10 mm V cut by the split roundel. Casting machines: 10 of 10 yes. Judged the same piece by 3 of 3 readers (agent/JUDGE.md), so it is closed; all three named one minor fault, the hollow mouth corner beside the hinge.
3. Warnings that stand: 9 masses need their own feeder, none severe; 8 thin tips or rims, 1 thin patch; one gap of 0.299 mm under the 0.3 rule.
4. Heads: every fold, lobe and bead is its own body (`ROLLS`), laid along lines clicked on views 1 and 2 over a sunk ground, then struck with the tools' marks; the skin goes through `even_skin` before anything is cut (facet turn 3.75 of 5.0 degrees).
5. Counted: no stones, no enamel. Two heads, 10 openings round the tube (a reading), two roundels, one split by the hinge.
6. Decisions, not seen: the hollow inside, the wall (0.8 hoop, 1.0 heads), solid muzzle ends, how the clasp's knuckles divide, a ball that unscrews, a pin that goes in from either side, both sides of each head alike.
7. The camera of view 2 was fitted again to the whole outline and the clasp; the roundels' lines are traced from view 3 as shapes, no reading of them is claimed.
8. Size: 70.0 x 67.1 x 10.7 mm (museum: 70 x 70 x 10), 53.4 g in 18k. 158.9 mm round the opening, read in view 1 with the contact shadow left out.
9. Still different: metal between the openings wider and smoother than the worn original (0.38 mm at least, so that it casts), folds cleaner, no rim line along the long lobe, frill and far lobe plainer in view 2, eye ring larger, hinge split straight; see `sheet.jpg`.
10. Build: `python agent/pieces/met446732/build.py view1.jpg out/` (3 minutes and 4.5 GB, then about 10 minutes and 6.5 GB for the sign-off; 1.2 million faces).

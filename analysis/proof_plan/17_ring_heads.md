# Brief 17: Ring heads, clusters and stone rows

**Why:** see brief 16; the other half of the missing ring parts are heads and stone rows. Pendants, earrings and
bracelets carry the same heads, so nothing here may assume a finger.

**Do:** one builder per head or row, from the reading, sized by `engine/seat_rules.py` only:
1. flower and leaf clusters (rg180); shared-prong and bar rows (adcad323, fivestone); bezel tube with bead set stones
   (rg173); dome pave on a split band (ring008); mermaid's 120-stone field (106 laid today).
2. rows of large stones with side rails (CADLIB-08); channel, flush, three-stone, toi et moi, halo of every cut, double and
   hidden halo, bezel and half bezel, basket and trellis galleries, tension-look; milgrain (CADLIB-24).
3. Every cut has a seat: trillion, briolette and pearl have none on the sketch path (`engine/complex_seats.py`), and
   `engine/recommend.py` picks a cushion by width alone.
4. STONES-03's rest: a stone beside an arm must not sit in metal (`plan.seat_stones`, `plan.clear_collisions`).
5. Pave beads read as computer-made in the renders: balls as large as the stones. Build them as a setter raises them.
6. `test_vocabulary.py` (CADLIB-26): heads x cuts x sizes x whole pieces, not only the head on its own.
7. The pave dome (`plan.build_dome`, reading `pavedome`, 290 stones of 0.8 mm) builds in 32 s and fails the stone gate:
   every stone has 0.6 % of itself under the girdle in metal (limit 0.5 %; the same on all, so the seat and the exported
   stone probably differ by a hair: `seats.GEM` against `export.CUTS`), and 126 have 8 to 12 % in metal (limit 8 %; beads).
8. H2 with a pave row added: one stone sits 40 % in metal. H2's fillets are lumpy and one strand has a crease.
9. The stone gate takes about 90 s for 290 stones; most of it is one point search per stone (`quality.stone_checks`).

Owns: `engine/cad/heads.py`, `engine/cad/rows.py` (with 16), new `engine/cad/clusters.py`, `engine/complex_seats.py`.

**Ends when** every head and row above builds in a whole ring and on a flat pendant plate, each stone seated and held
(`engine/cad/quality.py`, `engine/final_check.py`), and has been looked at.

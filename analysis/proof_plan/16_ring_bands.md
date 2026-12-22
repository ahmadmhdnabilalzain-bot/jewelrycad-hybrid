# Brief 16: Ring bands and shanks of every type

**Why:** 20 of the 26 recorded ring readings stop with a named gap; only H1, H2, H3, H6, ring021 and pavedome build. Half
of the gaps are bands nobody wrote a builder for. Brief 17 has the heads and stone rows.

**Do:** one builder per band, planned and built from the reading, each with its row in the coverage table
(`engine/cad/coverage.py`, `covers` in `engine/cad/intent.py`):
1. crossover and bypass (rg158, rg168); wire loops and the head without a gallery, `none_openwork` (rg154, rg158, rg190,
   rg230); swirl (rg188); motif frame and ginkgo (rg193); wire bundle and granulation (sunflower, with brief 07).
2. cathedral, split, twisted, rope, euro (flat-bottom), knife edge, comfort fit, tapered, stacked and two-finger rings;
   signet (CADLIB-10, 13). A two-finger ring needs a size check of its own in `engine/final_check.py` (NOTESA-11).
3. CADLIB-06 (bulge from a curve template), CADLIB-14's rest: soft joints claw to rail and shoulder to head, and H2's lumpy
   joints (`engine/cad/blend.py`).
4. `engine/cad/intent.py` still has rules taken from the sealed designer rings (`THIN_STOCK_W_MAX`, the head-height rule):
   replace them with a published source or a training design.
5. A band no builder covers goes to the general body (brief 01), named in the report. It never stops the ring.
6. H6 fails the final check `band.width.head` (0.30 mm, limit 0.6, at 78 deg). It may be a claw leg that is measured, not
   the band: find out which, and fix the ring or the measurement. H3's band ends meet the wings at a hard corner.
7. A ring builds in 11 to 111 s, against 7 to 38 s before the leg fillets: profile it (`plan.build_ring`).

Owns: `engine/cad/shanks.py`, `engine/cad/rows.py` (with 17), new `engine/cad/shank_*.py`.

**Ends when** every recorded ring reading and one ring of each type above builds to one closed, castable solid at US 4, 7
and 11 in 18k, passes `engine/final_check.py`, and has been looked at beside its photo.

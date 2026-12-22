# Brief 06: Necklaces and chains

**Why:** nothing in the engine builds a necklace today; only a centre part is treated as a pendant.

**Build** `engine/cad/chains.py` and `engine/cad/necklaces.py`:
1. Chains from exact links: cable, curb, figaro, belcher, box, rope, snake-like, paperclip, ball. Parameters: wire, link
   size, length. Links interlock without touching, move, and cannot come apart. Many equal links: build one, place copies.
2. Say which parts are cast by the factory and which are bought (machine chain, lobster or spring clasp) and list them in
   the spec sheet; `engine/findings.py` has the existing way.
3. Necklace types: pendant on chain, Y-necklace, station necklace, riviere and tennis necklace (graduated stones), bib and
   collar, name necklace joined at both ends, bead or pearl strand (the metal parts and the stringing list).
4. Size: total length from the order including clasp; the drape is for the render only, never for the cast parts.
5. The delivered STL holds the cast parts laid out ready to cast, each a closed solid, named in the 3DM.

Pendant centres come from brief 04, joints from brief 15: import when they land.

**Ends when** every type above is built from a reading to the right length with working links and a correct parts list.

**Handed over from the packages (2026-12-22):** plug in at `engine/cad/categories.py` (copy the toy pendant in
`engine/cad/test_categories.py`). `engine/final_check.py` has no chain length check: add it. `plan.to_mesh` drops pieces
under 1 mm3: small links need that rule per declared body.

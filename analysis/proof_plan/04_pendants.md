# Brief 04: Pendants and pendant centres

**Why:** the planner refuses every pendant. The CAD is written on `claude/track-l-pendants` (pull request 389, 39 files)
and was never merged. That branch also holds the earrings part: port only what pendants need, brief 05 takes the rest.

**Do:**
1. Port `engine/cad/pendants.py` and `engine/cad/pendant_intent.py` with tests, and the smallest call lines in shared files.
2. Fix from `packages/D.md`: SURFACE-04 (bail placed on air when the top is not one peak), SURFACE-07 (everything scaled to
   25 mm whatever the stones or type), and the bail part of SURFACE-27.
3. Cover: solitaire, halo, cluster, geometric and pierced, letter and name plates, key, cross, heart, coin and medallion,
   figure (body from briefs 01 and 02), locket as outside shape. Bail types: fixed, rabbit ear, hidden, loop on the back.
4. Size from the order when given, else from the stones, else a stated typical size per type with its source.
5. The pendant must hang straight: centre of gravity under the bail; check it.

**Ends when** every type above is built from a reading to one closed solid with a bail that is truly attached.

**Handed over from the packages (2026-12-22), first task:** `engine/complex_seats.py` looks for the main stone only at the
top (+Z) of a ring head and takes any 3.5-13 mm hole for a finger hole, so a pendant, earring or bracelet can lose its main
stone. Fix it for every kind of piece; briefs 03 and 05 wait for it. The CAD path plugs in at `engine/cad/categories.py`
(one row; copy the toy pendant in `engine/cad/test_categories.py`).

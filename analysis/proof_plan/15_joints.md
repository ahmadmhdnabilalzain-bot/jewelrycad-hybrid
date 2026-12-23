# Brief 15: Hinges, clasps, jump rings, links that hold

**Why:** bracelets, necklaces and earrings all need joints, and today the links slide apart and the clasp does not catch.

**Own** `engine/findings.py` and `engine/parts.py`.
1. Fix from `packages/D.md`: SURFACE-01 (links slide out), SURFACE-02 (box clasp does not latch and joins nothing),
   NOTESA-01 (the multi-part construction never runs in a customer job), and the mechanism part of SURFACE-27.
2. Parts: tube-and-pin hinge, tennis link joint, box clasp with tongue and safety, fold-over clasp, bangle hinge and catch,
   lever back, omega, jump ring (soldered or open), loops to take a bought lobster or spring clasp.
3. One simple interface for briefs 03-06, described at the top of `engine/parts.py`: a joint returns its two halves, its pin,
   its clearance, its movement range and which bodies are cast or bought.
4. Test movement on the finished solids: through the whole range no collision, and pulled in every direction the parts stay
   together. Clearances fit casting shrinkage and polishing, with their source.

**Publish the interface first** (a first commit with types and one working joint within your first hour), because four other
briefs wait for it.

**Ends when** each joint above passes the movement and pull tests at small, medium and large size.

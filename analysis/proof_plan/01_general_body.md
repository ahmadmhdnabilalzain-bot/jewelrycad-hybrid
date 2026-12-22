# Brief 01: General body for any shape

**Why:** a shape without a builder stops the job (`PlanGap`). "Any jewelry" needs one path that always gives clean metal.

**Build** `engine/cad/freeform.py`: given the 3D sketch (a mesh), the photo reading and the target size, return one closed,
smooth solid for any piece of any kind or for one named part of it.
- Reuse `engine/cad/sculpt.py` (clean volume, cage, Catmull-Clark fit, creases). Do not edit it: brief 02 owns it.
- Hard-surface shapes too, not only animals: keep flat faces flat, round tubes round, straight edges straight. Snap to
  planes, cylinders and swept profiles where the sketch is within a stated tolerance.
- Functional parts are exact CAD on top of the body: stone seats (`engine/seats.py`), finger hole at the exact size, flat
  back or scooped back, and an attachment pad for a bail, post or clasp. Define this interface in the module docstring.
- Thin places are thickened to the wall limits of `engine/castability.py`, never left.
- Return which elements were built by the general path, and the largest distance from the sketch.

**Test on** the cached training sketches of every kind (rings, bangles, pendants, earrings, bracelets centre parts).

**Ends when** at least 25 different cached sketches, at least 4 of each kind that is available, become closed castable solids
without one stop, with side-by-side pictures, and time and memory per piece.

**Handed over from the packages (2026-12-22):** the final check tells wall thickness on non-rings only through
castability, and has no list of false failures on good designer files: measure both on your bodies and report the numbers.

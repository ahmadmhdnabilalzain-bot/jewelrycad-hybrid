# Closures: does what opens, closes or moves really do so?

`engine/bench/closures.py`, called by `checklist.sign_off`. Planted cases: `engine/bench/test_closures.py`.

## What it asks
1. Keeps shut: undercut measured, thread, friction, pin. 2. Opens: nothing in the way over the whole travel, the
finger reaches. 3. Goes together: each pin has a way in; linked loops cast in one file. 4. Spring: room, and
1.5 t d / L2 under 0.25 % (HANDOVER section 8), less in 21k and 22k.

Declared in the order where the shape cannot say: `Order.closures` (what moves, path, what holds, leaf, thread, where
the finger presses) and `Order.pins` (way out, which end is made afterwards).

Refused without a declaration: a hinged bangle, a non-bangle bracelet with no bought clasp, any body named clasp,
tongue, latch, lever, omega, catch, toggle, locket, lid, safety or swivel.

## Stored pieces
The check alone on each piece built from its own `build.py`, written to STL and read back (not a full sign-off).
CB pieces and ring pieces rg154 to ring008 were not run.

| piece | refused | is it true? |
|---|---|---|
| met446732 (also night-piece-3) | clasp pin: no way in | yes: pin, button and ball are one solid, both ends wider than the bore |
| met446732 | clasp: no answer | yes: nothing declares it |
| rehearsal_r4 | clasp pin: no way in | yes as drawn: both ends 2.8 on a 2.0 pin, 0.8 high; the screw cap its note speaks of is not a body |
| rehearsal_r4 | clasp: no answer | yes |
| rehearsal_r3 | both ear posts: back cannot go on | by geometry yes: the leaning post puts the back face within 2.5 mm from 3.0 to 4.1 mm along it. Rests on my 2 mm for the lobe (no source): a lobe over 3 mm clears it |
| glbr0031 | clasp and safety: no answer | yes: nothing declares them |
| met451447 | clasp: no answer | yes: nothing declares it |
| met451447 | pin_front, pin_rear: no answer to how they go in | no answer: yes. The words "cannot be put in" are not shown: the front pin is a bayonet (`clasp.py`), so its turn has to be declared; the rear pin was not examined |
| N7 | hinged clasp: no answer | yes: nothing declares it (the piece is marked unfinished) |
| N6, r7, r1 | passed | posts, thread hand and pins measured |
| N5, H5, r6, met450957, scrollband, sunflower | passed | nothing in them that this check measures |

Not run: met238030, neck10010, panther, rehearsal_r2, rehearsal_r5 need their
photo to build (not in the repository).

## Tests
- `test_closures.py` 36 planted cases, exit 0.
- Every test file that calls `sign_off`, and the hinge, bracelet and pieces tests near it: exit 0, but for two below.
  `test_bracelet_chain` run alone, exit 0.
- **Red, caused by this check, green on the commit before it** (not edited, for the lead):
  - `engine/cad/test_hoop_signoff.py`: the engine's hinged hoop snaps its post into a catch and declares nothing.
  - `engine/cad/test_locket.py`: the engine's locket lid snaps over a bead and declares nothing.
  To turn them green those two builders must declare their closure and the check must measure the snap. A rough
  cantilever estimate (not a measurement of the ring) puts the locket's lip far over 0.25 %, so expect refusals.

## Not covered
- Brooch pin and catch: left to `bench.pin_catch`, which this check does not extend.
- Bought clasps, bought tie clip: not modelled, noted "not measured".
- Locket, huggie, omega, cufflink toggle: only through a declaration; no planted case of their own.
- Pieces built by the old `cad` pipeline that do not go through `bench.sign_off`.
- No builder declares `Order.closures` yet: every such piece is refused until its builder does.
- Spring limit: 0.25 % for cast and wrought alike. The cast-yield figure (90 MPa, 0.11 %) is not applied.

## Found on the way, not mine to change
- `agent/pieces/met450957/build.py:34`: `own_photo` is inside a comment, so `build()` raises NameError.
- `split.threaded()` calls two linked rings not threaded (its reach is one ring's width).

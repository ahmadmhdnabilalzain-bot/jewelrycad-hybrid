# Closures: does what opens, closes or moves really do so?

`engine/bench/closures.py`, called by `checklist.sign_off`, and by the CAD earring builder for hoops (the job's `closures`
step). Planted cases: `engine/bench/test_closures.py`.

## What it asks
1. Keeps shut: undercut measured, thread, friction, pin, bought spring. 2. Opens: the path is free over its travel,
the press frees the catch before anything else touches, the finger reaches. 3. Goes together: each pin has a way in (as
straight stock; a bayonet's turn counts), a pin drawn bent is refused. Two linked parts cast apart are "threaded" only
when a loop passes through an opening and there is no way out with the catch pressed (`joints.check._threaded`); held
with no loop is asked about. A pin may be declared put in with a closure open (`Pin.with_open`, proved in that state) or
set in wet cement into a bought part (`Pin.cement`, never a pin that carries a clasp). A shut ring opens by naming a
linked pair of links left free (`Closure.free`). A hinge pin may be kept by two loose ends (`Pin.ends`: riveted over, or a nut each end; `cad/bracelets/check`
refuses one with nothing at an end). A screwed part goes on by its declared thread, not by a straight way. A
short thread on a long pin is read where it is. Before two parts are called threaded, a declared latch is also turned open
and the way out searched at 0.1 mm. A thread is read inside
the hole it screws into. A body written away from where it sits shut (a flat line) is given `Closure.pose` (name, rigid
4x4), used only while that closure is read: no scale, and posed bodies may not run into anything. A declared safety or hinge does not answer for the clasp. 4. Spring: room, strain under the yield of its state and karat, and the leaf free of its own casting.

Declared where the shape cannot say: `model.Piece.closures` (`Closure`, `Spring`, `Thread`) and `.pins` (`Pin`).
Measured and false refuses at once. Not declared is a remark saying what to declare (`REFUSE_UNDECLARED = False` until
the lead switches it).

Spring limits (`joints.catches.spring_limit`): as cast 0.11 %, cold worked 0.35 %, age hardened 0.42 % (18k yellow or
rose), scaled for 14k, 21k and 22k. A cold worked casting is refused. Hardening needs a `harden` step with no solder
after it. Over 0.25 % is noted as wear. A slit under 0.2 mm counts as cast shut.

## Stored pieces
The check alone on each piece built from its own `build.py`, written to STL and read back (not a full sign-off). Runs
of 2026-12-31 at 9c0bd15c to fec3518b; what changed after that only touches declared leaves, and no stored piece
declares one. So bite, strain and state are "not declared" for every piece with a clasp. CB, rg and ring008 not run.
Pieces needing a photo got a blank one.

| piece | closure | bite, strain, state | verdict | is it true? |
|---|---|---|---|---|
| met446732 | hinge pin, clasp pin | not declared | REFUSED clasp pin: no way in | yes: pin, button and ball are one solid |
| met451447 | hinge pin, bayonet front pin | not declared | REFUSED pin_rear: no way in | by the metal yes: both ends too wide to peen; its cap is not a body of its own. Front pin passes, turned 90° |
| rehearsal_r4 | hinge, screw pin clasp | not declared | REFUSED clasp_pin: no way in, cannot be taken out | yes as drawn: the note says post plus screwed cap, the file has one solid |
| rehearsal_r5 | arms, box clasp, chains | not declared | REFUSED pin_left, pin_right: no way in; 16 bodies "cannot be taken out" | pins: yes as drawn (flower heads "soldered on after", drawn as one). The 16: NOT about the piece. `removed=` there lists everything that does not turn; the builder's field, to fix there |
| glbr0031 | tennis clasp, safety | not declared | REFUSED safety_pin: drawn bent 0.10 mm | yes: the bores follow the curve |
| N7 | hinged bangle | not declared | passed with remark | nothing declares its latch |
| N6 | 2 screw posts | thread right hand | passed | measured |
| rehearsal_r3 | 2 ear posts | - | passed with remark | back goes on when the lobe is over 3.1 mm |
| rehearsal_r7 | 2 hinge pins, 2 posts | - | passed | pins have a straight way in |
| rehearsal_r1 | 2 pivot pins | - | passed | same |
| met238030 | brooch | - | passed | brooches are `bench.pin_catch`'s |
| rehearsal_r2 | 2 pearl pins (cemented), 2 figure-eights | - | REFUSED pearl_pin: no straight way | NO: cemented into the pearl after hooking. Its builder declares `Pin(cement=...)` |
| rehearsal_r2, piece-4's build | pin_top, pin_perch | - | REFUSED both without the declaration; PASSED with `Pin(name, way, cement='pearl_top'/'pearl_perch')` | with cement declared: passes |
| met446732 at 08e659f3 (judges' build) | hinge pin, two-part clasp pin | right-hand M1 on the pin's end | REFUSED undeclared (ball: no straight way); with the thread declared, one refusal: 0.011 mm play, 0.015 asked | the thread play is as drawn |
| N5, H5, r6, met450957, panther, scrollband, sunflower | none measured | - | passed | jump rings and chain are not checked here |

Not run: met447021, neck10010 (their builds read the real photo, not in the repository).

## Real case behind the leaf rule
glbr0031 at 535b58aa (frozen in `engine/testdata`): the U spring's upper arm is solid with the end wall at its neck,
and the check says "still joined". With only the neck sawn out it says a 0.16 mm slit remains (near x -5, z -27; also
0.19 mm beside the button's neck). Both are under 0.2; its builder has not been told by me.

## With REFUSE_UNDECLARED on
These stored pieces would also refuse for want of a declared clasp: N7, glbr0031, met446732, met451447, rehearsal_r4,
rehearsal_r5.

## Not covered
- A part trapped with no loop through any opening is only asked about, not refused, while the switch is off.
- The two spring limits rest on a 90 MPa yield for cast gold graded L and unverified; two maker sheets give 370
  (Cooksongold 18ct KK yellow, annealed) and 390 MPa (Argen clasp wire, 62 % gold, soft). Limits not changed.
- Brooch pin and catch (left to `bench.pin_catch`). Bought clasps and tie clip: noted "not measured".
- The `cad` locket and hoop declare and are measured. Earrings: only `earring.hoop` is measured; other CAD findings
  (lever back, omega, screw post) are not.
- The bought click catch of a huggie or hoop under 17.6 mm (14k, 18k): sizes declared, not measured
  (`knowledge/open_questions.yaml` hoop_click_fitting). Its spring is the maker's.
- Omega and cufflink toggle: only through a declaration, no planted case of their own.
- The leaf-free cut needs a declared root and tip; a `Spring(size=...)` without them is noted, not measured.
- A bayonet's lock at the delivered turn is not measured.
- Pieces from the old `cad` pipeline that do not go through `bench.sign_off`.

## Found on the way, not mine to change
- `agent/pieces/met450957/build.py`: `own_photo` inside a comment (seen at 2a531d09; it built in this run).
- `split.threaded()` calls two linked rings not threaded (its reach is one ring's width).

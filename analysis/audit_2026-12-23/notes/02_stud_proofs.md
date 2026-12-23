# Stud drafts against shapes we own (audit 02, bench.start)

**The first proof (0.023 mm median) proves little.** The true stud was the library's basket stud and the draft used
the same library head, so claw width and basket depth agreed by construction.

**Fair proof:** two studs built from plain spheres, hulls and boxes, no library metal, rendered, marked by eye off the
render. One dimension given (overall head width). Not blind: the same session built and marked them.

| part | A: true | A: draft | B: true | B: draft | from |
|---|---|---|---|---|---|
| claws | 3 | 3 | 6 | 6 | read (tips) |
| claw angle error | | 2.0 deg | | 1.2 deg | read (tips) |
| stone mm | 4.4 | 4.40 | 5.6 | 5.61 | read (girdle) |
| claw diameter mm | 0.95 | 0.94 | 0.55 | 0.53 | read (`claw_px`) |
| basket floor under girdle mm | 2.6 | 1.71 | 1.7 | 2.17 | **library rule** |
| overall width mm | 4.91 | 5.18 | 6.37 | 6.40 | given: A, B |
| surface distance, median mm (draft>true / true>draft) | | 0.24 / 0.19 | | 0.50 / 0.23 | |

- **Not readable from a front photo:** basket depth (error -0.9 and +0.5 mm), the post, rails under the stone.
- **First run was wrong by my reading:** `nearer:` marked on the wrong side flipped the lean, and claws came out 28
  degrees off on B. Tips that are not evenly round the stone are now refused and the message names `nearer:`.
- No value was tuned to the truth after marking. `claw_px` was added after the
  first comparison and then read off the same picture.

## Basket depth from a mark (`basket_low:`)

Tried on A and B (lean 22 and 30): read 1.34 mm against 2.6, and 0.84 against 1.7. The foot's radius is assumed, and an
error in it grows by cot(lean); the arc marked can also be the middle rail. So the depth is read only at a lean of 40
degrees or more (checked there on the library's own head only, within 0.25 mm: not a fair proof). Otherwise start.md
says `basket depth not seen` and asks for it.

## Blind proof

`blind_stud.py` (header has the steps): the marker chooses a secret seed, marks, and only then is the truth opened.

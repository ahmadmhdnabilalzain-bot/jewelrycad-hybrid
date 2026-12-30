# One size changes: what followed (2026-12-23)

One number changed on a copy of each piece, built and signed off in full (`checklist.sign_off`, no renders). Photos:
`rg230.input.png` and `rg154.input.png` from the `gate-meshes` release. `agent/pieces/` is unchanged.

## As the pieces are written

| Piece | Change | Followed | Broke, and why |
|---|---|---|---|
| rg230 | ring US 7 → 9 | nothing: the build stops | the camera is fitted to the photo with the ordered size, so traced pixels miss the finger; `Finger(9.66)` is BORE/2 typed again |
| rg230 | stone 1.5 → 2.0 | all, castable | |
| rg154 | melee 0.9 → 1.0 | stones, beads | `band.width` 0.7 < 0.8; 13 stones typed (run 12.35 → 13.65 mm); camera reads `PAVE_D` |
| N5 | stone 6.5 → 7.0 | stone, claws, chain | every section grows with the stone (`MM = STONE / PX`: post 1.65 → 1.78); seat ring stays r 2.30; 3 severe feeders (was 0) |
| glbr0031 | length 180 → 190 | nothing in diameter | radii typed as mm (30.6, 26.37, 31.15, 28.1), loop units 31.2253 and 28 links typed; measures 178.6 |

N5 fails unchanged too: its order has no `length_mm`, which the checker now asks of a necklace.

## Copies written the way `agent/skills/resize.md` says (`cured.patch`), by `python -m bench.follow`

| Piece | Change | Result |
|---|---|---|
| rg230 | finger 17.35 → 18.976; stone 1.5 → 1.6 | both follow |
| rg154 | finger 17.35 → 18.976; centre 1.75 → 1.85; melee 0.9 → 1.0 | all three follow |
| N5 | stone 6.5 → 7.0 | follows but for the missing `length_mm` it has as ordered |
| glbr0031 | length 180 → 190 | passes: the pitch follows from the length (28 links to 30), all checks |

Not done: a main-stone change on glbr0031 (5.5 → 6.0 does not fit the link: pitch and width would have to come from the
stone). The static list does not see a number derived by hand in another form (`Finger(9.66)`, `30.6`); the changed
build does. `bench.follow` is not part of the hand-over gate.

Re-apply: `git apply analysis/follow/cured.patch`, then `python -m bench.follow ...` from `engine/`.

Correction, after the ruler changed: the old loop length (an ellipse through the middles of the bodies) hid that
glbr0031's pitch is laid on R0 while its joints lie 1.085 mm inside it. On the joint line it is about 173 mm, not 180,
and pulled taut about 186 (0.4 mm of play a joint). "Passes all checks at 190" above was under the old ruler. It now
reads "not measured" until the piece states `joints`, and on them it is short; rebuilding it is a separate task.

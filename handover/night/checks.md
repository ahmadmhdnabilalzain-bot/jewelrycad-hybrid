# checks: real faults the judges found and our checks let through

Branch `claude/night-checks` (from `claude/eloquent-mccarthy-i5h0l3` at 368ba76c).

## 1. Setter access: done, now in millimetres to spare
`engine/bench/setter.py`, called by `checklist.sign_off` on the written STL. Per stone set after casting: room on every side of
the girdle's disc on its way in, and per claw or bead the room round a pusher (0.5 tip, 2.4 at 8 mm; refuses under 0) and a
graver (0.3, 2.0; told only). Rows in `sign_off.json` `setter`, the tightest on the sheet's notes.
`Stone.extra['set_before'] = 'the flower'` turns a refusal into a note. Test `engine/bench/test_setter.py` (9).

| rg154 | stones short | beads the pusher misses | tightest pusher room |
|---|---|---|---|
| 9815d36a (posts beside beads; bench: 1 stone, 2 beads) | 0 (one is 0.029 short, inside the 0.03 tip) | 2 of 28 | -0.07 |
| 79c9ebc3 | 0 | 3 of 28 | -0.013 |
| e5fae7e, flower on (builder: 0.02 to 0.13 at four beads; judge-2: 10 of 28 missed) | 0 | 3 of 28 | -0.016 |
| e5fae7e, flower off | 0 | 0 of 28 | 0.126 |

ring008, rg173, rg230, rg193: pass. The library's claw, bezel and pave settings pass.

Weak, said plainly:
- The answer hangs on the lean (30 degrees, our judgement): at 45 the old faults vanish, at 25 a stone of e5fae7e flower-on is
  refused too. Judge-2's 10 of 28 is not reproduced.
- Metal within 0.3 mm of a bead and under 0.5 mm over the girdle counts as the bead itself. These reaches are tuned on the pieces
  above, not sourced.
- Lean, blade widening and both tools are no pool rows. Claws are read with the pusher.
- Not tried on a designer file: training_originals holds no file with stone records (STL and pictures only).

## Open
Lead's added work, in order: soldered joint in Order; quick_check thin warnings; windows (openings against the photo); one\nhinge check. Then items 2, 4, 5 (3 done by rg193's builder: facets.thin). Castable line should also say the printers' count.

## Seen, not mine
`tools/test_ci_shards.py::test_the_shards_are_balanced` fails on the untouched tip too (a shard needs 1500 s, limit 900).

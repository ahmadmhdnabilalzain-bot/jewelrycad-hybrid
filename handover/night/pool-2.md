# pool-2, night of 30 December

## State
Order done on `claude/night-pool-2`: open questions, designers' questions, contradictions, questions for people.
The 3 % goal is **not claimed**: an independent reader counts it on new questions.

## Numbers
- Open rows: 47 -> 28 (33 after merging the lead's branch, which added 5). The 28 need a person or our own test piece (`questions_for_people.md`).
- 94 designer questions, written before the rows, first 4 lines of `ask` read by hand:
  before 35 fit / 28 weak / 31 gap; after 73 / 20 / 1 (`pool-2_before.tsv`, `pool-2_after.tsv`).
  One reader, who wrote questions and rows: an upper bound. Some "fit" answers honestly say "no published figure".
- New rows: `knowledge/expert/design_vocabulary/designer_questions.csv` (51) and decision rows. Many are grade C
  from search excerpts, marked so in the note: open the page before raising a grade.
- The 1 gap (#42, resin to metal) has its row at line 7 of `ask`.

## Contradictions
Settled: gap between cast parts 0.3 (CONVENTIONS 7; 0.2 is only the engine's "surely fills"), 0.4 between crossing
wires; tension shank thickness follows the lead's head_wall row; UAE 14k 583; a granule or milgrain bead under 0.4 is not modelled; an alloy maker's flask temperature wins.

For the lead (engine code, not changed):
1. Seat: settled with the lead's findings. Stuller's 95-98 % are cutter sizes (pilot holes, divots, channels), not
   claw seats; a setter-set claw seat is 100 %, +0.03 is the cast-in-place fit. The rows now say which is which.
2. Milgrain bead: `channel_band.MILGRAIN_D` 0.35 is under the 0.4 floor (Stuller, techniques.yaml);
   `lattice.GAUGES` has 0.6 and `texture` reads 0.5.

## Traps
- The design brief is at its 30,000 character limit (59 spare on the animal pendant): one new "every" decision row
  can push out the `animal_depth.yaml` line and fail `test_bench_brief`. The lead branch 3e37692 alone failed it.
- `ask` sorts rules before research rows, so a right CSV row can sit at line 5-8. A short decision row lifts it.
- New rows can push a row out of `engine/test_know.py`'s question bank: run it after every block.
- A grade C answer with a decimal needs a range and the lower-case words "measure" or "ask the caster".
- A decision's `for` takes piece words only ("every", "ring"), and every grade C one goes into `open_questions.yaml`.
- Met answered 429 and many shop sites are blocked: not retried, marked as excerpts.

## Next
1. Open the excerpt pages that can be opened; grade up or remove.
2. Get the answers in `questions_for_people.md`.
3. The 20 weak questions in `pool-2_after.tsv`, mostly Deco, Georgian, kundan and pieces with no published figure.

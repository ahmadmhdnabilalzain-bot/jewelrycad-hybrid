# Pool, subjects b: wax and casting, stones, chains, rings, rare pieces

**Rows:** 119 new in `knowledge/decisions/subj_*.yaml` (wax 31, stones 29, chains 19, rings 18, rare 22), five maps
`knowledge/coverage/map_*.yaml`, 14 rows graded A or B, 105 C. Decision list and marks: `pool-subjects-b_decisions.md`, `_marks.tsv`.

## Numbers checked against opened pages
98 number rows: 6 confirmed, 20 corrected, 34 partly, 38 not found on any page that opened (the session proxy refused many
trade and supplier sites; they were left alone). A figure not found stays grade C.

## Held-back questions
Each set was written apart from the rows, its sha256 committed before scoring, retrieval by `run3.py`, graded by an agent that
had not written the rows, checked by `pool-subjects-b_check.py`. One grader each, no second reader.

| set | measured at | FIT | WEAK | HIDDEN | MISSING | WRONG | missing + hidden |
|---|---|---|---|---|---|---|---|
| 60 | `d0c70c9` | 42 | 11 | 5 | 0 | 2 | 8.3 % |
| 40 new | `b1ef801` | 26 | 10 | 1 | 1 | 2 | 5.0 % |

FIT / WEAK / HIDDEN / MISSING / WRONG by subject:

| subject | 60 | 40 |
|---|---|---|
| 1 wax, casting | 8/2/2/0/0 | 6/2/0/0/0 |
| 2 stones | 7/4/0/0/1 | 6/1/0/0/1 |
| 3 chains, bracelets | 10/1/0/0/1 | 4/4/0/0/0 |
| 4 rings | 10/1/1/0/0 | 5/2/0/1/0 |
| 5 rare, moving | 7/3/2/0/0 | 5/1/1/0/1 |

Critical: 60 set 21 of 25 FIT (2 hidden, 1 wrong); 40 set 8 of 15 FIT (1 missing, 1 wrong, 5 weak).
The 40 are harder on critical questions than the 60. **The pool does not meet a 2 to 3 % limit here either.**

## Changed after each score (not re-measured by a new set)
- After the 60: rose-cut bezel and wide-curb weight (both WRONG) with the number corrections.
- After the 40: pave and halo gap now follows `pave_gap` (N11); cufflink post now follows `cufflink_size` (N37).
- Then open: tungsten ring removal (N27), buckle strap slot (N40) and the other WEAK and HIDDEN rows; see below.

## The lead's four decisions
1. Nose stud wire (0.8 to 1.0 mm, 20 to 18 gauge): **not applied.** It needs a question swapped in `engine/test_know.py` ABSENT, and
   auto mode denied the command that held that edit. Test unchanged. Proposed swap: "how long is the post of a dermal anchor".
2. Pave gap: applied to `pave_gap` and open. The check fails only under 0.05 (`stone_gap.FLOOR_MM`), notes under 0.10.
3. Moving clearance: applied, 0.3 least cast in place in wax, 0.4 where there is room.
4. Shrink: applied, 2 % said to be unconfirmed (one caster 3 %), ask the caster's figure.

The held-back and 40-question scores above were taken before these four changes.

## After those counts: wrong hunt, unsourced numbers, gaps
1. Disagreeing rows: `pool-contradictions.md`, test `tools/test_knowledge_one_number.py` (red 9 of 9, then green).
2. 37 numbers with no source now say so; those deciding a casting: `pool-unfound.md`.
3. The weak, hidden and missing answers: gap rows added. 28 of 28 now reach the intended row by the agent's road.
   **Not a score**: the rows were written after seeing the questions, and no answer was re-judged. Most new rows are
   our judgement (grade C). New questions are needed to measure.

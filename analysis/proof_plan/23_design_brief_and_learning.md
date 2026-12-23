# 23 The item read, its rules on the table, and lessons that come back

The founder's picture of the agent (ledger #86): a client brings a photo to a senior jewelry designer. The designer sees what kind of piece
it is, knows at once which rules and standards go with it and which earlier pieces were like it, pictures how it will be
made, and keeps the design as close to the photo as gold allows. After every piece the designer knows more.

Today the agent looks (METHOD 1) and may `ask`; nothing makes sure that the rules for *this* piece reach it, finished pieces
are not listed for it, and what a job teaches is lost with the job folder.

## A. The design brief: `python -m bench.brief reading.yaml`

1. **The reading** is a small file the agent writes after looking: kind and family of piece (ids of
   `knowledge/expert/design_vocabulary/taxonomy.yaml`), how it is worn, metal, size, and every element with name, count, technique
   and role (main or minor). A name that is not in the vocabulary is refused with the nearest names; "not in the vocabulary" is allowed
   when said on purpose, and is printed as a gap.
2. **The brief**, one or two pages, made only of what the repo holds, every line with its file and line:
   standards of this kind (sizes, floors, weights, how it hangs or closes, comfort), for each element the rule, the skill page and
   the tool, stones before or after casting, machines that fit such detail, what usually goes wrong, **the two or three
   finished pieces most like it** (`agent/pieces/*`: NOTES and build.py), the order of building, and the
   questions the photo leaves open. Conflicts are resolved by the order of authority in `agent/KNOWLEDGE.md`.
3. **An element with no rule or no tool is printed as a gap**, never filled in.
4. Wired in: METHOD (between Look and Sizes), the `jeweller` tools and handbook, and the checker: a hand-over whose elements do
   not match its own reading is refused.
5. `agent/pieces/` gets an index read from the pieces themselves (kind, techniques, castable, judged, what was hard),
   so that a new piece is found without anyone keeping a list by hand.

## B. Lessons come back

1. At the end of every job, passed or not, the agent writes `lessons.yaml`: what went wrong, how it was seen, the cause,
   what cured it, the measurement that proves it, the element or technique it belongs to.
2. **A lesson is not a rule yet.** It enters the pool only when it is checked: reproduced by a test or a number, or
   seen on two pieces. Until then it is shown as "seen once". A wrong lesson must not spread to every later piece.
3. `tools/lessons.py` collects them from job folders, merges the same lesson, and proposes the page or test it belongs in. No customer
   photo, name or order detail ever goes into a lesson.
4. `bench.know` and the brief return lessons by element.

## Done when

- Ten readings of different kinds (ring, bangle, bracelet, necklace, pendant, earrings, brooch; sculpted, openwork, pavé, plain, enamel)
  give briefs in which someone who did not write the tool finds no wrong rule and no missing obvious one.
- For a finished piece left out of the index, its brief names the skill pages and tools that its build really used.
- Tests for each part, `agent/README.md` updated, core tests green. No paid calls.

# masters: wrap-up (2026-12-23, ~20:55 UTC)

## Branch and hashes
Branch `claude/knowledge-masters`.
- Last finished hash: `87b4895` = `280de4b` (sweep rows + report) + merge of pool `756506b` (`f2b611b`) + the sweep's
  `--seed` option. The pool session is closed and did NOT confirm taking `280de4b` or later; it has `8f9ad99`.
  Whoever integrates merges `87b4895` (test_jeweller not complete on it, see Tests).
- WIP hash: none. The commit after `87b4895` is this file only.

## Tests
- `280de4b`: knowledge_agrees, know, know_design, bench_brief, knowledge_pages, searches, estimate, bench_words PASS.
- `280de4b` test_jeweller: failed on `test_a_piece_goes_out_only_through_the_checker`; that case passes on the pool tip
  `756506b` and passes on the merge `f2b611b` (run alone).
- `87b4895` test_jeweller: STOPPED by me at 35 of 48 cases ok, no traceback. Not green, not red. Other tests were not
  rerun after the merge.
- Run from `engine/`: `export UV_SYSTEM_CERTS=1; unset UV_NATIVE_TLS; PYTHONPATH=. uv run python test_X.py`; from root
  `uv run python tools/test_knowledge_agrees.py`.

## Done
- Judgement pages: `agent/skills/openwork.md`, unseen side in `back.md`, decision rows in `knowledge/decisions/masters.yaml`.
- `tools/pool_sweep.py`; fixed question list `tools/pool_sweep/questions.tsv` (5,372 kind-question pairs, 1,307 questions;
  do not change it). Reports: `tools/pool_sweep/report.md`.

### Repeat the count (from repo root)
`uv run python tools/pool_sweep.py --count --seed N` writes `answers.tsv` (all) and `sample.txt` (12 per kind, 24 ring and
earring). Read every block of `sample.txt`, write `judged.tsv` (kind TAB question TAB 1 or 0, sample order), then
`uv run python tools/pool_sweep.py --report > tools/pool_sweep/report.md`. `--report` overwrites the notes under the table.
- Seeds used: 119 (first read, `judged_first.tsv`), 120 (second read, `judged.tsv`). Use a new one.
- 1 = fits: a shown answer gives the thing asked for that subject. A thickness, weight or size question needs a number or
  rule for that quantity on screen; casting/finishing needs what to do; general wear limits count for "worn comfort".
  0 = beside (includes weak-looking pages that name the subject only). There was no separate "weak" verdict in my read:
  WEAK % is the answers graded C by `bench.grade`, not my judgement.
- GAP % = (no answer + beside) / all, per kind from the read sample, overall weighted by the family weights in the script
  (an assumption).

### Gap per kind
| kind | first read (seed 119) | second read (seed 120) |
|---|---|---|
| ring | 37.5 | 12.5 |
| earring | 45.8 | 8.3 |
| pendant | 33.3 | 8.3 |
| bracelet | 41.7 | 33.3 |
| necklace | 33.3 | 25.0 |
| brooch | 33.3 | 8.3 |
| cufflinks | 16.7 | 8.3 |
| tie bar | 33.3 | 50.0 |
| anklet | 25.0 | 16.7 |
| all, weighted | 38.7 (±10) | 13.8 (±8) |

WEAK 40.1 %. Pass mark is 3 % overall and per kind: not met.

## Wrong or weak
- 13.8 % is self-judged: I wrote the rows and read the answers. The second reader the lead asked for never ran.
- The second read was taken BEFORE the last style, motif and chain rows; they reach 20 of its 23 misses (checked only that
  a decision row appears, not that it fits). After them the sample is repaired: never report a number from it.
- Many fill rows are grade C. `chain_gauge` gives no gauge; `motif_depth_and_wall` and `thickness_of_a_style` are broad and
  may surface as beside answers for other questions.
- `openwork.md` gives opening and bar widths marked "1 file": dimensions of single designers' files on a public repo.
  The wrap-up rule forbids that from now; the integrator or lead should decide whether to widen them to ranges.

### The 23 misses of the second read, by name
- ring: ring stacking weight grams
- ring: motif sunburst round thickness
- ring: ring east west weight grams
- earring: earring stud martini weight grams
- earring: open gallery thickness
- pendant: chain mariner / anchor thickness
- bracelet: style botanical thickness
- bracelet: style mughal and court india thickness
- bracelet: bracelet bolo weight grams
- bracelet: head crown / coronet round thickness
- necklace: style heraldic / crest thickness
- necklace: machine / cnc engraving thickness
- necklace: guilloche (engine turning) thickness
- brooch: gallery hidden halo round thickness
- cufflinks: motif flower marquise thickness
- tie_bar: style botanical thickness
- tie_bar: style mid-century (c.1945/50-1965) thickness
- tie_bar: guilloche (engine turning) thickness
- tie_bar: style medieval european thickness
- tie_bar: style ottoman / turkish thickness
- tie_bar: style yemeni silver thickness
- anklet: motif fleur-de-lis thickness
- anklet: style mid-century (c.1945/50-1965) thickness

Not reached by any decision row: open gallery thickness, machine/cnc engraving thickness, gallery hidden halo thickness.

## Pending, in order
1. `engine/test_jeweller.py` on the branch tip. Done when all 48 cases print ok.
2. Lead's split, NOT made: which misses "stand in the pool but are not brought" vs "really missing". I have no list of the
   former. Done when each miss above has one of the two with a file:line.
3. 40 NEW questions (20 the pool can answer, 20 it cannot), written without reading the search code. NOT written.
4. 40 of the 132 (seed 7) with question and answer only to a second reader; report the disagreement. A row where I said
   fits and they say beside is a gap.
5. Tie bar, bracelet, necklace holes first, then 30 new questions each with a new seed.
6. Holes without a source. Weights of necklace, anklet, cufflinks, tie bar: measure on our own built pieces (volume x
   density, range, "ours"). Hidden-halo and open-gallery wall: measure on training_originals.zip, ranges only. Chain gauge,
   tension wall, engraving depth: one try each (ganoksin, santafesymposium, V&A, Met), else
   `knowledge/open_questions.yaml` with what to ask the caster. Done when each has a row or an open question.
7. Thin items into `knowledge/open_questions.yaml` (bar widths from 1-2 files, inner-wall polish, lattice on a curve,
   "no hint" back). NOT done.
8. Corner radius and depth:opening, measured but NOT written into the pool: six pierced training pieces; corner radius
   median 0.06 mm (barely rounded, 5 % edge 0.01); opening depth : width median 1.1, 95 % edge 2.2. Put into
   `openwork.md` "Where bars meet" / "Inner walls" and rows `openwork_nodes` (says 0.1-0.15, judgement: too round) and
   `openwork_inner_walls` as grade A. Single-file choices (`unseen_side_choice`) to say "one piece" and become a customer
   question. Done when `test_knowledge_agrees.py` and `test_know.py` pass.
9. List of C rows that could become A by measuring: NOT made. Start: openwork_nodes, openwork_inner_walls, head_wall,
   weight and size by kind, motif_depth_and_wall.

## Decisions and numbers written nowhere else
- Family weights ring .45, earring .22, pendant .15, bracelet .10, necklace .05, brooch .015, cufflinks, tie bar, anklet
  .005: assumption, no source.

## Traps
- A colon inside an unquoted `when:` breaks every test that reads the pool.
- A broad size row pushed `sizing_findings` out of "usual necklace length"; necklaces were removed from `size_by_kind`.
- `test_bench_brief.py` and `test_jeweller.py` take over 10 minutes (jeweller about an hour here): run them in background.

## Lost with this machine
Scratchpad only: the measuring scripts for item 8. Method: project each STL to a 0.01 mm mask along the face axis; for
each enclosed hole, corner radius = largest disk whose opening keeps 99 % of the hole area; depth = ray depth of the metal
on the rim ring; ratio to the largest inscribed circle's diameter.

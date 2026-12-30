# pool-1: the pool for worn and linked pieces (branch claude/night-pool-1)

## State
- Tie bar, bracelet, necklace, anklet, cufflinks, brooch, bangle, earrings: 44 rows in
  `knowledge/decisions/worn.yaml` (A 8, B 8, C 28), 26 questions with no source in `open_questions.yaml`.
- Upgraded or filled: link_must_not_turn (C to B), clasp_safety, bracelet_anklet_length; brooch_pin_place
  (pool-2 did the same upgrade; their wording kept).
- The lead's branch is merged up to 3e37692 (merge 3b4283d). Lead integrates; no PR.
- Tests on 3b4283d: know, searches, knowledge_pages, contract, detail_metrics, knowledge_agrees, pool_gaps,
  knowledge_all pass; bench_brief 37 of 38. **Red on the lead's branch alone too** (3e37692, and at the merge
  before it; green at 0fc5527): test_any_living_thing_brings_the_reading_method, `animal_depth.yaml` is no
  longer in a sculpted animal pendant's brief. Not mine; test not touched.

## Numbers (hand judged by the author; `tools/pool_count/`)
| set | asked | miss before > after | fits before > after |
|---|---|---|---|
| main (questions.tsv) | 178 | 109 > 45 (61 % > 25 %) | 36 > 91 |
| fresh (fresh.tsv) | 64 | 43 > 21 (67 % > 33 %) | 11 > 25 |

- Main: rows were written with these questions in view, so it is an upper bound.
- Fresh: written and judged before any row, not tuned against. Same author for questions and rows.
- "After" includes weak answers that are not misses: main 42, fresh 18.
- **This is not the 3 %.** An independent reader must count with new questions.

## Cross-check on questions I did not write (`tools/pool_sweep.py --count`, weighted weak %)
Weak = no grade A or B line among what `ask` brings. Lead's tree > this branch: all 42.5 > 42.0; tie bar
49.0 > 41.0; bracelet 43.4 > 39.7; cufflinks 45.3 > 53.3; brooch 43.5 > 45.6; pendant 39.8 > 41.9.
It measures grade, not correctness. Grade C rows of mine push some A lines out: 4 of 388 cufflink questions
(two seen: the lost line was a ring weight row). GAP % (hand read) was not re-read here.

## Still weak
- Most C rows are our own order of asking or bench judgement, or search excerpts. They answer, but
  28 of 44 are not proof; the open list says what would close each.
- No source found: child lengths, comfort widths and weights, French cuff buttonhole, cufflink post,
  lapel pin, tie jaw opening and grip, torque and expanding bangles, clip-on grip, jhumka, layering.
- Fresh misses are mostly the same: an answer for one piece asked about another, or no number.

## Traps
- A decision row gets a 1.2 boost. New rows with common words push older answers out of the top 8:
  `engine/test_know.py` caught this six times ("usual necklace length", "bangle inner size",
  "smallest gap", "safely"). Reword the new row; do not touch the bank.
- A CSV id in `supersedes` may be named by `agent/brief_map.yaml`; `test_bench_brief` then fails.
- `know.ask` indexes `knowledge/`, so question lists live under `tools/pool_count/`.
- Its stemmer does not join "sliding" and "slide", "settle" and "settled": put both in `when`.
- Added search words in `know.py`: weigh = weight; child = baby = toddler.

## Next
1. A count by someone who did not write the rows.
2. Close the open rows from findings makers' catalogues (most sites are refused by the proxy here).
3. Replace the eight "settled first" rows' grade C with the founder's own order of asking.

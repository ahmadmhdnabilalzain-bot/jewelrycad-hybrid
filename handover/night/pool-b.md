# Pool B: sculpted heads, openwork and scroll, necklace and chain

Branch `claude/night-pool-b`, night of 30 December.

## What is where

| Kind | Map (decisions in order, with their axes) | New rows | Places | Closed | Weak (grade C) | Open |
|---|---|---|---|---|---|---|
| Sculpted heads and figures | `knowledge/coverage/map_sculpted_heads.yaml` | `knowledge/decisions/heads.yaml` (28) | 37 | 23 | 13 | 1 |
| Openwork and scroll | `knowledge/coverage/map_openwork_scroll.yaml` | `knowledge/decisions/openwork.yaml` (22) | 30 | 20 | 9 | 1 |
| Necklace and chain | `knowledge/coverage/map_necklace_chain.yaml` | `knowledge/decisions/chains.yaml` (17) | 34 | 16 | 17 | 1 |

"Closed" is grade A or B. Many A rows rest on one or two measured pieces, and each row's `basis` says so.
Weak and open places are in `knowledge/open_questions.yaml` with who can answer them.

## Own measure

20 questions per kind, written after the kind was closed, asked through `know.ask` and judged by the same
session that wrote the rows. "Fit" means one of the first three lines shown can be built from.

| Kind | Fit | Weak | Missing |
|---|---|---|---|
| Heads, first set | 9 | 0 | 11 |
| Heads, second set (after synonyms) | 13 | 2 | 5 |
| Openwork | 10 | 2 | 8 |
| Necklace and chain | 15 | 0 | 5 |

This is far above the 2 to 3 % the founder accepts. Read the numbers with care:

- The scorer is the author, so they are likely optimistic.
- The 100 questions of the independent count were in `pool_count.md`, which this session read before building
  the maps. No row was written to one of them on purpose, but the maps are not blind to them.
- The first heads set was taken before everyday words (species names, "drain holes") were added to the rows.
- After the last measure of heads, rows were trimmed so that older search tests pass again; the table holds
  the figures taken after that.

## Why questions still miss

Most misses have a row that answers them: the search does not bring it up. Two causes seen:

1. `know.answers` needs the rarest word of the question in the same line, so a synonym the row lacks is a miss.
2. `know.words` treats chain as necklace, and filigree, pierced and scroll as openwork. Rows that use these
   words often crowd out older pages. `test_know.py` failed on three such questions until the rows were trimmed,
   and trimming cost one openwork answer.

The search code is pool A's, and it was not touched.

## One change outside knowledge/

`engine/bench/brief.py`: a design brief prints six decided rows. Rows from the three new files now come after the
older holding and strength rows, so they never push one out (they still come before the looks files). Without this,
`test_an_unproven_answer_says_what_to_do_with_it` failed.

## Next, in order of value

1. Search: match rows on synonyms, and stop one kind's rows crowding a general question (pool A).
2. A caster or setter on the weak rows marked `breaks` in `open_questions.yaml`.
3. Measured designer files for scroll taper, feathers, curb and figaro links, station and graduation ratios.

Not used: Firecrawl or any paid service. Not opened: `knowledge/exam`, the sealed round, designer STL files.

# Pool A: pavé and eternity, solitaire, bezel and signet (31 December)

Branch `claude/night-pool-a`.

## What is in the pool now

| Map (`knowledge/coverage/`) | Places | Closed | Weak (grade C) | Open | Rows added (A / B / C) |
|---|---|---|---|---|---|
| map_pave_eternity | 22 | 10 | 12 | 0 | 18 (5 / 1 / 12) |
| map_solitaire | 22 | 10 | 12 | 0 | 16 (5 / 2 / 9) |
| map_bezel | 19 | 11 | 8 | 0 | 17 (7 / 3 / 7) |
| map_signet | 15 | 11 | 3 | 1 | 14 (9 / 2 / 3) |

32 entries were added to `knowledge/open_questions.yaml` (each says who can close it). The open place is which
finger a signet is worn on and which way the crest faces.

## Own measurement

20 new questions per group, written after the rows, asked once. "Fit" is judged by me, not by a second person.

| Set | File | First ask | Note |
|---|---|---|---|
| pavé, eternity | pool-a_pave.txt | 7 fit, 2 weak, 11 missing | before that stage's search fix |
| solitaire | pool-a_solitaire.txt | 9 fit, 2 weak, 9 missing | before that stage's search fix |
| bezel, signet | pool-a_bezel_signet.txt | 3 fit, 1 weak, 16 missing | before that stage's search fix |
| bezel, signet, second set | pool-a_after.txt | about 2 fit, 2 weak, 16 missing | after the bezel synonym fix: it did not carry over |

**The founder's 2-3 % is not reached by this work.** The rows exist; a search by words does not find them from a
question put in other words. Scores on the same questions after a fix are far higher and are not counted: they are
tuned.

## The search

Mended at the cause (`engine/bench/know.py`): filler words taken as the subject; a size in the question counted
against a row; dome/domed and stone/stones as different words; "engagement ring" read as a two-word subject; "gap"
merged with "hole"; a row for one sort of piece leading a question that never names it; missing jeweller synonyms.

Added: when a question names bezel, signet, solitaire or pavé, the command `python -m bench.know` lists every decided
question for that sort, so the asker can pick. `ask()` itself returns the same facts as before. A count that only
reads `ask()` or `answers()` will not see this.

Not mended: questions in scene words ("can the client garden in this ring"). That needs a search by meaning (a new
dependency, not allowed here) or an asker that names the decision it wants, for which the maps are the list.

Tests: `engine/test_know.py` has 8 questions that the search of 811cedf2 refuses (checked: it fails there on all 8,
passes now). `tools/test_knowledge_maps.py` holds the maps to real rows.

## One thing that got worse

Of the 79 questions in the older bank, 6 now rank their expected page lower, all still within the first 8: how to
protect an opal (2nd to 3rd), steps to build a solitaire ring (2nd to 5th), top-heavy ring (7th to 8th), milgrain
edge (2nd to 3rd), hollow the back of a signet (3rd to 6th), overlap of joined parts (2nd to 3rd). The signet and
overlap ones have a new decided row above that answers the question; the others are cost, not gain.

## Green

engine: test_know, test_know_design, test_knowledge_pages, bench/test_brief_page, bench/test_dress_kinds.
tools: test_knowledge_agrees, test_knowledge_all, test_knowledge_exam, test_knowledge_maps, test_pool_gaps.

## Later the same night: the maps lead the way in (57d0cae0)

All seven maps are in one format (pool B's three turned over from .tsv): 179 places, 101 closed, 74 weak, 4 open.
Every decided row is named by a map or listed in `knowledge/coverage/unmapped.yaml` (78 rows: the kinds that have no
map yet, and rows for every piece). The design agent has two tools, `map` and `rows`; the brief prints the map of
the piece; a question the words miss gets the 5 nearest rows of the map, marked NOT SURE.

**Blind measurement** (`pool-a_blind.tsv`): another agent wrote 40 questions before seeing anything, then answered
them map first, `ask` second, one pass.

| Set | Fit | Weak | Missing | Fits that rest on grade C |
|---|---|---|---|---|
| pavé, eternity (20) | 16 | 2 | 2 | 9 |
| solitaire (20) | 11 | 6 | 3 | 3 |

It is one reader of the same model family as the writer, not an independent jeweller. The 2-3 % is not reached: 5 of 40
missing. What is missing is mostly **reading the photo** (scale, stone diameter, telling setting styles and claw
count apart) and size tables (carat to mm above 2 mm). Three places contradict each other and need one answer:
eternity gap against pavé gap, claw seat depth against seat size, height of the upper gallery rail.

## The reading page, measured (`pool-a_page.tsv`)

Another agent wrote 80 questions before it saw anything, then answered them from the page alone, no search.

| Kind | Fit | Weak | Missing | Fits resting only on grade C |
|---|---|---|---|---|
| pavé, eternity | 15 | 3 | 2 | 5 |
| solitaire | 16 | 3 | 1 | 7 |
| bezel | 14 | 3 | 3 | 2 |
| signet | 15 | 2 | 3 | 3 |

9 of 80 missing (11 %), against 2-3 % wanted. One reader of the writer's model family. Missing: stone size from a photo
with no scale, a pre-print check list, band size on a bezel ring, east-west bezel, finish allowance (bezel, signet),
which way a crest faces, resizing a wide signet. Rows that pull against each other: pavé gap (eternity 0.10-0.20
against field 0.05), metal under a pavé or flush stone (three answers), gallery rail height, shank floors by karat.

## Caster and setter questions searched, wax first (`knowledge/decisions/casting.yaml`)

11 new rows, 8 older rows sharpened, the 14 questions marked searched. Almost all grade C: many casting sites are
refused by this network (read as search summaries), and no printer, rubber or wax maker publishes a minimum wall or claw.
Not done: measuring our own open data. Where the engine is on the unsafe side of what was found (no limit changed):

- `castability` `print_min_feature` 0.20/0.15 and `THIN_WALL_MM` 0.12 are resin figures; wax is 0.8 wall, 1.0 free wire
  (our judgement from bureau figures), 1.0 wall through a rubber mould.
- `THRESHOLDS` wire, plate, structural 0.25/0.18 and claw fail 0.33 are far under every wax figure (designer files).
- `printers.pixel_check` applies the resin pixel rule to the wax printers although their profile says `pixel_rule: false`.
- `export.shrink_factor` stops at 1.05; a vulcanised mould route is quoted at 5-7 %. No mould route is modelled at all.
- Tension set drawn from 2.2 mm; every published example is 2.5-4.0.
- Cast-in-place seats at girdle +0.03; public advice is split, the safe side where unknown is smaller.

## The 9 misses and the contradictions

Each of the 9 now has a row on the page of its kind (scale and stone shape from a photo, checks before the file leaves,
bezel band size, east-west, finish allowance, crest facing, wide-band sizing). Pavé gap, metal under a stone, gallery
rail, shank floors and the signet's solid-under-a-seal each say when the other row applies. Not measured again: a second
count on the same questions would be a repair to the test; it needs 80 new ones.

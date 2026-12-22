# Blind holdout sets

**H1–H7 are spent.** They were sealed on 2026-10-20, then scored in phases 0, 0b, 3 and 4 and in the design-intent
rounds, and engine rules were changed after those scores. From now on they are development samples: they stay in the
benchmark (part A) and in part C, and no result on them is evidence that the engine works on a design it has not
seen. `tools/holdout.py` refuses to call them blind (`analysis/holdout_reveals.json`).

| # | Piece |
|---|---|
| H1 | halo solitaire, pavé shank |
| H2 | rose-gold wave ring, pavé marquise cluster |
| H3 | rose-gold open bow ring, pavé loops |
| H4 | chain bracelet, three halo stations |
| H5 | butterfly Y-necklace on chain |
| H6 | princess four-prong solitaire, pavé shank |
| H7 | flower drop earrings on hook |

What still holds for them: their designer files are opened only by the launch gate's `c_score` job, after the engine
side of every pair is finished. Nothing measured from them is committed as a rule, a range or a calibration
(`tools/test_holdout.py` checks `engine/` and `knowledge/`).

Never held out: Ring021 (studied in depth), the Stark size series and the 122 earring.

## A new sealed set

Until these steps are done there is no blind evidence, and nothing may be reported as a blind result.

1. **Choose without looking.** A person picks at least 7 photo + designer file pairs that were never in this
   repository, on a release, in a session or in the training data, by photo and file name only. At least 3 piece types.
2. **Keep it outside this repository.** This repository is public. The designer files stay in private storage that no
   agent session and no workflow here can read. Only the sha256 of the archive is written down here before the test.
3. **Freeze.** The engine commit is fixed first. The photos are handed over after that, and the engine builds every
   design from its photo only. Every result is saved before the next step.
4. **Reveal once.** `tools/holdout.py reveal --set … --ids … --archive … --engine <frozen commit>` records the reveal and
   refuses a set or a design that was revealed before. Commit the ledger, then open the files and score.
5. **After the reveal the set is spent**, whatever the score. A changed engine needs a new set.

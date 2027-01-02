# The working guide: where it stands, and what is next (2 January 2027)

Branch `claude/night-how-made`.

## What there is

- Spec sheet section "How this piece is made": `engine/bench/how_made.py` (test `bench/test_how_made.py`).
- Working guide `<design>_how_to_make.pdf`: `engine/bench/guide.py`, line drawings `bench/guide_drawings.py`, test
  `bench/test_guide.py`. `checklist.sign_off` writes it beside the spec sheet, which names it.
- General steps: `knowledge/expert/workshop_process/steps.yaml`.
- What only a builder knows: `agent/pieces/<id>/making.yaml`, format `agent/MAKING_YAML.md`, checker
  `engine/bench/making.py` (test `bench/test_making.py`). `only: light|standard` for a part of one weight.
- Pages to look at: `handover/how_made/guide_earring_*.png`.

## Missing

1. Pictures. Join pictures must show the work as it then is: what is already soldered comes along (join 3 holds the cup
   with the lower cage and drop), so earlier seams that must not flow again are seen. Show the big join pictures once, in
   the soldering step; "Fit dry" gets one small row of all joins. Today both steps print every join, each with two lone
   parts.
2. Pictures of gates and feeders on each part, and a coloured polish / do-not-polish picture. None yet.
3. From the sign-off: sprue and feeder places, gold to weigh with gates and button, total of the known times. Only the
   plate stance is filled (from the casting files). The guide says "NOT COMPLETE" for the feeders, and for grams of gold
   per gram of wax where no source has the karat (21k).
4. Product names still in the worker's text: "3D Systems", "MultiJet", "EZ Rinse", "EasyClean", "Legor RADIAL" (support
   wax and pickle steps). Maker names come from `printers.csv` and bracketed names are cut; products have no source.
   Proposed: a brand-free name on those variants and chemicals in steps.yaml.
5. `engine/job.py` calls `export.deliver` itself, not `sign_off`: a design made that way gets no guide and no "How this
   piece is made". Not looked into further.
6. `names`, `finish` and `tell_customer` of making.yaml take no `only:`, so a solid version's guide can print lines about
   the light one.
7. s11's chemical line in steps.yaml carries "8 min working time" unflagged (its file rule allows no flag); the guide
   prints "see the investment maker sheet" for it.

## Which pieces have a making.yaml

- None on this branch.
- `met547771` on `claude/night-ram` (80399d6f): current format, reported by its builder as passing; no guide page has
  been made from it.
- `met451068` on `claude/night-piece-7`: an older shape, must be converted. The earring pages were made from the example
  in `agent/MAKING_YAML.md`, with the old hook.

## Commands

```
cd engine
PYTHONPATH=.. ../.venv/bin/python -P bench/test_guide.py      # about a minute
PYTHONPATH=.. ../.venv/bin/python -P bench/test_making.py
PYTHONPATH=.. ../.venv/bin/python -P bench/test_how_made.py   # about 2 min
```

A guide without a sign-off: `bench.guide.write(piece, making, path)`, `piece` being a `bench.piece.Piece`.

## Traps

- `sign_off` takes the weight from the folder name (`lightweight...` is light).
- A sign-off now also draws the guide's pictures; the added time on large pieces was not measured.
- Without a making.yaml the guide is written, headed NOT COMPLETE, and the sign-off notes carry each missing line.

# Which way makes a sculpted head (Met 446732, public domain)

```
python analysis/opus_sculptor/region.py out/      # about 7 minutes: three versions of one region, checked and pictured
```

## Step 3: brow, eye and folds in three ways (`region.jpg`)

| | Way | By eye |
|---|---|---|
| a | old build: even bars laid on a ground | plump and clean, but even: round ends, crest in the middle, nothing lies over anything |
| b | a + `masses`, `raise_`, `carve` | **worse than a**: every tool leaves its own edge on the finished bar, so it reads as scars and doubled lines |
| c | `lock.py`: each lock drawn by its crest | the folds flow, narrow to points, lie over one another; closest to the photo |

**(c) wins for the folds and the brow. It is not yet good enough to sell:** the eye is a set of rings round a ball, the
lobe has none of the photo's cut leaves at its end, the tips taper but hardly turn, and the metal between folds and nose is still bare. The dome, frill,
nose and collar in (c) are the old build's bars and look foreign beside the new folds.

Machine check of the half shown (thinnest mm: wall / wire / gap / detail; pattern printers that say yes):
a 1.78 / 0.66 / 0.21 / 0.21, 10 of 10; b 0.68 / 1.17 / 0.19 / 0.14, 9 of 10; c 0.57 / 0.75 / 0.17 / 0.18, 10 of 10.
c's 0.57 wall lies in the 0.4 to 0.6 band where the check warns that the fill depends on the area: it is an edge near
the collar and must be thicker in the whole head. The same shape decimated another way read 0.90 there and a gap of
0.14 (9 of 10), so these figures move with the mesh. Not checked here: the hollow inside, the weight, the back.

What `lock.py` does: the traced line is the **crest**; `back` and `lead` are the widths either side of it (so the crest is
off the middle), the back flank is hollow and dives under, the lead is full and turns back under itself, the root's
blend is 0.5 mm wide and runs out to 0.07, the tip narrows and sinks over 1.2 to 2 mm. Heights are read along the form's
own skin.

## The photo

The Met's original (2221 px) cannot be reached from this environment: `metmuseum.org` is not on its list of hosts. Used:
the 527 px copy in `agent/pieces/met446732/sheet.jpg`, about 11 px per mm, which is soft. It is still the only animal
head with locks among the repository's public photos (the owl met238030 is sharp, but wire and feathers). The crests were
traced on that copy, within about 0.3 mm. **The original should be used before any judging.**

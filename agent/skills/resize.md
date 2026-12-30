# One size changes, all follows

The customer changes the ring size, a stone or the length. That must be one edit in `sizes.yaml` and a new run of
`build.py`, never a new design. Write it so from the first line.

## Two kinds of size, two kinds of row

| Row | What it is | Used by | On a resize |
|---|---|---|---|
| `finger`, `length`, `stone ...` | what is ordered | the metal, the stones, `Order` | changes |
| `photo finger`, `photo stone ...` | the size you read the photo at | the camera, mm per px, the trace | never |
| `claw ...`, `bead ...`, `... wall`, hallmark | millimetres of gold | settings, shells | never |

At first order and photo rows hold the same numbers. They are still two rows.

```python
BORE, PHOTO_BORE = size('finger'), size('photo finger')
cam = camera.fit_ring(mask, PHOTO_BORE, FOOT, TOP)[0]
SEEN = trace.Finger(PHOTO_BORE / 2 + 0.985)     # trace on this chart: (arc mm, across mm)
BUILT = trace.Finger(BORE / 2 + 0.985)          # build on this one: the ornament keeps its millimetres
MM = size('photo stone') / PX                   # never size('stone') / PX: that would fatten every claw
```

## Every other number is worked out, never typed

| Typed (breaks) | Worked out (follows) |
|---|---|
| `Finger(9.66)` | `Finger(BORE / 2 + 0.985)` |
| `GIRDLE = 30.6` (a bracelet's radius) | `R0 + 1.95`, with `R0 = LENGTH / (2 pi)`; every radius from the wrist's axis |
| `UNITS = 31.2253` (loop in link pitches) | `LENGTH / PITCH` |
| `LINKS = 28` | `LINKS, PITCH = bench.follow.links_for(LENGTH, PHOTO_PITCH, CLASP)`: the count keeps the pitch near the photo's, the pitch follows from the length |
| `RING_R = 2.3` under a stone | `STONE / 2 - 0.95` |
| `PAVE_N = 13` | the same run, laid anew: `int(run / seats.pave_pitch(size('stone melee')))`, or a rail `pave_field` over the run |
| a band width read off the photo beside pavé | `max(read, stone + 2 rails)` |

A curved linked piece: lay the pitch on the joint line (the circle through the pin or bar axes), never on the
outer or middle circle, and give `model.Piece` its `joints`, one `(part_a, part_b, point)` for every joint round
the loop, clasp included. Without them the length is not measured and the piece is not signed off.

Stones are laid anew, never scaled. A full channel eternity: `channel_band.build(size('finger'), ..., full=True)` counts
the stones of the same size; `eternity_stone` resizes the stone instead, use it only when the count is ordered.
`shank.resize_shank` stretches a mesh and re-lays nothing: rebuild from `build.py`.

Extra bracelet length in a clasp is plain rail; its claws stay round its stone.

## Prove it

```
python -m bench.follow <piece>/build.py photo.png out/          (from engine/)
```

Run it once before you hand over. It refuses nothing at the gate; it leaves `follows.yaml`, and the spec sheet then
says which sizes the piece follows. It lists sizes typed again (`WRITTEN TWICE`, with the line: an open line for you
to settle), then changes each ordered size alone (finger two US sizes,
length 10 mm, stone 0.5, melee 0.1), builds and signs off each. `follows`: a checked piece again. `DOES NOT FOLLOW`:
the failures say where; `also as ordered` marks one the piece has anyway. About a minute per size for a ring. A literal
under 4 mm is only reported under a name that says stone, so a typed offset can hide from the list; the changed build
still finds it.

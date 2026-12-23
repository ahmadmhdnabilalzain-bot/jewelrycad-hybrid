# Which machine can make it

Every `bench.checklist.sign_off` writes `rep['machines']`. Read it before saying "castable": castable without a machine
is not an answer.
A piece that no printer and casting machine can make between them fails the sign-off (`machines.no_route`).

```python
rep = sign_off(metal, stones, order, out_dir, photo_stones=[])   # the count from the photo: required
m = rep['machines']
m['measures']                      # thinnest wall, wire, gap, detail, cut ({mm, at}) and size_mm, measured once
m['printers']['formlabs_form4']    # {'answer': 'yes' | 'no', 'why': [...], 'unknown': [...]}
m['casting_process']['resin']      # the casting itself, by pattern (resin / wax): {'answer', 'why', 'risks'}
m['casters']['schultheiss_vpc100'] # flask fit and fill, method, stone-in-place: {'answer', 'why', 'risks', 'unknown'}
```

On a mesh alone: `bench.machines.table(metal, order)`.

## Reading an answer

- `no` always says what is too small, how large it is, where (`at [x, y, z]`, mm) and which limit it misses. Fix that
  place; never the limit.
- `yes` means nothing that is known speaks against it. `unknown` lists what no maker states: say so to the customer's
  factory, do not turn it into a promise.
- `casting_process` is the one that bites first: a printer can resolve 0.1 mm that will not fill. `risks` are sections
  inside the reported range, where the fill depends on how large the thin area is.
- Which pattern: resin printers (`pattern: resin` in printer_profiles.yaml) read `casting_process['resin']`, wax
  machines `['wax']`.

- A printer or caster `yes` still lists, in `risks`, what may not cast: a wall of 0.32 mm is inside the range where the
  fill depends on how large the thin area is. Read the risks to the factory with the answer.

- `only wax patterns print it and only resin patterns fill`: each half works, the pair does not. Usually chance crevices keep
  the resin printers out and a wall under 0.4 mm keeps wax out. Close the crevices: that opens seven printers at once.
- All crevices at once, in about a minute: `bench.machines.too_fine(metal, order, limit_mm=0.13)`. The sign-off names only
  the narrowest one. They sit where a bead nearly touches a wall, a seat or another bead: overlap the two by 0.05 mm or
  part them by the printer's limit.
  `bench.crevices.close(metal, stones, order, .13)` does the first for all of them (four minutes on a pave ring) and names
  what it could not close.

## Where the numbers come from

- Printers and wax machines: `knowledge/expert/gold_production/printer_profiles.yaml` (`table: true`), sources in
  `printers.csv` (`printer.table.*`), read on the makers' pages 2026-12-22.
- Casting machines and the process floor: `knowledge/expert/gold_production/casting_machines.yaml`.
- Rule for pixel machines: detail under 2 x the pixel does not print (`printer.generic.pixel_floor`). Jetting machines
  state dots per inch, which is not a smallest feature, so they get no such limit.

## Limits of the measurement

- `risks` also names a thin spot too small to refuse on (from 0.05 mm²): a short pin, a claw tip or a sharp edge. Look
  at it on a render before you answer.
- `cut`: the narrowest engraved V open between 60 and 120 degrees (`bench.cuts`, from the mesh). `mm` is its width at half
  its depth, held against the machine's smallest `detail`: under it, the machine closes the deeper half of the line. For a
  plain V that is half the width at the surface, so a printer with a 0.17 mm limit needs a line 0.34 mm wide.
- All of a piece's cuts, seconds even on a million faces: `cuts, unmeasured = bench.cuts.find(metal)`, each `{mm, at,
  open_deg, surface_mm, depth_mm}`. A narrow valley between two beads, scallops or fine steps is the same shape and is
  listed too. Do not close an engraving as a crevice: widen it, or name the printers that take it.
- Inner corners, single steps, fillets and dishes are no cuts: a cut has two lips and a floor that narrows to a point.
- Not measured, and listed under `unknown`: a line with a round floor, always; a narrow mark open wider than 120 degrees or
  with a blunt floor, by place, on the printers it could matter to. Not looked for: cuts shallower than 0.02 mm or whose
  walls cover under 0.25 mm² (a V of 0.2 mm shorter than about 1 mm).

- Wall / wire: the thinnest connected patch of at least 0.25 mm² in that shape class; a single sharp edge is not a spot.
- A wall or wire counts only where a face stands across it: the flank of a raised V is not one.
- Gap: between nearly parallel walls, at the narrowest place (where a slot closes, it fuses). Detail: the narrowest
  groove between walls closer than 60 degrees (its median width, because a V closes to nothing at its floor), the worst of three samplings. Both up to 2 mm.
- Size: the piece's own box. No investment margin in the flask is added, because no source gives one.

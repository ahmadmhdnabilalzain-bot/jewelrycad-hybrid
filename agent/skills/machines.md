# Which machine can make it

Every `bench.checklist.sign_off` writes `rep['machines']`. Read it before saying "castable": castable without a machine
is not an answer.
A piece that no printer and casting machine can make between them fails the sign-off (`machines.no_route`).

```python
rep = sign_off(metal, stones, order, out_dir)
m = rep['machines']
m['measures']                      # thinnest wall, wire, gap, detail ({mm, at}) and size_mm, measured once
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
- Engraved lines with walls open wider than 60 degrees are not measured: each answer lists that under `unknown`.

- Wall / wire: the thinnest connected patch of at least 0.25 mm² in that shape class; a single sharp edge is not a spot.
- A wall or wire counts only where a face stands across it: the flank of a raised V is not one.
- Gap: between nearly parallel walls, at the narrowest place (where a slot closes, it fuses). Detail: the narrowest
  groove between steep walls (its median width, because a V closes to nothing at its floor), the worst of three samplings. Both up to 2 mm.
- Size: the piece's own box. No investment margin in the flask is added, because no source gives one.

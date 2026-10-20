# File units: mm or cm (`engine/units.py`, issue #89)

## Problem
CONVENTIONS §1 found 7 of 50 training STLs in cm (Stark ×5, 3alola ×2). The first rule read every file under 8 units
as cm. A genuine mm stud or charm under 8 mm was then scaled ×10: synthetic stud C0003 weighed **174 g of 18k**
instead of under 1 g, and its thickness checks ran on a part ten times too big.

## Rule
For an **unknown external file** (`castability.prepare(scale=None)`, `repair.load_mesh(units='auto')`):

| max extent (file units) | mean wall 2V/A (file units) | read as |
|---|---|---|
| ≥ 8 | any | mm |
| < 2.5 | any | cm (a mm reading would be a piece under 2.5 mm) |
| 2.5–8 | < 0.16 | cm |
| 2.5–8 | ≥ 0.16 | mm (stud, charm, small earring) |

- **Why the mean wall works:** 2V/A is the mean wall of the metal, and it is the same physical quantity in any piece.
  - Over all 55 training meshes, once in mm, it is **0.18–1.39 mm**: from the openwork `011` up to the solid
    Stark ring (size 215). The heaviest mm-native file is `R46/01`, at 1.21.
  - A cm file therefore reads 0.018–0.14 file units (the real cm files read 0.09–0.14).
  - A mm file reads ≥ 0.18.
- **The limit is 0.16.** Reading a file as cm means its walls are < 1.6 mm, above the heaviest training piece
  (1.39, Stark 215). Reading it as mm means its walls are ≥ 0.16 mm, under the lightest openwork (0.18).
- **Engine-built meshes are always mm**, and their callers never reach the rule: `job.py` castability (×2),
  `verify.py`, `pendant.castability_report`, and `tools/bench_complex.py` after repair all pass `scale=1.0`.

## Calibration: every training STL (`tools/units_audit.py`, workflow `units-audit.yml`)
- **Coverage:** 55 meshes from the `training-data-v1` release (designer folder plus originals, OBJ duplicates
  included). The blind holdout was not used.
- **Read as cm:** 12. These are the 5 Stark rings (STL and OBJ copies) and the 2 3alola earring files, exactly the
  CONVENTIONS list.
- **Read as mm:** the other 43, from the 11 mm `GPD-0006` up to the 198 mm `91`.
- **Changes from the old rule:** none. No training file is a mm piece under 8 mm. The new rule only matters for
  small studs and charms, which are covered by the synthetic cases in `engine/test_units.py`:
  - bezel stud, mean wall 0.41
  - prong head, 0.37
  - 0.5 mm wire hoop, 0.25
  - solid charm, 1.33
- Run 1 (workflow run 39422297287) used the first limit, 0.30. Run 2 (workflow run 39423576255) used the
  calibrated 0.16 and gave the same 12 cm / 43 mm split. Mean walls in file units: cm files 0.091–0.139, mm files
  0.180–1.211.
- Full table: `analysis/units/report.md`.

## Known limit
A mm piece under 8 mm made only of wire thinner than 0.32 mm (mean wall < 0.16) would read as cm. That is below
the designer floors for anything but filigree (CONVENTIONS §4: 0.25), and filigree is never a whole piece by itself.

The thinner margin is on the cm side. The largest Stark sizes (205 and 215, extent 2.57 and 2.69) read 0.133 and
0.139 against the 0.16 limit. Each ring size adds about 0.006, so a heavy cm ring of extent 2.5–8 with walls above
1.6 mm would read as mm. At that point it would also be heavier than every training piece; castability's weight
check shows it as 1/1000 of its true weight, which can't be missed on the spec sheet.

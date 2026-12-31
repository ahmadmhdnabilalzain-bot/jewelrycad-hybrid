# wax: the caster casts from wax, not resin (founder row 125)

On `claude/night-seat-gate`, as commits of their own after the seat gate (d8058ec), on the lead's word.

## Changed
- Spec sheet: steps start "wax pattern: printed, or injected from a rubber mould"; cast-in-place says wax; two lines,
  one per route (`export.WAX_ROUTES`). Figures: decision rows `shrinkage_by_route`, `wax_printed_minimums`,
  `wax_injected_minimums`, `mould_undercuts` (all grade C).
- Note, never a refusal: `export.mould_note` (the existing `bench.split.mould` reading, three axes, over 1 % shaded).
  2.7 s on 3.0 M faces. It is a note because rubber gives and three axes are not every pull.
- Default printer `mjp_2500w` (the one wax row of printers.csv with confidence H). `test_printers` expects it.
- Two open questions added: wax burnout schedule; what tears on release. No number invented.

## Stored pieces, old default against new
All 44 `agent/pieces/*/sign_off.json`: none names a printer, so none is judged by the default; old = new for every one.
Code that reads the default: `profile()` in `needs_light` (upload limit 5 MB in both). `pixel_check` with no printer
judges nothing. `bench.machines` answers for every `table: true` machine, not the default.

## Where resin still stands (not changed: findings and engine wording, not workshop instructions on the sheet)
- `castability.py`: print check is "castable-resin" (min feature, "sealed cavities trap resin", "no casting resin
  prints them"); THIN_WALL_MM 0.12 from a resin row; 50 µm pixel assumption. Verdicts depend on these numbers.
- `final_check.py`: "resin stays trapped" in hollow / drain reasons.
- `lighten.py`, `sculpt.py`, `pave_dome.py`, `seats.py`, `texture.py`, `needles.py`, `complex_seats.py`: vent, wall,
  gap and pixel floors quoted for resin. Geometry depends on them.
- `knowledge`: `resin_printing.csv`, printer profiles of resin machines, decisions on resin burnout; `agent/skills`.
A wax limit for any of these needs a sourced figure first; the pool's are grade C (walls 0.8 to 1.0).

## Not done
- Stored sheets and sign-off notes are not rebuilt; they still read resin until the piece is built again.
- The limits above are not re-based on wax.
- The mould note does not say which place cannot release, only the share.

## Proof
- `test_wax` failed first (at the steps, then at the delivered sheet), passes now.
- The 64 test files that reach the sheet or delivery passed with these changes on the lead's tip 9f953ea2.
  On this branch (with the seat gate) a smaller set was run again: wax, printers, export, factory_notes,
  stone_policy, machines, final_check, handed_over, pool_gaps, ci_shards, knowledge_maps.
- The project branch appends to `knowledge/open_questions.yaml` too: keep both sides' entries whole.

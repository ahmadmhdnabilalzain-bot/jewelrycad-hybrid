# Floors that still quote resin, against what the pool says for wax (a list; nothing changed)

Wax rows: decisions `wax_printed_minimums` and `wax_injected_minimums`, both grade C. Printed: wall 0.8 to 1.0, free
wire 1.0, supported 0.8, claw 0.5+, gap 0.3, long through hole about 1.0. Injected: wall 1.0 (0.8 small areas), wire
0.6 to 0.8, nothing on claws or gaps. No printer maker publishes a minimum. Rule kept: a floor stays or gets
stricter; grade C gives a remark at most.

| floor (where) | now, mm | its source | speaks of | wax source gives | proposal |
|---|---|---|---|---|---|
| print min feature, fail / warn (`castability.THRESHOLDS`) | 0.15 / 0.20 | 3 px of a 50 µm layer (3alola .3mf) | resin print | wall 0.8, wire 0.8 to 1.0 | stays; reword "castable resin"; remark under 0.8 |
| thin membrane (`castability.THIN_WALL_MM`) | 0.12 | printers.csv `heygears.pac10` | a casting resin's claim | wall 0.8 | stays; reword; same remark |
| sealed cavity (`castability.check_print`, `final_check` voids) | any | physics | resin, wax alike | none needed | stays; say "investment", not resin |
| hollow drain (`final_check.DRAIN_HOLE_MM`) | 2.0 | casting_rules `cast.hollow.escape` | metal casting, investment | hole 1.0 (through hole, not a drain) | stays; reword "resin stays trapped" |
| minimum opening (`castability.MIN_OPENING_MM`) | 0.4 | `cast.hole.min_stuller` | the casting | gap 0.3 | stays (already stricter) |
| crevice closing (`bench/crevices`, `machines.too_fine`) | 2 x the printer's pixel | printer profile | that printer, wax or resin | follows the chosen profile | stays; wax profile `mjp_2500w` has `pixel_rule: false`, so check what it closes |
| hollow wall / vents (`lighten`, CONVENTIONS §4) | 0.4 / 0.8 | our convention, worded "for resin" | resin | wall 0.8 | stays; remark: 0.4 is under the wax figure |
| vent (`lighten`, `sculpt` `vent_d`) | 2.5 | resin cupping drain over `cast.hollow.escape` 2.0 | resin print + casting | none | stays (the larger of the two) |
| smallest cavity kept (`pave_dome.vent_d`) | 0.8 | CONVENTIONS §4 | resin | hole 1.0 | could go to 1.0 (stricter): your call; changes stored geometry |
| halo gap (`seats.py`, CONVENTIONS §5) | 0.3 | "narrower resin gap fuses" | resin | gap 0.3 | stays |
| linked parts' clearance (`castability.THRESHOLDS`) | 0.20 / 0.30 | CONVENTIONS §5 | cast in place | gap 0.3 | stays; remark 0.20 to 0.30 |
| cast-in-place seat fit (`seats.RULES['cip_fit']`) | +0.03 on girdle | CD-070, CIP-035 | stone pressed into resin | nothing for wax | open question; wax is softer, no figure |
| cast-in-place prong overhang (`cip_prong_overhang`) | 0.12 | ST-E06 | resin | claw 0.5+ (thickness, not overhang) | stays |
| land beside an engraved edge (`texture.EDGE_LAND_MM`) | 0.15 | over the 0.12 a resin prints | resin | wall 0.8 (not a land) | stays; reword |

Not floors of a wax or resin part (no change): service wall 0.5 (`SERVICE_WALL_MM`, casting services), the karat and
wear floors (metal), `THRESHOLDS` wire / plate / prong / shank (designer files, metal), mesh tolerances in
`complex_seats` and `needles`.

## Decided by the lead and done (the table above is the list as it stood before)
- `pave_dome.vent_d` 0.8 to 1.0. Smallest tile section at 14 to 23 mm, 14k, 18k, 22k: 1.4 mm, so none moves.
- Walls under 0.8 mm: one line on the spec sheet, three thinnest places, never a refusal (`castability.caster_walls`,
  patches of 0.25 mm2 or more; those within 0.5 mm are one place, ours). Real pieces: rg173 2 places, thinnest 0.43;
  rg230 5, 0.46; rg193 1, 0.49; neck10010 5, 0.43; H5 9, 0.32; N7 9, 0.50; met447021 8, 0.35. Costs 6 to 32 s a piece.
  Uses `_even_walls` only: `thin_walls` (project branch) took 92 s and ran out of memory at this limit.
  Measured in batches of 2,000: at 50,000, `bench/part_library/test_rope.py` was killed over 13 GB (2.0 now;
  test: `test_wax` part 7).
- After the merge with the project branch `final_check` had two `_lips`: ours is `_bare_lips` now.
- "resin" reworded where a wax figure holds (halo gap 0.3) or physics does (sealed cavity); elsewhere marked as a resin
  figure, not confirmed for wax. No figure changed but the vent.
- Seat fit +0.03 kept, marked from resin; on `knowledge/open_questions.yaml`. One search: dental crown results only.

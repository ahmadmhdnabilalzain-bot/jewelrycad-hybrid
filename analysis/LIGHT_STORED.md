# Stored light builds against the shown-loss rule (session light, 2026-12-31)

Built from each `build.py` with a blank photo (the light/standard geometry does not read it). `shown_loss.find` on
`claude/night-light` 6cdba14f (rg154, rg193: their signings 5365d3ba, 0886ad7d).

| piece | gold saved | verdict |
|---|---|---|
| rg230 (edbda275) | 4.8 % | passes (slimmer plain band) |
| rg173 (80b28427) | 6.2 % | passes |
| rg154 (5365d3ba) | 5.8 % | passes |
| rg193 (0886ad7d) | 1.0 % | passes |
| rehearsal_r1 | 51.7 % | passes |
| met238030 | 17.6 % | passes |
| rehearsal_r3 to r7 | 7 to 31 % | refused, below |

Not measured: met446732 (its build checks the photo's content); tool-made and CB pieces.

## What is refused in r3 to r7, for the builder who redoes them

- **r3 (31.4 %) a real fault.** Two round bosses on each hoop are broken open by the channel behind them: seen from
  the side (+Y 8 mm2) as cut-off domes, set back up to 0.8 mm. Keep the full wall under those bosses.
- **r4 (7.3 %) likely a fault of the check, not of the piece.** The only change is the tube wall, 1.6 to 1.45 mm. Seen
  from below (-Z 31 mm2), through the bangle, the side walls of the round holes on the wrist side are 0.16 mm shorter
  and a ray goes a little further into each. No outline, ornament or hole changes; side by side I see no difference.
- **r5 (15.6 %) likely a fault of the check.** The floor inside the open hollow lies 0.3 mm deeper (-Y 439 mm2, seen
  from the wrist side; photo view 119 mm2, the far half seen through the bangle). The hollow is open in the standard
  too. Small spots up to 0.8 mm on +X (2 mm2) are not looked at yet.
- **r6 (22.0 %) a real loss.** The underside is lifted 0.55 mm: from the side the rim and bezels are that much
  shallower and the bezels get a ragged lower edge (all views, 25 to 47 mm2).
- **r7 (23.1 %) a real loss.** The same: the whole earring is about 0.5 mm shallower seen from the side (all views,
  26 to 48 mm2).

r4 and r5 are the cases where the check refuses what nobody would see: a surface that sank inside a hole or an open
hollow. A rule for them would need its own planted faults; none is loosened here.

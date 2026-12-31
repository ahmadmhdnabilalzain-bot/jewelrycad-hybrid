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

## Metal in a stone's way in, set-after-casting pieces (`stone_plan.way_in`, mm3 per stone, worst stone)

Nothing refuses by this yet. HANG_MM3 is 0.001; "over" counts the stones above it.

| piece | stones over | worst | stone | inside body, worst |
|---|---|---|---|---|
| glbr0031 at 1da75aef | 3 of 31 | 0.164 | princess 5.5 prong (the known claw case) | 0.014 |
| N7 | 4 of 4 | 0.158 | round 3.2 prong | 0 |
| H5 | 47 of 47 | 0.069 | round 1.1 pave | 0.011 |
| rehearsal_r6 | 128 of 128 | 0.067 | pear 2.35 prong | 0.290 |
| scrollband | 3 of 3 | 0.061 | round 2.38 prong | 0.026 |
| rg193 | 7 of 7 | 0.046 | round 1.6 prong | 0.023 |
| rg154 | 14 of 14 | 0.045 | round 1.75 prong | 0.014 |
| ring008 | 13 of 13 | 0.032 | round 0.9 prong | 0.007 |
| rg173 | 7 of 8 | 0.019 | round 1.15 pave | 0.004 |
| panther | 5 of 5 | 0.017 | round 1.7 pave | 0.010 |
| rg158 | 6 of 6 | 0.005 | round 1.0 bead | 0.003 |
| N5, N6, met238030, rg230, rehearsal_r4, r5 | 0 | 0 | | rg230 0.002 |
| rehearsal_r7 | 0 | 0 | | 0.094 (2 stones) |

Cast-in-place (the rule does not apply): glbr0031 on today's tip. No stones: met446732, met450957, met451447,
rehearsal_r1 to r3, sunflower. Not built: neck10010 (its build traces the photo).

Refusing everything over 0.001 would refuse eleven stored pieces. In prong and pave settings the metal drawn over the
girdle may be the claw before its bearing is cut; the setter cuts that. No threshold is chosen from these numbers.

## `wall.hollow` before and after it reads a pocket with its stone in (session piece-1, 2026-12-31)

A declared hollow is now read with the stones in (a pocket open only under its stone counts), and the rim beside a stone is
judged as on a piece that declares nothing. Each light version was built and measured by both checks; mm is the wall refused.

| piece, light | as its builder declares it, before / after | if it declared 0.5 | if it declared 0.75 |
|---|---|---|---|
| met447021 (declares 0.5) | passes / passes | passes / passes | 0.53, a stone's rim / 0.67, the shelf under the large stone |
| met447021 before its mend, 0.60 behind the pocket | passes / passes | passes / passes | the pocket not seen / seen, 0.60 to 0.69 over 45 mm2 |
| N6, rehearsal_r1, rg154 | pass / pass | pass / pass | pass / pass |
| met446732 | passes / passes | passes / passes | 0.60 / 0.60 |
| rg193 | passes / passes | passes / passes | 0.54 / 0.50 |
| rg230 | open line 0.46 / the same | 0.46 / 0.46 | 0.46 / 0.46 |
| met238030, r3, r4, r5, r7 | 0.34, 0.36, 0.39, 0.40, 0.29 / the same | the same | the same (r3: 0.66 / 0.66) |
| rehearsal_r6 | a sealed hollow, `voids`' to refuse / the same | | |

As declared, no verdict changes: only met447021 declares a wall. The five on the second last line were refused before this
change too, by today's check on a build of today. Not measured: rg173 (needs its photo), N5 (closed), H5, met450957, panther,
rehearsal_r2, ring008 (no light build of their own). An undeclared pocket under a stone is still not seen (0.40 mm planted
passes): only the builder's declaration brings the stones in.

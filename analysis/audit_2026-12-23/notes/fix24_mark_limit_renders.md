# The mark limit (6 marks, miss under .065) on five phone-like renders, true pose known

Builds rg154, rg158, rg173, ring008, glbr0031, each rendered at an unseen random lean with a close lens, blurred and
saved as JPEG; mask from the render's alpha. Marks: stone centres read by eye on the picture, one hand, once. Form: the
build's own mesh. Right = within 5 degrees of the true pose.

| case | poses right | right and refused | poses wrong | wrong and taken | miss when marks were right |
|---|---|---|---|---|---|
| all marks | 5 of 5 | 0 | 0 | - | .005 to .063 |
| six of them | 5 of 5 | 0 | 0 | - | .005 to .058 |
| form 5 % wide | 5 of 5 | 0 | 0 | - | .006 to .061 |
| each mark on the neighbouring stone | 4 of 5 | 4 (the marks were wrong) | 1 (glbr0031, 13.8 deg) | 0 | refused at .18 to .26 |

Not shown by this: only one pose came out wrong, so "no wrong pose taken" rests on one case (the six-ring table in
96a0531's work has 17 wrong cameras). No second hand. No real photograph. A real photo's mask and a real first-draft
form are both worse than these. glbr0031, the one bracelet, passes at .063, close under .065: the limit may refuse
right poses on large repeating pieces. Every right pose here overlaps .78 to .93, so the old .95 refused all of them.

## Planted wrong poses against a whole-outline score

The piece turned about its own middle by a known angle, re-centred on the photo, scored by overlap against the true
silhouette (an ideal cut-out; a camera not solved from marks; floor .95, whatever the build records).

| piece | lean | swing | spin | 3, 5, 8, 12 deg refused, worst axis |
|---|---|---|---|---|
| ring rg154 | 1 | 1 | 1 | 4 of 4 |
| bracelet glbr0031 | 1 | 1 | 1 | 4 of 4 |
| flat pendant (blind24 pend1) | 8 | 2 | 1 | 2 of 4 |

NOT in the code: the hand-over applies no such floor. rg230's own camera records .9747 (band fit, head left out) and
reads .8709 on the whole outline, as low as a 1 degree error above, so this measure has no floor that holds real
photos. What the hand-over measures itself is the miss on marks; a stored camera's score is still the build's word.

Cells: smallest planted error refused, degrees (1, 2, 3, 5, 8, 12 tried). 10 of the 12 refused on the worst axes.
The gap is a flat piece leaning towards the lens: its outline only shortens by the cosine (.968 at 3, .950 at 5).
Not tried: cameras solved from marks, a turn about a ring's finger hole (.9776 against .9788 true at 8 degrees).

## The measure in use now: mean outline distance, open over 1.3 % of the piece's size

No score the build records counts. It is measured on the final mesh and the customer's photo; over the floor the sheet
says `OPEN: camera not proven`, no refusal (a build that differs from its photo reads high too: true cameras on the 13
cut-out committed sheets read .003 to .070 between the two panels).

| piece | true camera | smallest planted error over the floor: lean, swing, spin (deg) |
|---|---|---|
| rg230 (real photo, full size) | .0117 | 1, 1, 1 |
| ring rg154 (render) | 0 | 2, 3, 3 |
| bracelet glbr0031 (render) | 0 | 3, 5, 5 |
| flat pendant (render) | 0 | none up to 12, 8, 3 |

Not caught: the pendant leaning to the lens (12 deg = .0064; its outline only shortens by the cosine: 3 deg is 0.14 %
of a length, 0.03 mm on 18 mm; 5 deg 0.38 %, 0.07 mm; 12 deg 2.2 %, 0.4 mm), a bracelet swung or spun 3 deg, a turn
about a ring's finger hole. What would catch them: three inner marks, or a second known length. Only one real photo at
full size stands behind the floor.

## Floor on five real pieces, two kept aside; camera fault told from build fault

Each build run once, its camera mapped onto its sheet panel (mapping overlap .95 to .98 on the five, .87 and .83 on the
two aside). Gap = mean outline distance over the size. Re-fit = the best small turn, size and shift from there.

| piece | true camera gap | camera turned 2 to 5 deg: gap, then after re-fit | part 5 % too big |
|---|---|---|---|
| rg230 | .0117 | .015 to .042, then .011 to .014 | .0119 (not seen) |
| rg154 | .0053 | .016 to .050, then .005 to .008 | .0085 (not seen) |
| rg173 | .0068 | .013 to .055, then .008 to .012 | .0079 (not seen) |
| glbr0031 | .0054 | .008 to .054, then .004 to .008 (swing 2, 3, 5 under the floor: not seen) | .0075 (not seen) |
| rg193 | .0090 | .011 to .031, then .008 to .009 (lean 2, spin 2 not seen) | .0106 (not seen) |
| aside: rg158 | .0182 | stays .015 after re-fit: said "build differs" | |
| aside: ring008 | .0193 | stays over .03 after re-fit: said "build differs" | |

The five set the floor at .013. Both pieces kept aside read over it with their own cameras and are said to differ from
the photo, not to have a wrong camera (their builds do differ there; their mapping is also the weakest, so this is not
a clean proof). I had seen all seven pieces' panel readings before choosing which two to keep aside.
Turns the measure cannot see stay listed by the unproven-angle lines.

## The same floor on full-size photos (training_originals.zip with its designer files; the seven without stayed closed)

Camera searched on the whole photo (`auto_camera`, 96 starting poses), cut out by `bench.cutout`, largest blob kept.

| photo | overlap | gap | what the picture shows |
|---|---|---|---|
| 1 (188) | .948 | .0064 | fits |
| 1 (190) | .905 | .0085 | fits |
| Ring021 | .872 | .0137 | claw tips differ (a watermark blob was dropped) |
| 1 (168) | .849 | .0198 | the cut-out keeps the floor reflection; the file has no stones |
| 1 (180) | .859 | .0240 | the cut-out keeps the floor reflection |

So the floor rests on 2 clean full-size photos, not the 5 asked, and the sheet says so. No full-size pair could be kept
aside: GLBR-0013's file is not its picture (overlap .35), Rg112's background cannot be cut, GPD-0006 and 12-10010P
have a chain their files lack. A real risk: a reflection left in by the cut-out reads as "the build differs" (168, 180)
and holds a true build. It is not measured how often a customer photo on a cloth does this.

## Tried and dropped: size of one part from the signed edge offset

Camera fixed; signed distance from each rendered edge pixel to the photo's edge, median over one part's edge minus the
median over the rest. Part = the top, bottom or left 25 to 30 % of the piece, grown about its own middle (large parts,
not single stones; 277 to 1212 px across at 1400 px wide; panel masks).

- Five pieces, true parts: -4.0 to +4.0 px. Limit set at -4.0 on these same 15 parts (no independent test).
- Caught with no true part of the five refused: 3 % too big 6 of 15, 5 % 12 of 15, 8 % 14 of 15 (one large growth
  matched another edge and read +18 px).
- The two pieces kept aside, true parts: ring008 reads -10.2 and -7.3 px, so true parts would be refused.

Dropped: it needs a camera as good as the five's, and nothing measured here says beforehand which camera that is.

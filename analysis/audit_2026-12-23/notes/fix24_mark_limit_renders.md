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

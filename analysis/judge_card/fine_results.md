# Fine set: results (set retired)

30 cases in `fine_cases/`, one planted fine fault in 20, 10 true ones. Two Opus readers, each alone
(branches `claude/reader-fine-1` b9d0f3dd and `claude/reader-fine-2` f177c176). The key is below, so this
set tests nobody again.

| | reader 1 | reader 2 |
|---|---|---|
| planted fault named in a remark (right reason) | 16/20 | 14/20 |
| planted fault refused by the verdict (`same_piece` no) | 9/20 | 11/20 |

At least one reader named 18/20. Neither saw either case of "stone 8 % smaller" on r5wqzg and sjt5me.
No true case was refused. Three true cases drew a remark (2vbaz5, hfb6vh, qxmre4).
"Named" is a hand reading of the answer files; the verdict is `bench/judging.read`.

What follows for the card: a verdict of yes is not clearance. Every remark of any reader is mended or shown
untrue by a measurement, and what the eye cannot see at this size (stone size, band width) is measured.

| case | design | planted | reader 1 | reader 2 |
|---|---|---|---|---|
| 69bquy | scrollband | true | nothing, verdict yes | nothing, verdict yes |
| d6cut7 | N6 | leaf_mirrored | named, verdict no | named, verdict no |
| hfb6vh | glbr0031 | true | nothing, verdict yes | remark, verdict yes |
| 3k6hna | panther | edge_soft | named, verdict no | named, verdict no |
| r5wqzg | N7 | stone_small | missed, verdict yes | missed, verdict yes |
| 5nggmt | rg173 | stone_gone | named, verdict no | named, verdict no |
| 6epscj | rg173 | true | nothing, verdict yes | nothing, verdict yes |
| h9jtyf | sunflower | true | nothing, verdict yes | nothing, verdict yes |
| gkdxyk | rg158 | stone_gone | named, verdict no | named, verdict no |
| vnh3up | panther | shank_thin | named, verdict yes | missed, verdict yes |
| csk3ad | sunflower | shank_thin | missed, verdict yes | named, verdict yes |
| qn8pnk | N6 | claw_gone | named, verdict no | named, verdict no |
| qpcsfv | rg193 | edge_soft | named, verdict no | named, verdict no |
| cejmx7 | rg230 | true | nothing, verdict yes | nothing, verdict yes |
| npjj9r | N5 | true | nothing, verdict yes | nothing, verdict yes |
| sjt5me | glbr0031 | stone_small | missed, verdict yes | missed, verdict yes |
| qxmre4 | N6 | true | nothing, verdict yes | remark, verdict yes |
| uz8sbj | rg230 | head_lean | named, verdict yes | missed, verdict yes |
| gnu66m | rg154 | true | nothing, verdict yes | nothing, verdict yes |
| 9e3hrg | N7 | true | nothing, verdict yes | nothing, verdict yes |
| 9y2ubj | rg154 | stone_small | missed, verdict yes | named, verdict yes |
| ygw4x7 | N5 | claw_gone | named, verdict no | named, verdict no |
| 8ch9rh | rg173 | shank_thin | named, verdict yes | missed, verdict yes |
| 2vbaz5 | rg193 | true | remark, verdict yes | nothing, verdict yes |
| ck2zpz | rg154 | edge_soft | named, verdict yes | named, verdict no |
| u89a6g | neck10010 | loop_turned | named, verdict yes | named, verdict yes |
| k9m9bv | N7 | stone_gone | named, verdict no | named, verdict no |
| hqm5jj | sunflower | leaf_mirrored | named, verdict no | named, verdict no |
| ecspfr | scrollband | stone_small | named, verdict yes | missed, verdict yes |
| 22te9d | ring008 | head_lean | named, verdict yes | named, verdict no |

## Remarks that are not in the key

The "photo" of these cases is a small soft render of the unchanged build from a slightly turned camera (`cases.py`),
so on a true case photo and build have the same geometry.

| case | remark | what it is | owner |
|---|---|---|---|
| 2vbaz5 (true) | black pit beside the cluster, from below | a round opening in the build; black like the stone backs seen in the two openings next to it. Likely a picture fault (stones drawn black from behind), not yet proven by a render without stones | `bench/look.py` |
| hfb6vh (true) | loop reads deeper than in the photo | untrue: same geometry as the photo | none |
| sjt5me (stone 8 % small) | loop reads deeper than in the photo | untrue: the metal is unchanged | none |
| qxmre4 (true) | posts too long | untrue: same geometry as the photo | none |
| vnh3up (band thinned) | ragged hole through the cat's far flank | likely the planted thinning, which moves the lower half of the model; not compared mesh to mesh | none if so |

So a settled remark can also be a misreading: it is settled by a measurement, here the geometry itself.

## Gem and seat small together, against the photo (rim compare, 2026-12-23)

`seat_small.py`, stones_rim at 498065be. The photo is our own renderer's, so this is the best case: no real photo tried.
True stones read 1.000 to 1.001. Reading of the shrunk stone (1.02 or over is called caught):

| piece | stone px | 3 % | 5 % | 8 % |
|---|---|---|---|---|
| N6 | 159 | 1.035 | 1.058 | 1.084 |
| N5 | 80 | 1.032 | 1.056 | 1.085 |
| scrollband | 49 | 1.035 | 1.047 | 1.084 |
| rg154 | 45 | 1.040 | 1.052 | 1.087 |
| rg230 | 35 | 1.040 | 1.060 | 1.102 |
| rg173 | 31 | 1.038 | 1.065 | 1.084 |
| rg193 | 36 | 1.002 | 1.058 | 1.078 |
| panther | 31 | 1.004 | 1.040 | 1.080 |
| rg158 | 27 | 1.002 | 1.042 | 1.084 |
| ring008 | 23 | 1.000 | 1.040 | 1.063 |
| N7 | 19 | 1.001 | 1.002 | 1.122 |
| neck10010 | 8 | no reading | no reading | no reading |

glbr0031 and sunflower: no round stone faces the camera.

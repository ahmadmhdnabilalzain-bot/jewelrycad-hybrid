# The picture check and the render schedule

## What is rendered when (engine/render_schedule.py)

| Stage | When | Pictures |
|---|---|---|
| check | before the verdict, only when every other check passed | 4 views at 1024 px: hero, front and top with stones, the underside of the metal |
| catalogue | after the STL is verified | the hero at 4000 px, the other views at 3000 px, 3 views of the metal alone |

- Each picture is one shot with its own record: what was rendered (a digest of mesh, stones and light) and the file's
  SHA-256. A finished shot is never rendered twice; another build or a damaged file is.
- Several runners can share the catalogue: `render_schedule.py JOB --shard 1/4`, then `--collect`.
- A shot that fails is tried again on its own, then reported under `missing`. It never changes the verdict or blocks the STL.
- A check picture that only misses its light or framing is made once more with that corrected.

## What blocks a picture (render_judge.matrix_check, render.matrix_verdict)

The gate used to block on the frame, the background and a saturation floor. Noisy pictures, half a piece and the wrong gold
passed, and for white gold so did black, flat and empty ones. The metal is now measured on the pixels where the renderer
saw metal, whatever their colour. Before, black or grey pixels dropped out of the measure.

| Limit | Value | Correct pictures | Planted failure |
|---|---|---|---|
| hue, yellow / rose | 34–50° / 8–34° | yellow 37–40, rose 25–31 (14k to 22k) | the other gold |
| saturation, white | ≤ 0.12 | 0.02–0.05 | yellow or rose for white: ≥ 0.41 |
| metal contrast | ≥ 0.12 | ≥ 0.129 (white solitaire from the front: little margin), next 0.24 (a flat pendant that faces the lens) | flat colour: 0 |
| dark share | ≤ 0.40 | ≤ 0.27 on a low view; 0.37 on a broad flat plate | black: 1.0; 65 % black: 0.65 |
| noise | ≤ 0.02 | ≤ 0.004 | grain: ≥ 0.08 |
| dark flat (dark and one even tone, share of the metal) | ≤ 0.045 | ≤ 0.023 (a signet in three-quarter view); 0.003 on a signet face seen straight on | a dark face that mirrors a gap in the light: 0.073 to 0.132 |
| outline seen in the picture | ≥ 0.60 | ≥ 0.97 | empty frame: 0 |
| piece seen by the camera | ≥ 0.97 | ≥ 0.999 | half a piece |

`engine/test_render_check.py` plants every failure for yellow, rose and white gold.

Dark flat came with the light it guards (30 December). The tent mirrored its black flags in flat polished faces, which
came out dark olive-brown. It now has a light card in front and one behind (0.3 and 0.45), and its two black flags sit
behind the piece only (`render/library.py`). The design is the same mesh before and after. It is measured at 512 px on
the long side: value under 0.55, slope under 0.002 per pixel, opened twice so that only areas count. A slope limit this
low lets a smoothly graded dark reflection through, so a face is refused only when it is one even tone. Under the old
light it refused the pendant (0.132), the signet in three-quarter view (0.073) and a name pendant seen straight on
(0.094). It passed the bracelet (0.012) and the pavé ring (0.016), which had smaller dark faces. Sheets before and
after: `analysis/night/pictures_*.jpg`. The cost is contrast on some pieces (the pendant and the pavé ring look
softer: in yellow, contrast went from 0.71 to 0.36 on the pendant, 0.56 to 0.33 on the pavé ring and 0.65 to 0.40 on
the signet, under the advisory 0.45 and well over the blocking 0.12).

Each stone group is also measured on its own pixels against its library colour (`render_judge.stone_failures`):

| Stones | Limit | Correct pictures | Blocks |
|---|---|---|---|
| coloured | hue within 30°, saturation ≥ 0.04 | within 21°, ≥ 0.06 | black, grey |
| colourless, grey, black | saturation ≤ 0.25 | ≤ 0.11 | pink |
| all but black | median value ≥ 0.15; colourless transparent ≥ 0.45 | ≥ 0.27; ≥ 0.56 | black; grey |
| black, and transparent coloured | value spread ≥ 0.07 | ≥ 0.19 | flat paint |
| colourless transparent | value spread ≥ 0.10 | ≥ 0.25 | flat paint |
| colourless transparent | black pixels ≤ 0.10 of the group, ≤ 0.25 of one stone | ≤ 0.003, ≤ 0.011 | one black stone among many |

Correct pictures: every library stone on six ring and pendant pieces, and 32 views of four diamond pieces (black share
measured on the diamonds only).

Known gaps: among many stones of one kind, one that is grey or wrongly coloured (not black) does not move the medians;
a red stone painted pink still passes.

**Stones held.** A stone counts as held when it touches the metal or fills its own opening. The finger hole is not metal any more.
A stone in front of the metal looks held in any picture, so the seats are measured in 3D by the final check, not here.

**Not proven here:** the look bounds of `MATRIX_RANGES` have no public reference set yet (#340) and stay advisories.

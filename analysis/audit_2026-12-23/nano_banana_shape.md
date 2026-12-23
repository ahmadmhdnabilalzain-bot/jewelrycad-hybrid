# Reading the shape of a piece from its photo with Nano Banana 3

Tests of 2026-12-23, by hand, outside the engine. Google's `gemini-nano-banana-3`, 2K, thinking high, Google's own normal-map prompt plus
"polished metal and gemstones are opaque and matte". Same angle as the photo only (ledger #103).

Measured against the designer's STL laid on the photo (camera fitted to the outline), metal only, stones left out:

| piece | surface direction, median error | same if every surface is guessed as facing the camera | depth of the head, median error | front/back order in the head |
|---|---|---|---|---|
| rg193 | 9.5 deg, after un-mirroring (53.5 before) | 48 deg | 0.34 mm over 12.2 mm | 95 % right |
| rg230 | 11.1 deg | 48 deg | 0.35 mm over 11.6 mm | 98 % right |

- **Mirrored left to right on 2 of 6 photos** (rg193, panther). Caught without any STL: along the outline a surface must face outwards; the
  sign of that average is negative when the map is mirrored. Prompting for the side did not prevent it.
- **Depth of a whole ring can be wrong:** rg230's band, median 2.9 mm off, 76 % order. rg193's band was right. The depth map of the panther
  turned engraved lines into holes. The depth in mm was fitted to the STL; from a photo alone the scale must come from the camera.
- Not measured: neck10010, panther, the mermaid ring, the beaded dome (looked at only). Fine beads and small stones look right; not counted.
- Only the visible side. Counts, sizes and outline come from the photo, never from the map.
- A regenerated "clear" picture is no reference: on rg193 it changed openings and invented a groove.
- About $0.10 to $0.24 and 40 to 90 s a map.

## Three more pieces, through the built tool (`engine/bench/shape_map.py`)

2026-12-23, same model and prompts, cut-out photos of release `training-data-v1`, one call a map, no retries. Cameras
fitted to each STL's outline and looked at (overlap 0.94 to 0.98; the panther is `03.stl`, not `1.stl`; the Stark signet
needed a half turn that its outline could not show). The check limits were set on rg193 and rg230 only, before these.

| piece | mirrored? | surface direction, median (90 %) | flat guess | depth, median (90 %) | over | front/back order | cost |
|---|---|---|---|---|---|---|---|
| panther ring (animal) | no | 8.8 deg (33) | 43 | 0.81 mm (2.00) | 21 mm | 94 % | $0.33 |
| Stark wolf signet (relief; STL in cm) | no | 7.8 deg (77) | 49 | 0.4 mm (1.2) | 19 mm | 99.9 % | $0.28 |
| rg188 cluster, stones left out | no | 12.9 deg (34) | 54 | 0.26 mm (0.71) | 16 mm | 98 % | $0.41 |

- Good: all three normal maps right way round and close to the designer's surface; no depth failure like rg230's band.
- Bad, the depth check on the panther: it marked about two thirds of the pixels "not to be used", though the marked
  depth was only twice as far off as the kept one (median 0.98 against 0.49 mm; 90 % 2.16 against 1.50). Paws and head
  lie over the body, and the check integrates the normals across such steps. It errs on the side of not using.
- Bad, detail: the Stark plate's fine lines and lettering give large angle errors (90 % at 77 deg over the whole piece).
  The tool's `compare`, given the designer's STL as the build, reads 8, 14 and 9 deg median (Stark, rg188, panther).
- Stones were left out on rg188 only; the panther's and the Stark's figures include every pixel.
- Not proven: that the guide makes the agent shape better (no build was made with it); worn or matt metal; chains,
  pendants, earrings; a clear failure of the depth map on a new piece, so the check's hit rate is unmeasured.
- Spent on these: $1.02.

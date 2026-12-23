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

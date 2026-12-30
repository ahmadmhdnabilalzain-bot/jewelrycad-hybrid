# FF-06: CB03's build time (closed, the two-minute goal not met)

| | before | after (46f54ef) |
|---|---|---|
| build | 270-303 s | 201 s |
| peak memory | 5.8 GB | 4.8 GB |
| checks, on top of the build | - | 68 s (blemish 13 s) |

The 201 s: place 52, walls 40, band 3, surface 52, snap 35, exact+measure 17. Inside place: shank `_mic_2d` about
15 s, fast_simplification 8 s, binary erosion about 6.5 s.

Lead, 12-23: good enough for the hour; no more speed work.

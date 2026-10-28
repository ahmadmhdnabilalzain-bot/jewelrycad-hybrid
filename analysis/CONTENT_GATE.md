# The design-content check (Phase 0 step 0.4, ledger #66)

**Answer.** The CAD quality gate now asks whether the design was built, not only whether what was built is clean.
`engine/cad/content.py` reads what the reading (the DesignSpec) asks for and measures it on the built metal. Results:

- **All 47 proven designer files pass**, each graded against its own reading.
- **Agent 15's plain-band builds of the 011 and sunflower designs fail**: on the 011 build the head region is nearly empty, and neither build carries fine metal where the reading asks for filigree.
- **All 7 CAD samples pass** (H1, H2, H3, H6, W1, W2, W3) (§3, `analysis/content/samples.jsonl`).

The check is in the gate's `CHECKS` as `content`. The job passes it the reading and the Tripo sketch (`job.cad_geometry` → `cad_info`); without a reading it grades nothing. 0 Tripo credits were spent and no holdout STL was opened.

## 1. What it grades

| part | applies when | measure | bar |
|---|---|---|---|
| stones | the piece carries stone placements (CAD builds do; designer STLs carry none, so it is not graded on them) | set stones vs the reading's non-pavé groups; melee vs its pavé groups. The two are parted by size, at the widest jump in sorted stone sizes (over 1.6×), because halo melee are prong-set and the setting name does not tell them apart | set stones exact; pavé 0.75–1.34× the reading's count |
| fine | the reading names filigree, granulation or lattice (not a twisted rope: EE1/EE2 carry a 1–2 mm rope on a solid bangle) | ring: head **surface density** = the surface area of the metal above the bore top, over that region's footprint seen from above (the convex hull of each island, summed). Other pieces: **specific surface** = area / volume | ring ≥ 1.9; other ≥ 3.6 /mm |
| motif | the reading names a motif, relief, figure, openwork frame, pavé field, or a motif-type head | head surface density | ≥ 1.2 |
| sketch | the job has the Tripo sketch | built head surface / the sketch's head surface, the sketch scaled to the build by its bore (by its overall size when the sketch's bore is a gap, as on W1) | ≥ 0.35 |

The ring frame (bore, head direction) comes from `judge.find_bore` and `judge.canonical_frame`, the same for a designer file, a build and a sketch, whatever their pose. Pieces whose reading is not a ring are graded whole, seen along their thinnest axis.

## 2. Thresholds and why

Measured by `analysis/content/calibrate.py` (rows: `analysis/content/designer.jsonl`, `analysis/content/ours.jsonl`). `engine/cad/test_content.py` replays every row at the committed bars.

- **fine, ring: 1.9.**
  - Designer filigree rings: R46 2.63 (a filigree basket on a heavy shank, graded as the 01 + 02 assembly), TAKIM 6 R 3.91, 011 5.42, 1.stl 5.57.
  - Agent 15: sunflower 1.26, 011 0.44.
  - The bar leaves R46 28 % of headroom and sits 1.5× over the better of agent 15's builds.
  - Whole-piece specific surface cannot do this on rings: R46's heavy shank dilutes it to 2.19, under a plain band's.
- **fine, other pieces: 3.6 /mm.** Designer filigree pieces read KOCANLi 5.08, 122 8.35 (5.53 with supports), TAKIM 6 9.37, 5 (7) 7.81. A plain band reads 1.4–2.9 (Stark 1.44–1.76, agent 15's builds 2.42 and 2.71).
- **motif: 1.2.**
  - Designer minimum: Ring008A1 1.38 (a pavé eye); then KOCANLi 1.58 and the scroll band 1.87.
  - Agent 15's 011: 0.44 (an outline wire 40 mm across on four posts).
  - **Limitation:** a plain band with no head reads about 2. So this part catches an empty or outline-only head, not a relief motif replaced by a plain band. On a CAD build with a sketch, the sketch part covers that case.
- **sketch: 0.35.**
  - The CAD samples read 0.50 (H6, a prong solitaire against Tripo's solid blob) to 1.88 (H3); W1 0.76, W3 0.97.
  - No agent-15 build had a sketch (the Tripo cache missed), so no known failure sets this bar. It is the least calibrated of the four: a backstop.
  - For scale: our 011 head against the designer's own head is 0.087, and our sunflower 0.215.
- **stones: 0.75–1.34×.** H1 places 40 melee against the reading's 32 (1.25×). The reader counts melee by eye.

**Designer files and readings.**
- 29 training pairs have recorded readings (`analysis/understanding/readings.json`).
- The 11 files with no photo (011, 5 (7), 1 KOCANLi, TAKIM 6, TAKIM 6 R, EE1, EE2, 20, 50, 51, 91) have content readings: piece type, techniques, motifs and head only. They were written from the A1/A2 construction notes before the bars were set (`analysis/content/readings_unread.json`).
- R46 is one ring in two files and is graded as its assembly.
- 50/51 are stations laid apart; each island is its own footprint.

## 3. The 7 CAD samples

Built as the job builds them (`analysis/content/samples.py`, the same path as `tools/quality_gate_samples.py`), with the reading and the cached sketch (W2 has none in its release).

| sample | grades | head density | vs sketch | stones placed / reading (set + pavé) | verdict |
|---|---|---|---|---|---|
| H1 | stones, sketch | 4.34 | 0.65 | 41 / 1 + 32 | pass |
| H2 | stones, motif, sketch | 2.56 | 0.75 | 8 / 8 + 0 | pass |
| H3 | stones, motif, sketch | 3.51 | 1.88 | 22 / 0 + 22 | pass |
| H6 | stones, sketch | 2.59 | 0.50 | 21 / 1 + 20 | pass |
| W1 | stones, motif, sketch | 1.86 | 0.76 | 143 / 0 + 120 | pass (a first run failed only because its open spiral sketch read a 5.2 mm bore, inflating the sketch 13×; the sketch is now scaled by its overall size when its bore-to-size ratio is off the build's) |
| W2 | stones, motif | 2.03 | no sketch | 10 / 10 + 0 | pass |
| W3 | stones, motif, sketch | 2.69 | 0.97 | 49 / 1 + 50 | pass |

## 4. All 47 designer files

`ring`: graded in the ring frame. Every file passes.

| file | reading | grades | ring | specific surface /mm | head density |
|---|---|---|---|---|---|
| 011.stl | (content reading) 011.stl | fine, motif | yes | 11.126 | 5.422 |
| 03.stl | panther | motif | yes | 2.107 | 4.415 |
| 1 (154).stl | rg154 | motif | yes | 4.414 | 3.11 |
| 1 (158).stl | rg158 | motif | yes | 3.737 | 2.143 |
| 1 (168).stl | rg168 | motif | yes | 3.708 | 2.867 |
| 1 (173).stl | rg173 | motif | yes | 4.32 | 4.048 |
| 1 (180).stl | rg180 | motif | yes | 4.946 | 5.197 |
| 1 (188).stl | rg188 | motif | yes | 3.587 | 3.748 |
| 1 (190).stl | rg190 | motif | yes | 3.72 | 2.75 |
| 1 (193).stl | rg193 | motif | yes | 4.997 | 4.959 |
| 1 (230).stl | rg230 | motif | yes | 4.185 | 2.089 |
| 1 KOCANLi.stl | (content reading) 1 KOCANLi.stl | fine, motif | no | 5.084 | 1.582 |
| 1.stl | sunflower | fine, motif | yes | 10.917 | 5.573 |
| 12#10010P.stl | neck10010 | motif | no | 5.163 | 2.904 |
| 122.stl | earring122 | fine, motif | no | 8.345 | 2.039 |
| 122_supports.stl | earring122 | fine, motif | no | 5.526 | 6.207 |
| 20.stl | (content reading) 20.stl | motif | no | 5.553 | 5.37 |
| 3alola-earning1__3alola-earning1-without.stl | crossrod | motif | no | 2.186 | 4.826 |
| 3alola-earning1__3alola-earning1.stl | crossrod | motif | no | 2.197 | 4.91 |
| 5 (7).stl | (content reading) 5 (7).stl | fine, motif | no | 7.81 | 6.255 |
| 50.stl | (content reading) 50.stl | motif | no | 5.482 | 2.612 |
| 51.stl | (content reading) 51.stl | motif | no | 5.506 | 2.526 |
| 91.stl | (content reading) 91.stl | - | no | 3.714 | 3.855 |
| a1.stl | pavedome | motif | yes | 3.855 | 5.493 |
| ADCAD-323.stl | adcad323 | - | yes | 2.768 | 5.26 |
| dragon.stl | dragon | motif | yes | 2.112 | 4.831 |
| drnGNf.stl | scrollband | motif | yes | 2.702 | 1.865 |
| EE1.stl | (content reading) EE1.stl | - | no | 7.864 | 4.098 |
| EE2.stl | (content reading) EE2.stl | - | no | 8.145 | 4.076 |
| fivestone.stl | fivestone | - | yes | 2.034 | 2.477 |
| GLBR-0013.stl | glbr0013 | - | no | 5.651 | 4.285 |
| GLBR-0020.stl | glbr0020 | - | no | 4.917 | 4.219 |
| GLBR-0031.stl | glbr0031 | - | no | 4.258 | 4.355 |
| GPD-0006.stl | gpd0006 | - | no | 4.233 | 4.479 |
| mermaid.stl | mermaid | motif | yes | 3.51 | 6.298 |
| R46__01.stl | r46 | fine, motif | yes | 2.192 | 2.629 |
| R46__02.stl | r46 | fine, motif | yes | 2.192 | 2.629 |
| Rg112Nf.stl | rg112 | motif | yes | 2.142 | 2.762 |
| Ring008A1.stl | ring008 | motif | yes | 4.473 | 1.382 |
| Ring021.stl | ring021 | motif | yes | 1.865 | 4.315 |
| stark_175.stl | stark | motif | yes | 1.762 | 2.382 |
| stark_185.stl | stark | motif | yes | 1.667 | 2.386 |
| stark_195.stl | stark | motif | yes | 1.583 | 2.406 |
| stark_205.stl | stark | motif | yes | 1.506 | 2.403 |
| stark_215.stl | stark | motif | yes | 1.436 | 2.408 |
| TAKIM 6 R.stl | (content reading) TAKIM 6 R.stl | fine, motif | yes | 9.476 | 3.905 |
| TAKIM 6.stl | (content reading) TAKIM 6.stl | fine, motif | no | 9.372 | 4.111 |

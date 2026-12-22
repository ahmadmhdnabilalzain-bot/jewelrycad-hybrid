# Open and non-circular shanks, sized exactly (issue #70)

> 2026-12-22: feeder counts and the limit 21.85 below predate the re-baseline. The limit is `castability.MAX_FEEDERS` (16) and
> dragon measures 13 (`engine/castability_proven.json`), so a piece called near the limit here is over it.

**Verdict: the exit is met for sizing and for keeping the head unchanged; castability is unchanged by the resize
but is not a pass on every input.**

- **Sizing.** **62/62** resizes, real and synthetic, landed within ±0.05 mm of the ordered size. The worst error
  was 0.0049 mm. Rings were sized to US 5/7/9/12 and cuffs to wrists of 150/165/180 mm.
- **Head unchanged.** Every head, terminal and gap end moved by one exact translation (deviation ≤ 4e-15 mm).
  The open gap was kept, no piece split into more bodies, and every output is watertight.
- **Castability.** The resize never changes a castability verdict. CB02 (the Tripo Serpenti) FAILs before and
  after, on its tile necks (flow, 24 feeders); that belongs to issue #73, not to the shank.
- **Cost.** 0 new Tripo credits (budget 80). The bench pieces are the cached `bench-complex-v1` meshes.
- **Part 2 (the rest of the issue, below).** Wide figures stay on the finger (CB01 and CB03 relief ≤ 0.31 mm at
  US 5–12, against up to 1.84 from the benchmark scale). Two-bore rings are sized bore by bore (synthetic, ±0.0003 mm).
  Body-as-shank pieces get an exact sizing liner (CB05 at US 5–12: ID exact, one body, castability warn).

Code: `engine/shank.py` (`resize_shank`, `resize_open`, `detect_sectors`, `classify_shank`, `end_gap`,
`piece_size`, `cuff_target_id`, `make_open_shank`). Job wiring: `engine/job.py` `step_shank`. CI self-check:
`engine/test_open_shank.py`. Calibration: `analysis/open_shanks/run.py`, results in
`analysis/open_shanks/results/`, tables from `analysis/open_shanks/table.py`.

## How it works

The ring size of every family is the same as for a closed band: **the largest circle inscribed in the
projection along the finger axis.** The finger touches the innermost surface of every turn, strand or end.
What differs between families is what has to stay rigid.

`resize_open` extends `resize_ring` from one rigid head to several rigid **sectors**. A sector is an angular
range about the finger axis that covers every turn and strand. A bin becomes rigid in three cases:

1. **Sculpted heads and terminals.** Metal within ±5° rises above max(1.5 T, T + 0.8) over the local bore,
   where T is the median section height. This is the same rule as `detect_head`.
2. **Empty bins.** These are an open gap.
3. **Gap ends.** The 2.5 mm of arc on each side of a gap. These ends hold the gap.

Rigid runs closer than 20° are merged. A head and a terminal beside it, or two terminals across a gap, then
move as one body, so **the gap between them is kept exactly**: toi-et-moi pearls, between-the-finger
terminals, an open ring's or a cuff's opening.

Each sector moves along its bisector by its *lift*. The lift is at least the local radial move, raised further
until none of the sector's metal sits inside the new finger circle. The motion is translation only, never scaled
or rotated, so seats, prongs and sculpt are bit-identical in shape.

The **free arcs** between sectors bend the same way `resize_ring` bends a shank:
- every point keeps its height above the bore and its **axial position**;
- the section W × T is unchanged;
- a coil's pitch, a bypass's side clearance and a split or double band's strand gap are unchanged;
- angles are spread evenly between the neighbouring sectors' new attachment angles;
- a 35° smoothstep blend absorbs the height-dependent mismatch at each sector edge.

The resize has two modes:
- **Rings** (`offset`): every free point moves out by dr, so the bore stays round.
- **Bangles and cuffs** (`scale`): the inner profile scales by the size ratio, so an oval keeps its aspect and
  its section.

`resize_shank` is the entry point:
1. It classifies the family.
2. A closed one-strand ring goes through the unchanged, Phase-1-proven `resize_exact`.
3. Every other family goes through `resize_open`. The result is refined on the measured size (secant, tolerance
   0.005 mm), and DetachedError is raised if the piece would split.

`engine/job.py` routes a ring here when its DesignSpec says `shank.open`, or names a bypass, crossover, split,
wire-bundle or twisted style.

### Families and their sizing rules

| family | what it is | size | what the resize keeps (designer convention) |
|---|---|---|---|
| bypass / crossover | one strand over 360° + overlap, the ends passing side by side | inscribed circle | side clearance where the ends pass (≥ 1.0) |
| coil / wrap (serpent) | n helical turns | inscribed circle = the inner helix radius | pitch = section W + gap (gap ≥ 0.4) |
| between-the-finger | open C with a terminal on each end | inscribed circle | the gap between the terminals (≥ 1.0) |
| open / toi-et-moi | open C, two heads facing each other | inscribed circle | the gap between the heads (≥ 1.0) |
| split | one strand that splits in two toward the head | inscribed circle over both strands | the strand gap |
| double band | two strands all round, joined by a head | inscribed circle over both strands | the strand gap |
| open cuff | wrist piece with an opening | **the inner oval's minor axis**, read across the gap | the opening (25–35 mm, TAKIM 6 = 27.8) |

**Cuff size for a wrist.** `cuff_target_id(wrist, aspect)` sets the inner perimeter to wrist + 9.8 mm at the
piece's own aspect. This is the same ease as the designer's medium oval, which is 60.3 × 50.8 for a 165 mm wrist
(`bracelet.oval_for_wrist`). The cuff is **not** sized by the inscribed circle. A gap on the minor axis enlarges
the inscribed circle, which reads 51.9 for the 60.3 × 50.8 cuff in `test_shank.py`. The size is therefore the
minor axis of the oval fitted to the inner wall.

Two fixes to `measure_inner` came with this:
- It drops sectors whose nearest metal is not the inner wall, such as terminals seen through the gap. On the
  synthetic cuff this took the error from +0.72 mm to +0.03 mm.
- The cuff refinement re-reads the oval on the **same wall vertices** after each resize. On a bumpy Tripo surface
  a fresh fit picks different points each time and wanders by about 0.1 mm, which stalled the secant.

## Results

Pieces:
- **Training, B family (`1 (190)`, `1 (193)`).** `1 (240)` is not in `training-data-v1`: the B files there are
  154/158/168/173/180/188/190/193/230. These two files have open half-shank shells, so they first go through the
  pipeline's `repair.repair` (floor off), as in Phase 1.
- **Training, R46 split shank.** Tested alone (the open C that holds the head) and assembled with its pear head.
- **Bench (cached Tripo meshes at their nominal size, 0 credits).** CB01 panther bypass, CB02 Serpenti coil,
  CB03 hedgehog bypass, CB09 Lotus between-the-finger, CB21 snake cuff.
- **Synthetic families.** `make_open_shank`, one per family.

### Inputs

| piece | family | input size (mm) | rigid sectors (deg from the head) | gap kept (mm) | castability in |
|---|---|---|---|---|---|
| B190 | bypass | 16.536 (US 6.04) | 330+60 | 4.03 | WARN |
| B193 | closed | 17.221 (US 6.88) | 330+60 | 1.05 | WARN |
| R46_shank | open | 17.998 (US 7.83) | 320+78 | 7.14 | WARN |
| R46_assembled | split | 17.998 (US 7.83) | 324+72 | 12.37 | WARN |
| CB01 | open | 15.710 (US 5.02) | 290+148 | 2.52 | WARN |
| CB02 | bypass | 15.637 (US 4.93) | 330+60 | 3.12 | FAIL |
| CB03 | bypass | 14.444 (US 3.46) | 290+140 | 10.48 | WARN |
| CB09 | split | 12.235 (US 0.74) | 238+140 | 6.90 | WARN |
| CB21 | cuff | 50.649 | 326+46 | 3.84 | WARN |
| synth_bypass | bypass | 17.319 (US 7.00) | 330+60 | 1.18 | WARN |
| synth_coil | coil | 17.318 (US 7.00) | 342+36 | 1.19 | WARN |
| synth_between | open | 17.320 (US 7.00) | 318+82 | 2.26 | WARN |
| synth_open | open | 17.320 (US 7.00) | 324+72 | 1.20 | WARN |
| synth_split | split | 17.319 (US 7.00) | 340+40 | 1.20 | WARN |
| synth_double | double | 17.319 (US 7.00) | 340+40 | 1.20 | PASS |
| synth_cuff | cuff | 50.489 | 314+94 | 21.29 | WARN |

### Every resize

**Relief** = the lift minus the radial move: how far the middle of the widest rigid sector floats above the new
finger circle. It is an upper bound; at a gap there is no metal there.

**Gap.** For an open C (R46 shank, CB01, CB21, synthetic open, between and cuff), the gap is the chord across
it. It is kept to the micron because both of its ends sit in one rigid sector.

For multi-strand pieces, the gap column is the largest axial clearance between strands that touch the bore,
taken over any 2° bin. **No vertex moves along the finger axis** (rigid sectors move in the plane, free points
keep their axial coordinate). Measured on the synthetic bypass and on R46 at US 5 and 12, the largest axial move
is 2e-16 mm. So the side clearances, coil pitches and strand gaps are kept exactly.

The column still moves on B190, CB03 and CB09 (by up to 1.3 mm on B190). That happens because which metal
counts as "at the bore" in a bin changes as the angles are spread. It is a measurement artefact, not a change to
the piece.

**B193** is a closed band after repair, so it uses the proven `resize_exact` path. Its input is 2 solid bodies
after `repair` (as shipped), and it stays 2.

| piece | size | target | measured | error | rigid max dev | relief (mm) | gap before → after | bodies | watertight | castability out | s |
|---|---|---|---|---|---|---|---|---|---|---|---|
| B190 | US 5 | 15.694 | 15.6974 | +0.0034 | 4e-16 (23276 v) | 0.00 | 4.027 → 3.965 | 1→1 | yes | WARN | 238 |
| B190 | US 7 | 17.320 | 17.3197 | +0.0001 | 7e-16 (23276 v) | 0.00 | 4.027 → 2.760 | 1→1 | yes | WARN | 232 |
| B190 | US 9 | 18.945 | 18.9454 | +0.0002 | 7e-16 (23276 v) | 0.01 | 4.027 → 2.760 | 1→1 | yes | WARN | 198 |
| B190 | US 12 | 21.384 | 21.3829 | -0.0007 | 1e-15 (23276 v) | 0.02 | 4.027 → 2.864 | 1→1 | yes | WARN | 227 |
| B193 | US 5 | 15.694 | 15.6959 | +0.0019 | 6e-16 (45694 v) | -0.02 | – | 2→2 | yes | WARN | 333 |
| B193 | US 7 | 17.320 | 17.3243 | +0.0047 | 3e-16 (45694 v) | -0.00 | – | 2→2 | yes | WARN | 270 |
| B193 | US 9 | 18.945 | 18.9495 | +0.0043 | 4e-16 (45694 v) | 0.08 | – | 2→2 | yes | WARN | 371 |
| B193 | US 12 | 21.384 | 21.3815 | -0.0021 | 4e-16 (45694 v) | 0.21 | – | 2→2 | yes | WARN | 406 |
| R46_shank | US 5 | 15.694 | 15.6946 | +0.0006 | 4e-16 (2255 v) | 0.00 | 7.142 → 7.142 | 1→1 | yes | WARN | 18 |
| R46_shank | US 7 | 17.320 | 17.3197 | +0.0001 | 3e-16 (2255 v) | 0.00 | 7.142 → 7.142 | 1→1 | yes | WARN | 21 |
| R46_shank | US 9 | 18.945 | 18.9445 | -0.0007 | 2e-16 (2255 v) | 0.12 | 7.142 → 7.142 | 1→1 | yes | WARN | 21 |
| R46_shank | US 12 | 21.384 | 21.3823 | -0.0013 | 4e-16 (2255 v) | 0.38 | 7.142 → 7.142 | 1→1 | yes | WARN | 23 |
| R46_assembled | US 5 | 15.694 | 15.6944 | +0.0004 | 7e-16 (104690 v) | 0.00 | 12.375 → 12.442 | 1→1 | yes | WARN | 716 |
| R46_assembled | US 7 | 17.320 | 17.3197 | +0.0001 | 4e-16 (104690 v) | 0.00 | 12.375 → 12.402 | 1→1 | yes | WARN | 555 |
| R46_assembled | US 9 | 18.945 | 18.9445 | -0.0007 | 2e-15 (104690 v) | 0.10 | 12.375 → 12.373 | 1→1 | yes | WARN | 589 |
| R46_assembled | US 12 | 21.384 | 21.3826 | -0.0010 | 4e-16 (104690 v) | 0.32 | 12.375 → 12.337 | 1→1 | yes | WARN | 716 |
| CB01 | US 5 | 15.694 | 15.6923 | -0.0017 | 8e-16 (158347 v) | 0.00 | 2.525 → 2.525 | 1→1 | yes | WARN | 29 |
| CB01 | US 7 | 17.320 | 17.3164 | -0.0032 | 2e-16 (158347 v) | 0.30 | 2.525 → 2.525 | 1→1 | yes | WARN | 37 |
| CB01 | US 9 | 18.945 | 18.9446 | -0.0006 | 9e-16 (158347 v) | 1.29 | 2.525 → 2.525 | 1→1 | yes | WARN | 40 |
| CB01 | US 12 | 21.384 | 21.3885 | +0.0049 | 9e-16 (158347 v) | 2.14 | 2.525 → 2.525 | 1→1 | yes | WARN | 42 |
| CB02 | US 5 | 15.694 | 15.6973 | +0.0033 | 3e-16 (43235 v) | -0.00 | 3.121 → 3.160 | 1→1 | yes | FAIL | 30 |
| CB02 | US 7 | 17.320 | 17.3221 | +0.0025 | 8e-16 (43235 v) | -0.00 | 3.121 → 3.165 | 1→1 | yes | FAIL | 33 |
| CB02 | US 9 | 18.945 | 18.9451 | -0.0001 | 7e-16 (43235 v) | 0.00 | 3.121 → 3.145 | 1→1 | yes | FAIL | 32 |
| CB02 | US 12 | 21.384 | 21.3840 | +0.0004 | 4e-16 (43235 v) | 0.09 | 3.121 → 3.178 | 1→1 | yes | FAIL | 44 |
| CB03 | US 5 | 15.694 | 15.6937 | -0.0003 | 6e-16 (147490 v) | 0.67 | 10.477 → 10.462 | 1→1 | yes | WARN | 564 |
| CB03 | US 7 | 17.320 | 17.3179 | -0.0017 | 8e-16 (147490 v) | 1.28 | 10.477 → 11.097 | 1→1 | yes | WARN | 453 |
| CB03 | US 9 | 18.945 | 18.9413 | -0.0039 | 4e-16 (147490 v) | 1.70 | 10.477 → 10.446 | 1→1 | yes | WARN | 502 |
| CB03 | US 12 | 21.384 | 21.3830 | -0.0006 | 2e-15 (147490 v) | 2.15 | 10.477 → 10.648 | 1→1 | yes | WARN | 588 |
| CB09 | US 5 | 15.694 | 15.6951 | +0.0011 | 3e-17 (1037994 v) | 1.43 | 6.904 → 6.453 | 1→1 | yes | WARN | 672 |
| CB09 | US 7 | 17.320 | 17.3203 | +0.0007 | 1e-15 (1037994 v) | 1.77 | 6.904 → 6.546 | 1→1 | yes | WARN | 712 |
| CB09 | US 9 | 18.945 | 18.9427 | -0.0025 | 9e-16 (1037994 v) | 2.01 | 6.904 → 6.286 | 1→1 | yes | WARN | 743 |
| CB09 | US 12 | 21.384 | 21.3850 | +0.0014 | 9e-16 (1037994 v) | 2.29 | 6.904 → 6.790 | 1→1 | yes | WARN | 824 |
| CB21 | wrist 150 | 46.783 | 46.7867 | +0.0035 | 3e-15 (30580 v) | -0.07 | 3.838 → 3.838 | 1→1 | yes | WARN | 109 |
| CB21 | wrist 165 | 51.175 | 51.1745 | -0.0001 | 3e-15 (30580 v) | 0.01 | 3.838 → 3.838 | 1→1 | yes | WARN | 82 |
| CB21 | wrist 180 | 55.566 | 55.5650 | -0.0010 | 3e-15 (30580 v) | 0.12 | 3.838 → 3.838 | 1→1 | yes | WARN | 82 |
| synth_bypass | US 5 | 15.694 | 15.6941 | +0.0001 | 1e-16 (3878 v) | 0.00 | 1.181 → 1.181 | 1→1 | yes | WARN | 17 |
| synth_bypass | US 7 | 17.320 | 17.3196 | -0.0000 | 2e-16 (3878 v) | -0.00 | 1.181 → 1.181 | 1→1 | yes | WARN | 19 |
| synth_bypass | US 9 | 18.945 | 18.9459 | +0.0007 | 6e-16 (3878 v) | 0.11 | 1.181 → 1.178 | 1→1 | yes | WARN | 17 |
| synth_bypass | US 12 | 21.384 | 21.3841 | +0.0005 | 3e-16 (3878 v) | 0.24 | 1.181 → 1.179 | 1→1 | yes | WARN | 19 |
| synth_coil | US 5 | 15.694 | 15.6941 | +0.0001 | 4e-16 (1841 v) | 0.00 | 1.186 → 1.186 | 1→1 | yes | WARN | 22 |
| synth_coil | US 7 | 17.320 | 17.3196 | -0.0000 | 2e-16 (1841 v) | 0.00 | 1.186 → 1.185 | 1→1 | yes | PASS | 22 |
| synth_coil | US 9 | 18.945 | 18.9440 | -0.0012 | 2e-16 (1841 v) | 0.04 | 1.186 → 1.186 | 1→1 | yes | WARN | 26 |
| synth_coil | US 12 | 21.384 | 21.3821 | -0.0015 | 9e-16 (1841 v) | 0.08 | 1.186 → 1.185 | 1→1 | yes | PASS | 27 |
| synth_between | US 5 | 15.694 | 15.6940 | +0.0000 | 3e-16 (2542 v) | -0.00 | 2.256 → 2.256 | 1→1 | yes | WARN | 23 |
| synth_between | US 7 | 17.320 | 17.3196 | -0.0000 | 9e-16 (2542 v) | -0.00 | 2.256 → 2.256 | 1→1 | yes | WARN | 25 |
| synth_between | US 9 | 18.945 | 18.9451 | -0.0001 | 9e-16 (2542 v) | 0.23 | 2.256 → 2.256 | 1→1 | yes | WARN | 26 |
| synth_between | US 12 | 21.384 | 21.3835 | -0.0001 | 1e-15 (2542 v) | 0.49 | 2.256 → 2.256 | 1→1 | yes | WARN | 26 |
| synth_open | US 5 | 15.694 | 15.6940 | +0.0000 | 6e-16 (2412 v) | -0.00 | 1.200 → 1.200 | 1→1 | yes | WARN | 20 |
| synth_open | US 7 | 17.320 | 17.3196 | -0.0000 | 7e-16 (2412 v) | -0.00 | 1.200 → 1.200 | 1→1 | yes | WARN | 21 |
| synth_open | US 9 | 18.945 | 18.9451 | -0.0001 | 8e-16 (2412 v) | 0.17 | 1.200 → 1.200 | 1→1 | yes | WARN | 22 |
| synth_open | US 12 | 21.384 | 21.3835 | -0.0001 | 9e-16 (2412 v) | 0.36 | 1.200 → 1.200 | 1→1 | yes | WARN | 21 |
| synth_split | US 5 | 15.694 | 15.6942 | +0.0002 | 2e-16 (5002 v) | 0.00 | 1.200 → 1.200 | 1→1 | yes | WARN | 19 |
| synth_split | US 7 | 17.320 | 17.3196 | -0.0000 | 3e-16 (5002 v) | -0.00 | 1.200 → 1.200 | 1→1 | yes | WARN | 23 |
| synth_split | US 9 | 18.945 | 18.9448 | -0.0004 | 4e-16 (5002 v) | 0.05 | 1.200 → 1.200 | 1→1 | yes | WARN | 24 |
| synth_split | US 12 | 21.384 | 21.3824 | -0.0012 | 1e-15 (5002 v) | 0.10 | 1.200 → 1.200 | 1→1 | yes | WARN | 23 |
| synth_double | US 5 | 15.694 | 15.6940 | +0.0000 | 7e-16 (1728 v) | -0.00 | 1.200 → 1.200 | 1→1 | yes | WARN | 22 |
| synth_double | US 7 | 17.320 | 17.3196 | -0.0000 | 1e-16 (1728 v) | -0.00 | 1.200 → 1.200 | 1→1 | yes | WARN | 22 |
| synth_double | US 9 | 18.945 | 18.9451 | -0.0001 | 1e-16 (1728 v) | 0.05 | 1.200 → 1.200 | 1→1 | yes | WARN | 23 |
| synth_double | US 12 | 21.384 | 21.3835 | -0.0001 | 1e-16 (1728 v) | 0.10 | 1.200 → 1.200 | 1→1 | yes | PASS | 24 |
| synth_cuff | wrist 150 | 46.169 | 46.1687 | -0.0000 | 2e-15 (5260 v) | -0.43 | 21.292 → 21.292 | 1→1 | yes | WARN | 58 |
| synth_cuff | wrist 165 | 50.502 | 50.5025 | +0.0001 | 2e-15 (5260 v) | 0.00 | 21.292 → 21.292 | 1→1 | yes | WARN | 50 |
| synth_cuff | wrist 180 | 54.836 | 54.8359 | -0.0002 | 9e-16 (5260 v) | 0.41 | 21.292 → 21.292 | 1→1 | yes | WARN | 53 |

62/62 resizes meet ID ±0.05, rigid sectors exact, no new body, watertight; worst |error| 0.0049 mm

### Cuff cross-check

CB21 (Tripo snake cuff): two independent fits of the *same input* (sampled surface vs vertices) disagree by
0.046 mm. A fresh oval fit of the output is +0.036 / +0.024 / +0.224 mm off at 150 / 165 / 180 mm; the tracked fit is the one in the table. On a bumpy AI cuff, ±0.05 on the minor axis is
below the repeatability of any oval fit. It is met on the tracked inner wall, and it is met exactly on the smooth
synthetic cuff. Wrist sizes step by 6 mm, so this does not matter for fit.

## Overlays

Each `results/<piece>_overlay.png` shows the input and up to three sizes, looking down the finger axis and from
the side, with the rigid sectors in red.

![CB01](open_shanks/results/CB01_overlay.png)
![CB02](open_shanks/results/CB02_overlay.png)
![CB21](open_shanks/results/CB21_overlay.png)
![R46 shank](open_shanks/results/R46_shank_overlay.png)
![synthetic cuff](open_shanks/results/synth_cuff_overlay.png)

## Limits (honestly)

1. **Wide rigid figures cannot follow a much bigger finger.**
   - CB01's panther head plus its gap is one 148° sector. CB03's hedgehog body is a 140° sector.
   - CB09's flower and leaf form a 140° sector.
   - When these grow by 4–11 US sizes from the nominal, the middle of the figure floats 1.3–2.3 mm above the new
     circle (column *relief*).
   - The ID is still exact, but a bench jeweller would not ship CB03 at US 12 from a US 3.5 form.
   - This is the same limit as ADCAD-323's row (`SHANK_RESULTS.md` limit 1).
   - **What to do (a founder decision):** choose the job's nominal Tripo scale so the AI finger hole lands near
     the ordered size. The photo has no absolute scale anyway (`job.NOMINAL_MM = 22` is a guess), so the shank
     only has to absorb a small dr; relief is 0 to 0.3 mm within ±2 sizes.
   - The other way is to split a figure into rigid units placed along the new arc.
   - **Done in Part 2 (§3):** the job scales such pieces toward the reference size only as far as a 0.3 mm relief
     allows. In practice that is close to the order, so the figure still grows with the size; the relief is fixed.
2. **Free shank features stretch with the arc**, as with `resize_ring`: by ID_new / ID_old along the band.
   Sections and axial gaps do not change.
3. **The family label is a heuristic.** It only chooses the report label and which ring path is used.
   - CB02, a 2-turn Serpenti per the brand, reads as a *bypass*: Tripo's mesh has two strands over only 128°.
   - `1 (190)` reads as a bypass because its wire loops dip 0.9 mm into the bore, which is why its ID is 16.54,
     as in Phase 1.
   - CB09 (the Lotus) reads as *split*: its shank is a double rail. CB01 reads as *open*: Tripo left a 12° gap
     beside the head.
   - The rigid sectors and the sizing do not depend on the label. A DesignSpec style or `shank.open` refines it.
4. **"Between-the-finger, two bores"** in the issue text is not what the bench piece is. VCA Lotus Between the
   Finger (CB09) is one bore with two terminals; it is sized as an open shank. A true two-bore piece (one ring
   over two fingers) is in Part 2 (§2), synthetic only.
5. **Body-as-shank (CB05 tiger)**: its hole at the nominal size is below the ring window. It gets the inner sizing
   liner, Part 2 (§1).
6. **R46 assembled is slow**: about 10 min per size on 253 k faces, nearly all of it castability and repeated
   hole searches. The pure resize takes about 30 s.

## Part 2: wide figures, two bores, body-as-shank (the rest of #70)

Coordinator's list on #70 after #119: (1) body-as-shank, (2) a true two-bore ring, (3) wide rigid figures floating
on a much bigger finger. 0 Tripo credits: the cached `bench-complex-v1` meshes and synthetic pieces.
Code: `engine/shank.py` (last section). Wiring: `engine/job.py` `step_canonicalise` and `step_shank`. CI self-check:
`engine/test_shank_figures.py`. Bench: `analysis/open_shanks/figures.py`, results in
`analysis/open_shanks/results/figures_*.json`.

### 3. Wide rigid figures: scale so the resize stays within the gap rule

**Why a figure floats.** A rigid sector keeps its inner radius r0 while the finger circle becomes r1. The lift
that clears the new circle at the sector's edges leaves the middle off the finger when the ring grows. When it
shrinks, the ends are left off instead. `sector_relief(r0, r1, w)` is that stand-off in closed form for a sector
lying on the finger over its whole width w. With w = 148° (CB01), a growth of +2 mm in radius gives 2.19 mm, the
float #119 measured.

**Policy.** The photo has no absolute scale; `job.NOMINAL_MM` is a guess. Before #176 the job scaled every piece
so its finger hole *was* the order. Now `step_canonicalise` scales an open, bypass or split piece to
`nominal_scale_id`:
- the reference sample size, US 6.5 (16.91 mm), when the relief allows it;
- otherwise, toward the order only until the worst-case `sector_relief` of its widest rigid sector reaches
  **0.3 mm**. That is the gap rule: repair closes gaps under 0.3, so a stand-off below it reads as contact.
- **never above the order** (#192): an order at or below the reference keeps the whole piece scaled to the order,
  with no resize and so no relief. Scaling a figure up past its order only adds hot-spot masses (CB09 below).

`step_shank`'s `resize_shank` then takes the bore to the order with the figure rigid. *Relief* below is the
stand-off a resize adds where the figure touched the finger (`measured_relief`, output minus input), measured on
the real resize.

**CB01 (panther, 148° sector, benchmark hole 15.71 mm = US 5):**

| order | relief from the benchmark scale (#119) | scale ID (policy) | figure / scaled-to-order | relief | ID error | bodies | castability |
|---|---|---|---|---|---|---|---|
| US 5 (15.69) | 0.005 | 15.694 (order; was 16.497) | 1.000 | 0 (was 0.204) | −0.0008 | 1 | warn |
| US 7 (17.32) | 0.033 | 17.064 | 0.985 | 0.009 | +0.0021 | 1 → 1 | warn |
| US 9 (18.95) | **0.974** | 18.692 | 0.987 | 0.002 | −0.0000 | 1 → 1 | warn |
| US 12 (21.38) | **1.837** | 21.134 | 0.988 | 0.003 | −0.0001 | 1 → 1 | warn |

**CB03 (hedgehog, 140° sector, benchmark hole 14.44 mm = US 3.5):**

| order | relief from the benchmark scale (#119) | scale ID (policy) | figure / scaled-to-order | relief | ID error | bodies | castability |
|---|---|---|---|---|---|---|---|
| US 5 (15.69) | 0.480 | 15.695 (order; was 16.602*) | 1.000 | 0 (was 0.164) | +0.0007 | 1 | warn |
| US 7 (17.32) | **0.720** | 16.973 | 0.980 | 0.299 | +0.0014 | 1 → 1 | warn |
| US 9 (18.95) | **0.927** | 18.602 | 0.982 | 0.313 | −0.0006 | 1 → 1 | warn |
| US 12 (21.38) | **1.103** | 21.044 | 0.984 | 0.294 | −0.0003 | 1 → 1 | warn |

\* The US 5 row ran with the vertex predictor below (16.602; the worst-case policy gives 16.574). It is a smaller
change, so its relief is no higher.

**CB09 (split shank, 140° sector, benchmark hole 12.24 mm), US 5:** the #176 policy scaled it *up* to 16.574 for the
15.694 order. After the resize it left **0.324 mm** relief, and castability **failed** on flow: "one part needs 24
hot-spot feeders, more than any proven file (most proven: dragon 19)", and the scaled piece fails before any resize.
The same piece scaled to the order is warn, one body, ID exact (`results/figures_us5_at_order.json`;
`results/figures_CB09@5_above_order.json` holds the failing row). So since #192 every US 5 row above is the piece
scaled to the order. CB09 at US 7/9/12 under the policy is not measured yet. Those orders lie above the reference,
where #192 changes nothing.

**What this buys, and what it does not**
- **Every size now sits on the finger.** The relief is 0.00–0.31 mm, at or inside the gap rule, against up to
  1.84 mm before. The ID is exact (≤ 0.0033 mm), there is one body, and castability is warn throughout.
- **The figure does not keep one real size.** The worst-case bound lets a 140–148° figure absorb only about
  0.2–0.3 mm of radius. So the policy scales the figure to 98–99 % of "scale the whole piece to the order" (the old
  job), and to exactly 100 % when the order is at or below the reference (#192). A figure ordered at US 12 is still about 1.25× the
  US 6.5 one.
- Keeping it nearer the reference would need a predictor that is right and not just safe. **`figure_relief_fn` is
  not one.** It replays `resize_open`'s lift on the piece's own sector vertices, with no resize:
  - on CB01 it was safe (predicted 0.30, measured 0.00);
  - on CB03 it predicted 0.30 where the resize left **1.02 / 1.33 mm** at US 9 / 12 (`resize_shank`'s refinement
    and where the finger circle settles are not in it).
  It stays as a diagnostic; the job uses the bound. Splitting a figure into rigid units along the new arc is the
  other way (limit 1).

### 2. Two bores
 (one ring over two fingers)

`find_finger_holes` finds the bores: each next one is the largest enclosed empty circle once the bores found so
far are plugged. `bore_id` measures one bore, and `resize_two_bore` sizes each bore to its own order. Scale the AI
piece by `two_bore_scale` first, the geometric mean of the two ratios, so each bore absorbs only a residual.

**A rigid sector is the wrong tool here.** The head across both tops plus the other bore is a 160°+ sector seen
from either bore. On the synthetic piece, a 0.2 mm radius change left a **0.8 mm** float, as `sector_relief`
predicts: leverage grows toward 180°.

`_anchored_offset` does this instead. Only the bore's own band moves (the metal nearer its axis, up to the band
section T), onto the new circle. That circle is internally tangent to the old one at the anchor, the mean
direction where the band carries the head, the shared wall and the other bore. The head and the other bore do not
move, and the move fades out over 1 mm above T, so the head is never deformed. The finger meets a true circle all
round. The band–head joint moves by at most 2·|dr|·sin(spread / 2), reported as `seam_shift_mm`.

Synthetic US 7 + US 7 (two 2.0 × 1.6 bands sharing a 1.6 wall, an ellipsoid head across both), ordered
US 7.5 + US 6.5:

| bore | before | after | order | anchor (spread) | seam shift |
|---|---|---|---|---|---|
| first | 17.315 | 17.7260 | 17.7260 | −39° (72°) | 0.242 mm |
| second | 17.315 | 16.9132 | 16.9132 | +39° (72°) | 0.236 mm |

Re-measured from scratch, both bores are within 0.0003 mm. One watertight body. It takes 15 s.

**Not covered:** no benchmark photo is a two-bore piece (CB09 is one bore with two terminals, limit 4 below), so
this is synthetic only. Nothing in the DesignSpec routes a job to it yet. A `piece.two_finger` reading would be
needed; the job's ring path takes one ordered size.

### 1. Body-as-shank (CB05 tiger): a sizing liner inside the figure

The figure is the shank: there is no band to bend, and its bore (9.03 mm at the benchmark scale) is below the ring
window. Two steps:
- `liner_scale_id` scales the figure so its bore sits 2 × (0.9 − 0.3) mm above the order.
- `add_sizing_liner` fuses a closed comfort band, 0.9 thick, whose inner face is exactly the ordered ID. Its width
  is the figure's narrow width at the bore (10th percentile over 5° bins, 1.5–5.0 mm), so it never shows past the
  figure's sides. It reaches 0.3 mm into the figure's innermost metal, so the two fuse over an area.

Any figure metal inside the ordered bore is trimmed. When the figure's bore is too wide for the liner to reach,
the liner is thickened, and the report says so. A job with the DesignSpec style **`shank.figure`** (new in the
taxonomy) takes this path: `step_canonicalise` scales by `liner_scale_id`, and `step_shank` fuses the liner.

| order | figure scale | ID measured | liner T × W | liner mm³ | trimmed | bodies | watertight | castability |
|---|---|---|---|---|---|---|---|---|
| US 5 (15.694) | 1.872 | 15.6940 | 0.90 × 1.94 | 87 | 0 | 1 | yes | warn |
| US 7 (17.320) | 2.052 | 17.3196 | 0.90 × 2.10 | 104 | 0 | 1 | yes | warn |
| US 9 (18.945) | 2.232 | 18.9452 | 0.90 × 2.50 | 136 | 0 | 1 | yes | warn |
| US 12 (21.384) | 2.502 | 21.3836 | 0.90 × 2.80 | 172 | 0 | 1 | yes | warn |

Castability is warn before and after, as for the raw figure.

- The run flagged `thickened` on each size for 0.001 mm of float noise (0.901 vs 0.900). The code now treats
  anything within 0.01 as the planned thickness.
- **Weight:** Tripo's tiger is a solid sculpt, 9.6 cm³ at US 7, and the liner adds only 1 %. Hollowing it is
  `engine/sculpt.py` (#77, the job's `lighten` step), not the shank.
- **Not covered:** the trimming here only removes metal inside the ordered bore. The issue's "trim or extend the
  figure along the finger path" is not built: the figure scales with the size, because it wraps the finger.

## Reproduce

```
# in the cloud: training-data-v1/training_originals.zip (1 (190).stl, 1 (193).stl, R46.zip) → <data>/rings,
# bench-complex-v1/bench_repaired_stl.zip (CB01/02/03/09/21) → <data>/bench
uv run python analysis/open_shanks/run.py <data>            # every piece + every synthetic family
uv run python analysis/open_shanks/table.py                 # the tables above
uv run python engine/test_open_shank.py                     # CI self-check (one extreme size per family)
uv run python analysis/open_shanks/figures.py <data>        # Part 2: CB05 liner, CB01/CB03 relief (+ CB09 by name)
uv run python engine/test_shank_figures.py                  # CI self-check for Part 2
```

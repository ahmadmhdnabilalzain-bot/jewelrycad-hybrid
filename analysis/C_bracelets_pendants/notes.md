# Group C: bracelets GLBR-0013 / 0020 / 0031, pendant GPD-0006, key pendant 12#10010P

Scope: only the 5 listed originals plus their photos. Nothing under `blind_holdout/` was opened.
Scripts in this dir: `components.py` (shape-group census), `zoom.py` (per-shell colour renders),
`holes.py` (eye/jump-ring/bail IDs), `overlap.py` (pairwise overlap or gap between shells),
`union_volume.py` (manifold3d union, true volume and body count). Raw outputs: `*_out.txt`,
`<stem>.json` / `<stem>_views.png` from `tools/measure_stl.py`, and `z_*.png` zoom renders.

**Main finding.** None of the 5 files is the assembled customer piece. Each file holds only the
cast metal parts:
- No chain is modelled. Chain, clasps on chains and tube spacers are bought-in findings.
- No stones are modelled. Every "stone_like" flag from `measure_stl.py` in this group is a false
  positive: the convex metal primitives it caught are bars, hinge blocks, prongs and beads.
- Line bracelets come as an exploded production layout. Each link is placed once per copy in a
  grid with no instancing, ready for a casting tree, and the links are not interlocked.
- Parts are built from overlapping, un-booleaned primitives: gallery frames, prong cylinders,
  hinge blocks and bars, each its own closed shell.

## 1. Per-file table

All files are in mm as supplied (`scale_note` null). Volume is the **manifold union** of the
watertight shells. A plain sum of shells counts the overlaps twice, which overstates volume by
7–20 %. 18k yellow is taken as 15.5 g/cm³.

| file | category | tris | shells (metal / stone-flag) | stones modelled | whole watertight | union vol mm³ | 18k g | bodies after union | overall extents mm | key dims |
|---|---|---|---|---|---|---|---|---|---|---|
| GLBR-0013 | mixed-shape tennis / bar-link line bracelet, box clasp | 333,202 | 407 (232 / 175 false flags) | no | **no**: 135 open shells | 661.3 (272 closed shells only) | 10.25 | 28 (25 links + 3 clasp parts) | 104.7 × 31.3 × 5.1 (layout) | 25 links: settings 5.23×3.21, 4.70×3.20, 3.70×3.70, 3.70×2.70; link bar 8.13 (×20) or 7.77 (×5) long, 0.70×0.65 section |
| GLBR-0020 | station bracelet (stone bar on a double chain) | 43,330 | 5 / 0 | no | yes | 228.9 | 3.55 | 5 | 60.2 × 9.5 × 4.1 (layout) | 5 segments of 3 settings: 14.04 / 14.21 / 13.98 / 14.19 / 12.39 long × 4.1–4.47 wide × 4.15 tall; 15 settings, 48 prongs Ø0.60 |
| GLBR-0031 | princess-cut tennis (box links), box clasp with safety | 87,764 | 287 (214 / 73 false flags) | no | no (but all 287 shells are closed) | 1990.8 | 30.86 | 33 (28 links + 5 clasp parts) | 76.5 × 63.2 × 8.4 (layout) | link 5.21 (along chain) × 6.06 (across, prong-to-prong) × 6.17 tall; pin bar 6.93 × 1.00 × 0.80 |
| GPD-0006 | 4-prong princess solitaire pendant head + rabbit-ear bail | 15,972 | 9 / 1 false flag | no | yes | 73.8 | 1.14 | 1 | 6.95 × 10.96 × 6.47 | prongs Ø0.97–1.08 × 5.57; galleries 5.66 sq (1.2 thick) and 5.41 sq (1.0 thick); bail strip 0.95 thick, 2.72 wide |
| 12#10010P | openwork key pendant, 1 bezel stone | 67,594 | 42 / 6 false flags | no | yes | 101.4 | 1.57 | 2 (key + loose jump ring) | 9.12 × 27.49 × 4.08 | head Ø9.12 two-layer openwork; shaft Ø1.93; bezel OD 1.88 with 0.75 hole; bail jump rings OD 2.20 / ID 1.00 / 0.70 thick |

Wall thickness (inward-ray p5 / p50 on the largest shell): 0013 0.37 / 0.97; 0020 0.50 / 0.80;
0031 0.88 / 1.41; GPD 0.39 / 0.90; 12# 0.47 / 1.01 (its p1 is 0.04, which is gap-induced; see §4).

## 2. Per-file construction observations

### GLBR-0031: princess tennis bracelet (photo: about 31 princess stones, box clasp, figure-8 safety)
- **28 identical links**, laid out as a 3-column grid (pitch 14.04 × 6.35 mm). There is no
  instancing; each copy is its own mesh. Each link has 11 overlapping shells:
  - top gallery frame 5.11 × 5.89 × 1.30, opening 3.32 × 3.58;
  - bottom frame 4.80 × 5.54 × 1.00, opening 3.12 × 3.60, sitting 2.5 mm below the top frame;
  - 4 corner claw prongs, 1.24 × 1.15 section × 6.17 tall, slightly leaning;
  - a solid hinge block 0.96 × 2.13 × 2.03 on one side;
  - an **eye block** of the same size on the other side, hole **1.00 × 0.80**;
  - a **pin/tab bar 6.93 × 1.00 × 0.80** that grows out of the solid block along the chain axis,
    at the eye's height (z −1.62 against the eye centre at −1.69).
- Hinge principle: link i's tab threads through link i+1's eye. The eye hole equals the bar
  section exactly (line-to-line, zero clearance), so fit is made at the bench by reaming or
  polishing after casting. The tab is left long (6.93) and trimmed or bent after assembly.
- The stone is not modelled. The seat is defined by the top frame plus 4 prongs, about 5.0 mm
  princess (frame 5.11 × 5.89; inner prong spacing 3.76 across the flats).
- Clasp, 5 parts:
  - double box 11.39 × 6.38 × 4.19, walls 0.80, carrying 2 stone frames and 8 prongs 4.04 tall;
  - single box end 5.16 × 6.38 × 4.16 with one frame and 4 prongs;
  - spring tongue 12.40 × 6.03 × 1.56;
  - safety lever 9.0 × 2.83 × 2.31;
  - safety eyes 2.83 × 1.92 × 2.26 with hole 0.85 × 0.72.
  The clasp parts are also stations, so the stone row is continuous through the clasp.
- Length: 31 stations (28 links, 1 single box, 2 in the double box) at a pitch of about 5.3 mm
  give **≈165 mm (6.5″)**. That pitch is inferred (link 5.21 plus a small gap) and was not
  measured on an assembly.

### GLBR-0013: mixed-fancy-shape bar-link bracelet (photo: 25 settings joined by flat bars, box clasp)
- **25 links in 5 shape families × 5 copies**, in a grid layout. Settings:
  - pear 5.23 × 3.21, with two frames 0.80 thick, 1.75 apart;
  - oval/marquise 4.70 × 3.20, ×10;
  - round/princess/heart 3.70 × 3.70, ×15;
  - emerald 3.70 × 2.70.
  Frame openings are 3.31 × 1.61, 3.10 × 1.60, 2.10 × 2.10 and 2.10 × 1.10.
- Prongs are round wires: Ø0.70 × 4.27 (20), Ø0.60 × 4.20 (20), Ø0.60 × 4.05 (20),
  Ø0.70 × 4.12 (20), Ø0.85 × 4.23 (20, clasp/heart), Ø0.70 × 2.44 (5, short tip prongs).
- Each link has a hinge block 2.60 tall × 2.30 wide × 1.1–1.3 thick, in two variants:
  - solid: the root of the bar;
  - eye: hole **0.65 × 0.70**.
  The connecting bar is **0.70 × 0.65 × 8.13** (7.77 on the emerald family) and is again
  line-to-line with the eye. Two short 2.8 × 0.70 × 0.65 struts stiffen the bar root.
- The bar is a visible design element in the photo: a flat bar between settings with a ball
  where it enters the next eye. It is **not** scaled per link; every family uses the same
  8.13 bar.
- Clasp:
  - box 6.95 × 3.96 × 2.94 with tongue slot 1.33 × 2.60;
  - tongue 7.78 × 3.74 × 1.10;
  - latch lever 5.58 × 2.00 × 1.63;
  - two latch eyes 1.60 × 1.38, hole 0.60 × 0.52;
  - decorative flower push-button 2.28 × 0.98 × 2.02, 13.3k faces (the densest part in the file).
- Length estimate: 25 × (setting about 4.3 + exposed bar 2–3) + clasp 7 gives
  **≈165–190 mm**. Confidence is low because the exposed bar length is not modelled.

### GLBR-0020: station bracelet (photo: 15 mixed fancy stones in one row, double cable chain, 4 tube spacers, lobster clasp)
- The STL is **only the stone bar**: 5 segment bodies of 3 settings each, each segment one
  connected watertight body of genus 15–16. Settings within a segment are fused by short wire
  bridges.
- Segments 1–4 end in a ring, OD about 2.4, **ID 1.00**, wire about 0.7. The other end has a
  small loop, hole 1.47 × 1.81. Segment 5 (12.39 long) has no ring; it is the terminal one.
  Neighbouring segments are joined by ring and loop, or by jump ring or solder; they are not
  interlocked in the file, but laid out in 2 staggered rows.
- Settings are open baskets: two wire frames (holes 1.47–2.19), with total height 4.15. There
  are 48 prongs for 15 stones (3–4 each), Ø0.60 with a Ø0.67 bead tip.
- Assembled bar length is ≈ Σ segment lengths (68.8) minus ring overlaps, so **≈60 mm**, which
  matches the 60.2 layout extent.
- **Chain, tube spacers and lobster clasp are absent.** Bracelet length is set entirely by the
  bought chain. The cast part is a fixed ~60 mm and does not change with wrist size.

### GPD-0006: princess solitaire pendant head (photo: 4-prong princess on a V/"rabbit-ear" bail, cable chain)
- The parts:
  - 4 claw prongs, eq. Ø0.97 at the base to Ø1.08 at the top, 5.57 tall, curved inward, with
    the top at z +1.77;
  - an upper gallery ring 5.66 sq outer / 3.23 inner, 1.2 thick, at z −1.8…−0.6;
  - a lower gallery ring 5.41 / 3.38, 1.0 thick, at z −3.8…−2.8, with a 1.0 mm vertical gap
    between the rings;
  - prongs rise 2.37 above the upper gallery for the crown and the claw tip.
  The stone is not modelled; the seat implies a princess of about 5.0–5.5 mm.
- Bail: two mirrored ears, each 2.72 wide, strip **≈0.95 thick**, loop void **≈2.8 × 3.6**.
  They are joined to the gallery back by a 1.95 × 1.03 × 1.22 connector block. All 9 shells
  overlap (0.10–0.98 mm³ each) and union to **1 body**.
- No chain and no jump ring. The chain threads straight through the rabbit-ear bail.

### 12#10010P: openwork key pendant (photo: key on cable chain, one round stone in a white bezel)
- Head Ø9.12 is built from:
  - a top openwork plate 1.02 thick (ring ID 8.65);
  - a bottom plate 0.80 thick (ID 7.92);
  - a rim 8.87 × 1.36 (ID 7.27);
  - a star rosette 5.02 × 1.17 (ID 3.78);
  - 8 petal struts 0.50 × 1.18 × 0.70;
  - 8 Ø0.5 beads;
  - 8 spacer blocks 1.37 × 0.82 × 1.28 between the plates (these are the 6 "stone" false flags);
  - a centre bezel OD 1.88 / hole 0.75, about 1.05 tall, for a ≈1.5 mm round stone that is
    **not modelled**.
- Shaft Ø1.93, 6.68 long, with turned collars Ø2.2. The bit is 4.23 × 4.08 × 1.01 with
  small piercings (0.60 × 0.29).
- Bail: a flat soldered ring on top of the head (OD 2.20, ID 1.00, 0.70 thick), plus a
  **separate vertical jump ring** of the same size interlocked with it. The clearance between
  the two rings is only **0.038 mm**, so they would fuse if cast in place. The chain passes
  through the vertical ring.
- Assembly gaps: many primitives sit 0.05–0.29 mm apart instead of overlapping. Petal-to-petal
  is 0.119, spacer-to-rim 0.217 and plate-to-rim 0.049. They union to one body only through
  other contacts.

## 3. CONVENTIONS (engine rules)

| # | rule | value / range | evidence | confidence |
|---|---|---|---|---|
| C1 | **Never model the chain** for pendants or station bracelets. Output only the cast head or station bar plus a bail or attachment ring. Chain length is metadata for the purchased chain, not geometry. | — | 0020, GPD-0006 and 12#10010P all omit chain, spacers and lobster though the photos show them | high |
| C2 | **Chain/bracelet length parametrises by REPEATING identical links, never by scaling.** Link geometry is fixed by stone size. N_links = round((L_target − clasp_len) / pitch). | 0031: pitch ≈5.3, 28 links + clasp stations, ≈165 mm; 0013: 25 links | identical link copies; settings unchanged across copies | high (repeat); medium (pitch values) |
| C3 | For **station bracelets** the cast bar is fixed length (about 60 mm for 15 stones). Wrist size changes only the bought chain on each side. | 60 mm bar, 5 segments × 3 stones, segment 12.4–14.2 | 0020 | high |
| C4 | Line bracelets are delivered as **separate per-link bodies** (exploded grid, about 1–8 mm spacing) for casting, with no interlocks in the file. Option: emit an assembled preview plus a production plate. | 0031: 33 bodies; 0013: 28 bodies | grid layouts | high |
| C5 | **Hinge = eye block + tab bar.** The eye's hole equals the bar section (line-to-line). Bar section is 1.00 × 0.80 (heavy, 5 mm stones) or 0.70 × 0.65 (light, 3–5 mm stones). Bar length is about 1.3–1.9× link length (6.93 / 8.13), trimmed at the bench. Eye block 2.0–2.6 tall × 2.1–2.3 wide × 0.96–1.3 thick. | see left | 0031, 0013 | high (geometry); low (bar length rule) |
| C6 | If the engine casts links **pre-assembled**, add clearance of at least 0.10–0.15 per side to the eye (designers rely on bench reaming instead) and at least 0.3 mm for loose interlocking rings. | ≥0.3 mm interlock gap | 12#10010P 0.038 mm would fuse | medium (industry rule; the data shows the violation) |
| C7 | **Prongs:** round wires Ø0.60 (stones ≤3 mm), Ø0.70 (3–5 mm), Ø0.85–1.08 (≥5 mm princess or clasp). Claw prongs on large princess are 1.24 × 1.15. Height 4.0–6.2 incl. under-gallery. Tips rise about 2.4 above the top gallery (GPD). Bead tip about 1.1× wire. | | 0013, 0020, 0031, GPD | high |
| C8 | **Basket galleries:** 2 frames (top and bottom), frame wire 0.8–1.3 thick, 0.8–1.2 wide (rim width = (outer − inner)/2 ≈ 0.8–1.2). Vertical spacing 1.0–2.5. The frame opening leaves the pavilion open (light hole). | | all | high |
| C9 | **Bail / attachment rings:** jump ring OD 2.2–2.4, ID 1.0, wire 0.6–0.7. Rabbit-ear V bail strip 0.95 thick, 2.7 wide, void ≈2.8 × 3.6. Bail fused to the head via a connector block ≥1.0 × 1.0. | | 12#, 0020, GPD | high |
| C10 | **Stones are never in the STL**, so the engine outputs metal only. Seats are implied by frame and prongs. Bezel for a ≈1.5 mm stone: OD 1.88, light hole 0.75, height 1.05. | | all 5 | high |
| C11 | **Box clasp on line bracelets is itself stone-set** (stations continue through it): box walls 0.80, tongue 1.1–1.56 thick, safety lever plus eye holes 0.5–0.85. 0031 sizes: double box 11.4 × 6.4 × 4.2, tongue 12.4 × 6.0. 0013 sizes: box 6.95 × 3.96 × 2.94, tongue 7.8 × 3.7. Scale the clasp by link width, not by bracelet length. | | 0013, 0031 | high |
| C12 | **Minimum metal:** most features ≥0.6 mm (prong wire 0.6, bar 0.65, frame 0.8). Measured p5 wall is 0.37–0.5 on light pieces, so the engine floor should be 0.6 (0.5 absolute at prong tips). | | wall stats | medium |
| C13 | Metal weight scale: light line bracelet about 10 g 18k (≈660 mm³); heavy 5 mm princess tennis about 31 g (≈1990 mm³); station bar 3.6 g; solitaire head 1.1 g; key pendant 1.6 g. Use these as sanity bounds. | | union volumes | high |

## 4. Mesh quality and castability issues (for the repair step)

1. **Overlapping un-booleaned primitives everywhere.** Pairwise overlap is 0.03–1.5 mm³, and
   the sum of shells overstates volume by 7–20 % (0031: 2374 vs 1991 mm³). Repair must do a
   manifold union per body before volume, weight or thickness checks.
2. **GLBR-0013 has 135 open shells.** 120 are stray 1–2-triangle fragments of 0.4–0.8 mm (delete
   anything with fewer than 4 faces or zero volume). 10 eye blocks and 5 emerald frames are
   non-watertight and need hole-filling before union. Without the fix those 15 parts drop out
   of the volume.
3. **Near-miss gaps of 0.04–0.29 mm** between primitives (12#10010P: petals 0.119, spacers
   0.217, plate/rim 0.049). These make hairline slots that become investment fins or weak cold
   joints. Rule: close any gap < 0.3 mm (offset or union with a 0.15 mm dilation) or open it
   to ≥ 0.3 mm.
4. **Interlocked ring with 0.038 mm clearance** (12#10010P bail) fuses if cast in place. Either
   cast separately (the designer's intent) or enforce ≥ 0.3 mm.
5. **Line-to-line pin/eye fits** (0013, 0031) are fine for separate casting plus bench assembly,
   but a pre-assembled print needs added clearance (C6).
6. **Very dense decorative parts:** the 0013 clasp button has 13.3k faces for a 2 mm part, and
   the 12# rosette has 11.7k faces. These are safe to decimate (fast-simplification), but only
   to a tolerance under 0.02 mm.
7. `measure_stl.py` stone detector **false positives**: convex metal bars, hinge blocks, prongs,
   beads and spacer blocks are flagged as stones (175 / 73 / 6 / 1 here). The flag should also
   need a faceted gem signature, such as a girdle plane and a crown/pavilion with few large
   faces, and should exclude parts that overlap or attach to metal. Its reported weights
   (sum of "metal" shells, excluding the false stones) are wrong. Use `union_volume.py`
   numbers instead.

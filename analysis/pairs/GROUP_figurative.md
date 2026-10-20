# Figurative group: photo → STL playbook (6 decoded pairs)

Pairs: `panther` (03.stl / 1.jpg), `dragon` (dragon.stl / 1 (1).jpg), `scrollband` (drnGNf / Dn2A.png),
`pavedome` (a1 / 2023-11-17 screenshot), `sunflower` (1.stl / f1.jpg), `mermaid` (goddess-of-the-sea / 03c2b934.png).
Per-pair files: `<id>.json` and `<id>.md`. Scripts and images: `scripts_figurative/` (`out/*_views|_unwrap|_sections|_pave_rays.png`).
Method:
- One STL at a time.
- The ring frame is set by three things: the finger axis is the smallest extent; the head is the widest-and-tallest 90° window; the ID is the largest empty circle in the axial projection.
- Unwrapped outer and inner radius maps.
- Axial and radial sections.
- Chunked z-buffer height maps for the pavé hole census.

## 1. Cross-pair numbers (mm; ratios to ID)

| | panther | dragon | scrollband | pavedome | sunflower | mermaid |
|---|---|---|---|---|---|---|
| ID (US) | 18.97 (9.0) | 17.32 (7.0) | 18.94 (9.0) | 16.56 (6.1) | 18.93 (9.0) | 16.56 (6.1) |
| bottom shank w × t | 4.2 × 1.7 | 4.0 × 2.44 | 9.0 × 1.0–1.4 | 3.2 × 1.8 | 3.05 × 1.06 | 4.0 × 1.6 |
| bottom width / ID | 0.22 | 0.23 | 0.475 | 0.19 | 0.16 | 0.24 |
| head width / ID | 0.69 | 1.09 | 0.475 | 0.31 | 0.81 | 0.71 |
| head top above ID top / ID | 0.40 | 0.25 | 0.09 | 0.38 | 0.41 | 0.72 (claws) |
| ornament arc span | 155° figure | ±90° flare | 360° | 207° tiles | ±60° head | ±60° head + tail |
| weight strategy | open back channel under a solid figure | none (solid, about 22 g) | none (wall 1.0) | hollow tile boxes on a 0.6 liner | open wire cage | sizing segment + rails + open back |
| relief / skin | full-round figure | sigil 0.45, scale skin 0.3 (0.37 proud) | relief 0.4–0.65 on a 1.0 field | pavé skin 0.6 | wire 0.25–0.6, granule 0.6 | pavé skin 0.9 |
| stones (not modelled) | 5 × Ø1.8 row | none | 3 × Ø2.0 at 120° | ~60 × Ø0.9 | none | 1 × Ø10 + ~100 pavé Ø1.0–1.5 |

## 2. Where the line falls: sculpted vs engineered

The STL itself shows where the line is: **the designers kept sculpted parts as separate shells**.
- Panther: sculpt shell + shank shell with a shared seam.
- Dragon: core + open scale skin + 10 mirrored wing shells.
- Panther prongs: separate beads.

Read the split this way.

| Layer | Who makes it | Examples | Engine module |
|---|---|---|---|
| **A. Size circle and bore** | engineered | ID from the ring size; bore a true cylinder (or comfort dome 0.5 on wide bands) | `shank` |
| **B. Shank sweep** | engineered | width taper from 0.16–0.24 × ID at the bottom to the head width over ±90–130°; D/oval section 1.0–2.4 thick | `shank` |
| **C. Head envelope** | engineered from photo ratios | head width 0.3–1.1 × ID, height 0.25–0.41 × ID (0.7 with a big stone), arc span 120–210° | `layout` |
| **D. Free-form figure** | **sculpted** (AI image-to-3D) | panther body, mermaid torso/hair, dragon wing (once, then mirrored), dragon head mass | `figure` |
| **E. Surface ornament** | drawn/procedural, **not** free sculpt | sigil (2D extrude 0.45), scroll panels (2D curves embossed 0.4–0.65, mirrored, arrayed ×3), scale skin (tiled texture 2–3 mm pitch), sunflower (polar arrays 12/24 + granule fill), pavé tiles (array of 12) | `ornament` |
| **F. Stone layer** | engineered, catalogue-driven | seats, prongs/claws/beads, through-holes 0.4–0.55 × stone, pitch = stone + 0.05–0.15 | `settings` |
| **G. Weight / castability** | engineered | open back channel, hollow tiles on a liner, rails + sizing segment, wire gauges | `hollow` |
| **H. Merge and clean** | engineered | union the shells, stitch seams, drop debris, trim skin out of the finger zone | `repair` |

**Only layer D is the job for AI image-to-3D.** In 3 of the 6 pairs (scrollband, pavedome, sunflower) there is **no free sculpt at all**: the photo is decoded into counts, ratios and one or two drawn motifs that are arrayed and mirrored. Running image-to-3D on those would be worse than a parametric generator, because the result would not have exact wire gauges, seat holes or a clean bore.

Decision rule for the engine:
- If the photo shows an animal or human figure → layer D (AI image-to-3D) for that figure only.
- Then clip the figure to the head envelope (C), fit its underside to the shank (B), and run E–H deterministically.
- Repeated motifs (petals, scales, tiles, pavé, scroll panels) → never sculpt. Detect the motif and its count, then array it.

## 3. Photo → mm (scale recovery)

No photo has a ruler. Designers anchor on two things.
1. **The ring size → ID.** All figurative dimensions scale with the ID (table above).
2. **A catalogue stone, if one is present.** Stone sizes are discrete (melee 0.9/1.0/1.3/1.8/2.0; centre 10 mm round). Counting stones across a band gives the band width: n × (stone + 0.05–0.15).
   - panther: 5 × 1.9 = 9.3 = the shank width at that point
   - pavedome: 4–5 rows × 0.9 ≈ the tile length
   - mermaid: stone ≈ 0.6 × ID
3. **No stones (dragon, sunflower) → texture pitch.** Scale 2–3 mm, granule 0.6, wire 0.4. Count the elements in the photo.
4. Then measure ratios in the photo (head width / hole Ø, head height / hole Ø). Allow ±15 % for 3/4 foreshortening, and check against the ranges in §1.

## 4. Generalisable rules (numbers)

1. Bottom shank width = 0.16–0.24 × ID (wide bands 0.45–0.5); thickness 1.0–1.8 (signet 2.4).
2. Head height above the ID top = 0.38–0.41 × ID for domes and figures, 0.25 for a signet, about 0.7 for a 10 mm centre stone in claws.
3. Head width: figure ≈ 0.7 × ID; signet face ≈ 1.0 × ID; flower head ≈ 0.8 × ID.
4. Relief: graphic sigil 0.4–0.5; applied scrolls 0.4–0.65 (≈ 0.5 × wall); scale skin 0.3 thick, 0.35–0.4 proud; rim lips 0.4–0.5.
5. Weight: never a sealed hollow. The options are:
   - an open back channel 1.5–2.0 deep with 1.0–1.6 rails (panther)
   - hollow 0.6 boxes on a 0.6 liner vented by slits and seat holes (pavedome)
   - an openwork cage on 0.6–0.7 rails (sunflower)
   - a solid bottom sizing segment of about 100° plus rails (mermaid)

   Plain or ornamental bands with a wall ≤ 1.4 stay solid.
6. Stones: through-hole 0.4–0.55 × stone; 4-prong seat with prongs at stone/2 + 0.3; shared prong beads Ø1.3 in a row; Y-claws for big stones; pavé skin 0.6 (tiles) to 0.9 (figure).
7. Ornament symmetry:
   - repeated panels are mirror-symmetric (scroll panels, petals, wings)
   - polar arrays use 2:1 fold doubling (12 → 24)
   - accent seats are in a polar array (3 at 120°)
8. Designers model at the customer's size (3 pieces at US 9, 1 at US 7, 2 at US 6). There is no single default; the engine must take the size as input.

## 5. Corrections to existing notes/conventions (verified here)

| Claim (where) | Finding | Evidence |
|---|---|---|
| Panther "solid cast, not hollowed" (E notes; CONVENTIONS §1 row 6) | **Open back channel** over about 205°, 1.5–2.0 deep (5.1 under the haunch), rails 1.0–1.6; the figure above is solid. It has no *sealed* voids, which is what the E notes tested. | `out/panther_unwrap.png`, `panther_sections.png`, `panther_backscoop.json` |
| Dragon left solid | Confirmed: no back scoop once the bore centre is correct. **But** the scale skin skirts hang 1.4 mm inside the finger cylinder at the face edges, so the full-width inscribed ID reads 15.59 instead of 17.32. CONVENTIONS §2 "inscribed over full width" needs an exception: ignore open skin shells, or use the central shank width. | `dragon_probe.json` (mode core), `dragon_sections.png` |
| Sunflower ID 20.76 (E notes) | **18.93** (US 9.0): the edge rails define it | `sunflower_probe.json` |
| Mermaid ID 20.4 / US 10.8 (E notes) | **16.56** (US 6.1): set by a solid bottom sizing segment; the sides are recessed on rails | `mermaid_unwrap.png`, `mermaid_sections.png` |
| Scroll band ID 18.38 (E notes) | 18.94 (US 9.0) | `scrollband_probe.json` |
| "Flat inside is the norm" (CONVENTIONS §2) | The 9 mm scroll band has a **0.5 comfort crown** (R ≈ 20). Flat may hold for narrow classic bands only. | `scroll_detail.json` |
| Pavé hole 0.4–0.7 × stone (CONVENTIONS §3) | Consistent: pavedome hole Ø0.40 at pitch 0.85 (≈ 0.45×); mermaid 0.53 at 1.15 (≈ 0.46×); scrollband 0.8 for Ø2.0 (0.4×) | `*_pave_rays.json`, `scroll_detail.json` |
| Sunflower lightweight by lace; pavedome open-backed tiles; mermaid open-backed head; dragon scale skin unioned = no | Confirmed. The pavedome tiles are, more precisely, **boxes on a 0.6 liner** (not open toward the finger). | sections |

## 6. Engine pipeline implied by the six pairs

1. **Classify the photo**: figure / signet / ornamental band / pavé segments / filigree / centre stone. Several can apply.
2. **Read the counts** from the photo: stones, tiles, petals, panels, claws. Read the ratios: head width / hole, head height / hole, arc span.
3. **Fix the scale** from the ring size (ID), cross-checked by catalogue stone sizes and texture pitch.
4. Build the **engineered skeleton** (A–C): bore, shank sweep with taper law, head envelope.
5. **Figure only** (D): AI image-to-3D. Clip it to the envelope, conform its underside to the shank, and mirror it if it is bilateral.
6. **Ornament generators** (E): extrude/emboss 2D motifs, polar or linear arrays, texture skins, granule fills.
7. **Stone layer** (F) from catalogue sizes.
8. **Weight pass** (G) by piece type (rule 5), then **repair** (H): union shells, trim the finger zone, wall ≥ 0.4 (lace) or ≥ 0.8 (structure).

## 7. Confidence

- **High:** IDs, shank and head ratios, construction types (sections + inner maps).
- **Medium:** stone sizes inferred from prong/claw/hole geometry; fold counts by FFT; face dimensions of the tilted dragon face.
- **Low:** pavé stone counts (height-map census sees only outward-facing seats).
- Sunflower gauges come from a mesh decimated to 0.7M faces.
- All conclusions rest on n = 6. The "only figures need AI" line is the clearest pattern, but it needs more pairs to confirm.

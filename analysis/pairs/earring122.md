# earring122: drop earring: two interlocked filigree tube hoops on a French hook with a flower bead

STL `extracted/turkish-earring-exclusive-for-the-first-time20240408-147488-8gx3al/alareefi3d/turkish-earring-exclusive-for-the-first-time/122.stl` · photo `originals/122-3.jpg` · units mm

## 1. Photo
- Viewpoint: studio render of the pair, both 3/4, the left one tilted to show the depth
- Visible: French ear hook; white flower bead under the hook; small jump ring; small upper hoop interlocked through a large lower hoop; hoops are lattice (diamond mesh) tubes with white spiral stripes (two-tone)
- Occluded / ambiguous: the tube cross-section and whether it is hollow or open; how the small hoop attaches to the jump ring; the stripe construction (geometry or plating)

## 2. Scale anchoring
- Anchors: ear hook (standard French hook about 18-20 mm tall, 0.7-0.8 wire); big-to-small hoop ratio
- STL proportions: big_hoop_od 20.67; big_band 2.99 tall x about 2.1 radial; small_hoop_od 13.2; big_over_small 1.57; eye OD 3.1, ID 1.6, wire 0.8; drop_len_without_hook 31.2
- Photo, right earring: big hoop about 280 px wide, hook about 210 px tall, so the hoop is about 1.3 x the hook, about 20 mm (STL 20.67). The small hoop follows from the 1.57 ratio. Hoop sizes are catalogue values (20 / 13); the designer picks the big hoop from the drop length, and the band depth (3.0) from the visible tube thickness, about 1/7 of the hoop diameter.

## 3. Visible features
| photo | STL construction | key mm | n |
|---|---|---|---|
| large lattice hoop | closed shell genus 350: a ring band OD 20.67, 2.99 tall, rounded rails dia about 0.5 at the edges and an outer rail 0.79 eq.; diamond-mesh wires 0.26-0.6 between them | od 20.67; band 2.99; wire_p50 0.48 | 1 |
| small lattice hoop | same construction, OD 13.2, tilted about 60 deg to the big hoop and passing through it | od 13.2 | 1 |
| spiral white stripes | diagonal ribbons inside the lattice band (seen as diagonal lines in the front view); colour is plating |  | 2 |
| jump ring / loop at the top of the small hoop | eye ring OD 3.1, ID 1.6, wire 0.8, at the top of the small hoop, axis along X | eye_id 1.6 | 1 |

## 4. Hidden construction
- **hoop interlock cast in place** (min_gap 0.62): The two hoops are separate shells, already interlocked, with >= 0.6 clearance (enough for >= 0.3 casting), so they are printed and cast as one tree.
- **open lattice band, no sealed hollow** (wire_p10 0.26; wire_p50 0.48; rails about 0.5): Light weight by mesh; needs a thicken check (44 % < 0.4).
- **designer supported file** (sprue_button dia 3.0 -> 2.2, 2.8 tall; feeders 8; print_pins 71): See notes E; the supports are separate shells.

## 5. Photo vs STL
- ear hook, flower bead and jump ring absent (bought findings)
- one earring only; the pair is mirrored / duplicated at order
- hoops modelled interlocked at a fixed angle rather than hanging

## 6. Recipe
- 1. Pick the big hoop OD from the drop (20 mm) and the small hoop = big / 1.57.
- 2. Hoop body = sweep a rounded 3.0 x 2.1 band profile around the circle; fill it with diamond-mesh wire 0.3-0.5 between edge rails of about 0.5.
- 3. Add spiral ribbons (about 0.5) running diagonally across the band (for two-tone).
- 4. Interlock: rotate the small hoop about 60-90 deg and pass it through the big one with >= 0.3 gap (designer 0.6).
- 5. Add a top eye (OD 3.1, ID 1.6, wire 0.8) on the small hoop for the findings.
- 6. Do not model the hook, bead or jump ring.
- FIXED: no size parameter beyond the hoop diameters.

## 7. Generalisable rules
- earring STL = cast drop only; findings are bought
- eye for findings: ID 1.6 >= jump ring wire + 0.8
- interlocked parts cast together need >= 0.3 (designer used 0.6)
- lattice band depth about 0.15 x hoop OD

## 8. Confidence
- dimensions: H
- stripe_construction: L
- hoop_ratio: H

Conventions checked: bought findings omitted confirmed; interlock >= 0.3 satisfied here (0.62)

Metal: volume_mm3 108.03; g_18k 1.67

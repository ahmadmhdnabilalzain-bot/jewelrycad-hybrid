1. Object: ring, 12th-13th century, gold, cast and chased; Met 450957 (acc. 48.154.10), Open Access. Credit: "Gift of Alastair Bradley Martin, 1948".
2. Counted: hexagonal table, 6 corner knobs, 2 side buds, 4 scroll fields; lace of 2 crossing ribbons, 2 pointed ovals with crosses, 2 loops, 2 curls; each shoulder 1 capped human head, 2 wings, 2 serpents, 1 chased shield. No stones.
3. Hidden sides (decided): second shoulder equals the photographed one, lower hoop chasing mirrored, inside of band and underside of table plain.
4. Casting: round finger hole 21.6 mm (US 12 1/4; the original hoop is D-shaped) with a hidden liner behind each head to carry the hoop round; band 2.75 mm at the bottom; chasing 0.2-0.55 wide.
5. Size: built 29.5 W x 23.1 D x 27.3 H mm; catalogue 28.6 x 22.2 x 28.6 (inches). Drawn in 4.5 % along the finger towards it; the hole stays round.
6. Weight 18k as cast: standard 29.02 g, lightweight 27.05 g (open back under concealed masses, 6.8 % less; it hollows the inside of the band). Both castable, 9 of 10 printers, 10 of 10 casters.
7. Form 3 says no: a 0.14-0.15 mm gap in the lace (under 2 x its 85 um pixel). bench.machines.too_fine(0.17) lists no crevice; the gap is not closed.
8. Differs most: the lace is a plainer, flatter sheet than the deeply cut and feathered weave of the original; side lobes and loops especially.
9. Also differs: eyes and cap of the heads, simpler serpent heads, smoother chasing, polished instead of worn; face sits less prominent in the top-shoulder view.
10. Not in sets/known.yaml yet, so tools/bench_exam.py has no photo row for it. Independent judge: NOT the same piece; the bezel centre: the deeply pierced quatrefoil with chiselled interlaced dragons became a shallow busy plate with wire loops; corner heads are smooth pegs.

## Next (2026-12-22 20:26 UTC, round 2, helper of session 16)

- **Tried this round:** camera.refine on all four views (outline overlap .75-.87 -> .84-.89; main lens 112 -> 102 mm). Traced quatrefoil with through holes; hooked open U curls (.9-1.2 mm thick); feather ribs and graver strokes on the floor; sunk scroll fields with ground strokes; bolder frame (top z 13.3); beasts remade: necks half .76-1.16 mm, blunt heads 3.1 x 2.8 mm, chevrons every 1.0 mm.
- **Failed:** tube necks of half 1.3 with a long down-turned snout read as caterpillars with horns. A flat dragon floor read as large empty openings. warp.move not used: it moves clay, this build is strokes; landmarks were set on the strokes and measured with bench.face on sf48-154-10a (mouth and neck creases 100 % found, off .2-.5 mm p90).
- **Failed earlier:** lightweight refused once for "overlap 0.375 mm3 at (-10.93, 4.40, 7.27)"; true winding numbers there were 0 and 1, a ray-lattice artefact. Re-run on the merged final_check.
- **Still weak:** central straps and dragon feathering flatter than the photo; scroll leaves simpler; corner heads busier than the smooth knobs.
- **Next step:** sign off both versions (~35 min), copy sign_off.json and sheet.jpg (<=150 KB) here, rewrite the ten lines, then judging.pack on sf48-154-10b and 3 fresh readers. `sign_off.json` is still round 1 until then.
- **Running:** the round 2 sign-off on the merged base (started ~20 min before this stamp, pictures and standard under way): `uv run python agent/pieces/met450957/build.py <photo folder> <out folder>`; JEWELRY_BPY_PYTHON must point at a Python with bpy.

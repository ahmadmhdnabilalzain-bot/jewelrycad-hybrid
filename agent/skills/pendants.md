# Skill: pendants from a photo

Tools: `camera.facing`, `bench.straps`, `pendant_hang.hang`, `checklist.Bail`. Worked example: `pieces/neck10010/build.py`.

1. **Cut the chain off first.** Crop the photo to the piece and clear everything above the bail. Shop pictures paint the
   background behind openings black: clear pure black too, or every opening counts as missing metal.
2. **Is it really flat on?** Look for side walls. A round rim's front circle gives the turn: its width over its height is
   the cosine, and wall seen = depth x sine. Which side of a HOLE shows its wall tells which side the lens is on. If the
   far end shows more wall than the middle, the lens is near: give `facing` a `dist`.
3. **Find the domes.** Compare the middles of the rim, of each star and of the stone. If they walk sideways, the piece rises
   towards the lens by (shift / sine of the turn). The outline alone never shows this.
4. **Scale** from a stone: try the calibrated sizes and keep the one whose bezel or prongs also come out normal. Say that it
   is an assumption.
5. **Mitred lattices, stars, Greek keys:** `straps.strap` with a `bevelled` section, then `straps.lift` over the dome.
   `bench.wires` would round every corner.
6. **Stems, finials, balusters:** `straps.read_profile` on the side that nothing covers, then `straps.turned`. Never type a
   turned profile in by eye.
7. **Sunk stars and octagons:** all sides stand equally far from the middle, so an extrusion with `scale_top` is an exact bevel.
8. **Hang last**, on the finished metal with the setting: `hang` finds the line through the centre of gravity. A bit or a
   charm on one side moves the loop off the middle (0.3 mm on the key). Pass `checklist.Bail` to the order: the sign-off
   measures on the written STL that the loop is closed, the chain passes and the piece hangs straight.
9. **The customer pictured a necklace: show one.** `straps.spaced` and `straps.cable` lay the chain on the line of links seen
   in the photo; give chain and jump ring to `sign_off(findings=...)` (3DM only) and to `look.render(extras=...)`, or as `Piece.findings`.
10. **A second colour on one casting** is plating, or a separate part that is soldered. Say which. Plating is
   `Piece.plated` ([page](colour_and_finish.md)): the picture and the factory page then show it.
11. **Raised borders:** `straps.strap(outline, straps.rounded(...), closed=True)` over the edge of the sunk field.

Mistakes already made:
- Chain and white bezel were left to the notes: a judge sees the picture, and there they were missing.
- The rim's side was read as shallow panels. Enlarge the side strip 14 times and trace its openings like any other element.
- Black in an opening was decided without proof. Compare it with the black inside the chain's links: the same = background.
- Elliptic links leave no room for the next link's wire in their pointed ends; `oval_link` is blunter.
- Turning the camera in the wrong order made the stem lean: the piece turns on its own upright (`facing` does this now).
- The radius of a turned part was read along X; its visible edge stands square to the view, 2 % off at 13 degrees.
- The photo's pixel stairs were turned into the metal as fine rings; `read_profile` takes them out.
- Bevels at 34 degrees count as a badly faceted curve in the quality gate. A designed edge turns more than 40: use 45.
- One pixel is not zero: pixel 0 has its middle at 0.5. A whole stem came out one pixel fat on both sides.

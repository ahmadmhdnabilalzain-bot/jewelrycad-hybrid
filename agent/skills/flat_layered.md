# Skill: flat and layered pieces: thin plate, disc pendant, plaque, stencil (cut-out), back plate and frame, layered brooch, stacked sheets

0. **A front photo does not give the total depth of a layered piece:** ask the customer for a side photo; without one
   choose it, and name it on the spec sheet.
1. **One flat plate or several layers?** Look for shadow lines and parts crossing over: each step is a layer. Count
   them before modelling, and state the total depth (a sum of layers and gaps, judgement when the photo is from the
   front only). Worn brooches measure about 8 to 19 mm front to back, pin fitting and stones included: 10 mm
   ([V&A O298986](https://collections.vam.ac.uk/item/O298986/), a diamond piece of the 1800s), 17 mm (O115307, about
   1830), 19 mm (O382855, the 1800s); a bold one of 1967 reaches 41 mm (O1136495).
2. **Thickness of a plate**: at least the karat wall floor, [metal_choice](metal_choice.md). A large unsupported sheet
   gets more, or a raised rim or slight dome so it does not warp in casting or bend in wear (judgement).
3. **Build** with `bench.flat_plate` (outline, holes, rounded edge); openings at least 0.4 (CD-037; the tool refuses less). A honeycomb:
   `bench.pierced`.
4. **Layered**: front work, then posts or a frame, then the back frame. Layers must either overlap by 0.06 or more
   (CD-044) or stand apart by 0.3 (analysis/CONVENTIONS.md §5) so polish reaches them; anything between is a slot that
   traps investment (judgement).
5. **Thick next to thin** freezes unevenly: avoid thin, thick, thin runs (casting_rules `cast.solid.thin_thick_thin`).

| Looks wrong when | Cause |
|---|---|
| rippled or bent sheet from the caster | too thin for its span, or one thick boss in the middle |
| layered brooch reads flat | layers merged into one relief |
| brooch tips forward | depth all in front of the pin: [wearing](wearing.md) |

## Openwork (pierced plate, lattice): what one practice file measures [A]
One designer piece only (a key with a layered rosette bow about 5 across), so a sample, not a house rule: front layer 8
holes round a centre, 0.64 to 0.72 wide, bars 0.32 to 0.62 (middle value 0.48); the layer behind, holes of 0.45,
bars about 0.6; inside corners left nearly sharp, radius 0.1 or less. The floors in `techniques.yaml` (openwork.lattice)
still decide what is built; bars by span, polish inside a pierced wall, azures and lattice on a curved band: not measured.
Both stand, each for its own piece: bars under 0.6 are for a small lit rosette held all round; a free name plate or a
bar that carries weight keeps the 0.6 floor.

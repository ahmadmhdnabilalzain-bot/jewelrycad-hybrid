# rehearsal_r2: a parrot pendant of two baroque pearls, 73 mm, 18k yellow

Photo: the Met, CC0, https://images.metmuseum.org/CRDImages/es/original/DP-35997-001.jpg
Sign both weights: `.venv/bin/python tools/sign_record.py sign rehearsal_r2=<photo>`. Bought parts against the casting:
`PYTHONPATH=engine .venv/bin/python agent/pieces/rehearsal_r2/test_bought_parts.py <photo>`.

Rebuilt on 30 December from the photo. The version of 23 December (3 of 3 readers) cut two chips off a bought pearl.

## What was read anew, and what it changed
1. Head: the pearl's own round boss is the brow and its small ball the beak. The old build had a brow ridge and a hooked beak.
2. Eyes: almonds let into the pearl, red above and below a gold bar, the black pupil on the outer side.
3. Collar: three rows of leaves, 1.6 mm apart, start 1.5 mm higher, so that tips and colours fall where the photo has them; the top row is plain gold.
4. Mount: outline drawn again, narrower on the right; a round gold line follows the big pearl.
5. Chains: links of flat band (0.26 x 0.7 mm), alternately broad and edge-on, hanging in the cast rings.
6. Top: a loop with a rounded flat ring, a collar with a blue band, a bell with cup, bud and turned-out leaves, three eyes.
7. Perch: 20 blue stripes broader than the gold; a wide open right end with a ribbed floor; the left end blunt.
8. Feet: deeper and thinner toes with knuckles, the claw a step narrower.
9. Drop: the pin is one long wire loop, seen edge-on; the pearl's profile read again.

## Pearls and bought parts
- Each pearl goes in along one straight way, onto a peg on that way. Its bed is cut last. A pearl that is cut, or that shares
  metal with the gold, stops the build.
- The chains' last links have 0.1 mm of room beside the shoulders. Least gap of a hanging part: 0.019 mm.
- Chains, jump rings, figure-eight links and the two pins are bought or made at the bench: on the 3DM, not in the STL.
- Castings, each its own file (`build` declares them): bird with perch, top mount, two eyes. Enamel and pearls go in after casting. No cut stone in the photo: none set.

## The light version (`build(photo, light=True)`)
Same outside. The neck, shoulders and thighs are hollow behind the big pearl, which closes them; its bed keeps a wall of
0.4 mm that curves in under the pearl as a shelf. The perch is a tube with closed ends and
two oval vents behind (an open end showed from the side). The way from the neck into the pearl's bed ends 1.05 mm before the
middle: further forward it showed past the pearl.
No inner corner of the hollow is tighter than 0.3 mm. The wall is declared on the order; undeclared, the final check refuses it.

## Traps
- Between two feather cells a film can stay that no gate refuses (0.02 to 0.08 mm thick, under 1 mm long). The four small cells
  beside such films are not hollowed (`feathers.GOLD_AT`): those feathers stay gold; look again when rows, pitch or the chains' room
  change. Leaving a round place out instead bit a hole of 0.4 mm into the raised feathers, and nothing but the eye saw it.
- Cell walls (`RIM_MM`) at 0.18 leave a post of 0.08 mm where three cells meet; smaller leaves on the mount hold no enamel.
- Colours the photo's hue cannot tell are in `BY_EYE`: read again when rows or pitch change (one leaf is named by its place).
- One build takes about 3 minutes and its quick check 7 GB: one at a time.

## Decided (one front view shows none of it)
- All depths, the hind toes, the back of the top mount (repeats the front), leaf cells on the back of the bird.
- The left chain's last link lies kinked in the photo; ours hangs straight. The photo's chips and wear are not copied.

Signed 31 Dec 17:03, both weights, nothing failing: 17.67 g and 14.09 g (3.58 g or 20 % less), four castings, 73 mm over all. All ten
casting machines take every casting; printers 5 of 10 for the bird, 6 for the mount, 9 for the eyes: use one that holds 0.09 mm detail.
Outline of the standard weight over the cut-out 0.873: the chain links hang in another phase, and the cut-out has no hole in the bail, where photo and build have one.
Edges 0.678. Pictures: sheet.jpg, sheet_light.jpg (the vents show on the light one's back). Judges: not yet.
Where the 0.09 mm detail is (the lead asked): on the bird the slit where a feather's tip runs out on the left shoulder, beside the side ring
(-5.23, -2.33, 0.95), and the end of a feather groove under the lower edge of the big pearl (0.06, -15.34, 1.23), which the pearl hides from
the photo; on the mount a corner between the wing and the ring under it (-0.94, 28.63, -0.03). At 0.15 each would be 0.06 mm wider, 3 px of
the photo at its 45 px a mm: no form in the photo changes. The records name only the narrowest place of each kind, so more may come up behind
these. At 0.13 four of the five printers' reasons go, the Form 3 needs 0.17. Shape frozen while it is judged: nothing built.
Decided by the lead (17:36), for the ONE build after the three cards, not before: open these three places to 0.18 mm, so that the Form 3 is in
too; look again for what comes up behind them; stop where a printer's wish would change what the photo shows.
Also for that build (lead, 18:27): four paper skins, surfaces that nearly meet, largest 0.10 mm2 and about 0.005 mm thick. Find them with
`castability.paper_skins` (claude/night-checks 6db4d176) and close them. `photo.yaml` names the museum's photo; its fingerprint was checked against
a fresh download on 31 Dec. The sign-off takes the cut photo, not this one.

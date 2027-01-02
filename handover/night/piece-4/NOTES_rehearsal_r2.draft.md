# rehearsal_r2: a parrot pendant of two baroque pearls, 73 mm, 18k yellow

Photo: the Met, CC0, https://images.metmuseum.org/CRDImages/es/original/DP-35997-001.jpg
Sign both weights: `.venv/bin/python tools/sign_record.py sign rehearsal_r2=<photo>`. Bought parts against the casting:
`PYTHONPATH=engine .venv/bin/python agent/pieces/rehearsal_r2/test_bought_parts.py <photo>`.

Rebuilt on 30 December from the photo. The version of 23 December (3 of 3 readers) cut two chips off a bought pearl.

## What was read anew, and what it changed
1. Head: the pearl's own round boss is the brow and its small ball the beak. The old build had a brow ridge and a hooked beak.
2. Eyes: almonds let into the pearl, point above, round below: one red ring, one black oval in it, a gold line round both.
3. Collar: three rows of leaves, 1.6 mm apart, start 1.5 mm higher, so that tips and colours fall where the photo has them; the top row is plain gold.
   The neck is an oval at every height, tapering up; the front's rows run on round both flanks as gold relief. Its edge goes round in tips, and a
   smooth cup rises from it to the pearl, so the peg does not show.
4. Mount: outline drawn again, narrower on the right; a round gold line follows the big pearl.
   The big pearl's front is one dome, its crown left of the middle, as the photo's shading has it. Gold and pearl stand 0.03 mm apart at the
   edge; the bench lays the gold against the pearl last, with a burnisher.
5. Chains: links of flat band (0.26 x 0.7 mm), alternately broad and edge-on, hanging in the cast rings.
6. Top: a loop with a rounded flat ring, a collar with a blue band, a bell with cup, bud and turned-out leaves, three eyes.
7. Perch: 20 blue stripes broader than the gold; a wide open right end with a ribbed floor; the left end blunt.
8. Feet: each is one hand: leg into a broad palm, a web down to the perch, two thick toes in one slope to a joint, flat claws.
9. Drop: the pin is one long wire loop, seen edge-on; the pearl's profile read again.

## Pearls and bought parts
- Each pearl goes in along one straight way, onto a peg on that way. Its bed is cut last. A pearl that is cut, or that shares
  metal with the gold, stops the build.
- The chains' last links have 0.1 mm of room beside the shoulders. Least gap of a hanging part: 0.019 mm.
- Chains, jump rings, figure-eight links and the two pins are bought or made at the bench: on the 3DM, not in the STL.
- Castings, each its own file (`build` declares them): bird with perch, top mount, two eyes. Enamel and pearls go in after casting. No cut stone in the photo: none set.

## The light version (`build(photo, light=True)`)
Same outside. In BOTH weights the neck and thighs are hollow behind the big pearl, which closes them (standard keeps 1.5 mm); its bed keeps a wall of
0.4 mm that curves in under the pearl as a shelf. The perch is a tube with closed ends and
two oval vents behind (an open end showed from the side). The way from the neck into the pearl's bed ends 1.05 mm before the
middle: further forward it showed past the pearl.
No inner corner of the hollow is tighter than 0.3 mm. The wall is declared on the order; undeclared, the final check refuses it.

## Traps
- Two cells of the back stay gold (`feathers.GOLD_AT`): beside them a film was left that no gate refused.
- Four cells of the back once stood in the wall of the head pearl's bed: `body.floored` takes such cells out. Ask each cell against each pearl.
- Thin fins between feather and mount are left uncut with small balls (`body.FINS`). Too large a ball bites a bald dot: look at the picture.
- The chase follows a skin read on a grid. Its wave of 0.01 mm drew ladders on steep gold: `fair=2.0` smooths it. Round the chain rings the
  chase stops 0.45 mm from the wire (`RING_BARE`); a square spare there showed as a bare window.
- Cell walls (`RIM_MM`) at 0.18 leave a post of 0.08 mm where three cells meet; smaller leaves on the mount hold no enamel.
- Colours the photo's hue cannot tell are in `BY_EYE`: read again when rows or pitch change (one leaf is named by its place).
- One build takes about 3 minutes and its quick check 7 GB: one at a time.

## Decided (one front view shows none of it)
- All depths, the hind toes, the back of the top mount (repeats the front), leaf cells on the back of the bird.
- The right eye leans less than in the photo, and fewer leaves on the thighs hold colour: there is no room for a cell with a wall round it.
- The left chain's last link lies kinked in the photo; ours hangs straight. The photo's chips and wear are not copied.

SIGNED_BLOCK

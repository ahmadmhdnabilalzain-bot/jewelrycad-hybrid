# Worked examples: exact patterns and period looks, with the numbers

Rules: [patterns_exact](../skills/patterns_exact.md). The sizes are examples of the arithmetic; a real job takes
every size from its own photo.

## 1. Three-strand plaited ring, US 7 (built and counted)
Photo: strands of about 1.2 mm, ten bights visible all round one edge. Bore 17.35, d 1.2, a = (1.2 - 0.1) / 1.732 =
0.635, middle radius 8.68 + 0.6 + 0.635 = 9.93, C 62.4 mm, pitch 6.24. B 10, gcd(3, 10) = 1: **one** cord of 3 laps.
Built on `wires.solid(Finger(9.93), ...)`: one watertight body, 3.72 wide, 22.3 across, 235 mm3 (about 3.6 g in 18k),
10 bights counted on each edge. With B 9 the same code gives three cords and 9 on each edge. Then cut the bore.

## 2. Twisted rope bangle, inside 62
Rope 3.0 over all, two strands, photo: one turn about every 9 mm. C = π x (62 + 3) = 204.2; 204.2 / 9 = 22.7, so 23
whole turns, pitch 8.88. Whole turns: two separate strands, each closing on itself. 22 1/2 turns would make one strand
of two laps with the same look. Make it with `strands.Twisted` (it rounds the turns); check 23 crests on the outer line.

## 3. Turk's head ring
Photo: 3 strands across, 8 loops on an edge. gcd(3, 8) = 1: one cord, as a knotted original would be. A photo read as
9 loops with one cord is a misread: 3 and 9 cannot give one cord. Read the pitch again.

## 4. Knotwork pendant panel, 18 x 30
Photo: 3 bights across the top, 5 down the side. gcd(3, 5) = 1: one cord. Grid: lattice pitch 6 (18 / 3 and 30 / 5),
cord 1.4 wide and 1.2 high, crossing rise 1.1, frame 1.2, the cord overlapping it 0.1 at each turn. Count on the render:
3, 5, and one cord traced. Holes between cords stay over 0.4.

## 5. Eight-point star pendant, 30 across
Photo: one strap weaving through eight points. {8/3}: gcd 1, one strap (8/2 would be two squares: check which the
photo shows by following one line). Points at every 45° on radius 15, strap 2.2 wide, raised 0.4 on a plate 0.8,
openings pierced where the photo is dark. Build one 45° sector and rotate; over and under alternate along the strap.

## 6. Greek key band ring, US 7
Module 0.5 (line and gap), key 2.5 high, two rails 0.5, band 3.5 wide, raised 0.4 on a 1.1 shank. C at mid height of
the key = π x (17.35 + 2 x 1.3) = 62.7; unit 6 modules = 3.0, so N = 21 units, pitch 2.99, module 0.498. All 21 face
the same way. Under 0.4 the gaps would close: a band narrower than 2.8 mm over the rails cannot carry this key.

## 7. Granulated disc, Etruscan manner
Disc 16, rosette of 6 petals, a ring of 24 grains of 0.6 round a boss. At R 3 the most that fit is 31, so 24 is a
spaced ring (pitch 0.785): right only if the photo shows gaps. Grains sunk 0.1 in the plate; twisted-wire border
(`Twisted` 0.6) outside the grains; petals as flat wire outlines 0.5 wide, 0.4 high. Proportion check against a museum
rosette: 4.1 cm across, 0.4 cm deep (V&A 8838-1863), a ratio of about 10 to 1: a disc this shallow is sheet, not a dome.
Do not cast granules under 0.4 to copy the ancient texture.

## 8. Viking plaited finger ring
Model: V&A 632-1871, plaited gold wire tapering to the back, where it is beaten flat; 29 x 30 x 8 mm, so the front is
about a quarter of the outer size deep. Photo gives the count of wires across the front (say 3): plait as in 1, with d
falling from 2.4 at the front to 1.0 toward the back and the last 8 mm merged into one flat oval 1.2 thick. A tapering
plait has its cords counted with the same B; the flat joint hides nothing, because both ends of every strand enter it.

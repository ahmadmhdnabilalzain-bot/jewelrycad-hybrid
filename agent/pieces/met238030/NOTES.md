# met238030: owl-head brooch, after Castellani (built by hand from one front photo)

"Brooch in the form of an owl head", Firm of Castellani, about 1860, gold and agate. The Metropolitan Museum of Art,
New York, 2014.713.10. Credit line: **Gift of Judith H. Siegel, 2014**. https://www.metmuseum.org/art/collection/search/238030
The record says `isPublicDomain: true` (read 2026-12-22). Photos used: DP-12990-011.jpg (front), SF2014_713_10_img2.jpg (back).

- **Castable: yes, both versions**, nothing failing. Standard 26.68 g, lightweight 21.98 g (shell 0.80 / 0.55 mm), 18k yellow,
  41.34 x 35.15 x 11.10 mm with hinge and catch. The museum: 41.3 x 34.9 x 11.2 mm.
- Casting machines: all 10, both versions. Printers, standard: 5 of 10 (Asiga Max X27, DWS DW 029MKIII HR, Solidscape S300, MJP 2500W,
  FlashForge WJ530); lightweight: 4 (not the Max X27). The other five refuse details of 0.03-0.05 mm and a V cut 0.08 mm wide.
  The slits are **not** all cleared: 319 under 0.17 mm were counted just before the grains were set in solder, which took away
  the narrowest at the ears; not counted again. `bench.crevices.close` was not run.
- V cuts: 795 more, 120 degrees open and wider, are listed by the check but not judged; sign_off.json keeps the ten narrowest.
- About 1.52 million faces. Sign-off: 702 s and 7.7 GB (standard), 726 s and 7.8 GB (lightweight), other builders running beside
  it; the model itself about 40 s, the pictures 250 s and 3.3 GB.

**The picture's finish is not the engine's polish.** The museum's piece is satin and carries 160 years of patina. So that like is
compared with like, the pictures draw the casting satin, in a warmer gold than the engine's 18k yellow, with brown patina: strong
where the skin lies low, darkest on the settings, a cloudy film on the open sheets. The cloud's places are chance, not traced. The
workshop sheet asks for 'oxidised' recesses; its own pictures are the engine's. The agate's bands are colour in the picture only:
the engine has no agate, the files say `onyx`.

Against the photo, worst first:
1. Colour: the photo's patina is richer, near black in places and iridescent blue-grey on the beak; the build's is one even brown.
2. The feathers' sheets are smooth; the original's are grainy, and its wires sparkle more.
3. The beak's two ridge wires stay apart to the tip and end round; the photo's melt into one flat strap with a square end.
4. The setting's petals are even round dishes; the original's are crumpled folds with black gaps between them.
5. The ears' floor is lighter than the photo's near-black one.
6. The agate's dark middle is greyer and its bands are sharper than the photo's.

Decided, not seen: the depth of the dome and the whole side view of the beak (only the total height is known); how it flows into
the head; shell thickness; the rise of a feather over the next (0.16 mm); nostrils as 1.2 mm pockets; six feathers of the last row by
the beak, of which the photo shows only the tips; how uneven the ears' grains lie; 5.2 mm holes under the stones for the setter (the original is
closed); 8.0 mm stones.
The back photo shows a hollow shell with a hinge, a tube catch and a small loop. Position is from it; sizes are decided, and
an open C hook replaces the tube catch. The pin stem is a separate finding (3DM only). The maker's mark is left out on purpose.

    .venv/bin/python agent/pieces/met238030/build.py DP-12990-011.jpg out/

Independent judge, first round: NOT the same piece (beak; ear granulation also wrong).
Independent judge, second round: NOT the same piece (beak); outline, ear shape and eye stones judged same.
Third round: beak rebuilt as one swept hook, ropes, ears and finish redone; not judged yet.
Independent judge, third round: NOT the same piece (outer scales); no element judged wrong; outline, ears, grains, brow and tabs judged same or slightly weaker.

Third round re-read on the workshop card (agent/JUDGE.md), three fresh readers: SAME PIECE, 3 of 3, no element graded wrong by any of them. Weak: the scale rows outside the right eye (gaps and broken arcs), the eye collets (thick rounded cups, not a thin cut edge), flat scale faces. Earlier yes/no verdicts no longer count. The readers saw the banded agates as inlaid bodies and the recesses as flat black, not the satin patina of the sheet; the files name the eyes as two onyx cabochons.

**That verdict was read on pictures the files do not carry** (`pictures()` in `build.py`: painted patina, banded agates).
The next reading takes its pictures from `bench.judging.pack`, which draws only the signed piece.

# Met 453205: seal with star, rings and writing, Turkey, 18th century (built 31 Dec 2026)

- Photo: The Metropolitan Museum of Art, 1983.135.11. Public domain (open access, isPublicDomain true): https://www.metmuseum.org/art/collection/search/453205
- **A copy for study. Not for sale, not to be worn, not for advertising: the face carries sacred names.**
- **Not finished until a person who reads Arabic has approved `reader.jpg` (16 numbered questions, in plain English and Arabic in `reader.md`).** Nobody has yet. No word was typed or guessed: the photo's strokes are followed.
- **Signed at 2a124b2f. Four places are redrawn since and not signed yet** (the third judge; window pixels): the stroke at 706, 360 in one piece, a round bend at 570, 306, a straight bar at 1467, 700; judge 7: the hook at 400, 1195. The one signing waits for the reader. `reader.jpg` shows the redrawn shape; the other pictures still show the signed one.
- The writing is cut mirrored, as on the original. The print reads right; sheet.jpg has the flipped picture for the reader.
- The original is silver (cast and engraved, 29 mm high, 27 mm across, 17 g). Ours is 22k gold. The same solid in silver would weigh 16.6 g with the thicker waist.
- Front from DP299947.jpg, the rest from DP304313.jpg and sf1983-135-11b.jpg. Cut the first down with `python build.py cut DP299947.jpg front.png`.
- Cast: the whole face with its wide lines, border and star. Recut by hand after casting: every line under 0.3 mm (small names in the middle, points of dots, thin ends).
- The edges are cut as a graver cuts them (`bench.graver`): long clean curves between sharp corners. The photo's edge is followed to 0.034 mm on 99 % of the plain walls. Further off: corners run out sharp where the photo rounds them, and wax (up to 0.155 mm, at 405, 716); one plain place, 0.077 mm at 671, 484. The hand list is edges.py.
- `photo.yaml` names the museum's whole picture with the seal's outline; the build takes that one or the cut-down one.
- Two sprues: the main one on the ball, a second where the stem meets the plate. Never on the face.
- The three slits beside the ball's hole are left out as wear or casting tears: the museum's record says only "Silver; cast and engraved" (collection API, object 453205); its web page could not be read.
- `mended.jpg`: the places three judges named, photo beside build.
- The hook of number 14 (`hook.jpg`, 8 times): dark metal runs from the hook's head into the line on both sides of a bright chip 0.2 mm wide, so they are one cut (judge 7 was right; it was built apart before). The chip is too small to cast and is left out. The dot's lower corner touches the hook.
- Two kinds of dot, as on the photo: four-pointed stars and round punched pits. The pits are drawn to their rim, lit wall counted, read by eye at 8 times; the writing check takes those 16 outlines from us, so it does not prove them.
- Depth of the cuts is ours, 0.32 mm: one light does not tell it.
- The tool for the writing is `bench.traced`: it cuts a slice of the finished metal and compares it with the photo, stroke by stroke. A fault stops the build. Its limit: it compares area and counts strokes, so "0 faults" does not see a round bowl cut square (863, 745 was signed so once). `graver.pockets` lists such places; all small letters were then looked at by eye, photo beside cut.
- **Stem and ball are read on the museum's two other pictures** (DP304313 three-quarter, sf1983-135-11b narrow side). Each picture's camera was solved by laying our own cuts over its writing (correlation 0.73 and 0.72; the opposite tilt gives 0.57). The stem's edges then lie within 0.05 mm of both, the ball within 0.18. First version: 14 degrees off in its turn, and too thick.
- **Chosen difference: the waist is 2.0 mm thick, the original's 1.25.** Cast 22k is soft: hardness 60 HV, taken as 100 MPa (our own estimate, no source gives the yield). Pushed sideways on the end of the ball the original's waist would bend at 8 N, ours at 20.5 N. Pressing straight down with 100 N gives 14 MPa.
- The light one: 27.7 g against 28.7, 3.3 %. A panel with a round arch and a softly broken rim in the stem's other flat, which no picture shows and which lies on the body: a flat border of 0.9 mm at the sides, 1.0 under the crest and 0.6 at the foot beside the rounding, round foot, 1 mm of gold behind it. It ends below the crest, on the flat: run up the stem it shows from above at any depth (tried 1.0 to 0.05 mm). The plate's back and a thinner stem were refused too.
- **Signed 1 January 2027, 13:33 UTC, both weights castable, nothing failing** (shape f6158f20; 28.70 and 27.74 g as cast, about 28.0 and 27.1 polished; 6 of 10 printers, 10 of 10 casting machines). Remarks: about 15 narrow ridges of 0.45 to 0.49 mm between the cuts near the rim, which a casting service may refuse; in the light one the panel is 2.1 times as deep as wide where 2 is allowed without a vent.
- Black in the cuts: sf1983-135-11a shows them black with the face bright. It goes on after the last polish.
- Lines thinner than 0.12 mm on the photo are cut 0.12 mm wide.
- Wax, powder and rust hide parts of the cuts. Each place below was followed by eye. Places are px in the cut-out picture, from the upper left.

## For the reader to look at

`reader.jpg`: the photo and our build side by side, both flipped as the print reads; the numbers are its rings; the middle and numbers 2, 14 and 16 once more, larger, below.

| Ring | Place | What |
|---|---|---|
| 1 | 1225, 320 | the end of the stroke lies under wax |
| 2 | 703, 358 | the stroke's own end, or a dot? Drawn in one: a fibre lay over the groove, and the second photo is without it |
| 3 | 396, 370 | a ridge thinner than 0.1 mm between two cuts: drawn as one cut |
| 4 | 1436, 528 | powder in the end of the stroke; it may touch the next one |
| 5 | 962, 738 | the small sign and the ring round it, drawn apart by a hair as the second photo shows; meant to touch? |
| 6 | 814, 616 | three or four graver scratches side by side, drawn as the one stroke they make |
| 7 | 555, 743 | the thin line across the frame fades out just before the ring; a thin line joins the frame and the letter: a slip of the graver, or meant? |
| 8 | 1405, 973 | a small dark slit beside the letter's foot: a scratch? |
| 9 | 1518, 1158 | the dot's right point touches the border line |
| 10 | 1488, 1205 | the dot's right point touches the border line |
| 11 | 852, 742 | a brown speck in the small letter's bowl: drawn as a stain, not cut; or the end of the stroke? |
| 12 | 862, 714 | a faint upright line over the small letter: drawn as a scratch, not cut; or a light stroke? |
| 13 | 967, 970 | the letter's end and the frame: drawn apart by a hair, as the photo shows; meant to touch? |
| 14 | 412, 1199 | the letter's hook, the star's line above and the dot beside it: drawn touching, as the photo shows; or meant to be apart? |
| 15 | 793, 747 | the start of the word: the soft shadow over it is drawn as shadow, not cut |
| 16 | 301, 791 | the hook's tip and the band under it: drawn apart by 0.1 mm; on the photo the tip all but touches; or meant to join? |

## Settled by the second photo

DP304313 is lit from the other side. Gold between two cuts is bright there, and `edges.jpg` shows both photos beside the build. Gold: 216, 1245; 200, 1113; 635, 749; 460, 1222; 172, 1072; 1038, 382; 1214, 471; 400, 1195; 1239, 1295; 950, 515; 1236, 310; 245, 1130; 684, 776. A chip, not a stroke: 940, 575; 530, 222. Cut: 890, 433; 686, 745; 1127, 1468; 1017, 1535.

## Followed by eye, sure

- a speck of wax or dust shines in the cut (cut): 1271, 296; 1088, 302; 1102, 306; 1174, 427; 1197, 566; 1439, 589; 1294, 633; 1400, 670; 1424, 677; 941, 688; 128, 738; 1502, 964; 753, 1005; 1489, 1209; 785, 609; 1102, 497; 1097, 507; 1522, 927; 1307, 1077
- yellow or white wax fills the cut; its walls are followed (cut): 1506, 1026; 1562, 1041; 1511, 1167; 1558, 1138; 1250, 1276; 1278, 1281; 1235, 1313; 1229, 1362; 1151, 1421; 524, 1465; 1021, 158; 1049, 189; 1036, 233; 977, 425; 1353, 398; 1571, 689; 1449, 891; 1407, 962; 1526, 936; 1517, 982; 1486, 983; 1151, 1352; 1194, 1371; 1230, 235; 1265, 298; 1305, 578; 1222, 577; 1222, 493; 1281, 465; 1460, 509; 1442, 584; 1435, 613
- the lit wall of the cut, with wax on it (cut): 1538, 567; 1520, 566; 1458, 613; 1443, 585; 1209, 350; 1259, 346; 1213, 545; 1225, 578; 1358, 523; 1243, 530; 1314, 503; 1427, 432
- the dot's own lower wall, lit (cut): 185, 1098
- white powder fills half of the dot (cut): 1123, 283; 1166, 314
- a glint across the stroke (cut): 1058, 369
- wax fills the lower half of the dot (cut): 1515, 1165; 1485, 1216
- rust and powder in the line (cut): 1033, 785
- powder in the corner of the frame (cut): 760, 673
- the thin end of the stroke, lit on one wall (cut): 898, 783
- white powder crosses the stroke twice (cut): 1292, 660
- the dot's own walls, lit (cut): 1480, 554
- rust (gold): 1132, 225; 1188, 353; 1204, 328; 884, 777
- rust on the bare metal (gold): 1481, 418
- the letter's eye, half in shadow (gold): 992, 427; 1273, 503
- a scratch (gold): 1165, 1392
- a hair (gold): 696, 737
- the bright edge between the stroke's end and the ring (gold): 971, 742
- the border line runs all round: wax fills it on the right, at the top and at the lower left

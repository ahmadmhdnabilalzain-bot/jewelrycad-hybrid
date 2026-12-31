# Met 447021: gold flower pendant with stones, Northern India, 18th to 19th century (built 31 Dec 2026)

- Photo: The Metropolitan Museum of Art, 17.191.31, "Gift of J. Pierpont Morgan, 1917". Public domain (open access, isPublicDomain true): https://www.metmuseum.org/art/collection/search/447021
- Museum's size: 38 x 20 x 3 mm. Scale from the 20 mm across the flower: 39.5 px a mm on the front view.
- `photo.yaml` fetches the front view and cuts it out by its outline, so a fresh checkout signs the piece without a picture in git. The outline (gold against ground, by colour) is not the tracing the piece was built from; overlap 0.97.
- The back view gave the closed domed back, the leaves' backs and the bead's sides. No side view: heights are ours, held by the museum's 3 mm.
- The metal alone is a little deeper than 3 mm and the large stone stands above it: the old stones and gold are worn.
- Collar: a shallow funnel pressed by hand. Its crest is read round the photo at 37 places (0.6 to 1.4 mm outside the stone), its 16 folds each at its own place and depth (`CREST`, `FOLDS`). Worn teeth and dirt are not copied.
- Setting: flat-backed stones on a ledge, each in its own outline traced off the photo, with a 0.35 mm lip to push over. Where a tray wall stands beside a stone, that wall is the lip. The original is kundan work: foil and pressed pure gold, no cast seats. Ours is a translation of it for casting.
- The original is probably hollow or filled; ours is solid, and the light one has a pocket behind the large stone, open only under that stone.
- The loose ring is a bought finding, drawn as the photo shows it lying. The chain is our addition: the photo shows none.
- Stones are as the photo shows them, not named by the museum: the red ones read as ruby or spinel, the flat grey ones as flat-cut diamond, the middle one as a milky cabochon.
- Petals 3, 4, 10 and 11 and the leaves' stones are up to 0.15 mm smaller at one side than read, so that gold can stand between them.
- With the loose ring stood up the piece is about 36 mm high, the museum says 38: the scale comes from the width, the height was not stretched to fit.
- Rebuild and sign: `python tools/sign_record.py sign met447021` (`photo.yaml` brings the photo); the readings are at the top of build.py.
- The loose ring's wire measures 62 to 66 px, 1.6 mm (first drawn 1.25).
- The thinnest gold is the rim beside the left leaf's stone (the sheet gives its number), in both weights. Behind the light one's pocket it is 0.75 mm, measured at every build.
- Where the leaves, bud, bead and ring join, the gold is measured at every build too and refused under 0.6 mm.

"""Self-check for the lettering fit score (surface_detail.CentrelineScore, fit_text metric="centreline"):
the cap height must not depend on how thick the photo's strokes came back (offline, synthetic, known answer;
issue #76 item 2).

The flat signet table of test_surface_detail.py carries WINTER over FELL, both cut at cap 1.10 mm, photographed
three ways (test_fit_words.photo, PIL's TrueType rasteriser, blur, noise and a lighting gradient):
- as cut;
- fat: every stroke dilated by a 5 px max filter (0.06 mm a side: glare, a soft polish);
- soft: every stroke blurred by a 3 px Gaussian before the photo's own blur (the image-to-3D melt).

Dice on the stroke mask follows the strokes' area, so fat and soft strokes fit up to 0.2 mm too big (1.28–1.30
against 1.10). The centre-line score compares the font's centre line with the strokes' skeleton, which a
dilation or a blur leaves in place. The engine must:

1. fit every word within 0.12 mm of 1.10 in all three photos with metric="centreline";
2. beat Dice on the fat and soft photos (smaller cap error, summed over the two words);
3. engrave the soft photo's layouts on the slab (one watertight body) and read both words back off the built
   mesh (the OCR round trip).

Thinned strokes (a min filter) are not part of the check: when a hairline vanishes both scores lose the size of
that letter, by up to 0.16 mm on FELL (FINE_DETAIL.md §8).
"""

import sys
from pathlib import Path

from PIL import ImageFilter

sys.path.insert(0, str(Path(__file__).resolve().parent))
import surface_detail as SD  # noqa: E402
import test_fit_words as T  # noqa: E402

LINES = [("WINTER", -1.6, T.INK, False), ("FELL", 1.6, T.INK, False)]
TOL = 0.12


def heights(words, grid, metric):
    lays = [SD.fit_text(w["text"], w["target"], grid, kind="line", metric=metric) for w in words]
    return lays, [la.height for la in lays]


def main():
    mesh = T.slab()
    soft = None
    for name, filt in [("as cut", None), ("fat", ImageFilter.MaxFilter(5)), ("soft", ImageFilter.GaussianBlur(3))]:
        gray, pmask = T.photo(mesh, LINES, filt=filt)
        face, grid, st = T.setup(mesh, gray, pmask)
        words = T.split_lines(face, grid, st, LINES)
        lays, h_cl = heights(words, grid, "centreline")
        _, h_dice = heights(words, grid, "dice")
        err_cl = [abs(h - T.CAP) for h in h_cl]
        err_dice = [abs(h - T.CAP) for h in h_dice]
        print(name, "centreline", [round(h, 3) for h in h_cl], "dice", [round(h, 3) for h in h_dice], flush=True)
        assert max(err_cl) <= TOL, (name, h_cl)
        if filt is not None:
            assert sum(err_cl) < sum(err_dice), (name, h_cl, h_dice)
        if name == "soft":
            soft = (face, grid, lays)
    face, grid, lays = soft
    reads, m = T.round_trip(mesh, face, grid, lays)
    print("read back", reads, m["stroke"])
    assert all(r["ok"] for r in reads), reads
    print("ok")


if __name__ == "__main__":
    main()

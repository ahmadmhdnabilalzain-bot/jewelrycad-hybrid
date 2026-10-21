"""Self-check for surface_detail.letter_mask and fit_text(metric="cleaned"): motif strokes in a word's band must
not size the word (offline, synthetic, known answer; issue #76 item 2).

On real faces the reader's band holds more than the word: CB13's crowns, Stark's shield border. The centre-line
score rewards covering the photo's skeleton, so it grew CB13's SECRET to 2.03 mm and Stark's WINTER to 1.43 (read
back EBNTER) in run 12 (FINE_DETAIL.md §8). The flat signet of test_fit_words carries WINTER over FELL at cap
1.10 mm, photographed with clutter drawn in the same ink:
- frame: a 0.25 mm shield border 0.85 mm off WINTER's top and FELL's bottom, its sides past the words' ends;
- both: the frame plus a crown of five spikes on a bar just past WINTER's end, on the soft (melted) photo.

The engine must:
1. on the clean photo, letter_mask keeps ≥ 90 % of the word strokes (it removes nothing that is a letter);
2. with clutter, the raw centre-line score is dragged by more than 0.5 mm on at least one word;
3. "cleaned" fits every word within 0.15 mm of 1.10 (0.12 is the clean-photo tolerance of test_fit_score;
   on the soft photo the crown fuses with WINTER's R and still adds 0.13);
4. a joined '[' frame round a word (Stark's shield: two bars and a side, out/stark_letters.png of run 15) has a
   letter's height and line but is long and nearly empty: it is dropped, every letter block is kept;
5. the frame FUSED to the word, as on Stark (run 15: the band is one component): thick bars across both ends,
   each touching an end letter and reaching past the cap line, joined by a hairline side outside the band, and
   neighbouring letters touching through hairline necks (melted serifs).
   letter_mask keeps ≥ 93 % of the letters (the necks are cut) and ≤ 5 % of the frame; with the hairline
   split and the in-band take-back switched off (thin=0, part_in=2) it keeps the whole frame (the run-15 state);
6. a word too faint to clean (Stark's FELL in run 18: one blob of four letters left, fitted at 0.35 against
   letters ≈ 0.75 tall) is fitted under RULES["clean_cap_min"] × its letters' height, so it falls back to the
   Dice fit of the whole band; a word whose letters survive does not;
7. a word broken into two runs by a gap wider than `gap` × cap (CB13's SECRET: its faint last letters sit 1.2 cap
   past the rest, so the run held 4 of 6 letters and the cleaned fit sized the word at 0.83, FINE_DETAIL §11):
   given the word's length, letter_mask keeps all six letters; without it, only the first four. A letter-high bar
   the same gap past the end of a full six-letter word stays out (the run is already as long as the word).
"""

import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, str(Path(__file__).resolve().parent))
import surface_detail as SD  # noqa: E402
import test_fit_words as T  # noqa: E402
from test_surface_detail import S_PX  # noqa: E402

LINES = [("WINTER", -1.6, T.INK, False), ("FELL", 1.6, T.INK, False)]
TOL = 0.15


def px(x, z):
    return (S_PX * x + 500, S_PX * z + 500)


def clutter(gray, crown):
    img = Image.fromarray((gray * 255).astype(np.uint8))
    d = ImageDraw.Draw(img)
    w = round(0.25 * S_PX)
    for a, b in [((-4.6, -3.0), (4.6, -3.0)), ((-4.6, -3.0), (-4.6, 3.0)), ((4.6, -3.0), (4.6, 3.0)),
                 ((-4.6, 3.0), (4.6, 3.0))]:
        d.line([px(*a), px(*b)], fill=T.INK, width=w)
    if crown:
        for k in range(5):
            x = 3.4 + 0.25 * k
            d.polygon([px(x - 0.1, -1.0), px(x + 0.1, -1.0), px(x, -2.4 + 0.15 * (k % 2))], fill=T.INK)
        d.rectangle([px(3.3, -1.1), px(4.5, -0.85)], fill=T.INK)
    return np.asarray(img.filter(ImageFilter.GaussianBlur(0.8)), float) / 255


def words_of(mesh, filt=None, kind=None):
    gray, pmask = T.photo(mesh, LINES, filt=filt)
    if kind is not None:
        gray = clutter(gray, crown=kind == "both")
    face, grid, st = T.setup(mesh, gray, pmask)
    return grid, T.split_lines(face, grid, st, LINES)


def bracket():
    """Six 0.8 × 1.1 mm letter blocks (0.25 mm strokes, a box each) in a row along u, and a joined '[' frame
    across both ends of the word and a side along it, joined (Stark's shield round WINTER): it has a letter's
    height and line, so only its length and emptiness tell it apart."""
    g = SD.Grid((0.0, 0.0), (8.0, 4.0), 0.025)
    U, V = g.centres()
    letters = np.zeros(g.shape, bool)
    for k in range(6):
        x0 = 1.0 + 1.0 * k
        box = (U >= x0) & (U <= x0 + 0.8) & (V >= 1.4) & (V <= 2.5)
        hole = (U >= x0 + 0.25) & (U <= x0 + 0.55) & (V >= 1.65) & (V <= 2.25)
        letters |= box & ~hole
    frame = (((np.abs(U - 0.6) <= 0.12) | (np.abs(U - 7.4) <= 0.12)) & (V >= 1.4) & (V <= 2.75)
             | (np.abs(V - 2.75) <= 0.12) & (U >= 0.6) & (U <= 7.4))
    return g, letters, frame


def fused_bracket():
    """bracket()'s six letter blocks with Stark's shield fused to them: 0.25 mm bars across both ends of the word,
    touching the first and last blocks and reaching 0.6 mm past the cap line, joined there by a 0.08 mm hairline
    along the word, and 0.08 mm necks between neighbouring blocks (counted with the letters): one component."""
    g, letters, _ = bracket()
    U, V = g.centres()
    letters |= (np.abs(V - 1.95) <= 0.04) & (U >= 1.0) & (U <= 6.8)
    frame = ((((U >= 0.75) & (U < 1.0)) | ((U > 6.8) & (U <= 7.05))) & (V >= 1.4) & (V <= 3.1)
             | (np.abs(V - 3.06) <= 0.04) & (U >= 0.75) & (U <= 7.05)) & ~letters
    return g, letters, frame


def split_word(shift=1.1, bar=False):
    """bracket()'s six letter blocks on a longer face, the last two moved `shift` mm on (gap 0.2 + shift); with
    `bar`, the six blocks in place and a 0.25 mm letter-high bar 1.3 mm past the last one (a border segment off the
    word's end). Returns (grid, letters, bar)."""
    g = SD.Grid((0.0, 0.0), (10.0, 4.0), 0.025)
    U, V = g.centres()
    letters = np.zeros(g.shape, bool)
    for k in range(6):
        x0 = 1.0 + 1.0 * k + (shift if k >= 4 and not bar else 0.0)
        box = (U >= x0) & (U <= x0 + 0.8) & (V >= 1.4) & (V <= 2.5)
        hole = (U >= x0 + 0.25) & (U <= x0 + 0.55) & (V >= 1.65) & (V <= 2.25)
        letters |= box & ~hole
    post = (U >= 8.1) & (U <= 8.35) & (V >= 1.4) & (V <= 2.5) if bar else np.zeros_like(letters)
    return g, letters, post


def main():
    g, letters, _ = split_word()
    L = SD.word_length("SECRET")
    on = SD.letter_mask(letters, g, "line", direction_deg=0.0, length=L)
    off = SD.letter_mask(letters, g, "line", direction_deg=0.0)
    kon, koff = float((on & letters).sum() / letters.sum()), float((off & letters).sum() / letters.sum())
    print("split word: kept with length", round(kon, 3), "without", round(koff, 3), flush=True)
    assert kon == 1.0 and koff < 0.7, (kon, koff)
    g, letters, bar = split_word(bar=True)
    kept = SD.letter_mask(letters | bar, g, "line", direction_deg=0.0, length=L)
    print("word + bar off its end: letters kept", round(float((kept & letters).sum() / letters.sum()), 3),
          "bar kept", int((kept & bar).sum()), flush=True)
    assert (kept & letters).sum() == letters.sum() and not (kept & bar).any()

    g, letters, frame = fused_bracket()
    one = SD.ndi.label(letters | frame, structure=np.ones((3, 3), bool))[1]
    old = SD.letter_mask(letters | frame, g, "line", direction_deg=0.0, thin=0, part_in=2)
    kept = SD.letter_mask(letters | frame, g, "line", direction_deg=0.0)
    lk, fk = float((kept & letters).sum() / letters.sum()), float((kept & frame).sum() / frame.sum())
    print("fused bracket: components", one, "old frame kept", round(float((old & frame).sum() / frame.sum()), 3),
          "letters kept", round(lk, 3), "frame kept", round(fk, 3), flush=True)
    assert one == 1 and (old & frame).sum() == frame.sum()
    assert lk >= 0.93 and fk <= 0.05, (lk, fk)  # the hairline necks (2 %) are cut by design

    grid, words = words_of(T.slab())
    fell = words[1]
    U, _ = grid.centres()
    us = U[fell["target"]]
    faint = fell["target"] & (U <= us.min() + 0.2 * (us.max() - us.min()))  # only the F came back
    fb = SD.fit_text("FELL", faint, grid, kind="line", metric="cleaned", direction_deg=0.0)  # as Stark records it
    dice = SD.fit_text("FELL", faint, grid, kind="line", metric="dice", direction_deg=0.0)
    ok = SD.fit_text("FELL", fell["target"], grid, kind="line", metric="cleaned", direction_deg=0.0)
    print("faint FELL: fallback", fb.clean_fallback, round(fb.height, 3), "dice", round(dice.height, 3),
          "| full FELL fallback", ok.clean_fallback, round(ok.height, 3), flush=True)
    assert fb.clean_fallback and abs(fb.height - dice.height) < 1e-9 and not ok.clean_fallback

    g, letters, frame = bracket()
    kept = SD.letter_mask(letters | frame, g, "line", direction_deg=0.0)
    print("bracket: letters kept", round(float((kept & letters).sum() / letters.sum()), 3),
          "frame kept", round(float((kept & frame).sum() / frame.sum()), 3), flush=True)
    assert (kept & letters).sum() == letters.sum() and not (kept & frame).any()

    mesh = T.slab()
    grid, words = words_of(mesh)
    for w in words:
        kept = SD.letter_mask(w["target"], grid, "line").sum() / w["target"].sum()
        print("clean photo", w["text"], "kept", round(float(kept), 3), flush=True)
        assert kept >= 0.9, (w["text"], kept)

    dragged = 0.0
    for name, filt, kind in [("as cut, frame", None, "frame"), ("soft, frame + crown", ImageFilter.GaussianBlur(3), "both")]:
        grid, words = words_of(mesh, filt, kind)
        raw = [SD.fit_text(w["text"], w["target"], grid, kind="line", metric="centreline").height for w in words]
        cl = [SD.fit_text(w["text"], w["target"], grid, kind="line", metric="cleaned") for w in words]
        print(name, "centreline", [round(h, 3) for h in raw], "cleaned", [round(la.height, 3) for la in cl],
              "kept", [round(la.kept_frac, 3) for la in cl], flush=True)
        dragged = max(dragged, max(abs(h - T.CAP) for h in raw))
        for la in cl:
            assert abs(la.height - T.CAP) <= TOL, (name, la.text, la.height)
    assert dragged > 0.5, dragged
    print("ok")


if __name__ == "__main__":
    main()

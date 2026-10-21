"""#194 before/after sheets: the render a design had before the rebuild next to its two catalogue options.

    uv run python tools/before_after.py OUT.jpg --before BEFORE.png --with-stones A.png --metal-only B.png \
        [--photo PHOTO.png] [--title "H1 (blind holdout)"]

One row of 1500 px tiles (ledger #53: sheets with tiles of 1500 px or more), each on the catalogue sweep:
[customer photo,] before, after with stones, after metal only. The before is the release the design was rendered
in before #194 (renders-gold-v1 for the gold designs, phase3-jobs-v2 for the blind jobs).
"""
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "engine"))
import render as R  # noqa: E402


def sheet(out: Path, before: Path, with_stones: Path, metal_only: Path, photo: Path | None = None,
          title: str = "") -> Path:
    tiles, labels = [], []
    if photo is not None:
        tiles.append(photo)
        labels.append(f"{title} customer photo".strip())
    tiles += [before, with_stones, metal_only]
    labels += [f"{title} before".strip(), f"{title} after: with stones".strip(), f"{title} after: metal only".strip()]
    return R.contact_sheet(tiles, out, cols=len(tiles), cell=R.SHEET_CELL, labels=labels, background=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--before", required=True)
    ap.add_argument("--with-stones", required=True)
    ap.add_argument("--metal-only", required=True)
    ap.add_argument("--photo")
    ap.add_argument("--title", default="")
    a = ap.parse_args()
    print(sheet(Path(a.out), Path(a.before), Path(a.with_stones), Path(a.metal_only),
                Path(a.photo) if a.photo else None, a.title))

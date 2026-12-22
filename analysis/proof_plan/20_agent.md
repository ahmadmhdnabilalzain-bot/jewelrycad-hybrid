# Brief 20: The jeweller agent, played by hand until it is strong enough

**Why:** ledger #79. The product is an agent that converts the photo to the STL, with a workspace that has Blender and every
tool installed. It is not run until it is proven strong. The first piece made this way (rg230, `agent/examples/`) went from
the photo to a signed-off STL and looks like the photo; the fixed builders had never produced that ring. What a work
session cannot do with these pages and tools, the agent cannot do either.

**Read first:** `agent/METHOD.md`, `agent/CHECKLIST.md`, `agent/skills/`, `agent/examples/scroll_ring.py`, `engine/bench/`.
`render/setup.sh` installs Blender for the pictures.

## For every session, on the pieces listed for it

For each piece: photo from the release named in `sets/known.yaml` (`gh release download`), then the METHOD, steps 1 to 7.
Deliver in `agent/pieces/<id>/`:

- `build.py`: the piece as a script like the example. Every number is read on the photo, or comes from a named trade
  rule; none comes from a designer's file of the same piece. That file stays closed until the sheet has been judged.
- `sign_off.json` and `sheet.jpg` (at most 150 KB), nothing larger. STL and 3DM stay out of git.
- `NOTES.md`, ten lines: elements counted on the photo, hidden sides decided, changes made for casting, what still differs.

**The contract of `build.py`** (so that the exam can rerun it; `agent/examples/scroll_ring.py` shows it):

```python
from bench.piece import Piece          # engine/ is on sys.path when the exam imports the file
def build(photo: Path) -> Piece:       # Piece(metal, stones, order, camera, photo_stones)
```

- `metal`: the finished casting(s), finger hole and seats cut, no stones in it. `stones`: `export.Stone` placements.
- `order`: `checklist.Order`; `design` is the id, `kind` is ring | bracelet | pendant | necklace | earrings (a bangle
  is a bracelet with `bangle=True`).
- `photo_stones`: `final_check.ReadStones(role, shape, count, size)` counted on the photo, never made from `stones`;
  `[]` when there are none.
- `build` uses the photo and code only: no designer file, no mesh or CAD file, no network. It writes and renders nothing.
  Pictures and `sign_off.json` come from a `main()` of your own.
- `sign_off.json` is the one `checklist.sign_off` wrote with that `photo_stones`, plus
  `"judged": {"same_piece": true|false, "worst_difference": "...", "build": "<digest>", "by": "by hand, not the product's judge"}`.
  The judge gets the digest from `uv run python tools/bench_exam.py --digest <id>`; change a script and the piece has
  to be judged again.
- A piece of someone else's design (the CB set) is not committed: keep its folder outside git and examine it with
  `--pieces agent/pieces --pieces <folder>`; the table marks it "outside git".
- Run it: `uv run python tools/bench_exam.py --out jobs/bench_exam/r1 [--only <id>]` (one table, `EXAM_TABLE.md`).

Then improve what the agent will hold: a technique you had to invent becomes a function in `engine/bench/` (or in the
CAD module that owns it) with a test, and a page in `agent/skills/`. A mistake you made becomes a line in that page.
**Three pieces that truly look like the photo and are signed off beat ten that nearly do.** Say plainly which do not.

| Session | Pieces first | Skill pages it owns |
|---|---|---|
| 01 general body | tools for everyone: snap a trace to the wire's real edges; stone and wire sizes in mm from the photo; the camera of a flat piece from a round stone; piece-independent parts of a build | `measuring.md` |
| 02 figures | panther, sunflower, dragon, mermaid | `figures.md` |
| 03 bracelets | glbr0031, CB20, glbr0013, CB21, N7 | `bracelets.md` |
| 04 pendants | neck10010, crossrod, CB10, CB16, gpd0006 | `pendants.md` |
| 05 earrings | CB17, earring122, CB18, N6 | `earrings.md` |
| 06 necklaces | necklace pieces from the training pairs, then name and station necklaces | `necklaces.md` |
| 07 filigree | openwork and lattice as `bench.wires` patterns; scrollband | `filigree.md` |
| 08 relief | rg112, stark, r46 | `relief.md` |
| 09 inlays | CB17's bars, cabochon and pearl pieces | `inlays.md` |
| 16 ring bands | rg158, rg168, rg188, rg190 | `shanks.md` |
| 17 ring heads | rg193, ring008, rg154, rg173, rg180 | `heads.md` |
| 13 proof runner | `tools/bench_exam.py`: reruns every `build.py`, signs off again, one table (piece, castable, notes, minutes, judged) | none |

## The judge

Never the builder. A fresh session or subagent gets the photo, the sheet and the sign-off only, and answers per element:
present, right count, right place, right shape; then "the same piece: yes or no" and the worst difference. Its answer goes
into `sign_off.json` under `judged` with the words "by hand, not the product's judge".

## Later parts of this brief (coordinator)

1. **Handbook for the model:** METHOD and CHECKLIST as the fixed instructions, skills loaded when needed, `knowledge/` read
   by tool. Small tools with clear errors; pictures returned to the model at each look.
2. **The loop** through the API with a turn, time and money limit per design, every step logged, no way to deliver a file
   that is not signed off. Built and tested against recorded answers, no paid call.
3. **The workspace:** one image with the engine, Blender and the fonts, one permanent volume for jobs and caches, on the
   founder's Runpod account. Price stated and a yes awaited before anything is created.
4. **The exam**, `agent/EXAM.md`.

**Ends when** exam part 1 is passed for every kind of piece.

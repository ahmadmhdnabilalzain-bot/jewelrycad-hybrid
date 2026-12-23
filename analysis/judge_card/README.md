# The judge's own exam

`agent/JUDGE.md` holds the card, the rule and the result table. Here are the tool that makes a known case and the readers' answers.

- `cases.py`: a designer's original and the photo it was sold with in, the pictures A, B, C and the card's text out; `--blur MM`
  melts the detail by a known amount, `--other-side` turns a ring half round when the camera picked its wrong side, `--soft-far PX`
  gives the photo a shallow depth of field that the pack must find again (`bench.lens`); every copy is drawn through the lens
  read on the true file. The originals
  are in the release `training-data-v1`; they judge the judge and are never used for building.
- `cases.py set`: many cases at once from committed builds, each negative with one planted fault (a quarter of the stones
  gone, an element missing, an extra one, a motif turned, a third too tall, a fault at the back). The "photo" is a small soft
  render of the unchanged build from a slightly turned camera, so the answer is exact. A true case is easier here than with
  a real photo, and the back fault cannot be seen in the photo, so the card as written may pass it.
- `cases/`: the packs, under random names. A reader gets one folder and nothing else. The answer key is not in the repository.
- `answers/`: every reading, word for word. `NAME__same_N.txt` is a case whose right answer is "the same piece", `NAME__not_N.txt`
  one that must fail. `engine/bench/test_judging.py` runs the rule over all of them.

How a round is run: make the cases into folders with names that say nothing; give each fresh reader `card.txt` and nothing else;
save the answer here; run the test. A true case that fails: look at its A.jpg first, the camera is wrong more often than the card.

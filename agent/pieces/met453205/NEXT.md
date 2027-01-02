# Met 453205, seal: what comes next (2 January 2027)

**Waits for a person who reads Arabic. Do not sign before they have answered.** Practice piece, not for sale: sacred names, the original is silver.

- Signed: shape f6158f20, both weights, castable. `build.py` and `writing.py` are newer (present shape e4dc2600 by my last report, NOT signed): places redrawn since, see NOTES.md.
- Give the reader `reader.jpg` (present shape, 16 red numbers) and `reader.md` (16 questions, English and Arabic). The Arabic of the questions is ours and nobody has checked it.
- Number 16: on the photo the hook's tip all but touches the long stroke below it. We drew them apart by 0.1 mm. The reader says joined or apart; nobody guesses.
- Places of the numbers on the photo, and the code: `DOUBTS` in `writing.py`; table in NOTES.md.

## After the answers
1. Mend `writing.py` letter by letter as answered. An unclear answer is asked again.
2. `engine/bench/test_traced.py` and `test_graver.py` green (in `engine/bench`, `PYTHONPATH=..`, with `-P`). They compare with the photo; they cannot judge a wrong reading.
3. Look at the new shape beside the photo, enlarged. Then sign ONCE, both weights: `.venv/bin/python tools/sign_record.py sign met453205=PHOTO`; count on half an hour.
4. Renew `sheet.jpg`, `hook.jpg`, `mended.jpg` from the signed file, and NOTES.md with the reader's answers.

Traps: the photo is not in git (`data/proof/in/`), fetch the Met's original again (address and checksum in photo.yaml). `hook.jpg` and `mended.jpg` show the shape before the last redrawing.

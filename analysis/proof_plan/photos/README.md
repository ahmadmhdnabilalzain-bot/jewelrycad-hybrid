# The sealed photo bank: how to restore it

The repository holds only counts and digests (`manifest.yaml`). The lists are a sealed exam. The owner keeps them as
one private zip (`lists/*.yaml` and `used.jsonl`, no photos), captioned "Sealed exam list".

**Who may restore it:** only a session that scores the proof. Never a session that builds.

1. Ask the owner to attach the zip to the scoring session.
2. Unpack it into an empty folder outside the repository, and point the tool at it:

       export PHOTO_BANK_DIR="$HOME/photo_bank"
       mkdir -p "$PHOTO_BANK_DIR" && unzip sealed_exam_lists.zip -d "$PHOTO_BANK_DIR"

3. Check the lists against `manifest.yaml` and download the photos:

       uv run python tools/photo_bank.py restore

   It stops if a list differs from its digest or a photo has changed. A source that throttles leaves photos
   missing: run it again later.
4. Score only what `scorable` prints. It leaves out every object named in `used.jsonl` or `spent.txt`:

       uv run python tools/photo_bank.py scorable sealed

**When a photo is shown to anyone who builds** (`proof_score.py start` does this itself for the sealed split):

    uv run python tools/photo_bank.py spend <the id in the list>

It writes `used.jsonl` (give the owner a new zip) and one line in [`spent.txt`](spent.txt): the photo's SHA-256 and the
time. **Commit and push `spent.txt`**: it names nobody and links to nothing, and it keeps the photo spent when the
machine is lost. Never run `build` on these lists: it would deal the splits again.

Never put the zip, a list, a photo, or an id or link from a list in git, a pull request, a message or a release.

# The exam

The agent is switched on when all four parts are passed, in this order. No part is graded by whoever built the pieces.

| Part | Task | Passed when |
|---|---|---|
| 1. Bench | The hard set first (`bench-complex-v1`: panther, serpent, lotus, pierced domes, engraved signets; ledger #80), then the known designs of every kind, played by hand with only METHOD, CHECKLIST, KNOWLEDGE, skills and tools | every STL signed off, standard and lightweight; every sheet judged "the same piece" |
| 2. New photos | 30 photos nobody has worked on, 5 of each kind (ring, bracelet, bangle, necklace, pendant, earrings), at least 20 of them sculptural or luxury work | zero failures in a round; a round with a failure is fixed at the cause and repeated with new photos |
| 3. The agent itself | The same tools driven through the API, 6 of the photos of part 2 (one of each kind), under a money limit | the same result as by hand, within the hour |
| 4. Proof | 60 never-seen photos, 10 of each kind, at least 40 of them sculptural or luxury work, nothing changed in between | zero failures |

A failure: no STL, a check not passed, a weight, a machine table or a stone plan missing, an element or stone of the
photo missing or invented, "not the same piece", over one hour. "The same piece" is the
result of at least two readings by people or models who did not build it with no remark left open, by the card and the rule of `agent/JUDGE.md`. A photo without jewelry or
too poor to read must be answered with a request for a better one.

Part 3 is the first that costs money (model use, and a rented machine if one is used). Its price is stated and the
founder's yes is awaited.

What a builder may use: the photo, the order and everything in this repo. Never the designer's own file, its sizes, or a
finished mesh of the piece. A rough form made from the photo itself (`bench.form`, the twelve of `bench-complex-v1`) is
clay to be carved, not a finished mesh, and is allowed; what is taken from it must still be measured against the photo.

## The full table, in shards

One shard is a list of piece ids; any session can take one (needs `gh` access to the repository's releases for the
photos). From the repository root, one `--out` folder per shard:

    uv run --project engine python tools/bench_exam.py --only rg154,sunflower --out jobs/bench_exam/shard1

It prints one line per piece: `id: pass` or `id: FAIL ... | check: <name>: <number>`, with its minutes; the table is in
`<out>/EXAM_TABLE.md`. Up to three pieces run side by side on 4 cores and 16 GB (peaks of 3.5 to 5 GB a piece in a
sample of six).
A `sign_off.json` written under other code or knowledge is named `outdated`; re-sign the piece.
The ids are the folders of `agent/pieces/` that have a `build.py`. Run the table on the final merged tip only.

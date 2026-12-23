# What is missing, ranked (2026-12-23, 08:15 UTC)

The target: one photo of any jewelry in, a castable checked gold STL + 3DM + spec sheet out, the same piece, two weights, within one
hour, by an agent alone. Proven on sealed photos with zero failures.

**Where we are, honestly.** Finished pieces by today's rules: **0**. Eleven counted as done before; no record says which shape the readers saw, so
none of those verdicts can be tied to the signed file (14, PC-02/03). They are not lost: each must be signed again and read again. No photo that
the builders had never seen has been finished within the hour. No piece has been cast in metal.

The audit read every line in 14 slices: 165 findings, 11 of them could let a wrong or uncastable piece out ([findings/](findings/)).

## The gaps, worst first

| # | What is missing | Why it blocks the target | State |
|---|---|---|---|
| 1 | **A path from a new photo to a build.** Every `build.py` was written by hand | nothing starts without a person | `bench.start` makes a first build in parts in 1 to 4 s (02), face-on views only; turned views and first depth in work |
| 2 | **The right shape.** 88 of 96 reader misses are shape, count, place or depth | a castable piece that is another piece is worth nothing | outline measured before any reader (01, AG-05), live bench (3 to 16 s a look), sculpting cage (page to come), sections for leaves; the pilot decides |
| 3 | **A castable check without holes** | an STL could pass and fail at the caster | 04 (sizes, drainage, held castings, walls) in its last full run; 05 (stones held, claws) open. **Until both are in, no "castable" is to be trusted** |
| 4 | **Verdicts that hold** | "same piece" could be passed by copied, thin or unseen readings | closed for new readings (10, 14); all pieces to be read again; judge cases on more than 4 designs to come |
| 5 | **Richness and crispness held against real files** | an almost empty ring passes every check; ours had 12 % and 33 % of a designer's surface | the shared designer files become the measured standard (#100), in work |
| 6 | **The agent connected to the app** | the app still starts the older pipeline | the way there and back exists and passes the app's own sale rule with both weights (09); not switched on until the agent is proven |
| 7 | **Time** | catalogue pictures alone take hours on 4 cores: 505 s a view at 3000 px | fastest setting being measured (09); a GPU is the founder's decision, with a price |
| 8 | **Kinds and settings** | "any jewelry" | in: box and other clasps, brooch pin, opening locket, trillion and wedge seats. Open: brooch end to end, chains that do not lie flat (03), kite, briolette, invisible setting (no published dimensions found) |
| 9 | **A reader of fine detail** (engraving, fine ornament from the photo) | luxury work lives there | SF-02 (11), next |
| 10 | **A real caster and a senior jeweller** | everything above is measured by us | the founder's step, once pieces are signed again |

## The order of work

1. Close 3 and 4, sign and read every piece again. That gives the first count to be trusted.
2. Pilot on `panther` (head) and `scrollband` (leaves) from the photo alone, by Opus 5.6 sessions; blind readers compare old, new and the
   designer's ([MASTER_BENCH.md](MASTER_BENCH.md)). If the new way does not clearly win, the plan changes before more is built on it.
3. Full runs on public photos with the clock on: photo in, both weights out, within the hour.
4. Only when 1 to 3 hold: the founder's own 11 photos (#97), then the sealed set.
5. Only then the API agent, the app switched to it, and anything paid.

What fixes alone cannot give: "better than a senior designer" stays unproven until a human senior judges finished pieces (#96, #100).

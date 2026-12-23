# Skill: moving parts: hinge, clasp, spinner (fidget, meditation ring), swivel, tremblant (en tremblant), articulated links, hanging charms, clearance and gap, cast in one or assembled

Decide first, for every part that moves: **what turns or slides, what stops it, and whether it is cast in place or
assembled from two castings.** A moving part with no stop and no retainer is not finished.

| Piece | Decide and build | Numbers, source | Wrong when |
|---|---|---|---|
| Anything **cast in one** that must stay free | a gap all round | at least 0.3 (`findings.MIN_CLEARANCE`; analysis/CONVENTIONS.md §5: a file with 0.039 is one solid piece; Materialise asks 0.3 in gold too, <https://www.materialise.com/en/academy/industrial/design-am/gold>) | parts fused; a gap closed by a sprue or support |
| **Hinge** (bracelet, bangle, locket, hoop) | odd number of knuckles, pin through all: `joints.hinge` | 3, or 5 from 12 mm (FCW-073); pin 0.8 in a 2.5 knuckle for links, 2.0 with wall 0.9 for bangles; cast knuckle wall gold or platinum 0.5, silver 0.75 (casting_rules `cast.wall.hinge_tube`) | two knuckles only; knuckle split by a short pin; no stop, so it folds through the body |
| **Jump ring**, charm eye | `findings.jump_ring` | inner 1.0 to 2.1, wire 0.6 to 1.0 (CONVENTIONS §5) | charm cannot turn: eye and ring in one plane |
| **Clasp** | [clasps](clasps.md): box, lobster (bought), toggle | tongue and safety as written there | tongue with no spring room; spring parts in 21k or 22k gold |
| **Swivel** ring (bezel turns over) | two bodies, a bought pin each side; `bench.swivel` | `Order('ring', bodies=2, swivel=True)` | head touches the band mid-turn; turn clearance is not measured by the check, so sweep it yourself |
| **Spinner** band (turns round an inner band) | inner band with a raised lip each side that holds the outer band; two castings, the second lip closed at the bench (judgement) | cast in place only with 0.3 each side. **No source** for an assembled one: start at 0.3 each side (ours: the gap our hinge knuckles are cut with, `findings.knuckle_clearance_cutter`; a design figure, not measured on a spinner) and let the workshop fit it, written on the spec sheet | outer band slides off, or cast touching |
| **Tremblant** (flower that shakes) | the head on a coiled or thin spring wire, bought or drawn, never cast soft; room all round it (judgement) | flexible or coiled stalks ([V&A O115384](https://collections.vam.ac.uk/item/O115384/), brooch about 1850, paste in silver); **no source** for the spring's size: design a seat for a bought spring, at the maker's size, named on the spec sheet, so the workshop fits it; `bench.coil` is for serpent bands, **no tool for a spring** | head rigid on a post; head hits the piece when it shakes |
| **Articulated links** (tennis, line, panel) | each link turns both ways; `joints.hinge`, `bench.links`, `cad.chains` | gap as above | row that only bends one way or not at all |
| **Hanging drops and charms** | `bench.hanging.hang` says where each comes to rest and whether it swings | bail through the point above the centre of mass | face turns to the body; drop jams on the frame |

**Polishing** takes up to 0.2 mm off a surface (`allow.finish.stuller`), so a polished gap ends wider than cast, a
polished pin and knuckle wall thinner. Model the wall that much over its floor where it is polished, never the gap
under 0.3. Tumbling inside a hinge does nothing: ream and pin after casting (judgement).

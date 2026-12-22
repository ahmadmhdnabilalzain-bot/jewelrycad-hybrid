# Proof plan: any jewelry image becomes a castable STL

Goal (ledger #74, #75): a photo of ANY jewelry becomes a castable, verified gold STL within one hour, and this is
proven, not claimed. This page is the plan of record. It replaces "fix the audit list and see".

## Where we stand (2026-12-22, measured)

| Question | Answer today |
|---|---|
| Which recorded photo readings are built as a whole piece? | **6 of 26 rings** (H1, H2, H3, H6, ring021, pavedome; the other 20 stop at a named missing part); **0 of 10 other pieces** (4 bracelets, 3 pendants, 2 earrings, 1 necklace: no builder for their kind). The planner used to accept all 26 rings by dropping what it could not build |
| Of the last full-CAD sample, how many were built? | 2 of 4 reached "render pending" (both rings), 2 stopped. No design has yet been delivered by the full-CAD engine through every check |
| What happens with a shape that no builder knows? | The job stops. There is no general way to build an unknown shape |
| Kinds of pieces in the 49 known test designs | mostly rings; no necklace is labelled |

A plan that is accepted is not a piece that is built, and a piece that is built is not a piece that casts.

## Why fixing the audit list alone does not reach the goal

1. Builders exist only for shapes somebody wrote. "Any jewelry" needs a **general path** for the rest.
2. Every test design was seen during development. Only **never-seen photos** can prove anything.

## Architecture that covers any photo

| Layer | Covers | Built from |
|---|---|---|
| 1. Exact CAD builders | shanks, heads, seats, pave, bails, posts, hinges, clasps, links, chains | `engine/cad/`, `engine/findings.py`, `engine/parts.py` |
| 2. General body | any metal shape without a builder: rebuilt as a clean, closed subdivision surface from the 3D sketch (never the raw sketch, ledger #59) | `engine/cad/sculpt.py`, new `engine/cad/freeform.py` |
| 3. Functional CAD on any body | stone seats, finger hole and size, bail, post, clasp are always exact CAD, also on a general body | layer 1 on layer 2 |
| 4. Final check on the delivered files | one body, walls, stones, size, weight, printable, castable; read back from the STL and 3DM | package A |
| 5. Photo match | an independent judge compares the piece with the photo; what differs goes back to the builder | `engine/cad/compare.py` |

A missing exact builder may lower a design to layer 2. It may never stop a design, and never hide a lost element: the
report names every element built by the general path.

## Who converts the photo (ledger #79)

An agent does, working as a senior jewelry designer: it looks at the photo, finds the camera, builds, lays the build over the
photo, corrects, and signs off against the casting standard. Layers 1 to 5 are the tools in its hand, not a fixed pipeline
that guesses the shape from words. Pages and tools: [`agent/`](../../agent/README.md), work: [brief 20](20_agent.md). It is
played by hand in the work sessions until it passes [the exam](../../agent/EXAM.md); before that no API agent runs.

## Stages, and what ends each one

| Stage | Work | Ends when |
|---|---|---|
| 1. Foundations | audit packages A, B, C, F, G (final check, stones, CAD builder, renderer, job flow) | merged, reviewed, own tests pass |
| 2. All kinds of pieces | briefs 01-19 below, in parallel, one cloud session each | every recorded reading of every kind gets a built piece that passes the final check offline |
| 3a. Known designs by hand | the agent's method on the hard luxury set first (brief 21), then the known photos of every kind (brief 20) | exam part 1: every STL signed off and judged the same piece by someone else |
| 3. Known designs | the 49 benchmark designs and the designer pairs, run in the sessions, no paid calls | zero failures in the final check; every photo-match failure has a cause and a fix |
| 4. Learning rounds | 30 never-seen photos a round, 5 of each kind (ring, bracelet, bangle, necklace, pendant, earrings), full path from photo to STL. Each failure is fixed at its cause; the next round uses new photos | one round with zero failures |
| 5. Proof | 60 never-seen photos, 10 of each kind, engine frozen, judged by someone who did not build it | **zero failures**, each within one hour |
| 6. Launch gate | `analysis/LAUNCH_GATE.md` | PASS |

Zero failures in 60 means, with 95% confidence, a true failure rate below 5%. 300 photos would bring that below 1%.
No finite test proves "every photo in the world", so the final check also runs on every customer order: a piece that
fails it is never delivered.

**A failure** is any of: no STL; STL or 3DM fails the final check; a stone or element of the photo missing; wrong size;
the photo judge says "not this design"; over one hour. A photo that shows no jewelry, or is too blurred to read, must be
answered with a request for a better photo; that answer is checked by a person's label made before the run.

## Money

Stages 1-3 use no paid calls. Stage 4 and 5 need one 3D sketch per photo (40 Tripo credits, about $0.40): about 1,200
credits a round and 2,400 for the proof, plus photo reading and judging. Asked for with exact numbers before stage 4.
A rented GPU helps only the renders; its price is stated before it starts.

## Work now (stage 2): one cloud session per brief

Rules for all: [RULES.md](RULES.md). Shared files (`engine/job.py`, `engine/cad/intent.py`, `engine/cad/plan.py`,
`engine/cad/types.py`) take only the few lines that call a new module.

| Brief | Topic | Owns |
|---|---|---|
| [01](01_general_body.md) | General body for any shape | new `engine/cad/freeform.py` |
| [02](02_figures.md) | Figures and organic shapes at designer quality | `engine/cad/sculpt.py` |
| [03](03_bracelets.md) | Bracelets, bangles, cuffs | `engine/cad/bracelets.py`, `engine/bracelet.py` |
| [04](04_pendants.md) | Pendants, brooch-like centres, bails | `engine/cad/pendants.py`, `engine/cad/pendant_intent.py`, `engine/pendant.py` |
| [05](05_earrings.md) | Earrings of every type, as pairs | new `engine/cad/earrings.py`, `engine/earring.py` |
| [06](06_necklaces.md) | Necklaces and chains | new `engine/cad/chains.py`, new `engine/cad/necklaces.py` |
| [07](07_filigree.md) | Filigree, lattice, cages | `engine/cad/filigree*.py`, `engine/cad/organic.py` |
| [08](08_relief.md) | Relief, textures, engraving, lettering | `engine/cad/relief.py`, `engine/texture.py`, `engine/surface_detail.py`, `engine/finish_surface.py` |
| [09](09_inlays.md) | Inlays, enamel, cabochons, pearls, coloured stones | `engine/inlays.py` |
| [10](10_reader_judges.md) | Photo reader and judges | `engine/understand*.py`, `engine/judge.py`, `engine/cad/compare.py` |
| [11](11_housekeeping.md) | Tests that cannot fail, documents, knowledge tables | package J |
| [12](12_photo_bank.md) | Never-seen photo bank | new `tools/photo_bank.py`, `analysis/proof_plan/photos/` |
| [13](13_proof_runner.md) | One command: photo to verdict, many machines | new `tools/proof_run.py` |
| [14](14_full_suite.md) | Whole test suite on the joined code | no engine file |
| [15](15_joints.md) | Hinges, clasps, jump rings, links that hold | `engine/findings.py`, `engine/parts.py` |
| [16](16_ring_bands.md) | Ring bands and shanks of every type | `engine/cad/shanks.py`, new `engine/cad/shank_*.py` |
| [17](17_ring_heads.md) | Heads, clusters and stone rows | `engine/cad/heads.py`, `engine/cad/rows.py`, `engine/complex_seats.py` |
| [18](18_pictures.md) | Pictures that look photographed, in time | `engine/render*.py`, `render/library.py` |
| [19](19_changes_and_reports.md) | Customer changes, casting reports, job-flow leftovers | new `engine/changes.py`, `engine/field_report.py`, `engine/escalate.py` |
| [20](20_agent.md) | The jeweller agent: method, standard, tools, skills, exam | `agent/`, `engine/bench/`, `render/bench_look.py` |
| [21](21_luxury.md) | Luxury and sculptural pieces: the hard set, two weights, machines, stone plan (ledger #80 to #84) | `agent/`, `engine/bench/` |
| [22](22_rehearsal.md) | Dress rehearsal: a fresh session plays the agent on one never-seen photo, only the repo, one hour | `agent/pieces/<its name>/`; then the page or tool that failed it |
| [23](23_design_brief_and_learning.md) | The item read, its rules on the table, lessons that come back (ledger #86) | new `engine/bench/brief.py`, `tools/lessons.py` |

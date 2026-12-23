# Brief 21: Luxury and sculptural pieces, delivered the way a factory needs them

**Why:** ledger #80 to #84. The simple pieces are warm-up. What counts is a panther, a serpent, a lotus, a pierced dome, an
engraved signet: photo in, castable STL out, that a stranger calls the same piece.

**Read first:** `agent/METHOD.md`, `agent/KNOWLEDGE.md` (how to ask the knowledge), `analysis/COMPLEX_BENCHMARK.md` (the
set, its readings, the gaps found), `analysis/pairs/GROUP_figurative.md` (how designers build figures).

## How a sculptural piece is built

1. **Split it on the photo:** what is sculpted (animal, figure, petal, drapery) and what is engineered (finger hole,
   shank, seats, pavé field, lattice, hinge, clip, lettering). A third of the hard set has nothing to sculpt.
2. **Clay for the sculpted part only.** A generated form (12 of the set are already paid for: release `bench-complex-v1`,
   `CB*.glb`; no new credits) or a form modelled in `engine/bench`. Clay is never the piece: it has the volume, not the
   detail, and its stones, pavé and eyes are melted.
3. **Fit the clay to the photo's camera**, as `bench.camera` does for a ring, before anything is judged.
4. **Carve what the clay lost,** from lines traced on the photo: eyelids, nostrils, lips, ears, whisker dots, claws, scale
   and feather rows, folds, petal edges. Sharp where the photo is sharp. Mirror what is a mirror pair.
5. **Engineer the rest exactly:** finger hole, shank, seats cut into the real surface, stone by stone, with beads.
6. **Open the back** for weight, the way designers do (`engine/lighten.py`, `engine/cad/sculpt.py`), then sign off.

## Who builds which

| Session | Pieces, hardest question first | Tool and page the agent gets from it |
|---|---|---|
| 01 | the clay tools for everyone; pavé on a sculpted surface (`bench/pave.py`) | `bench/clay.py`: load, fit to the camera, mirror, carve and raise along traced lines, sharpen an edge, blend into a shank; `sculpting.md` |
| 02 | CB01 Panthère ring | `figures.md` |
| coordinator | CB03 hedgehog | `sculpting.md` |
| 10 | CB05 tiger | `figures.md` |
| 03 | CB21 panther cuff, CB22 double snake cuff | `bracelets.md` |
| 13 | CB23 floral cluster bracelet | `bracelets.md` |
| 11 | CB04 double lion ring | `figures.md` |
| 12 | the photo bank: luxury, Turkish and museum pieces nobody has built | none |
| 04 | CB16 Panthère pendant, CB15 Lalique head | `pendants.md` |
| 05 | CB17 Panthère tassels, CB18 chandeliers | `earrings.md` |
| 06 | necklaces: a collar with a sculpted centre | `necklaces.md` |
| 07 | CB11 lattice bombé, CB07 pierced leaf band, CB10 openwork sphere | `filigree.md` |
| 08 | the machine table (below), then CB08 mermaid signet, CB13 intaglio, CB14 acanthus | `machines.md`, `relief.md` |
| 16 | CB02 Serpenti coil, CB09 lotus between the finger | `shanks.md` |
| 17 | the stone guide (below), then pavé on a sculpted surface: CB06 skull, and the heads of CB01 and CB21 with 02 and 03 | `stones.md`, `heads.md` |
| 13 | the exam on this set (first job), both weights, machine and stone answers in its table | none |

Finish the simple piece on the bench now if it is within an hour; do not start another.
**One hard piece that is truly right beats five that nearly are.** Say plainly what is still wrong.

## What every finished piece states (sign-off, spec sheet, exam table)

- **Two versions, standard and lightweight**, each its own STL, 3DM and complete sign-off. Same look, same seats. If gold
  cannot be taken out safely, say so with the reason; never two equal files with two names. Above 5 g a
  reason is not enough since 2026-12-23: the lighter one is built (agent/METHOD.md; `bench.finished`: "standard only").
- **The weight as cast** of each: grams of gold for the ordered karat from the written file, the stones' weight apart, and
  the total. With it the grams after polishing, and the gold to melt with its feeders, each marked as an estimate with its
  source.
  **How (session 13):** `from bench import versions; versions.two_versions(piece, out_dir)` writes `standard/` (the
  piece as built), `lightweight/` (or the reason why not) and `versions.json`; the exam calls the same code.
- **The machines:** see below. "Castable" without a machine is not an answer.
- **The stones:** cubic zirconia unless the order says otherwise, set before or after casting, and why.

### The machine table (session 08)

The ten or so machines gold factories really use for resin and wax patterns, and the casting machines behind them.
`knowledge/expert/gold_production/printer_profiles.yaml` has nine printers, from search excerpts: check each against the
maker's own data sheet, correct it, add those that are missing (wax jetting and DLP lines common in Turkey, Italy, India,
China), and drop what factories do not use. For each: pixel or spot, layer, smallest wall, wire, gap and engraving that
survives, build size, castable material, source and date. For casting machines: method (vacuum, pressure, centrifugal),
flask size, temperature, thinnest section they fill per alloy, stone-in-place yes or no. Then
`engine/bench/machines.py`: `table(metal, order)` measures the piece's thinnest wall, wire, gap, detail and size once and
answers per machine: yes, or no and exactly what is too small and where. A value without a source says so.

### The stone guide (session 17)

`agent/skills/stones.md` and the check behind it (`engine/stone_policy.py` owns the rules): when stones go in before
casting (in the wax or resin) and when after; what changes in the seat, prong, bead, gap, investment, burnout, flask
temperature, quench and plating; which sizes, cuts and settings are never cast in place; zirconia worked through fully,
diamond and the others as the table already in `knowledge/expert/stone_types`. The seat in the STL must be the one the
chosen way needs. The factory page of the spec sheet says it step by step.

## Rules

As brief 20: numbers from the photo or a named rule; the judge never built it; this repository is public
and the hard set's designs and photos belong to others, so for CB pieces only `sign_off.json` and `NOTES.md` (what worked,
what did not, in words) are committed. `build.py`, traces and pictures stay in the session until the owner decides where
they are kept. The technique itself, without the design, is committed as a tool and a skill page. No paid call, no workflow run. New techniques become tested functions in `engine/bench/` and a skill page.

**Ends when** the whole hard set is signed off in both versions and an independent judge calls every piece the same piece.

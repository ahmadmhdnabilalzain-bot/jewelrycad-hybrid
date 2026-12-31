# The knowledge, and how to ask it

**Grades of a figure** (one definition; `knowledge/source_grades.yaml` grades the sites):
**A** measured by us, a standard, a patent, a textbook, a trade school or a laboratory, the page opened (museum records
with sizes count as measured). **B** the maker's or caster's own data sheet, opened. **C** everything else, any search
result not opened included: a range, never a bare figure, and **ask the caster** or **measure** before it decides the build.

**One answer per question.** `knowledge/decisions/` holds the decided figure for what breaks a piece or loses a
stone; `ask` and `brief` do not show the rows it replaces. A new source that disagrees changes the decision or is listed
under it, never stands beside it.

**Never answer a trade question from memory.** Ask:

    python -m bench.know "bead size for 1.3 mm pavé stones"          (from engine/; as the agent: the `ask` tool)
    python -m bench.know --kind tool "seat for an oval stone"        only the functions that build or check it
    python -m bench.know --map solitaire                              one kind's decisions, in order (tool `map`)
    python -m bench.know --rows solitaire_claw_count                  decided rows by name (tool `rows`)

For a kind with a map, **read the page first**: the `brief` tool gives, after the brief, every decided answer of
the piece's kinds in order (`python -m bench.know --page pave_eternity bezel`). `ask` only for what is not on it;
what neither has is an open question.
In a map, `only: [bracelet]` on a place prints it on the page of such a piece only; other pieces get its rows named
by key at the end. A full region page (turkish, gulf, islamic) takes a new row this way, on its own map.

Every answer gives its file and line. A number that goes into a piece is written with that place beside it, or with the
photo it was measured on. If nothing fits, ask once more in other words, and then say "not in the knowledge": decide like
a jeweller on the safe side, and write the decision in the notes. An invented source is worse than an open question.

## The order of authority

1. **The photo and the order:** what the piece looks like, its size, its metal, its stones.
2. **`rule`:** what this engine decided. The designers' production files won over the books where they disagreed.
3. **`recipe`:** how a kind of piece is put together, and the names of things.
4. **`research`:** sourced trade values, with their confidence. L means one weak source.
5. **`lesson`:** what was measured on earlier pieces.

## What to ask at each step

| Step of the METHOD | Ask about |
|---|---|
| 1 Look | the name of the shank, head, setting, technique or motif you see: its definition and usual sizes |
| 3 Sizes | stone sizes that exist for the cut; carat for a size; ring, bangle and chain sizes; posts, bails, clasps |
| 4 Construction | the recipe of the kind of piece; the `tool` that builds each element; how designers built the like |
| 5 Build | prong, bezel, bead, channel and gap for this stone size; wall and wire floors for this gold |
| 6 Finish | open backs and the lightweight version; feeders and thick places; what the printer and the caster can hold |
| 7 Hand over | the stone plan (before or after casting), densities and weight, hallmark, the files a factory needs |

## Where it lives

| Subject | Owner |
|---|---|
| Setting stones: prongs, bezels, pavé, channels | `knowledge/expert/bench_setting/` |
| Stones: cuts, sizes, carats, proportions | `knowledge/expert/gems_settings/` |
| Stone kinds: heat, hardness, before or after casting | `knowledge/expert/stone_types/` |
| Gold: alloys, floors by karat, printers, hallmarks, factory files | `knowledge/expert/gold_production/` |
| Casting: feeders, flask, resin, shrinkage, defects | `knowledge/expert/metals_casting/` |
| Sizes and bought parts: rings, wrists, chains, posts, clasps | `knowledge/expert/sizing_findings/` |
| Names, styles, techniques, proportions | `knowledge/expert/design_vocabulary/` |
| Composition, carving order and anatomy, lettering, hidden sides, weight, finish | `knowledge/expert/design_vocabulary/design_craft.yaml` |
| Build recipes per kind of piece, step by step | `knowledge/expert/cad_workflow/` |
| What designers really do, measured on their files | `analysis/CONVENTIONS.md`, `analysis/pairs/GROUP_*.md` |
| How the agent works, techniques, mistakes made | `agent/METHOD.md`, `agent/skills/`, `agent/pieces/*/NOTES.md` |

**Adding to it:** one fact in one place, in the file that owns the subject, with its source, date and confidence. Then a
question to `engine/test_know.py`, in the words someone would ask it. A question that finds nothing useful there is a bug.

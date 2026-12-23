# Knowledge exam, round 1: is the pool enough for senior work?

**Verdict: no.** The pool can make most pieces castable. It cannot yet make them well designed.
It gave 208 of 307 marks (68 %), and 12 of 60 cases could be answered in full.

Pool examined: commit `389ab52`, 2026-12-23. `knowledge/exam` was not read. The cases stay private, so they can test the
next round too.

## Method (keep it the same next round)

1. 60 cases with 307 marks were written and hashed before the pool was opened. The hash was unchanged at the end. About
   half of the marks are the examiner's trade judgement; the numbers come from trade sources, many read as search excerpts.
2. Each case got at most 6 questions through `ask`, one `brief`, and the pages these name. The examiner's own knowledge
   did not count.
3. A mark is given or not given. A mark with two parts needs both. A number passes if it lies in the sourced range, or if
   the pool names its source and the value works in the trade.

**How exact this is.** The marks were graded in one pass by one examiner. A last check added 8 marks to 7 cases, all from
answers read late. The working record holds a total for every case but not a file and line for every mark, so read the
total as good to a few points. The verdict does not depend on them. Next round, record every mark with its line.

## Marks by topic

| Topic | Marks | Share | Cases answered in full | Cases under half |
|---|---|---|---|---|
| Casting, weight, polish | 28/30 | 93 % | 4 of 6 | 0 |
| Shanks, galleries, backs | 24/30 | 80 % | 2 of 6 | 1 |
| Completing hidden sides | 16/20 | 80 % | 1 of 4 | 0 |
| Filigree, openwork, granulation | 22/31 | 71 % | 1 of 6 | 0 |
| Stone settings | 37/53 | 70 % | 2 of 10 | 2 |
| Lettering and relief | 12/20 | 60 % | 0 of 4 | 1 |
| Sculpture (animals, figures, plants) | 29/51 | 57 % | 1 of 10 | 3 |
| Hinges, clasps, findings | 18/32 | 56 % | 0 of 6 | 3 |
| Proportion, period, region | 22/40 | 55 % | 1 of 8 | 4 |
| **All** | **208/307** | **68 %** | **12 of 60** | **14** |

The pattern: strong where a number decides, weak where an eye decides.

## Where the pool leads to a wrong piece (6 cases)

| Line | What it says | What goes wrong |
|---|---|---|
| `agent/skills/pendants.md:170` | A brooch pin lies 1 mm over the centre of weight | The trade puts it in the upper third. A heavy brooch tips forward on cloth |
| `agent/CHECKLIST.md:30` | Light reaches the back of every transparent stone | Opens the back of foiled, closed-back settings. The pool knows these at `knowledge/expert/design_vocabulary/techniques.yaml:306` and `knowledge/expert/gold_production/karat_min_dimensions.csv:34` |
| `knowledge/expert/design_vocabulary/techniques.yaml:360` | Turkish, Middle-Eastern and Indian work is one "regional filigree" style | Three traditions get one look. Two cases |
| `knowledge/expert/bench_setting/engine_defaults.yaml:148` | A fragile stone shown with prongs gets 6 prongs | Changes the design, and is wrong for an emerald cut, which is held at its corners. Line 156 of the same file says V-prong corners |
| `agent/CHECKLIST.md:45` | "Repeats are equal" | Makes a living, graduated row look mechanical. `agent/examples/lotus_collar.md:14` says the opposite: no two alike |
| `knowledge/expert/bench_setting/rules_casting_design.csv:44` | An overlap of 0.06 mm is accepted as a joint | Weak for thin leaf and twig work. Its own source asks for 0.15 |

## Numbers that contradict each other

| Topic | Values |
|---|---|
| Line bracelet hinge | Cast in place (`engine/joints/tennis.py:1`) or links as separate bodies (`knowledge/expert/cad_workflow/recipes.yaml:167`). Some services refuse interlocked parts (`knowledge/expert/metals_casting/vs_designer_files.csv:22`): ask the caster first |
| Pave gap | 0.05 (`knowledge/expert/cad_workflow/tools.yaml:125`) or 0.10 (`agent/skills/stones.md:97`) |
| Pave bead | 0.43 to 0.65 (`analysis/CONVENTIONS.md:54`) or 0.35 to 0.45 (`agent/skills/stones.md:92`) |
| Prong for a 1 ct round | 1.0 to 1.3 (`knowledge/expert/metals_casting/casting_rules.csv:49`) or 0.85 (`knowledge/expert/cad_workflow/tools.yaml:160`) |
| Metal under a flush stone | 0.67 x its depth (`knowledge/expert/bench_setting/rules_bezel_channel_flush.csv:24`) or depth + 0.2 (`knowledge/expert/gems_settings/README.md:251`) |
| Hinge pin | 2.0 to 2.1 (`knowledge/expert/sizing_findings/vs_designer_files.csv:14`), 1.0 (`knowledge/expert/design_vocabulary/techniques.yaml:38`) or 0.8 (`knowledge/expert/cad_workflow/tools.yaml:364`), without saying which piece needs which |
| Drain hole | 0.8 (`agent/skills/filigree.md:28`), 2.0 (`knowledge/expert/metals_casting/vs_designer_files.csv:8`) or 2.5 (`knowledge/expert/metals_casting/resin_printing.csv:49`) |
| Polishing loss | 0.1 (`agent/skills/relief.md:56`), 0.10 to 0.15 (`knowledge/expert/design_vocabulary/techniques.yaml:28`), 0.2 (`knowledge/expert/bench_setting/rules_prong_head.csv:25`) or 0.3 (`knowledge/expert/gems_settings/settings_prong_bezel.csv:166`) |
| STL face limit | 500,000 (`knowledge/expert/cad_workflow/production.yaml:55`) or 5,000,000 (`knowledge/expert/gold_production/engine_defaults.yaml:253`) |

## The ten gaps that matter most

1. **Composition.** No rules for a leading element, its supports, rhythm, empty space or lines that flow into one another.
   Graduation and variation exist only inside one worked example, which its own reviewers called not luxury work yet
   (`agent/examples/lotus_collar.md:70`).
2. **Regional and period styles as building rules.** Gulf bridal, Ottoman and Turkish, kundan and meenakari, art deco and
   art nouveau are one-line markers at best. An agent needs layout, sections, setting, back and finish for each.
3. **The human figure.** Nothing on proportions, stance, how cloth folds and shows the body, or the anatomy of a skull.
4. **Animal faces and wings.** Muzzle and eyelids are marked as not solved (`agent/skills/figures.md:127`). Feather groups,
   manes in large locks and what tells one species from another are missing.
5. **Less common settings.** Fanned tapered baguettes, woven trellis heads, scalloped halos and large cabochons. Invisible
   setting has rail sizes, but no warning that it needs specially cut stones and no alternative to offer.
6. **Findings beyond rings.** Cufflinks are absent as a design. Missing: where a brooch pin sits, when it needs two stems,
   which way the catch opens, and how a collar follows the neck.
7. **Limits for wearing.** No grams an ear can carry (`agent/CHECKLIST.md:37` asks for it without a number), and no rule for
   balancing a top-heavy ring or for the space beside a wedding band. Briefs lack weight figures for most ring types.
8. **Lettering as design.** The pen's thick and thin in Arabic, the shape of its dots, when a seal is mirrored, optical
   centring, and asking the customer when a word, above all a sacred one, cannot be read.
9. **The back as part of the design.** The checklist wants hidden sides to look designed (`agent/CHECKLIST.md:44`), but
   nothing shows how: a gallery that suits the style, undersides of wings and links, a matching finish.
10. **Planning the finish.** Which parts are polished before they are joined, and where matte is right because a mirror
    cannot be reached. The contradictions above belong here too: one number for each use.

**Finding what is there.** `ask` matches words, not meaning. Questions in design words (rhythm, top-heavy, empty space)
mostly return unrelated tool pages. New design pages need the words an agent would use in their titles.

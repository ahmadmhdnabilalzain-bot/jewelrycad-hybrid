# Brief 02: Figures and organic shapes at designer quality

**Why:** customers send panthers, mermaids, dragons, flowers and leaves. The founder's verdict on the last sample was
"30 to 40% of the shape".

**Own** `engine/cad/sculpt.py` and its tests. Start from the branch `claude/melted-caps` (read it, port what is sound).
- Faces, scales, hair, feathers, petals and claws must stay crisp at ring scale and still cast.
- Pave on a figure: a clean carrier surface under the stones (`engine/surface_pave.py`), stones not floating or sunk.
- Compare with the designer files of the training pairs only.
- Find what makes it slow; a figure must be built in under 10 minutes on 4 cores.

**Ends when** mermaid, panther, dragon, sunflower, crouched figures and at least 5 more organic training designs build as
closed castable solids, each with a before/after sheet against photo or designer file, and the list of what still differs.

**Handed over from the packages (2026-12-22):** KNOWDATA-08 (`packages/G.md`): a heavy figure or dome is only weighed, never
opened from the back to save gold. Add the back opening, with the least wall kept and measured.

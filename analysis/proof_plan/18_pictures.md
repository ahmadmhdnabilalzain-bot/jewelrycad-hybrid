# Brief 18: Pictures that look photographed, in time

**Why:** the customer buys from the pictures. Plain bands, pave beads and small stones still look computer-made, and the
full catalogue on one machine probably does not fit beside the CAD in the hour.

**Do:**
1. Measure first: seconds and memory of the four check views and of each catalogue view at full size on this machine's
   processor. Write the table; no estimate.
2. Several machines on one catalogue: `engine/render_schedule.py JOB --shard i/n` and `--collect` exist, no workflow calls
   them. Wire them in the engine workflow (do not dispatch it), and let `--collect` update `job_report.json` too.
3. Looks: large flat metal has one even tone; small stones are grey with speckle; white gold is pale on its lit side. Real
   studio light, tiny polish marks and edge wear are allowed in the material, never a change of the shape.
4. The black mark under the head in the underside view of the solitaire: find what it is.
5. The gate: a plain white solitaire measures 0.129 against a limit of 0.12 for metal contrast. Calibrate on plain white
   pieces of every kind; planted faults (`engine/test_render_check.py`) must still be refused.
6. A blue or green zirconia still renders as sapphire or emerald (`render/library.py` `coloured_gem`).

Owns: `engine/render*.py`, `render/library.py`.

**Ends when** the measured time of a full delivery fits the hour on the stated machines, and one piece of each kind has
before and after pictures that a reviewer who did not make them calls photographed.

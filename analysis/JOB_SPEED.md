# Job speed: no Tripo band fit under a whole-ring rebuild (#282)

Some regions rebuild the **whole ring** as clean CAD at the ordered ID: `bypass` (#245), `bar_ring` (#241) and
`pave_dome` (#231). Before this change, `job.ring_geometry` still ran the `shank` step on the Tripo mesh and fitted
its band to the order (`step_shank`), and then the region threw that band away.

## Change
- **`escalate.replaces_ring(spec, regions)`** returns the region that will rebuild the whole ring from the unfitted
  AI band, else None. It reads the region plans only (`wants_pave_dome`, `bypass.plan`, `bar_ring.plan`), so it does
  no geometry work.
- **`job.ring_geometry`:** when that region is planned, `shank` is recorded as `ok / n/a` with `replaced_by` and no
  band is fitted. The job status stays `ok` (`summarise`), and `verify.undeliverable_steps` does not object.
- **Fallback:** if the regions step then rebuilds no whole-ring region (`whole_ring` in its report is empty, or the
  step failed), everything from the shank step on runs again on the symmetric mesh with the band fitted, exactly as
  before. A delivered bore is never left unfitted.
- **`channel_band` keeps its fitted band**, even though it also rebuilds the whole ring. It reads the band thickness
  off the band that `step_shank` fits at the recommended thickness (N3: 1.78 mm fitted, 1.88 raw AI), so skipping
  the fit would add 1.8 % metal to save 9 s.

## Measured
Local `tools/launch_gate.py run`, the cached `gate-meshes` (0 Tripo credits), 4 cores. Main `f3a8973` and this branch
ran side by side, so both columns shared the CPU. Every run made 2 attempts: the render step is a stub in this
container, so `render_quality` fails and the ladder tries once more. Both sides are affected the same way.

| design (region) | `shank` step, main → PR | gate run, main → PR | delivered output, main → PR |
|---|---|---|---|
| N4 (bypass, main path) | 267.7 s + 21.4 s → 0 | **676.0 → 463.6 s (−31 %)** | ID 17.319 → 17.319; 277.565 → 276.891 mm³; 18k 4.30 → 4.29 g |
| fivestone (bar_ring, main path) | 8.9 s + 2.2 s → 0 | 373.4 → 369.9 s | **identical**: 240.311 mm³, 3.72 g |
| N3 (channel_band, with the skip; withdrawn) | 8.8 s → 0 | 321.9 → 319.2 s | 242.225 → 246.572 mm³, 3.75 → 3.82 g: **not kept** |
| pavedome (pave_dome, the escalation's region; `job.run_job(regions=['pave_dome'], cut_seats=False)`, run alone) | 15.0 s → 0 | 388.9 → 392.1 s (noise) | recommended **identical**: 443.582 mm³, 6.88 g; lightest 437.2 → 437.0 mm³ (6.78 → 6.77 g); castability WARN on both |

pavedome's full gate run was stopped. Its attempt 0 (the plain path, before the ladder reaches `pave_dome`) spent
**over 47 min in `seats`**, setting the reading's 200-stone pavé on the Tripo metal. Two pavedome jobs side by side
were also killed by the container's memory limit (about 7 GB each). So pavedome was measured on the `pave_dome`
region directly, main first and then this branch.

On N4, fivestone and N3, verify gave the same verdicts on both sides: design_match, ring_id, weight, stone_seats and watertight pass, castability
WARN, and judge the same.

### N4's 0.68 mm³
- **The source:** `bypass._measure_width` reads the AI wire under the finger. It gets 2.578 mm on main's fitted band
  and 2.572 mm on the symmetric AI mesh at its nominal scale (bore 16.91, `scale_policy: nominal`).
- **Size of the difference:** 6 µm on a 2.57 mm wire, about a fifth of a 25–50 µm printer's resolution, and
  0.0105 g in 18k.
- **Which reading is truer:** the 2.572 is the unaltered AI reading. On main, the fit had already reshaped the band.
  Measuring at the mesh's own bore reads 2.569, so that would not bring the two closer.
- **Castability:** WARN on both, but for a different reason. Main warns on flow (2 abrupt thick-to-thin steps). The
  PR warns on one 0.245 mm wire patch under the 0.25 engine floor, which is above the fail floor (designer gauges
  0.18–0.25).

## Not done here (next speed-ups)
On a whole-ring rebuild, `seat_detect` (70 s on N4, 72 s on pavedome), `seats`, `gallery` and `inlays` also run on
metal that is then thrown away. Their outputs are dropped too, except the inlay solids, which a whole-ring rebuild still carries into
the 3DM. Skipping them is a bigger change of output, so it needs its own issue. Also, `verify.check_stone_seats` reads the
`seats` step. The larger cost is elsewhere: on a pavé dome, the escalation reaches `pave_dome` only after attempt 0
has paved the Tripo dome (over 47 min). A pavé dome reading (`escalate.wants_pave_dome`) could go to `pave_dome` on
the main path, the way bypass and bar rings already do (`MAIN_PATH`).

## Reproduce
```
uv run python tools/launch_gate.py run --id N4 --dir <gate-meshes dir> --out <out>
```
Do this once on main and once on this branch, then compare `job/attempts/*/job_report.json` (the `shank` and
`regions` steps, `output.volume_mm3`) and `verify.json`.

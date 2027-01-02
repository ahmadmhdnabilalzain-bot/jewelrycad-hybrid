# App order → jeweller agent → delivery

The joint for findings JB-01 to JB-09. New module `engine/handed_over.py`; `engine/contract.py` calls it. The old
pipeline stays the default for `stage: build` until the lead switches it.

## Who works the job, until the app may call a model

A Claude session plays the agent. No runner change, no model call:

1. The app's build ends as `finalizing` (or the lead starts it by hand).
2. `contract.py prepare --run-id R --job-dir D` writes the agent's job folder `D` from the app's order.
3. The session works `D` with the jeweller workshop and hands over (`engine/jeweller`).
4. `engine/handed_over.py D [--version lightest]` draws the catalogue renders, on any machine with Blender.
5. `contract.py deliver --run-id R --job-dir D` checks `D` and sends it to the app.

Later the runner does step 3 itself. The adapter reads only the folder, so it does not care who made it.

## In (JB-03): `params` → `D/order.json`, `D/photo.png`

| App | Agent | Rule |
|---|---|---|
| `piece_type` | `kind`, `bangle` | `engine/pieces.py`; bangle → `bracelet` + `bangle`; `auto` → from the reading |
| `size` ring | `inner_diameter_mm` | `job.target_id_mm` |
| `size` length | `length_mm`; bangle: `inner_diameter_mm` = length / π | |
| `karat`, `stone_type` | `karat`, `stone` | stone `null` → `cz` |
| `gold_colour` | `colour` | `null` = as in the photo: the reading's, else left out |
| `variation` | its picture is `photo.png` | its spec is not used |
| `changes` | `wishes: [{id, text}]` | gold, karat, stone, size and version changes are applied to the order; the rest go as written |
| `weight_version` | not the agent's | it picks which version's files are the deliverables |

A field that cannot be mapped is an error, never dropped.

## Out (JB-02): `D/result.json` + `D/handover/try_N` → the app's build result

| App | From | Rule |
|---|---|---|
| `deliverables` stl, 3dm, pdf | `standard/` or `lightweight/` | the ordered version |
| the other version's files, `FACTORY.md`, `sheet.png` | try folder | uploaded now; the app cannot show them until WB-03 |
| `weights` | both STL volumes × density (`weight.exact`) | 14k to 22k; `recommended` = standard, `lightest` = lightweight; **both are owed**, a folder without one is refused with `lightweight_reason` |
| `renders`, `renders_metal_only` | the delivered STL + stone placements, `render.render_job`, 4000 px | until they exist `deliver` refuses and the order stays `finalizing` |
| `comparison_*.png` | the hand-over's six `pictures/` | to compare only, never sold as renders |
| `checks.castable` | `sign_off.json` of the delivered version | the checker's own record |

Refused, with the reason, before anything is uploaded: a folder whose `order.json` differs from the app's order; a
missing file; a sign-off that is not castable; a weight that does not match the sign-off.

## Statuses and answers (JB-06)

| `result.json` status | Report to the app |
|---|---|
| `delivered` | `done` |
| `needs_better_photo` | `needs_attention` with `needed` as the reason |
| `standard_only` | `finalizing`; the message says the lighter version is owed |
| `not_finished`, `cannot_be_made` | `cannot_be_made`: the app treats it as `finalizing` plus an urgent alert; `needed` is for us, never shown (founder row 50; payload agreed with slice 13) |

Each wish is answered `{text, applied, note}` in `handover.json` `changes`. No answer counts as not applied. If no wish
of the latest request can be applied, the report is `unchanged` and the customer keeps the design.

## A change round (JB-04)

A delivery copies the accepted `build.py`, `reading.yaml` and order to `accepted/`. Saved work keeps `accepted/` across
orders. `prepare` puts `accepted/build.py` and `reading.yaml` on the bench with the wishes, so the session edits the
accepted piece. It does not start from the photo.

## Progress (JB-08) and the other commands (JB-09)

`Progress` also reads the agent's `state.json` and `handover/try_*`. `deliver` accepts either kind of job folder.
`field_report` gets the same `job_report.json` the old path writes: the adapter writes it.

## What slice 01 (`engine/jeweller`) must change

`new_job` with wishes and an accepted `build.py`; `hand_over` takes an answer per wish into `handover.json`;
`result.json` `folder` relative to `D`; `factory.page` must not crash on stones (AG-02); forms booked through the hook
in `handed_over` before they are bought.

## What the web app must change (slice 13)

- **WB-01:** nothing for one version: the adapter sends today's shape.
- **WB-03:** accept and show `versions: {recommended|lightest: {stl, 3dm, pdf}}`, `lightest_reason`, `factory_page`,
  `comparison`; all production files only after payment.
- **WB-04:** an `other` kind with a longest side. The agent's command line needs it too (slice 01).
- **WB-07:** keep the reading only for the choices page; decide whether variations stay; keep change rounds.

## Not solved here

The renders' time. Measured on 4 cores, one view of the one-stone test ring: 505 s at 3000 px, 854 s at 4000 px. A
delivery is 16 views per version: about 3.8 hours (2.2 at 3000 px), far over the founder's hour (row 72). A GPU is the
founder's decision.

Still to come: hashes of the signed-off files and the checked order in `handover.json`, so that a swapped file or an
edited `order.json` is refused (asked of slice 01).

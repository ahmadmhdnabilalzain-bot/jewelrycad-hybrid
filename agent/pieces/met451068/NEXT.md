# Met 451068, earring: what comes next (2 January 2027, 01:45 UTC)

**Signed and castable: `shape.py` (1ce4348b), both weights. Judges 3, 5, 7: luxury not yet. The rebuild is drawn in `wip/shape.py`: NOT built whole, NOT signed.**
`next.patch` is the older half step (crumbs only); `wip/shape.py` already holds all of it. Use the patch only if the WIP is given up.

## The joint list (judges 3, 5, 7), one rebuild with all of it
Keep: 33 flutes, outline, domes with grains, seams, hang, hollows, the straps' twist. Place = function in `wip/shape.py`.

| | Asked | Place | State in the WIP |
|---|---|---|---|
| 1 | Crumbs away everywhere, back and sides too; look at each slit in close-up | all; `_closed_up` fills slits under 0.13 | 3 to 23 small slits a casting are still filled (`check.py` lists them). NOT looked at in close-up |
| 2 | Flutes: round backs, no flat top; groove a thin dark line opening towards the lower band; one bright pinched point each at the widest line | `cup`, `ROUND_TO OPENS PINCH SOFT FOLD` | round, groove opens below. The bright point is WEAKER than the photo's |
| 3 | Hook drawn in the sheet's pictures, own 1:1 drawing with sizes, reference STL "bent from wire, do not cast"; no step at the sleeve's mouth | `hook`, `sleeve`, `LINE` | decided and drawn (below); drawing and STL NOT made |
| 4 | Cage straps: no slab in the gaps, thinner behind, sides rounded so wires are seen | `_bar`, `BASE` | done; the outline is still a little toothed |
| 5 | Sleeve: crisp turns to the very top | `sleeve` | done |
| 6 | Ball: lower rings twisted wire, no cogs; twisted wire over the bare lower half, smaller windows there | `top`, `_garland`, `_window`, `DEEP` | done |
| 7 | Tail: no cut edge under the three balls; grains touch and hide the post | `drop` | grains done; a faint line is left on the barrel's shoulder |
| 8 | Lower cage's small discs: lower, overlapping, on the collar, no free edge that catches | `_cage`, `INWARD SHINGLE`, `lower_cage` | overlap; they still lean out a little and two show a small notch |
| 9 | Two loose discs: thinner, against the domes, no stalk, edges broken | `_laid`, `DISC6 DISC3` | done. DISC6 stays 3.2 out: at 3.3 and more a 0.06 mm feather edge |
| 10 | Upper rope unbroken, discs in front, no plain band under it | `cup`, `_cage(over_rope)`, `ROPE_TOP` | done |
| 11 | Washing: the standard's throats as wide as the light one's (1.2 to 1.5) | `_bossed` (`wide`) | the standard now uses the light one's room; throats NOT measured again |

**Weight** (castings checked one by one, not the joined file): standard 13.19 g (signed 14.61), light 12.85 (14.05). With hook 0.62 and sleeve 0.08: 13.9 and 13.5 an ear.
Standard / light: top .81/.77, upper cage 1.34, cup 5.92/5.73, lower cage 1.23, drop 3.90/3.79. Light saves only 0.34 g: the floor of 0.62 stops it.
**Walls**: judge 5 measured 0.18 round the ball's windows and 3.5 mm2 under 0.3 in the top part; asked: 0.40 in wax, or say where not and why. NOT measured again.

## The hook, decided by the lead (2 January)
Hard drawn 1.0 wire, full to its end, no thinned foot. Round its straight part a 0.37 twisted wire is wound (solder it), about 15 turns, 1.74 across; the photo's sleeve is 1.69 to 1.75.
The wire stands about 2 mm deep in the ball's neck, wall over 0.5. Ring 13.8 across outside (measured, not 14.4). Both are bought wire: two rows in `making.yaml`.
Bending: 14 g is 0.14 N at 6.4 mm: about 9 MPa in 1.0 wire. No source for the yield of soft 21k was found: do not write a factor as proven.

## Done and proven
Every casting (standard; light: top, cup, drop; the cages are the same) passes drain, hollow wall, blind hole, narrow hole and feather edge in `check.py`. One warning: the drop has no 2 mm way out, as in the signed one.
`wip/wip.jpg`: photo beside the parts as drawn, slits not closed. It is a working picture, not the signed metal.

## Next step
1. `git merge` nothing: work from `wip/shape.py`. Mend 2, 7, 8; look at 1; measure 11 and the walls.
2. Copy it over `shape.py`. In `build.py`: pop `sleeve` beside `hook`, both into `findings` and the outline; the remark with `FOOT_R` and `SEATED` must go (both names are gone).
3. Full `castings()` of both weights, then all of `final_check.check_mesh`. Crops of 1, 2, 4, 5, 6, 7 beside the photo to the lead BEFORE signing.
4. Sign; renew `form.jpg`, `details.jpg`, close-ups from the signed file; `making.yaml` in the format of `agent/MAKING_YAML.md` on `claude/night-how-made` (with `engine/bench/making.py`, `test_making.py`); delete `wip/`, `next.*`, this page.

## Commands, from the repository's root
- `.venv/bin/python -P agent/pieces/met451068/wip/check.py drop light`: one casting, 1 to 3 minutes. Run it first.
- `.venv/bin/python -P agent/pieces/met451068/wip/look.py out.jpg flutes,ball,hook`: about 4 minutes.
- Both weights built whole, with checks: about 10 minutes. Signing: `.venv/bin/python tools/sign_record.py sign met451068=PHOTO`, with `--trial` first; 20 to 25 minutes each time.

## Traps
- Photo and cut-out (`data/proof/in/`) are NOT in git. Fetch the Met's original again (address and checksum in photo.yaml); `build.py` refuses any other picture. `look.py` needs `cut.png`, the same photo with its ground cut away, 2744 x 2744.
- Two faces under 0.13 mm apart that open less than 60 degrees are filled with facetted plugs: those are the crumbs. Open the corner or bed it in a round wire.
- The sign-off names only the worst wall. A close-up counts only from the signed file.

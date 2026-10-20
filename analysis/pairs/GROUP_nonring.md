# Non-ring playbook: photo + main size → cast STL (bracelets, pendants, earrings)

Built from 7 decoded pairs: `glbr0013`, `glbr0020`, `glbr0031`, `gpd0006`, `neck10010`, `earring122` and `crossrod`.
Each pair has its own JSON and MD file in this folder. Scripts are in `scripts_nonring/`:

| script | what it does |
|---|---|
| `census.py` | shell census |
| `render.py` | 3-view splat renders |
| `slice.py` | section polygons and holes |
| `gap.py` / `gap_kd.py` | shell clearance |
| `rod_contact.py` | hyperboloid fit |
| `gen_md.py` | renders the JSON to MD |

All values are in mm.

## 0. What the designer actually ships (all 7)

- **Metal only.**
  - No stones, chains, ear hooks, beads or lobster clasps.
  - The jump ring is modelled only when it is the piece's own bail (key, crossrod).
  - Seats are implied by frames, prongs and bezels.
- **Primitives are not booleaned.** Frames, prongs, blocks and rods are separate closed shells that overlap or only touch. Union them before weighing (the plain sum overstates by 5–20 %).
- **Multi-part pieces are exploded:**
  - links sit in a grid;
  - station segments stay at their true X and alternate segments are offset 5.00 in Y;
  - clasp parts are separated.
- **Moving joints are left for the bench:**
  - tab bars are stock length with a line-to-line eye;
  - rivet pins are left unpeened;
  - one jump ring is left 0.039 from fusing.

  If the engine casts anything pre-assembled, it must add clearance (≥ 0.3).

## 1. Reading the photo

1. **Classify.** The class decides what is geometry and what is a finding.

   | class | modelled | not modelled |
   |---|---|---|
   | line bracelet | links + clasp | — |
   | station bracelet | stone bar | chain, spacers, lobster |
   | pendant | head + bail | chain |
   | earring | drop | hook, bead, jump ring |

2. **Count the repeats:**
   - stations around the ellipse (31, 25, 15);
   - shape cycle (0013: oval, pear, emerald, heart, round);
   - rods (15).
3. **Name each stone cut** and assign a calibrated size.
4. **Read the joint type from what is visible between stones:**
   - flat bar → bar-link hinge (0013);
   - stones edge to edge in boxes → box tab hinge (0031);
   - tilted stones that look continuous → rigid groups of 3 plus rivet pivots (0020).

## 2. Scale: no ruler, so anchor on standard parts

| anchor | how | seen in |
|---|---|---|
| stone size | prong centres sit on the girdle outline. Round: prong-circle Ø ≈ stone. Princess: corner prong centre is 0.6 out on the diagonal | 0013 round 3.99 → 4.0 · GPD 5.0 |
| px/mm from a front-centre stone | stone px ÷ stone mm; then ellipse major axis ≈ bracelet diameter, and C = πD gives a check on the station count | 0031: D/pitch 10.7 ⇒ 33 pitches ≈ 31 stations + clasp · 0013: 57 mm D |
| proportion of the whole | key length/head 3.0 (photo 2.93); hoop big/small 1.57; rod L/d 17 | key, 122, crossrod |
| findings of known size | French hook about 18–20 mm ⇒ hoop about 20 mm; chain link ≈ rod Ø | 122, crossrod |
| **ordered length** (main size) | only line bracelets turn it into geometry: `N = round((L − clasp_len) / pitch)`. For stations and pendants it goes to the bought chain | 0031, 0013 vs 0020, GPD |

## 3. Primitives the engine needs

| primitive | parameters (designer values) |
|---|---|
| **basket setting** | bottom frame z 0–0.8 + top frame (0.8–1.3 thick), 1.0–2.5 apart, light hole ≈ 0.35–0.5 × stone, frame outer ≈ stone − 0.3 (fancy) |
| **prong** | Ø 0.50 (≈3 mm stone) · 0.60 (≈4) · 0.70 (5–6 fancy) · 0.84 (4 round) · 1.07 (5 princess) ≈ 0.2 × stone; ball tip ≈ 1.1 × wire; rise 0.47 × stone above the upper gallery |
| **box link (heavy tennis)** | top frame = stone outline, 1.2 thick; 4 posts 1.07 × 0.92 rising 2.8 above it; bottom frame 2.5 below |
| **bar-link hinge** (0013, light) | blocks 2.6 × 2.3 × 1.2 at ±1.70 from the setting centre; bar 0.70 × 0.65; eye line-to-line |
| **tab hinge** (0031, heavy) | blocks 2.13 × 2.03 × 0.96 at ±2.03; tab 1.00 × 0.80 × 6.93 stock; eye hole 1.00 × 0.80 |
| **rivet pivot** (0020, new) | eye disc OD 2.5, 0.9 thick; hourglass hole 0.90 waist / 1.10–1.16 mouths; pin Ø0.80 × 1.0 on the next segment at the same X; terminal pins at both bar ends for the chain |
| **solitaire pendant head** | upper square gallery 1.13 s / 0.65 s × 1.2; lower 1.08 s / 0.68 s × 1.0, 1.0 below; 4 corner prongs 0.21 s |
| **V bail** | two wires ≈1.1 × 0.91, splayed ±0.8 → ±1.75, loop void 2.8 × 3.6, fused to the gallery back by a 2 × 1 × 1.2 block |
| **ring bail** | flat ring 2.2 / 1.0 / 0.7 on 2 lugs + loose jump ring (key); or Ø1.0 wire ring ID 2.0 on a 1.7 × 1.8 × 2.3 post, in the face plane (crossrod) |
| **melee bezel** | OD ≈ 1.55 × stone, seat ≈ stone − 0.05, light hole ≈ 0.55 × stone |
| **openwork disc head** | rim 0.6 wall, full depth; front lattice 0.5–1.2; beads Ø0.5; **open back** |
| **lattice tube hoop** | rounded band 3.0 × 2.1 (≈ 0.15 × OD), edge rails ≈0.5, mesh wire 0.26–0.6; top eye ID 1.6, wire 0.8 |
| **ruled-rod bundle** | N rods Ø d, length 17 d, tilt ≈33°, waist r = 0.97 · d / (2 sin(π/N)), so neighbours just touch (gap 0.001–0.006) |

## 4. What repeats with size, and what stays fixed

| piece | repeats with the ordered length | fixed |
|---|---|---|
| line bracelet (0031, 0013) | identical link × N (pitch 5.3 heavy princess; ≈6.5–7.3 bar-link) | link, hinge, clasp (clasp carries 2–3 stations) |
| station bracelet (0020) | nothing; chain per side = (L − 60 − clasp) / 2 | bar = n_stones × 3.99, in rigid groups of 3 |
| pendant (GPD, key, crossrod) | nothing; chain is metadata | head and bail |
| earring (122) | nothing | hoops (20.7 / 13.2), eye |

## 5. Ordered recipe (engine)

1. Classify the piece and list the findings to omit.
2. Detect repeats, stone cuts and count; fix the stone sizes (anchor table §2).
3. Build one unit: setting, then hinge or joint, then bail.
4. Resolve N from the main size (line bracelets only); bar or chain split for stations.
5. Clasp: stone-set box clasp sized by link width (line bracelets), else none.
6. Layout:
   - production: grid or exploded, joints unassembled;
   - optional assembled preview with ≥ 0.3 clearance.
7. Repair:
   - union per body;
   - drop debris;
   - close or open gaps < 0.3;
   - flag walls < 0.3–0.45;
   - convert cm to mm when the max extent is < 8.
8. Sanity weight (18k): station bar 3.6 g · solitaire head 1.1 · key 1.6 · lattice drop 1.7 · light line 10.3 · heavy tennis 30.9 · solid rods 21.9.

## 6. Corrections to `CONVENTIONS.md` / earlier notes (from these pairs)

- **0020 joints are rivet pivots, not ring-and-loop or jump rings.** Each of the 4 joints is a Ø0.80 pin in a Ø0.90 hourglass eye, with matching X to 0.01. Two terminal pins anchor the chain.
- **GPD V-bail ears are about 1.1 × 0.91 wires,** not "strip 0.95 × 2.72"; 2.72 is the splayed bounding width.
- **The key bezel seat is 1.12–1.15,** so the stone is about 1.2, not about 1.5.
- **0031 posts measure 1.07 × 0.92** at mid-height (the earlier 1.24 × 1.15 includes the flare).
- **Tab and bar length is stock, cut at the bench:** a straight bar in assembly would collide with the next link's own block (0031: 6.93 vs 5.3 pitch; 0013: 8.13 vs about 7).
- **Interlock clearance:** the earring hoops ship with **0.62** (safe), the key ring with 0.039 (unsafe). Keep the rule at ≥ 0.3.
- **New rule: ruled-rod tangency** (crossrod).

## 7. Confidence

- **H:** findings omission, repeat-not-scale, joint geometry (0020, 0031), GPD head, crossrod geometry, key proportions.
- **M:**
  - stone sizes (seats only, cuts from the photo);
  - 0031 stone 4.5–5.0 (the post positions leave a 4.2 clear width, so the seat notching is not modelled);
  - rivet-peening intent;
  - 0013 eye fit (slice noisy; taken from notes C).
- **L–M:** bar-link pitch and bracelet lengths (from photos only; no assembled file).
- **L:** earring stripe construction (plating vs geometry).

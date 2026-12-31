# Pool count, 100 fresh questions (merge-d, 30 December)

**Missing: 50 %** as the agent asks. The founder's limit is 2 to 3 %. The pool is far from it.

Columns are fits / weak / missing, in questions (10 a kind, so also per cent overall).

| kind | first ask | as the agent asks | best of two asks |
|---|---|---|---|
| solitaire | 1 / 1 / 8 | 3 / 2 / 5 | 4 / 2 / 4 |
| pavé and eternity | 0 / 0 / 10 | 0 / 0 / 10 | 0 / 2 / 8 |
| bezel and signet | 1 / 5 / 4 | 2 / 5 / 3 | 4 / 3 / 3 |
| openwork and scroll | 0 / 2 / 8 | 1 / 2 / 7 | 1 / 3 / 6 |
| sculpted head | 1 / 0 / 9 | 1 / 1 / 8 | 1 / 1 / 8 |
| pendant | 1 / 3 / 6 | 3 / 4 / 3 | 4 / 4 / 2 |
| earring | 1 / 0 / 9 | 3 / 2 / 5 | 3 / 3 / 4 |
| necklace and chain | 0 / 1 / 9 | 2 / 3 / 5 | 2 / 3 / 5 |
| bracelet and bangle | 5 / 2 / 3 | 6 / 2 / 2 | 7 / 1 / 2 |
| casting and finishing | 3 / 2 / 5 | 3 / 5 / 2 | 3 / 5 / 2 |
| **all 100** | 13 / 16 / 71 | 24 / 26 / 50 | 29 / 27 / 44 |

- **first ask**: the question as written, `know.ask`, what `know.answers` keeps. 53 of 100 said NOT IN THE POOL.
- **as the agent asks**: a second wording only after NOT IN THE POOL, as the tool tells the agent to.
- **best of two asks**: a second wording for every question that did not fit. Kinder than the agent; the ceiling.

## How it was counted
- Pool: commit 643a5ca (lead branch merged in). Questions: `pool_count_questions.tsv`, committed before any was asked.
  Second wordings: `pool_count_second.tsv`, written after the first answers were seen.
- No `--kind` filter and nothing hidden.
- fits: a number or rule one can build by, for this kind and size, with a source (a tool's own range counts).
  weak: part of it, no source, or one example. missing: nothing, or another kind's answer.
- One scorer, judged by hand. A second scorer would move some weak ones either way.
- How independent: no page of knowledge/ or agent/skills was opened for this job before the questions were committed,
  and the pool-1 and pool-2 lists were not opened. But this session had earlier merged the masters and craft pages,
  shortened six decision answers and added one bead size, so it had seen parts of the pool.
- Checked afterwards against the 891 strings of the earlier lists: no exact repeat. Two are close in topic to a
  pool-1 question (C05 lobster clasp for a 4 mm chain, G02 bangle hinge knuckles) and were kept; without the two,
  missing as the agent asks is 50 of 98.
- The new open_questions entries change no `ask` answer (the same 100 asked again).

## Every question
F fits, W weak, M missing: first ask, then second wording.

| id | 1st | 2nd | question | what came back first | what the second wording added |
|---|---|---|---|---|---|
| S01 | M | F | For a 6.5 mm round solitaire with four claws, how far should the pavilion point stay above the inside of the shank? | only the gallery rail page | culet at least 0.5, designers 0.8 |
| S02 | M | M | How much narrower should a solitaire shank get just under the head than at the bottom, for a 1 carat stone on a size 6 ring? | nothing | no taper under the head |
| S03 | M | M | At what angle do the claws of a six claw solitaire lean in from the gallery to the girdle of a 7 mm stone? | claw count only | no lean angle |
| S04 | M | F | On a tulip head solitaire with an 8 x 6 mm oval, how high above the finger should the table of the stone sit for daily wear? | nothing | solitaire head 3.8-8.5 above the finger |
| S05 | M | W | For a 5 mm princess solitaire, how thick is the V claw metal that wraps each corner? | nothing | claw thickness by stone width, not a V claw |
| S06 | F |  | Where does the lower gallery rail of a basket head sit, as a height between the culet and the girdle, on a 6 mm stone? | upper rail in the middle third |  |
| S07 | M | M | How wide a gap should be left under a solitaire head so a straight wedding band can sit flush against it? | toi et moi ring (other kind) | child's necklace page (other kind) |
| S08 | M | F | What claw tip shape and diameter suits a 0.3 carat round in a delicate solitaire? | nothing | claw 0.70 for 3-5 stones, ball tip |
| S09 | W | W | For a cathedral solitaire, how high up the head do the shoulders meet it for a 6.5 mm stone? | shoulders 20-35 deg, one file's arms at r 13 | no meeting height for the stone |
| S10 | M | M | How is a 10 x 8 mm emerald cut solitaire kept from leaning and turning on the finger: what bottom width and shank weight? | nothing | nothing |
| P01 | M | M | On a 2 mm wide band, what is the largest pave stone that still leaves enough metal at both edges? | nothing | no largest stone for a band width |
| P02 | M | M | In a full eternity ring of 2 mm stones, how much gap must stay between neighbouring girdles so the ring does not crack when worn? | nothing | no gap for an eternity ring |
| P03 | M | M | How far down the sides of the finger should pave go on a half eternity so it can still be resized by two sizes? | nothing | coverage words only |
| P04 | M | M | For U-cut pave on a 1.8 mm shank, how deep and how wide is the U cut between two stones? | channel tool (other setting) | no U cut size |
| P05 | M | M | How is the number of stones chosen for a size 7 full eternity of 2.5 mm rounds so the last one closes evenly? | nothing | no count rule |
| P06 | M | W | In a three row pave band 4 mm wide, how much are the rows offset from each other and what stays between rows? | one-row pave only | gap 0.05-0.15; no row offset |
| P07 | M | M | What claw diameter for shared claws between 3 mm stones in an eternity ring? | CAD tool names | CAD tool names |
| P08 | M | W | How thick must the band be under 1.3 mm pave so the seats and holes do not break through the inside? | no number for pave | 0.40 plate under melee, flagged against 0.8 |
| P09 | M | M | Where stones of a pave field grade in size from 1.5 to 1.0 mm, how much may two neighbours differ before the eye sees a step? | nothing | nothing on pave grading |
| P10 | M | M | What holds the end stone of a pave row where the row stops on a tapering shoulder? | figure-ring pave stop (other question) | nothing |
| B01 | M | F | For an oval 10 x 8 mm cabochon in a full bezel, how high does the bezel wall rise over the girdle edge? | nothing | cabochon bezel about 0.33 x stone height |
| B02 | M | M | What taper in degrees should the outside of a bezel have on a 6 mm round so it looks light but sets well? | nothing | no taper angle |
| B03 | M | M | How wide are the openings of a half bezel on a 7 mm round, in degrees of the girdle left bare? | bead sizes (other) | no opening width |
| B04 | W | W | Under a bezel set cabochon, how wide should the seat ledge be and should the back be open? | wall base 0.45, lip 0.25 | same; no ledge width or back rule together |
| B05 | W | F | On a men's oval signet of 14 x 12 mm, how thick is the table so it can be hand engraved 0.5 mm deep? | engine parameter plate 1.4 | plate 1.25-1.4, groove 0.2-0.5 deep |
| B06 | W | F | How is a heavy signet ring hollowed from the back: what wall under the engraved face and at the sides? | plate and cavity, no side wall | hollow 1.6, plate 1.1-1.4, sides 0.9-1.5 (measured) |
| B07 | F |  | How wide should the bottom of the shank be on a signet with a 16 mm head, size 10? | men's signet bottom width 5.0 (measured) |  |
| B08 | W | W | Should a signet table be flat or domed, and by how much is a domed one crowned over 13 mm? | flat or slightly domed, no crown | same |
| B09 | M | M | What border width is left round an intaglio on a cushion signet face? | nothing | no border width |
| B10 | W | W | For a flush set 2.5 mm stone in a signet band, how thick must the band be and how far below the surface does the table sit? | table flush; thickness only for a channel | table level for flush; no band thickness |
| O01 | M | M | In a pierced scroll band, what is the thinnest a scroll arm may be where it curls free of the others? | nothing | nothing for a scroll arm |
| O02 | M | M | How large a touching area do two scrolls need where they meet so the joint does not break? | nothing | nothing for scrolls |
| O03 | M | W | How should a scroll taper from its root to its eye: what ratio of width? | animal ratios (other) | end ball or taper; no root-to-eye ratio |
| O04 | M | F | In openwork on a 6 mm wide ring, how much solid rail stays at each edge of the band? | nothing | lattice shank rails 0.8-1.6 |
| O05 | W | W | How small can a pierced hole be in a 1.2 mm thick plate and still cast and polish clean? | one bow's holes 0.45-0.72; letters 0.4 | letter openings (other kind) |
| O06 | W | W | In a filigree pendant of 30 mm, what wire is the outer frame and what wire the inner curls? | tool defaults 0.28 / 0.7, no source | gauge names without numbers |
| O07 | M | M | Should openwork walls be bevelled or straight through, and by what angle are they opened to the back? | nothing | azure under stones (other) |
| O08 | M | M | How is a dome of openwork over a finger stopped from snagging clothing and hair? | nothing | nothing |
| O09 | M | M | How much of the surface of an openwork bangle may be open before it bends in wear? | nothing | nothing |
| O10 | M | M | For milgrain along the edge of a scroll, what bead diameter and spacing? | nothing | nothing |
| H01 | M | M | For a lion head ring 18 mm wide, how deep must the carving around the eyes be to read at arm's length? | nothing | nothing |
| H02 | F |  | How thick should the walls be when a sculpted animal head on a ring is hollowed from inside? | wall 0.45-0.6, or 1.1 for a thick body |  |
| H03 | M | W | What is the thinnest an ear tip or horn tip of a ring figure may be so it survives wear? | nothing | ram horn 0.07 of head length near the tip; no wear floor |
| H04 | M | M | How far may a sculpted head stand above the finger on a ring worn every day? | nothing | engagement ring height (other kind) |
| H05 | M | M | How is fur texture cut on a panther ring: groove width, depth and direction? | nothing | nothing |
| H06 | M | M | For a serpent wrapping twice round the finger, what body diameter at the neck and at the tail tip? | nothing | nothing |
| H07 | M | M | How are stone eyes of 1.5 mm set into a sculpted animal head: bezel, beads or gypsy? | bar setting (other) | figure proportions |
| H08 | M | M | Where do the shoulders of a figural ring meet the band so there is no step against the neighbouring fingers? | nothing | nothing |
| H09 | M | M | How much should a small human face on a ring be exaggerated in relief compared with true proportions? | nothing | nothing |
| H10 | M | M | How wide may a sculpted ring head be across the knuckle before the fingers cannot close? | nothing | other pieces |
| N01 | F |  | Where is the bail placed on an asymmetric pendant so it hangs level? | centre of mass under the bail (our rule) |  |
| N02 | W | W | What is the usual height of a solitaire pendant with its bail for a 6 mm stone? | one princess pendant measured | nothing |
| N03 | M | W | How thick should a 25 mm coin style disc pendant be so it does not feel cheap or bend? | nothing | at least the wall floor, rim or dome |
| N04 | W | F | What inside size must a bail have to take a 3 mm curb chain with its clasp? | end ring passes the clasp by 0.5-1.5 | bail inside 0.5-1.5 over the widest part |
| N05 | W | W | How much may a large pendant weigh before it pulls a 1.5 mm chain out of shape? | no maker gives a limit; pull test | same |
| N06 | M | M | How is the back of a pave heart pendant finished behind the stones? | nothing | enamel relief back (other) |
| N07 | M | F | For a drop pendant of two linked parts, what jump ring wire and diameter lets them swing without tipping forward? | nothing | jump ring wire 0.6-1.0, inside 1.0-2.1 |
| N08 | M | W | What width and depth do the side walls of a photo locket of 22 mm need to take two pictures? | ring weights (other) | depth under 4 or 5-8; no wall width |
| N09 | M | F | How deep should the dish be behind an enamelled pendant face, and how high the cell walls? | nothing | enamel cells 0.5-0.7, rim from 0.4 |
| N10 | M | M | For a cross pendant 30 mm tall, where on the upright does the crossbar sit and how thick are the arms? | nothing | no proportions |
| E01 | M | F | What post diameter and length for a stud earring in 18k for an ordinary lobe? | nothing | post 0.76-0.90, length 9-11.1 |
| E02 | M | M | How deep and how far from the post end is the notch for a butterfly back cut? | nothing | notch count only |
| E03 | F |  | What is the most one drop earring may weigh for comfortable all day wear? | 1-4 g all day |  |
| E04 | M | W | For a huggie of 12 mm inside diameter, what tube cross section and where does the hinge sit? | nothing | tube 1.3-2.0, inside 8-12; no hinge place |
| E05 | M | M | Where is the post placed behind a 9 mm stud so the face does not tip forward on the lobe? | nothing | nothing |
| E06 | M | M | How large an inner diameter and wire thickness for a plain 30 mm hoop that keeps its shape? | ancient lion-head hoop (other) | same |
| E07 | M | F | How are the tiers of a chandelier earring joined so they move but do not tangle? | nothing | each drop on its own ring with room round it |
| E08 | M | M | What basket height for a 5 mm round stud so it sits close to the ear but takes a back? | nothing | no basket height |
| E09 | M | W | Should the two earrings of a figural pair be mirrored, and which way does each face? | nothing | a pair is left and right; no facing |
| E10 | M | W | How long is a lever back and where does its hinge go for a 15 mm drop? | alloy page (other) | lever back about 16.6 long; no hinge place |
| C01 | M | M | What wire diameter and link length for an 18k curb chain 50 cm long that carries a 4 gram pendant? | nothing | no gauge per chain type |
| C02 | M | W | How does the link size graduate from centre to clasp in a graduated collar? | nothing | one three-row example |
| C03 | M | F | What length is a choker, a princess and a matinee necklace for a woman? | nothing | choker 356-406, princess 457 |
| C04 | M | M | How much gap must two neighbouring station links have so a necklace lies flat on the neck curve? | nothing | anti-flip page, no gap |
| C05 | M | W | What size of lobster clasp suits a 4 mm wide chain? | nothing | lobster sizes for 1-2 mm chains only |
| C06 | W | W | How is a rigid front section of a necklace curved so it follows the collarbone? | shape of the neck, no measures | link swing rules, no curve |
| C07 | M | M | In a tennis necklace of 3 mm stones, how long is each link and how much play at the joint? | nothing | chain tool, no tennis link |
| C08 | M | M | Where do the chains attach on a centre motif 60 mm wide so it does not flip over? | a source line only | soldering clasps (other) |
| C09 | M | F | What gap should a soldered jump ring allow in a rolo link of 1 mm wire so links move freely as cast? | nothing | cast interlocked parts with 0.3 gap |
| C10 | M | M | How much does a 45 cm cable chain of 1 mm wire weigh in 18k? | tool floor only | no weight per length |
| G01 | W | W | What inside width and depth for an oval bangle for a 16 cm wrist? | oval short axis 42-52 only | same |
| G02 | F |  | How many knuckles and what pin diameter for the hinge of a 5 mm wide hinged bangle? | 3 knuckles, pin 2.0, wall 0.9 |  |
| G03 | F |  | How long and thick is the tongue of a box clasp on a 6 mm bracelet, and how much spring lift? | tongue 10 x 6 from 0.4 sheet; cast 1.1-1.56 |  |
| G04 | F |  | What safety catch goes on a box clasp and where is it placed? | figure-8 on the tongue side |  |
| G05 | W | F | How much clearance per side between hinge knuckles when the bangle is cast in two halves? | 0.3 split gap in the bangle tool | axial gap at least 0.3 between knuckles |
| G06 | M | F | How large an opening does a cuff need to go over the wrist, and how much may it be bent? | nothing | cuff opening 30, allowed 25-35 |
| G07 | M | M | What play in degrees does each joint of a link bracelet need to wrap the wrist? | nothing | nothing |
| G08 | M | M | How is the weight of a heavy bracelet clasp balanced so the face stays on top of the wrist? | nothing | necklace clasp (other kind) |
| G09 | F |  | For a tennis bracelet of 2.5 mm stones, what is the usual length and the number of links? | 7 in default, links from the pitch |  |
| G10 | F |  | How thick should a solid slip-on bangle of 4 mm width be so it keeps its round shape? | slip-on thickness 1.5-2.0 |  |
| F01 | F |  | How much larger must the model be to allow for shrinkage in 18k yellow casting from a resin print? | model true size, 0.1-0.2 to polish |  |
| F02 | F |  | How much metal is lost to filing and polishing on a flat face, so how much to add in the model? | up to 0.2 lost on polished faces |  |
| F03 | F |  | Where is the sprue put on a ring with a heavy head and a thin shank? | sprue on the thick section |  |
| F04 | M | W | What is the largest ratio of thick to thin section next to each other before porosity appears? | nothing | avoid abrupt steps; no ratio |
| F05 | M | W | What inside radius should a concave corner have so a polishing tool reaches it? | nothing | sharp corners out of reach; no radius |
| F06 | M | M | Which surfaces of a two tone ring are plated or polished before the parts are joined? | nothing | nothing |
| F07 | M | M | How thick is rhodium plating on white gold and does it change the fit of parts? | plating order only | no thickness |
| F08 | W | W | What surface finish is given inside a ring shank, and how is a comfort fit dome measured? | flat inside, no comfort fit; no surface finish | same |
| F09 | W | W | How deep must a hallmark area be and how large a flat for the stamps inside a 2 mm shank? | flat 3 x 1 mm; no depth | same |
| F10 | M | W | At what layer height and orientation is a ring resin printed so the polished faces stay smooth? | nothing | tilt 30-45 deg; no layer height |

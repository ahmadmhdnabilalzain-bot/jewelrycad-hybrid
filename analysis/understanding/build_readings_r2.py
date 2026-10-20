"""Second blind reader (session p2-finish): readings of the 29 training photos and the 21 bench-complex-v1 photos.
Written from the photos only; analysis/pairs/*, the STLs, CONVENTIONS.md, the reader-1 readings (except the one
rg154 record seen while checking the file format) and the bench designer readings were not opened."""
import hashlib, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "engine"))
import understand as U

S = sys.argv[1]  # folder with map.tsv, photos/ (training originals) and bench/x/ (bench_complex_v1.zip)

def st(role, shape, count, arr, setting, rel=None, mm=None, detail=None, prongs=None, colour="colourless",
       vis=None, ref=None):
    return {"role": role, "shape": shape, "count": count, "arrangement": arr, "setting": setting,
            "size_rel": rel, "size_ref": ref or ("finger_id" if rel is not None else "piece_width"),
            "size_mm_est": mm, "setting_detail": detail, "prongs": prongs, "colour": colour, "count_visible": vis}

def ring(ptype, sub=(), stones=(), shank=("shank.plain", "profile.flat", "medium", "none", False),
         head=(None, None, "low"), **k):
    return dict(piece={"category": "ring", "type": ptype, "subtypes": list(sub)}, stones=list(stones),
                shank=dict(zip(("style", "profile", "width_class", "taper", "open"), shank)),
                head=dict(zip(("style", "gallery", "height_class"), head)), **k)

def other(cat, ptype, sub=(), stones=(), **k):
    return dict(piece={"category": cat, "type": ptype, "subtypes": list(sub)}, stones=list(stones), shank=None,
                head=None, **k)

def M(colour, sec=None, finish=("high_polish",)):
    return {"colour": colour, "secondary": sec, "finish": list(finish)}

def V(angle="three_quarter", copies=1, kind="studio_render"):
    return {"angle": angle, "copies": copies, "photo_kind": kind}

R = {}
R["rg154"] = ring("ring.fashion.motif", ["ring.bypass"], [
    st("centre", "round", 1, "single", "prong", 0.13, detail="head.prong_4", prongs=4, vis=1),
    st("accent", "round", 11, "row", "pave", 0.06, detail="bead-set row on the upper strand", vis=11)],
    ("shank.split", "profile.flat", "thin", "none", True), ("head.none_openwork", None, "low"),
    view=V("front"), styles=["style.contemporary"], motifs=["custom:diamond_kite_star"],
    techniques=["openwork.motif_frame", "pave.bead_set"], symmetry="none", openwork=True, metal=M("rose"),
    confidence=0.8, notes="Two strands; four kite-shaped open petals around the centre stone, one petal rotated.")
R["rg158"] = ring("ring.fashion.motif", [], [
    st("accent", "round", 6, "graduated_row", "pave", 0.08, detail="bead/micro-prong row on a swirl tail", vis=6)],
    ("shank.plain", "profile.flat", "medium", "none", False), ("head.none_openwork", None, "low"),
    view=V("three_quarter"), styles=["style.contemporary"], motifs=["motif.swirl", "custom:heart_loop"],
    techniques=["openwork.motif_frame", "pave.bead_set"], symmetry="none", openwork=True, metal=M("rose"),
    confidence=0.8, notes="Open looping ribbon motif on top of a flat band; 6 graduated melee on the inner swirl.")
R["rg168"] = ring("ring.halo", ["ring.cluster"], [
    st("centre", "round", 1, "single", "prong", 0.14, detail="illusion plate, small prongs", prongs=4, vis=1),
    st("halo", "round", 10, "halo", "pave", 0.055, detail="bead-set halo plate", vis=10)],
    ("shank.crossover", "profile.court", "medium", "none", False), ("head.halo", None, "low"),
    view=V("front"), styles=["style.contemporary"], techniques=["pave.bead_set"], symmetry="mirror",
    openwork=True, metal=M("rose"), confidence=0.7,
    notes="Twisted crossover shank opens into an eye shape around a round halo plate; halo count 10 +-2.")
R["rg173"] = ring("ring.bypass", ["ring.cluster"], [
    st("centre", "round", 7, "cluster_hex", "pave", 0.07, detail="1+6 bead-set disc", vis=7),
    st("accent", "round", 1, "single", "bezel", 0.08, detail="setting.bezel_tube at the open end", vis=1)],
    ("shank.bypass", "profile.court", "thin", "none", True), ("head.cluster", None, "low"),
    view=V("front"), styles=["style.minimal"], techniques=["pave.bead_set", "setting.bezel_tube"],
    symmetry="none", openwork=False, metal=M("rose"), confidence=0.8,
    notes="Open wire ring: a pave disc on one end, a small bezel dot on the other.")
R["rg180"] = ring("ring.cluster", [], [
    st("centre", "round", 7, "cluster_hex", "prong", 0.08, detail="head.flower_cluster shared prongs", prongs=2, vis=7)],
    ("shank.plain", "profile.flat", "medium", "none", False), ("head.flower_cluster", None, "low"),
    view=V("front"), styles=["style.classic", "style.botanical"], motifs=["custom:flower"],
    techniques=["blind_pocket.cutout"], symmetry="mirror", openwork=True, metal=M("rose"), confidence=0.85,
    notes="1+6 flower cluster with shared prongs; teardrop cutouts in the shoulders.")
R["rg188"] = ring("ring.cluster", ["ring.bypass"], [
    st("centre", "round", 7, "cluster_hex", "prong", 0.07, detail="raised shared-prong cluster", prongs=2, vis=7)],
    ("shank.bypass", "profile.flat", "thin", "none", False), ("head.cluster", None, "medium"),
    view=V("three_quarter"), styles=["style.contemporary"], motifs=["motif.swirl"], symmetry="none",
    openwork=True, metal=M("rose"), confidence=0.8,
    notes="1+6 cluster on a raised basket inside an open swirl frame on a thin shank.")
R["rg190"] = ring("ring.fashion.wire", [], [
    st("accent", "round", 1, "single", "bezel", 0.06, detail="setting.bezel_tube", vis=1)],
    ("shank.plain", "profile.court", "thin", "none", False), ("head.none_openwork", None, "high"),
    view=V("three_quarter"), styles=["style.minimal"], motifs=["custom:double_loop"],
    techniques=["setting.bezel_tube", "twisted_wire.round_wire_loop"], symmetry="none", openwork=True,
    metal=M("rose"), confidence=0.85, notes="Round-wire ring whose top rises into two upright loops; one tube-set melee.")
R["rg193"] = ring("ring.cluster", ["ring.fashion.motif"], [
    st("centre", "round", 7, "cluster_hex", "prong", 0.08, detail="1+6 shared-prong cluster", prongs=2, vis=7)],
    ("shank.plain", "profile.court", "thin", "none", False), ("head.cluster", None, "medium"),
    view=V("three_quarter"), styles=["style.botanical"], motifs=["motif.ginkgo"], techniques=["openwork.lattice"],
    symmetry="none", openwork=True, metal=M("rose"), confidence=0.8,
    notes="Fan/ginkgo leaf frame with an open lattice holding a 1+6 cluster.")
R["rg230"] = ring("ring.fashion.wire", [], [
    st("accent", "round", 1, "single", "bezel", 0.06, detail="setting.bezel_tube", vis=1)],
    ("shank.plain", "profile.court", "thin", "none", False), ("head.none_openwork", None, "low"),
    view=V("three_quarter"), styles=["style.victorian"], motifs=["motif.scroll"],
    techniques=["filigree", "setting.bezel_tube"], symmetry="mirror", openwork=True, metal=M("rose"),
    confidence=0.8, notes="Scroll/C-curl wire crown on a thin band; one tube-set stone at the centre.")
R["ring008"] = ring("ring.cocktail", [], [
    st("centre", "round", 16, "pave_field", "pave", 0.07, detail="empty seat holes between shared pins", vis=0)],
    ("shank.split", "profile.court", "medium", "none", False), ("head.dome_pave", None, "low"),
    view=V("three_quarter", kind="cad_render"), styles=["style.contemporary"], techniques=["pave.bead_set"],
    symmetry="mirror", openwork=True, metal=M("yellow"), confidence=0.5,
    notes="CAD render, stones not shown: a square field of seat tubes and pins inside a marquise frame; "
          "seat count is an estimate (12-25).")
R["ring021"] = ring("ring.solitaire", [], [
    st("centre", "round", 1, "single", "prong", 0.37, detail="head.double_claw (6 pairs)", prongs=12, vis=0)],
    ("shank.tapered", "profile.flat", "medium", "tapered", False), ("head.double_claw", "gallery.open", "high"),
    view=V("three_quarter", kind="cad_render"), styles=["style.classic"], symmetry="mirror", openwork=False,
    metal=M("yellow"), confidence=0.7, notes="Empty high double-claw head on a flat tapered shank; stone not modelled.")
R["rg112"] = ring("ring.signet", [], [], ("shank.tapered", "profile.court", "wide", "tapered", False),
    ("head.signet_table", None, "low"), view=V("three_quarter", kind="cad_render"), styles=["style.contemporary"],
    motifs=["motif.swirl", "custom:calligraphy"], techniques=["openwork.motif_frame", "engraving.relief_cast"],
    symmetry="none", openwork=True, metal=M("yellow"), confidence=0.85,
    notes="Oval signet table pierced with calligraphy-like strokes.")
R["fivestone"] = ring("ring.five_stone", [], [
    st("side", "round", 5, "row", "prong", 0.1, detail="head.bar, shared prongs inside a bar frame", prongs=2, vis=5)],
    ("shank.plain", "profile.court", "medium", "none", False), ("head.bar", None, "low"),
    view=V("three_quarter"), styles=["style.minimal"], symmetry="mirror", openwork=False, metal=M("white"),
    confidence=0.85, notes="Five equal rounds in a rectangular bar head; shared prongs between them.")
R["adcad323"] = ring("ring.eternity.half", [], [
    st("side", "emerald", 6, "row", "prong", 0.2, detail="east-west emerald cuts, shared prongs", prongs=4, vis=6)],
    ("shank.shared_prong", "profile.court", "medium", "none", False), ("head.shared_prong", None, "low"),
    view=V("three_quarter"), styles=["style.classic"], symmetry="mirror", metal=M("yellow"), confidence=0.85,
    notes="Six east-west emerald cuts on the top of the band, shared V-claws.")
R["stark"] = ring("ring.signet.mens", [], [], ("shank.tapered", "profile.court", "wide", "tapered", False),
    ("head.signet_table", None, "low"), view=V("three_quarter"), styles=["style.heraldic", "style.figurative_animal"],
    motifs=["custom:wolf", "motif.sunburst"], techniques=["relief.figurative", "relief.sigil", "texture.oxidised"],
    symmetry="mirror", metal=M("white", finish=["oxidised", "satin"]), brand_markers=["Game of Thrones: House Stark / Winterfell"],
    confidence=0.85, notes="Octagonal signet table with a wolf head relief and crenellated rim; shield with text on the shoulder.")
R["r46"] = ring("ring.cocktail", ["ring.solitaire"], [
    st("centre", "pear", 1, "single", "prong", 0.8, detail="3 ball prongs + V tip, scroll gallery", prongs=4,
       colour="orange (citrine/madeira)", vis=1)],
    ("shank.plain", "profile.court", "wide", "tapered", False), ("head.prong_4", "gallery.filigree_scroll", "high"),
    view=V("three_quarter"), styles=["style.classic"], motifs=["motif.scroll"], symmetry="mirror", metal=M("rose"),
    confidence=0.7, notes="One large pear (or rounded-triangle) coloured stone; tip held by a V corner.")
R["dragon"] = ring("ring.signet.mens", ["ring.figurative"], [], ("shank.tapered", "profile.court", "very_wide",
    "tapered", False), ("head.signet_table", None, "low"), view=V("three_quarter", copies=2),
    styles=["style.heraldic", "style.figurative_animal"], motifs=["custom:dragon", "motif.wing"],
    techniques=["texture.scale", "relief.sigil", "relief.figurative"], symmetry="mirror",
    metal=M("two_tone", "white"), brand_markers=["Game of Thrones: House Targaryen"], confidence=0.8,
    notes="Two copies shown. Scale-textured shank, dragon wings on the shoulders, round sigil table with a white rim.")
R["mermaid"] = ring("ring.figurative", ["ring.cocktail"], [
    st("centre", "round", 1, "single", "prong", 0.5, detail="6 coral-branch prongs", prongs=6, colour="blue (topaz)", vis=1),
    st("melee", "round", 150, "pave_field", "pave", 0.07, detail="bead-set pave on tail scales, arms, shank", vis=110)],
    ("shank.pave", "profile.court", "wide", "none", False), ("head.figurative", "gallery.open", "high"),
    view=V("three_quarter"), styles=["style.figurative_human"], motifs=["custom:mermaid"],
    techniques=["pave.bead_set", "relief.figurative", "texture.scale"], symmetry="none", openwork=True,
    metal=M("white"), confidence=0.6, notes="Mermaid wraps the shank and holds a large blue round; pave count very rough (120-200).")
R["panther"] = ring("ring.figurative", [], [
    st("accent", "round", 5, "row", "pave", 0.09, detail="bead/micro-prong row across the band", vis=5)],
    ("shank.plain", "profile.court", "wide", "tapered", False), ("head.figurative", None, "high"),
    view=V("three_quarter"), styles=["style.figurative_animal"], motifs=["custom:panther"],
    techniques=["relief.figurative"], symmetry="none", metal=M("two_tone", "white"), confidence=0.75,
    notes="White-gold panther crouched over a rose band; one row of 5 melee in front of its paws.")
R["pavedome"] = ring("ring.cocktail.dome", [], [
    st("melee", "round", 160, "pave_field", "pave", 0.06, detail="bead-set pave on ribbed segments", vis=120)],
    ("shank.plain", "profile.court", "medium", "none", False), ("head.dome_pave", None, "medium"),
    view=V("multi", copies=3, kind="cad_render"), styles=["style.contemporary"], techniques=["pave.bead_set"],
    symmetry="mirror", openwork=True, metal=M("yellow"), confidence=0.55,
    notes="Three views of one ring: a ribbed half dome of pave segments with gaps between; count rough (120-220).")
R["scrollband"] = ring("ring.band.wide", [], [
    st("side", "round", 4, "scatter", "prong", 0.12, detail="4-prong stations between the scrolls", prongs=4,
       colour="blue (sapphire)", vis=2),
    st("accent", "round", 1, "single", "flush", 0.05, detail="hidden stone inside the band", colour="blue", vis=1)],
    ("shank.plain", "profile.flat", "very_wide", "none", False), ("head.none_band", None, "flush"),
    view=V("three_quarter", kind="cad_render"), styles=["style.baroque_revival"], motifs=["motif.acanthus",
    "motif.fleur_de_lis", "motif.scroll"], techniques=["relief.repousse_style"], symmetry="polar",
    metal=M("two_tone", "white"), confidence=0.6,
    notes="Wide band, raised white acanthus/fleur-de-lis scrolls between prong-set blue stones; station count assumed 4 around.")
R["sunflower"] = ring("ring.cocktail.dome", ["ring.figurative"], [],
    ("shank.wire_bundle", "profile.flat", "very_wide", "none", False), ("head.flower_cluster", None, "high"),
    view=V("three_quarter"), styles=["style.ethnic_filigree", "style.botanical"], motifs=["custom:sunflower", "motif.scroll"],
    techniques=["filigree", "granulation", "openwork.lattice", "twisted_wire.rope"], symmetry="mirror", openwork=True,
    metal=M("yellow"), confidence=0.8, notes="Domed sunflower of granulation on a wide filigree openwork shank; no stones.")
R["crossrod"] = other("pendant", "pendant.geometric", [], [], view=V("front", kind="lifestyle"),
    styles=["style.contemporary"], motifs=["custom:crossed_rods"], symmetry="mirror", openwork=True,
    metal=M("rose"), findings=[{"type": "bail.jump_ring_fixed", "detail": ""}, {"type": "chain.rolo", "detail": ""}],
    confidence=0.85, notes="Bundle of round rods crossed in an X; watermark logo is not part of the design.")
R["earring122"] = other("earring", "earring.drop", [], [], view=V("front", copies=2),
    styles=["style.ethnic_filigree"], motifs=["custom:interlocked_hoops", "custom:flower"],
    techniques=["filigree", "openwork.lattice"], symmetry="mirror", openwork=True, metal=M("two_tone", "white"),
    findings=[{"type": "finding.french_hook", "detail": ""}, {"type": "jump_ring", "detail": ""}], confidence=0.85,
    notes="Pair. Two interlocked lattice hoops with a white spiral band, a white flower bead under a French hook.")
R["glbr0013"] = other("bracelet", "bracelet.line.bar_link", ["bracelet.tennis"], [
    st("station", "mixed", 24, "line", "prong", mm=5.0, detail="4-prong baskets: round, oval, pear, emerald, heart, marquise",
       prongs=4, vis=22)],
    view=V("front"), styles=["style.contemporary"], symmetry="none", metal=M("rose"),
    findings=[{"type": "clasp.box", "detail": ""}], confidence=0.7,
    notes="Mixed-shape stones linked by short bars; count 22-26.")
R["glbr0020"] = other("bracelet", "bracelet.station", [], [
    st("station", "mixed", 15, "row", "prong", mm=3.5, detail="mixed marquise/pear/oval/emerald/round, prongs", prongs=3, vis=15)],
    view=V("front"), styles=["style.contemporary"], symmetry="none", metal=M("rose"),
    findings=[{"type": "chain.cable", "detail": "double strand"}, {"type": "clasp.spring_ring", "detail": ""},
              {"type": "chain_station", "detail": ""}], confidence=0.8,
    notes="A central bar of 15 mixed-shape stones on a double cable chain.")
R["glbr0031"] = other("bracelet", "bracelet.tennis", [], [
    st("station", "princess", 32, "line", "prong", mm=5.0, detail="square box links with corner prongs", prongs=4, vis=24)],
    view=V("front"), styles=["style.classic"], symmetry="polar", metal=M("rose"),
    findings=[{"type": "clasp.box", "detail": ""}, {"type": "safety_catch", "detail": ""}], confidence=0.7,
    notes="Princess-cut tennis line, ~30-34 links.")
R["gpd0006"] = other("pendant", "pendant.solitaire", [], [
    st("centre", "princess", 1, "single", "prong", mm=5.0, detail="head.prong_4", prongs=4, vis=1)],
    view=V("front"), styles=["style.classic"], symmetry="mirror", metal=M("rose"),
    findings=[{"type": "bail.v_rabbit_ear", "detail": ""}, {"type": "chain.cable", "detail": ""}], confidence=0.9,
    notes="Princess solitaire in a 4-claw basket under a rabbit-ear bail.")
R["neck10010"] = other("pendant", "pendant.charm.key", [], [
    st("centre", "round", 1, "single", "bezel", mm=1.5, detail="tube/bezel at the rosette centre", vis=1)],
    view=V("front"), styles=["style.contemporary"], motifs=["motif.star_rosette"], techniques=["openwork.motif_frame"],
    symmetry="mirror", openwork=True, metal=M("rose"),
    findings=[{"type": "jump_ring", "detail": ""}, {"type": "chain.cable", "detail": ""}], confidence=0.85,
    notes="Key pendant: round bow with an open geometric rosette, one small stone at its centre.")

C = {}
C["CB01"] = ring("ring.figurative", ["ring.bypass"], [
    st("melee", "round", 140, "pave_field", "pave", 0.08, detail="bead-set pave head and shoulder", vis=100),
    st("eye", "pear", 2, "single", "bezel", 0.17, colour="green (emerald)", vis=2),
    st("accent", "cabochon", 1, "single", "bezel", 0.12, detail="carved onyx nose (inlay)", colour="black (onyx)", vis=1)],
    ("shank.bypass", "profile.court", "wide", "tapered", True), ("head.figurative", None, "high"),
    view=V("three_quarter", kind="product_photo"), styles=["style.figurative_animal"], motifs=["custom:panther"],
    techniques=["pave.bead_set", "relief.figurative"], symmetry="none", metal=M("yellow"),
    brand_markers=["Cartier Panthere"], confidence=0.6, notes="Pave panther head on an open court shank; pave count rough.")
C["CB02"] = ring("ring.figurative", ["ring.bypass"], [
    st("melee", "round", 200, "pave_field", "pave", 0.07, detail="pave scale segments", vis=140)],
    ("shank.bypass", "profile.court", "very_wide", "tapered", True), ("head.figurative", None, "low"),
    view=V("three_quarter", kind="product_photo"), styles=["style.figurative_animal"], motifs=["motif.serpent"],
    techniques=["pave.bead_set", "texture.scale"], symmetry="none", metal=M("white"),
    brand_markers=["Bulgari Serpenti Viper"], confidence=0.55, notes="Two-coil serpent of articulated pave scale segments.")
C["CB03"] = ring("ring.figurative", [], [
    st("melee", "round", 22, "pave_field", "pave", 0.08, detail="pave face", vis=18),
    st("eye", "round", 2, "single", "pave", 0.07, colour="blue (sapphire)", vis=2),
    st("accent", "cabochon", 1, "single", "bezel", 0.08, detail="nose", colour="black", vis=1)],
    ("shank.plain", "profile.court", "medium", "tapered", False), ("head.figurative", None, "high"),
    view=V("three_quarter", kind="product_photo"), styles=["style.figurative_animal"], motifs=["custom:hedgehog"],
    techniques=["pave.bead_set", "relief.figurative"], symmetry="none", metal=M("white"),
    brand_markers=["Boucheron Hans the hedgehog"], confidence=0.7, notes="Faceted pyramid spines form the dome; pave face.")
C["CB04"] = ring("ring.figurative", ["ring.bypass"], [
    st("melee", "round", 14, "pave_field", "pave", 0.08, detail="white-gold pave plaques on both heads", vis=12),
    st("eye", "cabochon", 4, "single", "bezel", 0.1, colour="green (emerald)", vis=3)],
    ("shank.bypass", "profile.court", "wide", "none", True), ("head.figurative", None, "high"),
    view=V("top", kind="product_photo"), styles=["style.figurative_animal", "style.retro"], motifs=["custom:lion"],
    techniques=["relief.figurative", "engraving.hand"], symmetry="polar", metal=M("two_tone", "white"),
    confidence=0.6, notes="Two lion heads facing each other on a bypass, chased mane texture.")
C["CB05"] = ring("ring.figurative", [], [
    st("centre", "cabochon", 1, "single", "prong", 0.5, detail="4 prongs", prongs=4, colour="green (emerald)", vis=1),
    st("halo", "round", 12, "halo", "bezel", 0.07, detail="rose cuts in a white-gold collet halo", vis=7),
    st("eye", "cabochon", 2, "single", "bezel", 0.1, colour="green (emerald)", vis=1)],
    ("shank.split", "profile.court", "wide", "none", True), ("head.figurative", None, "high"),
    view=V("front", kind="product_photo"), styles=["style.figurative_animal"], motifs=["custom:tiger"],
    techniques=["enamel.champleve", "relief.figurative", "granulation"], symmetry="none",
    metal=M("yellow"), confidence=0.6, notes="Tiger with black enamel stripes wraps the finger; cabochon in a halo on the head.")
C["CB06"] = ring("ring.figurative", [], [
    st("melee", "round", 300, "pave_field", "pave", 0.07, detail="white diamond pave skull", vis=200),
    st("melee", "round", 120, "line", "pave", 0.06, detail="pink sapphire snake", colour="pink", vis=90),
    st("eye", "round", 2, "single", "bezel", 0.05, colour="black", vis=2)],
    ("shank.plain", "profile.court", "wide", "none", False), ("head.figurative", None, "high"),
    view=V("front", kind="product_photo"), styles=["style.figurative_human"], motifs=["custom:skull", "motif.serpent"],
    techniques=["pave.bead_set", "relief.figurative"], symmetry="none", metal=M("black_rhodium"), confidence=0.45,
    notes="Pave skull with a pink pave snake, carved coral skull on top (a carved part, not a seat). Counts very rough.")
C["CB07"] = ring("ring.band.wide", ["ring.solitaire.accented"], [
    st("centre", "round", 1, "single", "bezel", 0.45, detail="engraved bezel", vis=1),
    st("side", "round", 12, "scatter", "bezel", 0.13, detail="collets in openwork leaves", vis=10)],
    ("shank.plain", "profile.flat", "very_wide", "none", False), ("head.bezel", None, "flush"),
    view=V("front", kind="product_photo"), styles=["style.classic", "style.botanical"], motifs=["custom:leaf"],
    techniques=["openwork.lattice", "engraving.hand", "texture.florentine"], symmetry="mirror", openwork=True,
    metal=M("two_tone", "yellow"), brand_markers=["Buccellati style"], confidence=0.65,
    notes="Wide openwork band with engraved yellow rims; large bezel round flanked by two rows of collet stones.")
C["CB08"] = ring("ring.signet", ["ring.figurative"], [], ("shank.tapered", "profile.court", "very_wide", "tapered", False),
    ("head.signet_table", None, "low"), view=V("top", kind="product_photo"), styles=["style.art_nouveau", "style.figurative_human"],
    motifs=["custom:mermaid", "custom:shell", "custom:letters"], techniques=["relief.figurative", "texture.oxidised"],
    symmetry="none", metal=M("yellow", finish=["oxidised"]), confidence=0.75,
    notes="Free-form relief table: mermaid, shell and raised monogram letters.")
C["CB09"] = ring("ring.figurative", ["ring.bypass"], [
    st("centre", "round", 1, "single", "prong", 0.2, vis=1),
    st("side", "round", 6, "halo", "bezel", 0.12, detail="collets around the centre", vis=6),
    st("melee", "round", 200, "pave_field", "pave", 0.07, detail="pave petals and leaves", vis=160)],
    ("shank.bypass", "profile.court", "medium", "none", True), ("head.flower_cluster", None, "medium"),
    view=V("top", kind="product_photo"), styles=["style.botanical"], motifs=["custom:lotus", "custom:leaf"],
    techniques=["pave.bead_set"], symmetry="none", openwork=False, metal=M("white"),
    brand_markers=["Van Cleef & Arpels Lotus between-the-finger"], confidence=0.55, notes="Layered pave petals; counts rough.")
C["CB10"] = other("pendant", "pendant.medallion", [], [
    st("accent", "round", 7, "scatter", "bezel", mm=2.0, detail="collets among engraved leaves", vis=7),
    st("melee", "round", 30, "outline", "pave", mm=1.0, detail="rim of small stones", vis=20)],
    view=V("front", kind="product_photo"), styles=["style.classic", "style.botanical"], motifs=["motif.acanthus"],
    techniques=["engraving.hand", "texture.florentine", "openwork.motif_frame"], symmetry="mirror", openwork=True,
    metal=M("white"), findings=[{"type": "bail.fixed", "detail": ""}, {"type": "chain.wheat", "detail": ""}],
    brand_markers=["Buccellati style"], confidence=0.45, notes="Small in the photo; stone counts uncertain.")
C["CB11"] = ring("ring.cocktail.dome", [], [], ("shank.split", "profile.court", "medium", "none", False),
    ("head.none_openwork", None, "medium"), view=V("three_quarter", kind="product_photo"), styles=["style.contemporary"],
    techniques=["openwork.lattice", "engraving.bright_cut"], symmetry="mirror", openwork=True, metal=M("yellow"),
    confidence=0.85, notes="Oval domed diamond-cut lattice on a split shank; no stones.")
C["CB13"] = ring("ring.signet", [], [], ("shank.tapered", "profile.court", "wide", "tapered", False),
    ("head.signet_table", None, "low"), view=V("three_quarter", kind="product_photo"), styles=["style.heraldic"],
    motifs=["custom:skull", "custom:crown", "custom:letters"], techniques=["engraving.hand", "texture.oxidised"],
    symmetry="mirror", metal=M("yellow"), confidence=0.8, notes="Oval signet with engraved skull, crown and lettering.")
C["CB14"] = ring("ring.signet.mens", [], [], ("shank.tapered", "profile.court", "very_wide", "tapered", False),
    ("head.signet_table", None, "low"), view=V("top", kind="product_photo"), styles=["style.victorian"],
    motifs=["motif.acanthus", "motif.scroll"], techniques=["engraving.hand"], symmetry="none",
    metal=M("two_tone", "rose", ["satin"]), confidence=0.8, notes="Cushion signet, rose-gold table hand-engraved with scrolls.")
C["CB15"] = other("pendant", "pendant.medallion", [], [], view=V("front", kind="product_photo"),
    styles=["style.art_nouveau", "style.figurative_human"], motifs=["custom:woman_profile", "custom:flowers"],
    techniques=["enamel.champleve", "relief.figurative"], symmetry="none", openwork=True, metal=M("yellow"),
    findings=[{"type": "jump_ring", "detail": ""}], confidence=0.7,
    notes="Gold profile framed by curling blue enamelled flower masses; no stones.")
C["CB16"] = other("pendant", "pendant.charm", [], [
    st("melee", "round", 90, "pave_field", "pave", mm=1.2, detail="pave head", vis=70),
    st("eye", "marquise", 2, "single", "bezel", mm=3.0, colour="green (emerald)", vis=2),
    st("accent", "cabochon", 5, "row", "bezel", mm=2.0, detail="onyx nose and collar studs", colour="black", vis=5),
    st("accent", "round", 6, "row", "bezel", mm=2.5, detail="dangling collet drops", vis=6)],
    view=V("front", kind="product_photo"), styles=["style.figurative_animal"], motifs=["custom:panther"],
    techniques=["pave.bead_set"], symmetry="mirror", metal=M("white"), findings=[{"type": "bail.hinged", "detail": "clip bail"}],
    brand_markers=["Cartier Panthere"], confidence=0.6, notes="Panther-head charm with a collar and six collet drops.")
C["CB17"] = other("earring", "earring.chandelier", [], [
    st("melee", "round", 110, "pave_field", "pave", mm=1.2, detail="pave head, links and pear drops (per earring)", vis=80),
    st("eye", "pear", 1, "single", "bezel", mm=3.0, colour="green (emerald)", vis=1)],
    view=V("front", copies=2, kind="product_photo"), styles=["style.figurative_animal"], motifs=["custom:panther"],
    techniques=["pave.bead_set", "enamel.champleve"], symmetry="none", metal=M("white"),
    findings=[{"type": "finding.omega", "detail": ""}], brand_markers=["Cartier Panthere"], confidence=0.5,
    notes="Pair. Panther heads with three articulated pave/onyx tassels ending in pear drops.")
C["CB18"] = other("earring", "earring.chandelier", [], [], view=V("front", copies=2, kind="product_photo"),
    styles=["style.classic"], motifs=["custom:interlocked_circles"], techniques=["twisted_wire.rope", "engraving.machine"],
    symmetry="mirror", openwork=True, metal=M("yellow"), findings=[{"type": "finding.omega", "detail": "clip"}],
    brand_markers=["Buccellati Hawaii"], confidence=0.8, notes="Pair. Cascade of textured interlocking wire rings.")
C["CB20"] = other("bracelet", "bracelet.bangle.hinged", [], [
    st("accent", "round", 16, "scatter", "flush", mm=2.2, detail="platinum flush/gypsy settings", vis=11)],
    view=V("front", kind="product_photo"), styles=["style.contemporary"], symmetry="none", metal=M("two_tone", "platinum"),
    findings=[{"type": "safety_catch", "detail": ""}], brand_markers=["Tiffany & Co. Etoile (stamped)"], confidence=0.7,
    notes="Two crossing bands, flush-set diamonds scattered; hinged with a box catch.")
C["CB21"] = other("bracelet", "bracelet.cuff", [], [
    st("melee", "round", 300, "pave_field", "pave", mm=1.3, detail="pave head and tail", vis=200),
    st("eye", "round", 2, "single", "bezel", mm=1.5, colour="green (emerald)", vis=1)],
    view=V("three_quarter", kind="product_photo"), styles=["style.figurative_animal"], motifs=["custom:panther"],
    techniques=["pave.bead_set", "relief.figurative"], symmetry="none", metal=M("two_tone", "white"),
    brand_markers=["Cartier Panthere style"], confidence=0.5, notes="Open cuff, pave panther head facing a pave tail end.")
C["CB22"] = other("bracelet", "bracelet.cuff", [], [
    st("centre", "marquise", 2, "single", "bezel", mm=8.0, detail="lozenge (kite) stone in a rubover", colour="dark blue/black"),
    st("melee", "round", 16, "pave_field", "pave", mm=1.0, detail="rose-cut pave on the head plaques", vis=12),
    st("eye", "round", 4, "single", "bezel", mm=1.2, vis=2)],
    view=V("front", kind="product_photo"), styles=["style.victorian", "style.figurative_animal"], motifs=["motif.serpent"],
    techniques=["texture.scale", "engraving.hand", "relief.figurative"], symmetry="mirror", metal=M("two_tone", "white"),
    confidence=0.55, notes="Two snake heads facing; scale-engraved tube body.")
C["CB23"] = other("bracelet", "bracelet.tennis", [], [
    st("station", "mixed", 200, "cluster", "prong", mm=4.0, detail="marquise, pear and round clusters", prongs=3, vis=110)],
    view=V("three_quarter", kind="product_photo"), styles=["style.classic", "style.botanical"], motifs=["motif.garland"],
    symmetry="polar", metal=M("white"), findings=[{"type": "clasp.box", "detail": ""}], confidence=0.45,
    notes="Wreath-like cluster line; count rough (150-250).")

# Holdout photos, read AFTER rubric v2 (understand.py CALIBRATED RULES R1-R5) was written and BEFORE any holdout fact
# was looked at: the out-of-sample test of rubric v2. The photos are the holdout photos inside training_originals.zip
# (same sha256 as blind-holdout-v1/holdout_photos.zip); holdout_targets.zip was never downloaded.
H = {}
H["H1"] = ring("ring.halo", ["ring.solitaire.accented"], [
    st("centre", "round", 1, "single", "bezel", 0.4, detail="full rim bezel", vis=1),
    st("halo", "round", 20, "halo", "pave", 0.1, detail="bead-set halo (grains < half the stone)", vis=17),
    st("melee", "round", 24, "row", "pave", 0.11, detail="bead-set shoulders; through-holes show the row runs on (R1)", vis=8)],
    ("shank.pave", "profile.flat", "medium", "none", False), ("head.halo", "gallery.open", "medium"),
    view=V("three_quarter", kind="cad_render"), styles=["style.classic"], techniques=["pave.bead_set"],
    symmetry="mirror", metal=M("yellow"), confidence=0.6,
    notes="Bezel centre in a bead-set halo; shoulder row continues past the visible part (holes inside the band).")
H["H2"] = ring("ring.cluster", [], [
    st("centre", "round", 8, "cluster", "prong", 0.075, detail="marquise-outline cluster, shared ball prongs", prongs=2, vis=8)],
    ("shank.crossover", "profile.flat", "medium", "none", False), ("head.cluster", None, "low"),
    view=V("front"), styles=["style.contemporary"], motifs=["custom:wave", "custom:leaf"], symmetry="none",
    openwork=True, metal=M("rose"), confidence=0.8, notes="Wavy crossover band framing a marquise cluster of 8 rounds.")
H["H3"] = ring("ring.bypass", ["ring.fashion.motif"], [
    st("accent", "round", 24, "outline", "pave", 0.06, detail="small grains/claws along the wing outlines", vis=21)],
    ("shank.bypass", "profile.court", "thin", "none", True), ("head.none_openwork", None, "medium"),
    view=V("three_quarter"), styles=["style.contemporary"], motifs=["custom:butterfly", "custom:bow"],
    techniques=["pave.bead_set", "openwork.motif_frame"], symmetry="none", openwork=True, metal=M("rose"),
    confidence=0.65, notes="Open bow/butterfly of four loops; two loops edged with melee, counted along the full outline (R1).")
H["H4"] = other("bracelet", "bracelet.station", [], [
    st("centre", "round", 3, "single", "prong", mm=4.5, detail="4-prong centres", prongs=4, vis=3),
    st("halo", "round", 42, "halo", "pave", mm=1.1, detail="bead-set halos, 14 per station", vis=40)],
    view=V("front"), styles=["style.classic"], symmetry="mirror", metal=M("rose"),
    findings=[{"type": "chain.cable", "detail": ""}, {"type": "clasp.lobster", "detail": ""},
              {"type": "jump_ring", "detail": ""}], confidence=0.7, notes="Three linked halo stations on a cable chain.")
H["H5"] = other("necklace", "necklace.lariat", [], [
    st("melee", "round", 34, "pave_field", "pave", mm=0.9, detail="pave butterfly wings + two small butterfly drops", vis=25)],
    view=V("front"), styles=["style.contemporary"], motifs=["custom:butterfly"], techniques=["pave.bead_set"],
    symmetry="mirror", metal=M("two_tone", "white"),
    findings=[{"type": "chain.cable", "detail": "Y drops"}, {"type": "jump_ring", "detail": ""}], confidence=0.5,
    notes="Y necklace: pave butterfly with two chain drops ending in small butterflies; pave count rough.")
H["H6"] = ring("ring.solitaire.accented", [], [
    st("centre", "princess", 1, "single", "prong", 0.4, detail="4 claw corners", prongs=4, vis=1),
    st("melee", "round", 22, "row", "pave", 0.07, detail="micro-pave shoulders", vis=18)],
    ("shank.pave", "profile.court", "thin", "none", False), ("head.prong_4_claw", "gallery.open", "high"),
    view=V("three_quarter", kind="cad_render"), styles=["style.classic"], techniques=["pave.bead_set"],
    symmetry="mirror", metal=M("white"), confidence=0.75, notes="Princess solitaire with a pave half shank.")
H["H7"] = other("earring", "earring.drop", [], [], view=V("front", copies=2), styles=["style.ethnic_filigree", "style.botanical"],
    motifs=["custom:flower", "custom:heart"], techniques=["filigree", "openwork.lattice", "texture.satin_brushed"],
    symmetry="mirror", openwork=True, metal=M("two_tone", "white"),
    findings=[{"type": "finding.french_hook", "detail": ""}, {"type": "jump_ring", "detail": ""}], confidence=0.85,
    notes="Pair. Layered flower of lattice with white satin rims under a white heart and French hook.")


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()

photos = dict(l.rstrip("\n").split("\t") for l in open(f"{S}/map.tsv"))
bench = {f.split(".")[0]: f for f in os.listdir(f"{S}/bench/x")}
out = {}
bad = []
for k, d in list(R.items()) + list(C.items()):
    try: U.parse_spec(d)
    except ValueError as e: bad.append((k, str(e)))
if bad:
    print(*bad, sep=chr(10)); sys.exit(1)
for k, d in R.items():
    out[k] = {"photo": photos[k], "photo_sha256": sha(f"{S}/photos/{photos[k]}"), "split": "training",
              "spec": U.parse_spec(d).to_dict()}
for k, d in C.items():
    out[k] = {"photo": bench[k], "photo_sha256": sha(f"{S}/bench/x/{bench[k]}"), "split": "bench-complex-v1",
              "spec": U.parse_spec(d).to_dict()}
hphotos = dict(l.rstrip("\n").split("\t") for l in open(f"{S}/hmap.tsv"))
for k, d in H.items():
    U.parse_spec(d)
    out[k] = {"photo": hphotos[k], "photo_sha256": sha(f"{S}/hphotos/{hphotos[k]}"), "split": "holdout",
              "rubric": "v2", "spec": U.parse_spec(d).to_dict()}
meta = {"reader": "Claude session p2-finish (second, independent reader; vision provider during development, "
                  "founder instruction #35)", "date": "2026-10-20", "rubric": "engine/understand.py READING_RUBRIC",
        "protocol": __doc__.strip(),
        "photos": "training: release training-data-v1 / training_originals.zip (photo->key map from readings.json); "
                  "complex: release bench-complex-v1 / bench_complex_v1.zip"}
json.dump({"meta": meta, "readings": out}, open(os.path.join(HERE, "readings_r2.json"), "w"),
          indent=1, ensure_ascii=False)
print(len(out), "readings")

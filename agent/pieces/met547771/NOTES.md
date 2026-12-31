# Gold amulet, a ram's head with a cobra, met547771

1. The Metropolitan Museum of Art, "Ram's-head Amulet", 1989.281.98. Public domain. https://www.metmuseum.org/art/collection/search/547771
2. Both weights signed off castable, nothing failing (`sign_off.json`): standard 66.2 g solid, lightweight 51.8 g (21.8 % less, hollow skull), 18k; 10 of 10 printers and 10 of 10 casting machines each. Not judged yet by the card (agent/JUDGE.md); no casting has been made.
3. Warnings that stand: 2 masses in the standard and 3 in the lightweight need their own feeder. On the sprues named on the spec sheet both pass the same check (`analysis/night/ram/feeding.jpg`); the sprues are not in the file. Holes through the outside were not checked against the photo: its cut-out keeps the museum's rod and wires. For a rubber mould 10 % of the skin (standard) and 25 % (lightweight) is shaded from both halves: print each wax, or let the mould maker cut round it.
4. Built from `analysis/opus_sculptor_ram` (`form.py`, `detail.py`, `metal.py`; README there), nothing kept from before is needed.
5. Frame: as it hangs. With its weight under the loop the head swings 49 degrees out of the museum's front view and its jaw lies on the chest; tilt left .7 degrees standard, .4 light. A 2.0 mm chain passes the loop. The camera is turned with it, so the photo still compares.
6. Light: wall of the skull 1.9 mm, 1.4 at the least where loop, horns and ears join it (drawn so: a full wall leaves lumps there that nothing feeds). Two drains on the side that lies on the chest, tapered from 2.2 mm at the room to 2.8 at the skin. Plugs are turned from rod of the same gold: nape first, soldered, jaw hole still open; rinse and dry; jaw last, by laser only, no torch after it.
7. Not seen, our reading: backs of the ears, back ribs of the horns, throat. Photos of them would settle it; the spec sheet says so.
8. Size 36.1 x 41.3 x 19.6 mm as it hangs, scaled by the museum's width alone (36 mm; it records 42 x 36 x 20 mm and 65 g).
9. Still different: see "Wrong or weak" in `handover/night/ram.md`.
10. Build, tried in fresh clones of cb67dc0d and 5aa744aa (same files bit for bit), 44 minutes, 12.7 GB, alone on the machine; the photo is the museum's `1989.281.98_front.jpg`:
    `uv sync --locked && bash render/setup.sh && .venv/bin/python agent/pieces/met547771/build.py 1989.281.98_front.jpg out/`
    sha256 `out/standard/met547771_piece_L41.3_18Y_v1_mm.stl` d0d3b3e3ddc98a91a37543a551f85e64ae9423503de3ab5d579efbdde9c3ef34
    sha256 `out/lightweight/met547771_piece_L41.3_18Y_v1_mm.stl` a305f5c042b1c4f1e9cf588105a8bb10fc5dbcda52fd24ce447112448e5123b6

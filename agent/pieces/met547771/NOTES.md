# Gold amulet, a ram's head with a cobra, met547771

1. The Metropolitan Museum of Art, "Ram's-head Amulet", 1989.281.98. Public domain. https://www.metmuseum.org/art/collection/search/547771
2. Both weights signed off castable, nothing failing (`sign_off.json`): standard 66.7 g solid, lightweight 52.1 g (21.9 % less, hollow skull), 18k; 10 of 10 printers and 10 of 10 casting machines each. Not judged yet by the card (agent/JUDGE.md); no casting has been made.
3. Warnings that stand: 2 masses in each weight need their own feeder. On the sprues named on the spec sheet both pass the same check (`analysis/night/ram/feeding.jpg`); the sprues are not in the file. Holes through the outside were not checked against the photo: its cut-out keeps the museum's rod and wires. For a rubber mould 9 % of the skin (standard) and 25 % (lightweight) is shaded from both halves: print each wax, or let the mould maker cut round it.
4. Built from `analysis/opus_sculptor_ram` (`form.py`, `detail.py`, `metal.py`; README there), nothing kept from before is needed.
5. Frame: as it hangs. With its weight under the loop the head swings 49 degrees out of the museum's front view and its jaw lies on the chest; tilt left .7 degrees standard, .4 light. A 2.0 mm chain passes the loop. The camera is turned with it, so the photo still compares.
6. Light: wall of the skull 1.9 mm, 1.4 at the least where loop, horns and ears join it (drawn so: a full wall leaves lumps there that nothing feeds). Two drains of 2.2 mm on the side that lies on the chest, hidden from the five other sides (bench.shown_loss), closed after casting with a plug of the same gold.
7. Not seen, our reading: backs of the ears, back ribs of the horns, throat. Photos of them would settle it; the spec sheet says so.
8. Size 36.1 x 41.2 x 19.6 mm as it hangs, scaled by the museum's width alone (36 mm; it records 42 x 36 x 20 mm and 65 g).
9. Still different: see "Wrong or weak" in `handover/night/ram.md`.
10. Build: `python agent/pieces/met547771/build.py front.jpg out/`: about 50 minutes and 13.5 GB, alone on the machine (2.8 and 3.3 million faces).

"""The agent's bench: what a jeweller at the screen needs to turn a photo into a castable piece.

    camera      where the photo was taken from, so that a pixel becomes a place on the piece in mm
    flat_camera the same for a flat piece photographed at a slant
    trace       the photo flattened in mm (round the finger, or on a plane), zooms with a pixel ruler
    snap        a clicked line pulled onto the wire's real middle, with its width
    measure     stones, gaps and heights in mm through the camera
    wires       scrolls, vines, openwork and bands as one filleted, closed solid
    straps      mitred lattices, domed heads, turned stems read off the photo
    rods        round bars free in space with soft joints: prongs, baskets, galleries, cages, hooks
    forms       clay for figures: masses, limbs and carved lines, each with its own blend, as one closed solid
    figure      a figure on the photo: its camera, landmarks in mm, lines laid on the clay, inner lines compared
    relief      letters with a section, crossing strokes, nested levels; their depth read back from the STL
    clay        a rough form fitted to the photo, smoothed, carved and joined to exact CAD: animals, figures, petals
    plates      split, pointed and swelling bands from their two edges, the base of such a solid
    look        the build drawn from the photo's own camera, over the photo and beside it
    edges       which lines of the photo the build misses, and which it has too many
    machines    which of ten printers and ten casting machines can make it, each limit with its source
    checklist   the casting standard, measured on the written files
    swivel      a swivel ring: band and bezel close the opening, the pins hold the bezel (Order.swivel)
    bail        how a pendant hangs: closed loop, chain passes, weight under it (Order.bail)
    hanging     where every free part comes to rest when worn: which way it faces, what it meets, whether a drop swings
    pin_catch   the pin of a brooch: cast pads, bought joint, stem and catch, its swing and hold checked
    versions    the standard and the lightweight version, each signed off and weighed
    neck        mm of the thinnest way for metal from one part into another, where the sheet's wall estimate is blind
    shown_loss  whether a lighter version shows, from the photo's camera or a free side, that metal is gone
    know        one question to all the trade knowledge
    finish      stone colours, plated areas, enamel and stone inlays: how they look and what the factory lays in later
    piece       what build.py gives back

Frame: mm, finger axis +Y, head +Z (the delivery convention). The method that uses these is agent/METHOD.md.
"""

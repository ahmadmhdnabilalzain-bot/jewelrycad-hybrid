"""The locks of the kada's left head (Met 446732), crest by crest, from the lowest to the highest."""
from lock import Lock

# px on view 1's crop in cage_proof (0, 0, 264, 231), enlarged five times: `camera` in region.py is that enlargement
SIDE = [
    # the upper lip: a broad roll under the third fold, its edge hangs over the open corner of the mouth
    Lock([(850, 868), (880, 800), (955, 735), (1050, 675), (1125, 600), (1165, 510)],
         back=[1.5, 1.4, 1.3, 1.2, 1.0, .6], lead=[.9, .8, .7, .65, .6, .4], high=[.6, .85, 1.0, 1.0, .95, .6], run_on=True, tip=2),
    # third fold: long, from under the jaw to the nostril
    Lock([(752, 880), (785, 820), (840, 745), (930, 670), (1020, 600), (1100, 520), (1130, 420)],
         back=[1.6, 1.7, 1.7, 1.4, 1.1, .8, .5], lead=[.9, .9, .9, .8, .7, .55, .35], high=[.6, .9, 1.2, 1.2, 1.1, .9, .6], run_on=True, tip=2, strands=((.55, .16),)),
    # second fold: a short comma between its neighbours, its tip turned up
    Lock([(642, 905), (660, 820), (700, 735), (770, 665), (850, 612), (918, 565), (948, 495)],
         back=[1.5, 1.6, 1.6, 1.3, 1.0, .7, .3], lead=[.95, 1.0, 1.0, .85, .65, .45, .25], high=[.65, 1.0, 1.3, 1.4, 1.25, .95, .5], run_on=True, tip=1.5),
    # first fold: the longest, over the others, an S up to the nose
    Lock([(530, 930), (528, 840), (555, 730), (630, 640), (740, 585), (860, 545), (965, 470), (1035, 370)],
         back=[1.5, 1.4, 1.3, 1.25, 1.2, 1.1, .9, .5], lead=[1.0, 1.1, 1.15, 1.1, 1.0, .95, .8, .5], high=[.65, 1.05, 1.4, 1.6, 1.55, 1.45, 1.25, .8], run_on=True, tip=2),
    # the lid: a pear round the eye, it rolls inwards over the ball, its tail runs up under the lobe
    Lock([(625, 535), (550, 545), (460, 562), (385, 612), (358, 690), (390, 765), (465, 790), (530, 765)],
         back=[.35, .6, .8, .9, .9, .85, .75, .6], lead=[.2, .3, .42, .5, .5, .48, .42, .35], high=[.6, .9, 1.1, 1.2, 1.15, 1.05, .95, .85], side='left', root=.2, hollow=.3),
    # the inner fold, from under the lid close round the ball
    Lock([(520, 605), (465, 597), (420, 630), (405, 680), (425, 725), (470, 742)],
         back=[.25, .4, .45, .45, .4, .3], lead=[.12, .18, .22, .22, .2, .15], high=[.5, .75, .85, .85, .75, .55], side='left', root=.15, tip=.9, heel=.9),
    # the rim that runs along the lobe
    Lock([(850, 320), (740, 262), (600, 285), (440, 360), (320, 455), (240, 570), (210, 670), (240, 712)],
         back=[.35, .5, .55, .55, .5, .45, .4, .25], lead=[.25, .4, .45, .45, .4, .4, .35, .2], high=[.8, 1.0, 1.05, 1.05, 1.0, .95, .9, .7], side='left', root=.25),
    # the lobe, the brow over the eye: a full body with a tail that curls round the bead
    Lock([(262, 712), (245, 645), (285, 545), (360, 468), (470, 412), (600, 385), (740, 385), (850, 425), (890, 490)],
         back=[.3, .5, .75, 1.0, 1.2, 1.35, 1.4, 1.1, .6], lead=[.25, .45, .7, 1.05, 1.5, 1.95, 1.95, 1.4, .7],
         high=[.7, .95, 1.25, 1.5, 1.8, 2.0, 2.0, 1.6, .9], side='right', hollow=.0, root=.15, grow=.1, tip=2.),
]
EYE = (467, 670), .72, 1.05               # the ball the lid curls round

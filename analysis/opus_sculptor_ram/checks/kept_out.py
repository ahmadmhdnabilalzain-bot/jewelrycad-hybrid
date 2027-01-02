"""Groups of marks kept out of the camera fit together: how far their sight lines then miss each other (mm), how far the cameras turn."""
import sys
sys.path.insert(0, '.')
import numpy as np
from scipy.spatial.transform import Rotation

import cams
from marks import MARKS

full = cams.fit(MARKS)[0]
for out in (['nostril +', 'nostril -', 'muzzle', 'slit +'], ['solder -', 'break +', 'hole'], ['eye +', 'eye -', 'lid +', 'lid -', 'tear -'],
            ['nostril -', 'muzzle', 'tear -', 'solder -', 'break +', 'hole', 'disc on neck', 'hairline']):
    c = cams.fit({k: m for k, m in MARKS.items() if k not in out})[0]
    turn = {v: np.degrees(np.linalg.norm(Rotation.from_matrix(c[v].R @ full[v].R.T).as_rotvec())) for v in 'LRQ'}
    print('out:', ', '.join(f'{n} {cams.meet(c, MARKS[n])[1]:.2f}' for n in out), '| cameras turn', ' '.join(f'{v} {t:.1f}' for v, t in turn.items()))

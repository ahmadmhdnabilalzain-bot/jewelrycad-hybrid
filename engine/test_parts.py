"""Self-checks for engine/parts.py (offline, no credits): copies in a photo mask."""
import numpy as np
from PIL import Image

import parts as PT


def _blob(mask, cx, cy, rx, ry):
    yy, xx = np.mgrid[:mask.shape[0], :mask.shape[1]]
    mask |= ((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2 <= 1


def test_copies():
    m = np.zeros((200, 300), bool)
    _blob(m, 80, 100, 40, 80)
    _blob(m, 220, 100, 38, 78)
    c = PT.find_copies(m, expected=2)
    assert c['n'] == 2 and c['method'] == 'components', c
    # touching pair: one component, cut at the emptiest middle column
    t = np.zeros((200, 300), bool)
    _blob(t, 100, 100, 55, 80)
    _blob(t, 200, 100, 55, 80)
    c = PT.find_copies(t, expected=2)
    assert c['n'] == 2 and c['method'] == 'column_gap' and abs(c['cut_x'] - 150) <= 3, c
    assert PT.find_copies(t, expected=1)['n'] == 1
    # one copy is cropped, the larger one
    img = Image.fromarray((m * 255).astype(np.uint8)).convert('RGB')
    crop, box = PT.crop_one_copy(img, m, PT.find_copies(m, expected=2))
    assert box[0] < 100 and crop.size[0] < 120, (box, crop.size)


def main():
    test_copies()
    print('parts OK: copies')


if __name__ == '__main__':
    main()

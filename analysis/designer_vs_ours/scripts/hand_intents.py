"""Hand-written intents (closest design the job's CAD builders can make; no sketch): 011 and sunflower."""
import copy, json, math, sys
from pathlib import Path
import numpy as np
S = Path(sys.argv[1])
base = json.loads((S / 'intents' / 'sunflower.intent.json').read_text())

def lobed(n, r_lo, r_hi, sx=1.0, sy=1.0, k=720):
    t = np.linspace(0, 2 * np.pi, k, endpoint=False)
    r = r_lo + (r_hi - r_lo) * np.abs(np.cos(n * t / 2)) ** 0.8   # n rounded petals
    return np.round(np.c_[sx * r * np.cos(t), sy * r * np.sin(t)], 3).tolist()

def make(name, id_mm, w, t, outline, top, wire, keep_rope, note):
    d = copy.deepcopy(base)
    d['id_mm'] = id_mm
    d['expect']['id_mm'] = id_mm
    d['expect']['bottom_w'], d['expect']['bottom_t'] = w, t
    d['expect']['head_top'] = top
    els = []
    for e in d['elements']:
        if e['name'] == 'shank':
            e['params'].update(id_mm=id_mm, width_bottom=w, thickness_bottom=t, width_top=w, thickness_top=t)
            p = e['path']
            n = len(p['theta'])
            p['w'], p['t'], p['r_in'] = [w] * n, [t] * n, [id_mm / 2] * n
        elif e['name'] == 'motif':
            e['template'], e['component'] = 'head.none_openwork', 'ornaments'
            e['params'] = {'motifs': e['params']['motifs'], 'techniques': e['params']['techniques'],
                           'frame': {'outline_wire': [wire, wire], 'infill_wire': [0.25, 0.3]},
                           'outline_top': outline, 'top_above_finger': top}
        elif e['name'] == 'rope_shank' and not keep_rope:
            continue
        els.append(e)
    d['elements'] = els
    d['report'] = d['report'] + [{'element': 'hand', 'photo': '-', 'sketch': 'none (Tripo cache miss, 0 credits)',
                                  'intent': note, 'why': 'designer_vs_ours evaluation: hand-written'}]
    d['inputs'] = {'key': name, 'hand_written': True}
    (S / 'intents' / f'{name}_hand.intent.json').write_text(json.dumps(d, indent=1))

# 011: 10-petal flower, ~41 mm across, head ~12 mm above the finger, shank 3.34 x 1.40 at the bottom, rails 0.4-0.6
make('011', 20.0, 3.34, 1.40, lobed(10, 13.0, 20.5), 12.0, 0.5, False,
     '10-lobed outline wire 41 mm across at 12 mm above the finger, plain 3.34 x 1.40 band')
# sunflower: head 22.8 x 15.5 mm, top 7.75 above the finger (designer 1.stl); the engine's own shank + rope
make('sunflower', 18.93, 3.6, 1.4, lobed(12, 8.0, 11.4, 1.0, 0.68), 7.75, 0.62, True,
     '12-lobed outline wire 22.8 x 15.5 mm at 7.75 above the finger on the engine-designed shank + rope')
print('ok')

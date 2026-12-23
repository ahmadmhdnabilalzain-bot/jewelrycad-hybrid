# The first real change round, played by a session (no key, no paid call)

From `engine/`. `A`: a job folder whose hand-over was accepted. `NEW`: a folder that does not exist yet.

```sh
export A=/path/to/accepted_job NEW=/path/to/change_job WISH="make the band thinner"
PYTHONPATH=. python - <<'PY'
import json, os, shutil, time
from pathlib import Path
import contract as C, handed_over as H
from jeweller import handbook, loop
from jeweller.workshop import TOOLS
a, new = Path(os.environ['A']), Path(os.environ['NEW'])
kept = new.with_name(new.name + '_accepted')
H.keep_accepted(a, kept)
order = json.loads((kept / 'order.json').read_text()) | {'wishes': [os.environ['WISH']], 'earlier': C.EARLIER}
loop.new_job(new, a / 'photo.png', order)
for name in ('build.py', 'reading.yaml', 'sizes.yaml'):
    if (kept / name).is_file():
        shutil.copyfile(kept / name, new / 'bench' / name)
shutil.copyfile(kept / 'piece.stl', new / 'accepted.stl')
(new / 'play.json').write_text(json.dumps({'order': order, 'started': time.time(), 'minutes': 60, 'hide': []}))
tools = '\n'.join(f'- `{t["name"]}`: {t["description"]}\n  `{json.dumps(t["input_schema"])}`' for t in TOOLS)
(new / 'pages.md').write_text(f'{handbook.system_prompt()}\n\n# The tools\n{tools}\n\n# This job\n{handbook.order_text(order)}\n')
PY
# read $NEW/pages.md and look at $NEW/bench/photo.png, then:
PYTHONPATH=. python -m jeweller.play "$NEW" read '{"path": "build.py"}'      # the first move; then work as usual
```

After the accepted `hand_over`:

```sh
PYTHONPATH=. python -c "import json,os,handed_over as H,contract as C; from pathlib import Path; j=Path(os.environ['NEW']); \
print('opened', C.accepted_piece_opened(j)); print(json.dumps(H.moved_since_accepted(j), indent=1))"
```

`moved_since_accepted` says which share of the surface is new or gone (more than 0.05 mm) and the box around it, in
build.py's coordinates. It does not know what the wish asked for: whoever reads it compares the box with the wish.
A session that plays leaves no talk log, so `opened` is False there. The workshop itself guards it in both: no hand-over
until `build.py` was opened with `read` before any `write` or `edit` of it, or `hand_over` carries `afresh` (why not).

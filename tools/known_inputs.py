"""Every mesh and uploaded photo on the repository's releases → analysis/launch_gate/known_inputs.json, {sha256: where}.

The launch gate refuses them in a fresh set (LAUNCH_GATE.md §1), superseded files too: development has seen them all.
Left out is only the fresh set that is about to run (`release` of fresh_set.yaml), until a gate run marks it as used
(`mark`, the workflow's plan job). Entries are only ever added. GitHub publishes the sha256 of each asset, so nothing
is downloaded.

    uv run python tools/known_inputs.py update           # before a fresh set is assembled; commit the file
    uv run python tools/known_inputs.py check            # the workflow: is the committed file complete?
    uv run python tools/known_inputs.py mark --run ID    # the workflow: this run builds the fresh set
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gate_rules as GR  # noqa: E402
from gate_workflow import pages  # noqa: E402

KNOWN = GR.ROOT / 'analysis' / 'launch_gate' / 'known_inputs.json'
FRESH = GR.ROOT / 'analysis' / 'launch_gate' / 'fresh_set.yaml'
PHOTO_EXT = ('.png', '.jpg', '.jpeg', '.webp')
USED = 'used-by-run-'


def used_marker(run_id: str) -> str:
    return f'{USED}{run_id}.json'


def is_input(release: str, name: str) -> bool:
    n = name.lower()
    return n.endswith('.glb') or n.endswith(PHOTO_EXT) and ('input' in n or 'input' in release)


def collect(releases: dict[str, dict[str, str | None]], about_to_run: str) -> dict[str, str]:
    """{release: {asset: digest}} → {sha256: 'release/asset'}. An input without a digest is an error."""
    out = {}
    for release, assets in sorted(releases.items()):
        if release == about_to_run and not any(n.startswith(USED) for n in assets):
            continue
        for name, digest in sorted(assets.items()):
            if not is_input(release, name):
                continue
            sha = (digest or '').removeprefix('sha256:')
            if not GR.is_sha256(sha):
                raise SystemExit(f'{release}/{name}: GitHub gives no sha256 ({digest!r})')
            out.setdefault(sha, f'{release}/{name}')
    return out


def main(argv=None) -> int:
    import argparse
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('cmd', choices=('update', 'check', 'mark'))
    ap.add_argument('--run', default='')
    a = ap.parse_args(argv)
    fresh = yaml.safe_load(FRESH.read_text())
    if a.cmd == 'mark':
        if not fresh['designs']:
            return 0
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / used_marker(str(int(a.run)))
            f.write_text(json.dumps({'run': a.run, 'designs': [d['id'] for d in fresh['designs']]}))
            subprocess.run(['gh', 'release', 'upload', fresh['release'], str(f), '-R', GR.REPO, '--clobber'], check=True)
        return 0
    found = {r['tag_name']: {x['name']: x.get('digest') for x in pages(f"releases/{r['id']}/assets")}
             for r in pages('releases')}
    if a.cmd == 'check' and not fresh['designs']:
        return 0  # nothing to compare
    seen, committed = collect(found, fresh['release']), json.loads(KNOWN.read_text())
    new = {h: where for h, where in seen.items() if h not in committed}
    if a.cmd == 'check':
        print(f'{len(committed)} known inputs, {len(new)} missing: {sorted(new.values())}')
        return 1 if new else 0
    GR.write_json(KNOWN, dict(sorted((committed | new).items(), key=lambda kv: kv[1])))
    print(f'{len(new)} new of {len(seen)} meshes and photos on {len(found)} releases → {KNOWN.relative_to(GR.ROOT)}')
    return 0


if __name__ == '__main__':
    sys.exit(main())

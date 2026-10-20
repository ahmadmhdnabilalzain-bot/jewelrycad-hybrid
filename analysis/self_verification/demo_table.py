"""Markdown table of guarded jobs (engine/retry.py job_report.json files) for analysis/SELF_VERIFICATION.md.

usage: uv run python analysis/self_verification/demo_table.py <jobs_dir>   (one sub-folder per job)
"""
import json
import sys
from pathlib import Path


def main(jobs):
    out = ['| job | attempt | strategy | run | verdict | failing checks | Tripo calls | s |',
           '|---|---|---|---|---|---|---|---|']
    details = []
    for rp in sorted(Path(jobs).glob('*/job_report.json')):
        r = json.loads(rp.read_text())
        for a in r.get('attempts', []):
            v = a.get('verify') or {}
            out.append(f"| {r.get('design')} | {a['attempt']} | {a['strategy']} | {str(a.get('run', a.get('reason', '')))[:60]} "
                       f"| {a['status']} | {', '.join(v.get('failing', [])) or '—'} | {a.get('tripo_calls', 0)} "
                       f"| {a.get('seconds', '')} |")
        out.append(f"| **{r.get('design')}** | | | | **{r.get('status')}** | "
                   f"{', '.join(r.get('failing', [])) or '—'} | {(r.get('tripo') or {}).get('calls', 0)} | {r.get('seconds')} |")
        last = next((a for a in reversed(r.get('attempts', [])) if a.get('verify')), None)
        if last:
            details.append(f"\n**{r.get('design')}**, attempt {last['attempt']} ({last['strategy']}):\n")
            for name, c in last['verify']['checks'].items():
                details.append(f"- `{name}` {c['status']}: {c['reason']}")
    print('\n'.join(out + details))


if __name__ == '__main__':
    main(sys.argv[1])

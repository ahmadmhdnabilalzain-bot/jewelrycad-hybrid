"""Namespace budget brake (founder ledger #62, 2026-10-26): the plan includes 100,000 unit-minutes a month
(≈3,300 a day) and Namespace has no spending cap, so we enforce one.

Each run sums today's (UTC) unit-minutes from GitHub's job records (runner profile × minutes). Over the daily
budget, every heavy workflow is disabled and its queued/running runs are cancelled. On a new day under budget, the
heavy workflows are enabled again. CI, coordinator, status and the brake itself are never disabled (merges must stay
possible; CI is kept small instead).

Usage: python scripts/budget_brake.py [--budget 3300] [--dry-run]   (needs GH_TOKEN, GITHUB_REPOSITORY)
"""
import argparse
import datetime as dt
import json
import os
import urllib.request

UNITS = {  # unit-minutes per minute (Namespace shape multiplier)
    'namespace-profile-jc-2': 4,   # 4 vCPU / 8 GB
    'namespace-profile-jc-4': 8,   # 4 vCPU / 16 GB
    'namespace-profile-jc-8': 16,  # 8 vCPU / 32 GB
    'namespace-profile-jc-16': 32,  # 16 vCPU / 64 GB
}
KEEP = {'ci', 'coordinator', 'status', 'budget-brake'}  # never disabled
API = 'https://api.github.com'


def gh(path, method='GET'):
    req = urllib.request.Request(API + path, method=method, headers={
        'Authorization': f"Bearer {os.environ['GH_TOKEN']}", 'Accept': 'application/vnd.github+json'})
    with urllib.request.urlopen(req) as r:
        body = r.read()
        return json.loads(body) if body else None


def ts(s):
    return dt.datetime.fromisoformat(s.replace('Z', '+00:00'))


def unit_minutes(job, now, day0=None):
    """Unit-minutes a job used; with day0, only its share from day0 on."""
    units = max((UNITS.get(lab, 0) for lab in job.get('labels') or []), default=0)
    if not units or not job.get('started_at'):
        return 0.0
    start = ts(job['started_at'])
    end = ts(job['completed_at']) if job.get('completed_at') else now
    if day0 is not None:
        start = max(start, day0)
    return units * max(0.0, (end - start).total_seconds() / 60)


def today_usage(repo, now):
    day0 = now.replace(hour=0, minute=0, second=0, microsecond=0)
    since = (day0 - dt.timedelta(hours=12)).strftime('%Y-%m-%dT%H:%M:%SZ')  # long jobs started last night
    total, per_wf, page = 0.0, {}, 1
    while True:
        runs = gh(f'/repos/{repo}/actions/runs?created=>={since}&per_page=100&page={page}')['workflow_runs']
        for run in runs:
            for j in gh(f"/repos/{repo}/actions/runs/{run['id']}/jobs?per_page=100")['jobs']:
                u = unit_minutes(j, now, day0)
                total += u
                per_wf[run['name']] = per_wf.get(run['name'], 0) + u
        if len(runs) < 100:
            return total, per_wf
        page += 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--budget', type=float, default=float(os.environ.get('DAILY_BUDGET') or 3300))
    ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args()
    repo, now = os.environ['GITHUB_REPOSITORY'], dt.datetime.now(dt.timezone.utc)
    used, per_wf = today_usage(repo, now)
    heavy = [w for w in gh(f'/repos/{repo}/actions/workflows?per_page=100')['workflows'] if w['name'] not in KEEP]
    over = used > a.budget
    lines = [f'{now:%Y-%m-%d %H:%M} UTC: {used:,.0f} of {a.budget:,.0f} unit-minutes today '
             f"({'OVER: heavy workflows off until tomorrow' if over else 'under budget'})"]
    lines += [f'- {k}: {v:,.0f}' for k, v in sorted(per_wf.items(), key=lambda kv: -kv[1]) if v >= 1]
    for w in heavy:
        if over and w['state'] == 'active':
            lines.append(f"disable {w['name']}")
            if not a.dry_run:
                gh(f"/repos/{repo}/actions/workflows/{w['id']}/disable", 'PUT')
                for status in ('in_progress', 'queued'):
                    runs = gh(f"/repos/{repo}/actions/workflows/{w['id']}/runs?status={status}&per_page=100")
                    for run in runs['workflow_runs']:
                        gh(f"/repos/{repo}/actions/runs/{run['id']}/cancel", 'POST')
        elif not over and w['state'] == 'disabled_manually':
            lines.append(f"enable {w['name']}")
            if not a.dry_run:
                gh(f"/repos/{repo}/actions/workflows/{w['id']}/enable", 'PUT')
    report = '\n'.join(lines)
    print(report)
    if os.environ.get('GITHUB_STEP_SUMMARY'):
        with open(os.environ['GITHUB_STEP_SUMMARY'], 'a') as f:
            f.write(report + '\n')


def _check():
    now = ts('2026-10-26T12:00:00Z')
    j = {'labels': ['namespace-profile-jc-16'], 'started_at': '2026-10-26T11:00:00Z',
         'completed_at': '2026-10-26T11:30:00Z'}
    assert unit_minutes(j, now) == 32 * 30
    assert unit_minutes(dict(j, labels=['ubuntu-latest']), now) == 0
    assert unit_minutes(dict(j, completed_at=None), now) == 32 * 60  # still running: counted up to now
    night = dict(j, started_at='2026-10-25T23:00:00Z', completed_at='2026-10-26T01:00:00Z')
    assert unit_minutes(night, now, ts('2026-10-26T00:00:00Z')) == 32 * 60  # only today's hour counts
    print('budget_brake self-check ok')


if __name__ == '__main__':
    _check() if os.environ.get('BUDGET_BRAKE_CHECK') else main()

"""The grade of a figure's source: A, B or C (knowledge/source_grades.yaml says what each means)."""
from __future__ import annotations

import functools
import re
from pathlib import Path
from urllib.parse import urlparse

import yaml

ROOT = Path(__file__).resolve().parents[2]
FIGURE = re.compile(r'\d(?:\.\d+)?\s?(?:mm\b|%|g\b|deg\b|°)')
UNOPENED = re.compile(r'search[ -](?:excerpt|preview|result|summar)|not opened|UNCONFIRMED', re.IGNORECASE)
_URL = re.compile(r'https?://[^\s)>\]"\'|;,]+')
_OWN = re.compile(r'\banalysis/|\bdesigners\' files\b|\bdesigner files\b')       # measured by us on the designers' files


@functools.cache
def _sites() -> dict[str, str]:
    data = yaml.safe_load((ROOT / 'knowledge/source_grades.yaml').read_text(encoding='utf-8'))
    return {site: grade for grade, sites in data.items() for site in sites}


def of_url(url: str) -> str:
    host = urlparse(url).netloc.lower()
    matches = [g for site, g in _sites().items() if host == site or host.endswith('.' + site)]
    return min(matches, default='C')


def of_text(text: str, where: str = '') -> str:
    """The best source a line names; our own measurement of the designers' files is A; a figure read only in a search
    result (the page not opened) is C whoever wrote the page."""
    if UNOPENED.search(text):
        return 'C'
    if where.startswith('analysis/') or _OWN.search(text):
        return 'A'
    return min((of_url(u) for u in _URL.findall(text)), default='C')

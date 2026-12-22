"""Where the photo bank (brief 12) finds photos, and how it asks: slowly, under a generic name, one request at a time.

A source adapter turns one search into `Candidate` records. Only licences that allow reuse pass `licence_allowed`
(brief 12: CC0, public domain, or CC BY with the credit kept). Each rule below names the page it came from, read
2026-12-22.
"""
from __future__ import annotations

import re
import time
from dataclasses import asdict, dataclass
from urllib.parse import urlsplit

import requests

USER_AGENT = 'photo-bank-research/1.0'
# Seconds between two requests to one host.
#   Met: at most 80 requests a second (metmuseum.github.io). Cleveland: no limit stated (openaccess-api.clevelandart.org).
#   Wikimedia: a client without contact details gets about 10 requests a minute, concurrency 1
#   (mediawiki.org/wiki/Wikimedia_APIs/Rate_limits).
INTERVAL_SECONDS = {'www.metmuseum.org': 15.0,  # its web pages answer 429 to a client asking every second
                    'commons.wikimedia.org': 10.0, 'upload.wikimedia.org': 10.0}
DEFAULT_INTERVAL_SECONDS = 1.0
RETRIES = 3
LONGEST_WAIT_SECONDS = 120.0
# A standard thumbnail width (wikitech.wikimedia.org/wiki/Robot_policy). Smaller originals have no thumbnail, and
# upload.wikimedia.org throttles a client without contact details that asks for originals: they are left out.
COMMONS_THUMB_WIDTH = 960
PICTURES = ('.jpg', '.jpeg', '.png', '.webp')
IMAGES_PER_OBJECT = 2  # the main view and one more (often the side): only one of them can enter the bank


class SourceError(RuntimeError):
    """A source did not give what was asked. The message names the address and the answer."""


class Throttled(SourceError):
    pass


@dataclass(frozen=True)
class Candidate:
    id: str            # '<source>:<object>:<image number>'
    source: str
    source_page: str
    image_url: str
    licence: str
    credit: str
    title: str
    note: str          # what the source says about the object: material, culture, date

    @property
    def object_id(self) -> str:
        return self.id.rsplit(':', 1)[0]

    def as_dict(self) -> dict:
        return asdict(self)


class Http:
    def __init__(self, session: requests.Session | None = None, clock=time.monotonic, sleep=time.sleep):
        self.session = session or requests.Session()
        self.session.headers['User-Agent'] = USER_AGENT
        self.clock, self.sleep = clock, sleep
        self.last: dict[str, float] = {}

    def get(self, url: str, params: dict | None = None) -> requests.Response:
        host = urlsplit(url).netloc
        for attempt in range(1, RETRIES + 1):
            wait = self.last.get(host, -1e9) + INTERVAL_SECONDS.get(host, DEFAULT_INTERVAL_SECONDS) - self.clock()
            if wait > 0:
                self.sleep(wait)
            self.last[host] = self.clock()
            try:
                response = self.session.get(url, params=params, timeout=90)
            except requests.RequestException as error:
                if attempt == RETRIES:
                    raise SourceError(f'{url}: {error}') from error
                self.sleep(5.0 * attempt)
                continue
            if response.status_code == 200:
                return response
            if response.status_code not in (429, 503) or attempt == RETRIES:
                break
            asked = response.headers.get('retry-after', '')
            pause = float(asked) if asked.isdigit() else 5.0 * 2 ** attempt
            if pause > LONGEST_WAIT_SECONDS:
                raise Throttled(f'{url}: asked to wait {pause:.0f} s')
            self.sleep(max(pause, 5.0))
        kind = Throttled if response.status_code == 429 else SourceError
        raise kind(f'{url}: HTTP {response.status_code}')

    def json(self, url: str, params: dict | None = None) -> dict:
        return self.get(url, params).json()


def licence_allowed(licence: str) -> bool:
    """CC0, public domain or CC BY. Share-alike, non-commercial and no-derivatives are refused."""
    name = ' '.join(licence.lower().replace('-', ' ').split())
    if name in ('cc0', 'cc0 1.0', 'public domain', 'pd', 'pdm 1.0'):
        return True
    # A country code is allowed only after a version: without one, 'sa', 'nc' and 'nd' would read as countries.
    return re.fullmatch(r'cc by(?: \d\.\d(?: (?!sa|nc|nd)[a-z]{2})?)?', name) is not None


def _plain(text: str) -> str:
    return ' '.join(re.sub(r'<[^>]+>', ' ', text or '').split())


def met(http: Http, query: str, limit: int, skip: int = 0) -> list[Candidate]:
    """Metropolitan Museum open access. v1 search was retired 2026-10-01; v1.1 pages with offset and limit."""
    base = 'https://collectionapi.metmuseum.org/public/collection'
    found = http.json(f'{base}/v1.1/search', {'q': query, 'hasImages': 'true', 'offset': skip, 'limit': limit * 3})
    out: list[Candidate] = []
    objects = 0
    for number in found.get('objectIDs') or []:
        if objects >= limit:
            break
        try:
            item = http.json(f'{base}/v1/objects/{number}')
        except Throttled:
            raise
        except SourceError as error:  # the index lists objects that have no record
            print(f'  skipped met:{number}: {error}')
            continue
        if not item.get('isPublicDomain') or not item.get('primaryImage'):
            continue
        objects += 1
        images = [item['primaryImage'], *item.get('additionalImages', [])][:IMAGES_PER_OBJECT]
        note = ', '.join(filter(None, (item.get('objectName'), item.get('medium'), item.get('culture'),
                                       item.get('objectDate'))))
        out += [Candidate(f'met:{number}:{n}', 'met', item['objectURL'], url.replace(' ', '%20'), 'CC0',
                          item.get('creditLine') or 'The Metropolitan Museum of Art', item.get('title', ''), note)
                for n, url in enumerate(images)]
    return out


def cleveland(http: Http, query: str, limit: int, skip: int = 0) -> list[Candidate]:
    """Cleveland Museum of Art open access, CC0 records only."""
    found = http.json('https://openaccess-api.clevelandart.org/api/artworks/',
                      {'q': query, 'cc0': 1, 'has_image': 1, 'limit': limit, 'skip': skip})
    out: list[Candidate] = []
    for item in found.get('data', []):
        if item.get('share_license_status') != 'CC0':
            continue
        images = [item.get('images') or {}, *(item.get('alternate_images') or [])]
        urls = [i['web']['url'] for i in images if i.get('web')][:IMAGES_PER_OBJECT]
        note = ', '.join(filter(None, (item.get('type'), item.get('technique'), ' '.join(item.get('culture') or []),
                                       item.get('creation_date'))))
        out += [Candidate(f'cleveland:{item["id"]}:{n}', 'cleveland', item['url'], url, 'CC0',
                          item.get('creditline') or 'The Cleveland Museum of Art', item.get('title', ''), note)
                for n, url in enumerate(urls)]
    return out


def commons(http: Http, query: str, limit: int, skip: int = 0) -> list[Candidate]:
    """Wikimedia Commons files whose own licence allows reuse. `query` is search words, or 'Category:<name>' for the
    files of one category (cheaper for Commons than a search, which it refuses when busy; `skip` does not apply)."""
    if query.startswith('Category:'):
        pick = {'generator': 'categorymembers', 'gcmtitle': query, 'gcmtype': 'file', 'gcmlimit': min(limit, 50)}
    else:
        pick = {'generator': 'search', 'gsrnamespace': 6, 'gsrsearch': f'{query} filetype:bitmap',
                'gsrlimit': min(limit, 50), 'gsroffset': skip}
    found = http.json('https://commons.wikimedia.org/w/api.php', pick | {
        'action': 'query', 'format': 'json', 'maxlag': 5, 'prop': 'imageinfo', 'iiprop': 'url|size|extmetadata',
        'iiurlwidth': COMMONS_THUMB_WIDTH})
    if 'error' in found:
        raise SourceError(f'commons search {query!r}: {found["error"].get("info")}')
    out: list[Candidate] = []
    for page in (found.get('query') or {}).get('pages', {}).values():
        info = (page.get('imageinfo') or [{}])[0]
        if info.get('width', 0) <= COMMONS_THUMB_WIDTH:
            continue
        if not urlsplit(info.get('url', '')).path.lower().endswith(PICTURES):  # Commons adds a query to the address
            continue
        meta = {key: value.get('value', '') for key, value in info.get('extmetadata', {}).items()}
        licence = meta.get('LicenseShortName', '')
        credit = _plain(meta.get('Artist', '')) or _plain(meta.get('Credit', ''))
        if not licence_allowed(licence) or (licence.lower().startswith('cc by') and not credit):
            continue
        out.append(Candidate(f'commons:{page["pageid"]}:0', 'commons', info['descriptionurl'],
                             info['thumburl'], licence, credit, page['title'],
                             _plain(meta.get('ImageDescription', ''))[:200]))
    return out


SOURCES = {'met': met, 'cleveland': cleveland, 'commons': commons}

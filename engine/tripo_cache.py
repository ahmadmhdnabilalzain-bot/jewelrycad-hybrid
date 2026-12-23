"""Tripo cache: every design is paid for once (founder ledger #49).

Tripo image-to-3D is the only paid AI step. Its output is a pure function of what we send: the exact photo bytes
uploaded, the model version and the generation settings. So the cache is content-addressed:

    key = sha256("tripo-cache-v1" \\0 photo bytes \\0 model \\0 canonical JSON of the settings)

and every generation looks the key up first. A hit costs nothing; a miss is generated once and stored. Re-running
a benchmark, a blind test or a customer job after an engine change therefore spends zero credits.

Store: the GitHub release `tripo-cache` of this repository (`<key>.glb` + `<key>.task.json`), behind a small
store interface so it can move to Vercel Blob later. `LocalStore` is the same layout in a folder (tests, offline).
The task JSON keeps the original Tripo task record plus a `cache` block: key inputs, source, GLB sha256 (checked on
every read).

usage:
  uv run python engine/tripo_cache.py key PHOTO [--model v3.1-20260211] [--autofix]
  uv run python engine/tripo_cache.py list
  uv run python engine/tripo_cache.py backfill [--dry-run]   # phase0-tripo, phase0b-tripo-pre, -pre-autofix
Environment: GH_TOKEN or GITHUB_TOKEN (contents: write to add), GITHUB_REPOSITORY (default: this repo),
TRIPO_CACHE=off | local:<dir> | release (default: release when a token is set, else ~/.cache/jewelrycad/tripo).
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import sys
import time
import zipfile
from pathlib import Path

KEY_VERSION = b"tripo-cache-v1"
DEFAULT_REPO = "ahmadmhdnabilalzain-bot/jewelrycad-hybrid"
DEFAULT_TAG = "tripo-cache"
API = "https://api.github.com"
UPLOADS = "https://uploads.github.com"
# Request fields that are not generation settings: the uploaded file token changes per upload, the model is
# hashed on its own.
NOT_SETTINGS = ("input", "file", "model", "model_version")
# Defaults the API applies when a field is omitted, made explicit so {"autofix": False} == {} in the key.
SETTING_DEFAULTS = {"enable_image_autofix": False}


# ---------------------------------------------------------------------------------------------------------
# Keys
# ---------------------------------------------------------------------------------------------------------

def settings_from_body(body: dict) -> dict:
    """The generation settings of a Tripo request body (everything but the input file and the model)."""
    s = {k: v for k, v in body.items() if k not in NOT_SETTINGS}
    for k, v in SETTING_DEFAULTS.items():
        s[k] = bool(s.get(k, v))
    return s


def cache_key(photo_bytes: bytes, model: str, settings: dict) -> str:
    """sha256 over the exact uploaded bytes, the model version and the canonical settings."""
    h = hashlib.sha256()
    for part in (KEY_VERSION, bytes(photo_bytes), model.encode("utf-8"),
                 json.dumps(settings, sort_keys=True, separators=(",", ":")).encode("utf-8")):
        h.update(part)
        h.update(b"\0")
    return h.hexdigest()


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _with_cache_meta(task: dict, key: str, glb: Path, meta: dict) -> dict:
    return {**task, "cache": {"key": key, "glb_sha256": _sha256_file(glb), "glb_bytes": glb.stat().st_size,
                              "stored": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), **meta}}


class CacheError(Exception):
    pass


# ---------------------------------------------------------------------------------------------------------
# Stores
# ---------------------------------------------------------------------------------------------------------

class LocalStore:
    """<root>/<key>.glb + <key>.task.json."""

    def __init__(self, root):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.name = f"local:{self.root}"

    def has(self, key: str) -> bool:
        return (self.root / f"{key}.glb").exists() and (self.root / f"{key}.task.json").exists()

    def keys(self) -> list[str]:
        return sorted(p.name[:-4] for p in self.root.glob("*.glb") if (self.root / f"{p.name[:-4]}.task.json").exists())

    def get(self, key: str, dest_glb) -> dict | None:
        if not self.has(key):
            return None
        task = json.loads((self.root / f"{key}.task.json").read_text(encoding="utf-8"))
        dest_glb = Path(dest_glb)
        dest_glb.write_bytes((self.root / f"{key}.glb").read_bytes())
        _verify(task, dest_glb)
        return task

    def put(self, key: str, glb, task: dict, meta: dict | None = None) -> dict:
        glb = Path(glb)
        rec = _with_cache_meta(task, key, glb, meta or {})
        (self.root / f"{key}.glb").write_bytes(glb.read_bytes())
        (self.root / f"{key}.task.json").write_text(json.dumps(rec, indent=1), encoding="utf-8")
        return rec


class ReleaseStore:
    """Assets of a GitHub release (REST API only). The asset list is read once and kept up to date locally."""

    def __init__(self, repo: str = DEFAULT_REPO, tag: str = DEFAULT_TAG, token: str | None = None, session=None,
                 create: bool = True):
        import requests
        self.repo, self.tag = repo, tag
        self.token = token or os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
        self.s = session or requests.Session()
        self.create = create
        self.name = f"release:{repo}@{tag}"
        self._release = None
        self._assets = None

    def _hdr(self, accept="application/vnd.github+json"):
        h = {"Accept": accept, "X-GitHub-Api-Version": "2022-11-28"}
        if self.token:
            h["Authorization"] = f"Bearer {self.token}"
        return h

    def release(self) -> dict | None:
        if self._release is None:
            r = self.s.get(f"{API}/repos/{self.repo}/releases/tags/{self.tag}", headers=self._hdr(), timeout=60)
            if r.status_code == 404:
                if not self.create:
                    return None
                r = self.s.post(f"{API}/repos/{self.repo}/releases", headers=self._hdr(), timeout=60, json={
                    "tag_name": self.tag, "name": "Tripo cache (content-addressed, ledger #49)",
                    "body": "Every Tripo image-to-3D output, keyed by sha256(photo bytes + model + settings). "
                            "Written and read by engine/tripo_cache.py; never edit by hand."})
            if r.status_code >= 300:
                raise CacheError(f"release {self.tag}: HTTP {r.status_code} {r.text[:200]}")
            self._release = r.json()
        return self._release

    def assets(self) -> dict:
        if self._assets is None:
            rel = self.release()
            self._assets = {}
            if rel is None:
                return self._assets
            page = 1
            while True:
                r = self.s.get(f"{API}/repos/{self.repo}/releases/{rel['id']}/assets", headers=self._hdr(),
                               params={"per_page": 100, "page": page}, timeout=60)
                if r.status_code >= 300:
                    raise CacheError(f"assets of {self.tag}: HTTP {r.status_code}")
                batch = r.json()
                self._assets.update({a["name"]: a for a in batch})
                if len(batch) < 100:
                    break
                page += 1
        return self._assets

    def has(self, key: str) -> bool:
        a = self.assets()
        return f"{key}.glb" in a and f"{key}.task.json" in a

    def keys(self) -> list[str]:
        a = self.assets()
        return sorted(n[:-4] for n in a if n.endswith(".glb") and f"{n[:-4]}.task.json" in a)

    def _download(self, name: str) -> bytes:
        a = self.assets()[name]
        r = self.s.get(f"{API}/repos/{self.repo}/releases/assets/{a['id']}",
                       headers=self._hdr("application/octet-stream"), timeout=600)
        if r.status_code >= 300:
            raise CacheError(f"download {name}: HTTP {r.status_code}")
        return r.content

    def get(self, key: str, dest_glb) -> dict | None:
        if not self.has(key):
            return None
        task = json.loads(self._download(f"{key}.task.json"))
        dest_glb = Path(dest_glb)
        dest_glb.write_bytes(self._download(f"{key}.glb"))
        _verify(task, dest_glb)
        return task

    def _upload(self, name: str, data: bytes, ctype: str):
        rel = self.release()
        if name in self.assets():  # replace (only happens if a broken upload left half an entry)
            self.s.delete(f"{API}/repos/{self.repo}/releases/assets/{self.assets()[name]['id']}", headers=self._hdr(),
                          timeout=60)
        r = self.s.post(f"{UPLOADS}/repos/{self.repo}/releases/{rel['id']}/assets", params={"name": name},
                        headers={**self._hdr(), "Content-Type": ctype}, data=data, timeout=900)
        if r.status_code >= 300:
            raise CacheError(f"upload {name}: HTTP {r.status_code} {r.text[:200]}")
        self.assets()[name] = r.json()

    def put(self, key: str, glb, task: dict, meta: dict | None = None) -> dict:
        glb = Path(glb)
        rec = _with_cache_meta(task, key, glb, meta or {})
        # GLB first: an entry counts only when both files exist, so a crash in between leaves no false hit
        self._upload(f"{key}.glb", glb.read_bytes(), "model/gltf-binary")
        self._upload(f"{key}.task.json", json.dumps(rec, indent=1).encode("utf-8"), "application/json")
        return rec


def _verify(task: dict, glb: Path):
    want = task.get("cache", {}).get("glb_sha256")
    if want and _sha256_file(glb) != want:
        glb.unlink(missing_ok=True)
        raise CacheError(f"cached GLB {glb.name} fails its sha256 check")
    if glb.read_bytes()[:4] != b"glTF":
        raise CacheError(f"cached file {glb.name} is not a GLB")


def default_store():
    """TRIPO_CACHE=off → None; local:<dir> → LocalStore; otherwise the release when a token is available."""
    mode = os.environ.get("TRIPO_CACHE", "")
    if mode == "off":
        return None
    if mode.startswith("local:"):
        return LocalStore(mode[6:])
    if mode == "release" or os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN"):
        return ReleaseStore(os.environ.get("GITHUB_REPOSITORY", DEFAULT_REPO))
    return LocalStore(Path.home() / ".cache" / "jewelrycad" / "tripo")


# ---------------------------------------------------------------------------------------------------------
# The one call every Tripo caller makes
# ---------------------------------------------------------------------------------------------------------

def lookup(store, key: str, dest_glb) -> dict | None:
    """The cached task with its mesh in dest_glb, or None. A cache that cannot be read is a miss, said aloud: the
    design is generated again rather than the customer's job lost."""
    try:
        return store.get(key, dest_glb)
    except (CacheError, OSError, ValueError) as e:  # OSError: network errors of requests too
        Path(dest_glb).unlink(missing_ok=True)
        print(f"WARNING: Tripo cache {store.name}: reading {key[:12]} failed, counted as a miss: {e!r}", flush=True)
        return None


def keep(store, key: str, glb, task: dict, meta: dict) -> dict:
    """Store a paid mesh → its record. A failed upload never costs the mesh: it stays in `glb`, and the record says
    that the cache does not have it."""
    try:
        return store.put(key, glb, task, meta)
    except (CacheError, OSError, ValueError) as e:
        print(f"WARNING: Tripo cache {store.name}: {key[:12]} was paid for and is NOT cached: {e!r}. "
              f"The mesh is in {glb}", flush=True)
        return {**task, "cache_error": repr(e)[:300]}


def generate_cached(photo_bytes: bytes, model: str, settings: dict, dest_glb, generate, store=None,
                    meta: dict | None = None) -> tuple[dict, bool]:
    """Look up first; on a miss call generate() → (glb_path, task dict), store it, return (task, hit).
    generate() is the only thing that spends credits."""
    store = default_store() if store is None else store
    key = cache_key(photo_bytes, model, settings)
    if store is not None:
        task = lookup(store, key, dest_glb)
        if task is not None:
            return task, True
    glb, task = generate()
    if store is not None:
        task = keep(store, key, glb, task, {"model": model, "settings": settings, **(meta or {})})
    return task, False


# ---------------------------------------------------------------------------------------------------------
# Backfill: what was already paid for goes into the cache
# ---------------------------------------------------------------------------------------------------------

# release → (input bytes: raw holdout photo or the preprocessed upload on the release, enable_image_autofix)
BACKFILL = {
    "phase0-tripo": ("raw", False),
    "phase0b-tripo-pre": ("input_png", False),
    "phase0b-tripo-pre-autofix": ("input_png", True),
}


def _holdout_names():
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
    from tripo_generate import HOLDOUT, request_body  # noqa: E402 - the photo table and the exact request
    return HOLDOUT, request_body


def backfill(store: ReleaseStore, releases=tuple(BACKFILL), dry_run: bool = False, work=None) -> list[dict]:
    """Copy every paid Tripo output on the Phase 0/0b releases into the cache under its content key. The holdout
    PHOTOS zip is the only blind-holdout file read (never the targets)."""
    import requests  # noqa: F401
    HOLDOUT, request_body = _holdout_names()
    work = Path(work or Path.home() / ".cache" / "jewelrycad" / "backfill")
    work.mkdir(parents=True, exist_ok=True)
    photos = None
    rows = []
    for rel in releases:
        src = ReleaseStore(store.repo, rel, store.token, store.s, create=False)
        names = src.assets()
        kind, autofix = BACKFILL[rel]
        for hid in sorted(HOLDOUT):
            if f"{hid}.glb" not in names or f"{hid}.task.json" not in names:
                continue
            task = json.loads(src._download(f"{hid}.task.json"))
            model = task.get("model")
            if not model:
                rows.append({"release": rel, "id": hid, "status": "skip: no model in task.json"})
                continue
            if kind == "raw":
                if photos is None:
                    hz = ReleaseStore(store.repo, "blind-holdout-v1", store.token, store.s, create=False)
                    photos = zipfile.ZipFile(io.BytesIO(hz._download("holdout_photos.zip")))
                name = HOLDOUT[hid]
                member = next((m for m in photos.namelist() if m.endswith("/" + name) or m == name), None)
                if member is None:
                    rows.append({"release": rel, "id": hid, "status": f"skip: {name} not in holdout_photos.zip"})
                    continue
                photo = photos.read(member)
            else:
                if f"{hid}.input.png" not in names:
                    rows.append({"release": rel, "id": hid, "status": "skip: no input.png"})
                    continue
                photo = src._download(f"{hid}.input.png")
            settings = settings_from_body(request_body("-", model, task.get("autofix", autofix)))
            key = cache_key(photo, model, settings)
            row = {"release": rel, "id": hid, "key": key, "model": model, "settings": settings,
                   "credits": task.get("credits_consumed")}
            if store.has(key):
                row["status"] = "present"
            elif dry_run:
                row["status"] = "would add"
            else:
                glb = work / f"{key}.glb"
                glb.write_bytes(src._download(f"{hid}.glb"))
                store.put(key, glb, task, {"model": model, "settings": settings, "source": f"release {rel}",
                                           "design": hid, "photo": task.get("photo"), "backfill": True})
                glb.unlink()
                row["status"] = "added"
            rows.append(row)
            print(json.dumps(row), flush=True)
    return rows


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description="Tripo content-addressed cache")
    sub = ap.add_subparsers(dest="cmd", required=True)
    k = sub.add_parser("key")
    k.add_argument("photo")
    k.add_argument("--model", default="v3.1-20260211")
    k.add_argument("--autofix", action="store_true")
    sub.add_parser("list")
    b = sub.add_parser("backfill")
    b.add_argument("--dry-run", action="store_true")
    b.add_argument("--index", help="write the backfill rows as JSON here")
    a = ap.parse_args(argv)
    if a.cmd == "key":
        _, request_body = _holdout_names()
        s = settings_from_body(request_body("-", a.model, a.autofix))
        print(cache_key(Path(a.photo).read_bytes(), a.model, s))
        return
    store = default_store()
    if a.cmd == "list":
        for key in store.keys():
            print(key)
        return
    if not isinstance(store, ReleaseStore):
        sys.exit("backfill needs the release store (set GH_TOKEN)")
    rows = backfill(store, dry_run=a.dry_run)
    if a.index:
        Path(a.index).write_text(json.dumps(rows, indent=1))
    print(f"{sum(r.get('status') == 'added' for r in rows)} added, "
          f"{sum(r.get('status') == 'present' for r in rows)} already present, "
          f"{sum(str(r.get('status')).startswith('skip') for r in rows)} skipped")


if __name__ == "__main__":
    main()

"""Self-check for engine/tripo_cache.py and its use in tools/tripo_generate.py (offline, no credits, no network).
Run: uv run python engine/test_tripo_cache.py"""
import json
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "tools"))

import tripo_cache as T  # noqa: E402
import tripo_generate as G  # noqa: E402

GLB = b"glTF" + bytes(range(256)) * 4

# 1. keys: deterministic, sensitive to every input, insensitive to dict order and to the file token
body = G.request_body("tok-1", "v3.1-20260211", False)
s = T.settings_from_body(body)
assert s == {"texture": False, "pbr": False, "geometry_quality": "detailed", "enable_image_autofix": False}, s
assert T.settings_from_body(G.request_body("tok-2", "v3.1-20260211", False)) == s, "file token is not a setting"
k = T.cache_key(b"photo", "v3.1-20260211", s)
assert len(k) == 64 and k == T.cache_key(b"photo", "v3.1-20260211", dict(reversed(list(s.items()))))
assert k != T.cache_key(b"photo2", "v3.1-20260211", s), "photo bytes"
assert k != T.cache_key(b"photo", "v3.0-20250812", s), "model"
assert k != T.cache_key(b"photo", "v3.1-20260211", T.settings_from_body(G.request_body("t", "v3.1-20260211", True))), \
    "autofix"
assert T.settings_from_body({"texture": False}) == T.settings_from_body({"texture": False, "enable_image_autofix": False})
# no length-extension ambiguity between fields
assert T.cache_key(b"ab", "c", {}) != T.cache_key(b"a", "bc", {})

with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    # 2. LocalStore: round trip with integrity check
    st = T.LocalStore(tmp / "cache")
    glb = tmp / "a.glb"
    glb.write_bytes(GLB)
    assert not st.has(k) and st.get(k, tmp / "x.glb") is None
    rec = st.put(k, glb, {"task_id": "t1", "credits_consumed": 40}, {"design": "H1"})
    assert st.has(k) and st.keys() == [k]
    got = st.get(k, tmp / "b.glb")
    assert got["task_id"] == "t1" and got["cache"]["design"] == "H1" and (tmp / "b.glb").read_bytes() == GLB
    assert rec["cache"]["glb_sha256"] == got["cache"]["glb_sha256"]
    (tmp / "cache" / f"{k}.glb").write_bytes(b"glTF-corrupted")
    try:
        st.get(k, tmp / "c.glb")
        raise AssertionError("corrupted GLB accepted")
    except T.CacheError:
        pass
    (tmp / "cache" / f"{k}.glb").write_bytes(GLB)

    # 3. generate_cached: one paid call, then hits only
    calls = []

    def gen():
        calls.append(1)
        p = tmp / "gen.glb"
        p.write_bytes(GLB)
        return p, {"task_id": "t2"}
    st2 = T.LocalStore(tmp / "cache2")
    t1, hit1 = T.generate_cached(b"img", "m", {"a": 1}, tmp / "o1.glb", gen, st2)
    t2, hit2 = T.generate_cached(b"img", "m", {"a": 1}, tmp / "o2.glb", gen, st2)
    t3, hit3 = T.generate_cached(b"img", "m", {"a": 2}, tmp / "o3.glb", gen, st2)
    assert (hit1, hit2, hit3) == (False, True, False) and len(calls) == 2, (hit1, hit2, hit3, calls)
    assert (tmp / "o2.glb").read_bytes() == GLB

    # 4. ReleaseStore against a fake GitHub REST API (pagination, upload order, download, missing release)
    class Resp:
        def __init__(self, code, data=None, content=b""):
            self.status_code, self._d, self.content = code, data, content
            self.text = json.dumps(data) if data is not None else ""

        def json(self):
            return self._d

    class FakeGitHub:
        def __init__(self, n_old=150):
            self.release = None
            self.assets = [{"id": i, "name": f"old{i}.bin"} for i in range(n_old)]
            self.blobs, self.log = {}, []

        def get(self, url, headers=None, params=None, timeout=None):
            self.log.append(("GET", url))
            if url.endswith("/releases/tags/tripo-cache"):
                return Resp(404, {}) if self.release is None else Resp(200, self.release)
            if url.endswith("/releases/7/assets"):
                p = params["page"]
                return Resp(200, self.assets[(p - 1) * 100: p * 100])
            if "/releases/assets/" in url:
                aid = int(url.rsplit("/", 1)[1])
                assert headers["Accept"] == "application/octet-stream"
                return Resp(200, content=self.blobs[aid])
            return Resp(404, {})

        def post(self, url, headers=None, params=None, data=None, json=None, timeout=None):  # noqa: A002
            self.log.append(("POST", url))
            if url.endswith("/releases"):
                self.release = {"id": 7, "tag_name": json["tag_name"]}
                return Resp(201, self.release)
            assert url.startswith(T.UPLOADS) and url.endswith("/releases/7/assets")
            aid = 1000 + len(self.blobs)
            self.blobs[aid] = data
            a = {"id": aid, "name": params["name"]}
            self.assets.append(a)
            return Resp(201, a)

        def delete(self, url, headers=None, timeout=None):
            self.log.append(("DELETE", url))
            return Resp(204)

    fake = FakeGitHub()
    rs = T.ReleaseStore("o/r", token="x", session=fake)
    assert not rs.has(k), "150 unrelated assets over 2 pages, no entry"
    assert fake.release is not None, "release created on first use"
    assert len(rs.assets()) == 150
    rs.put(k, glb, {"task_id": "t3"}, {"design": "H2"})
    ups = [u for m, u in fake.log if m == "POST" and u.startswith(T.UPLOADS)]
    assert len(ups) == 2 and rs.has(k), "GLB, then the task record"
    names = [a["name"] for a in fake.assets[-2:]]
    assert names == [f"{k}.glb", f"{k}.task.json"], names
    rs2 = T.ReleaseStore("o/r", token="x", session=fake)  # a fresh process sees the entry
    got = rs2.get(k, tmp / "r.glb")
    assert got["task_id"] == "t3" and (tmp / "r.glb").read_bytes() == GLB
    assert T.ReleaseStore("o/r", token="x", session=FakeGitHub(), create=False).has(k) is False

    # 5. tools/tripo_generate.py: a cache hit writes the GLB and the task record and never touches the API
    out = tmp / "out"
    out.mkdir()
    photo = tmp / "H1.input.png"
    photo.write_bytes(b"\x89PNG fake upload bytes")
    key = G.cache_key_for(photo, "v3.1-20260211", True)
    st3 = T.LocalStore(tmp / "cache3")
    st3.put(key, glb, {"task_id": "paid-once", "status": "success"}, {"design": "H1"})

    def no_network(*a, **kw):
        raise AssertionError("a cache hit must not call Tripo")
    G.call, G.requests.get = no_network, no_network
    G.generate("https://x", "H1", photo, "v3.1-20260211", {}, out, autofix=True, cache=st3)
    meta = json.loads((out / "H1.task.json").read_text())
    assert (out / "H1.glb").read_bytes() == GLB and meta["cache_hit"] == key and meta["task_id"] == "paid-once"
    # a different setting is a different key: no false hit (the fake network then proves it would pay)
    try:
        G.generate("https://x", "H2", photo, "v3.1-20260211", {}, out, autofix=False, cache=st3)
        raise AssertionError("autofix=False must not hit the autofix=True entry")
    except AssertionError as e:
        assert "must not call Tripo" in str(e), e

# 6. backfill plan: every Phase 0/0b release maps to the bytes Tripo actually received
assert T.BACKFILL["phase0-tripo"] == ("raw", False)
assert T.BACKFILL["phase0b-tripo-pre-autofix"] == ("input_png", True)
print("test_tripo_cache OK")

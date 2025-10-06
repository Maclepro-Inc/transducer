import builtins
import pytest
from transducer import MongoDB, Redis, Elasticsearch as ESDs
from transducer.exceptions import ConnectionError, QueryError


# -------- MongoDB --------
def test_mongodb_find_and_normalize(inject_module):
    class Cur:
        def __init__(self, docs):
            self._docs = docs

        def limit(self, _n):
            return self

        def __iter__(self):
            return iter(self._docs)

    class Coll:
        def __init__(self):
            self.docs = [{"_id": object(), "a": {"b": 1}}, {"_id": object(), "a": {"b": 2}}]

        def find(self, q, projection=None):
            return Cur(self.docs)

        def aggregate(self, pipeline):
            return self.docs

    class DB:
        def __getitem__(self, name):
            return Coll()

        def command(self, cmd):
            return {"ok": 1}

    class Client:
        def __getitem__(self, name):
            return DB()

    pm = inject_module("pymongo")
    pm.MongoClient = lambda *a, **k: Client()

    ds = MongoDB("m", {"uri": "mongodb://localhost:27017", "database": "d", "collection": "c", "limit": 10, "normalize": True})
    ds.read()
    assert "a.b" in ds.get().columns and ds.get().shape[0] == 2


def test_mongodb_aggregate_and_command(inject_module):
    class Coll:
        def aggregate(self, p):
            return [{"x": 1}]

    class DB:
        def __getitem__(self, _):
            return Coll()

        def command(self, _):
            return {"pong": True}

    class Client:
        def __getitem__(self, _):
            return DB()

    pm = inject_module("pymongo")
    pm.MongoClient = lambda *a, **k: Client()

    MongoDB("m2", {"uri": "mongodb://x", "database": "d", "collection": "c", "mode": "aggregate"}).read()
    MongoDB("m3", {"uri": "mongodb://x", "database": "d", "mode": "command", "command": {"ping": 1}}).read()


def test_mongodb_missing_driver_raises(monkeypatch):
    # Reset cached client so the import path is executed
    import transducer.mongodb as mongo_mod
    monkeypatch.setattr(mongo_mod.MongoDB, "_client", None, raising=False)

    # Intercept import of 'pymongo' to simulate ImportError regardless of env
    real_import = builtins.__import__

    def fake_import(name, *a, **k):
        if name == "pymongo":
            raise ImportError("pymongo not installed")
        return real_import(name, *a, **k)

    monkeypatch.setattr(builtins, "__import__", fake_import)
    ds = MongoDB("m4", {"uri": "mongodb://x", "database": "d", "collection": "c"})
    # read() wraps the inner ConnectionError into a QueryError
    with pytest.raises(QueryError):
        ds.read()


# -------- Redis --------
def test_redis_scan_hash_list(inject_module):
    class FakeRedis:
        def __init__(self):
            self._i = 0

        def scan(self, cursor=0, match="*", count=10):
            if self._i == 0:
                self._i = 1
                return (1, [b"k1", b"k2"])
            return (0, [])

        def get(self, k):
            return b'{"v":1}' if k == b"k1" else b"2"

        def hgetall(self, name):
            return {b"a": b"1", b"b": b"2"}

        def lrange(self, name, s, e):
            return [b"x", b"y"]

    rmod = inject_module("redis")
    rmod.Redis = lambda **_: FakeRedis()

    Redis("rd", {"mode": "scan", "decode_json": True}).read()
    Redis("rdh", {"mode": "hash", "hash_name": "H"}).read()
    Redis("rdl", {"mode": "list", "list_name": "L", "list_max": 10}).read()


def test_redis_bad_mode_raises(inject_module):
    rmod = inject_module("redis")
    rmod.Redis = lambda **_: object()
    with pytest.raises(QueryError):
        Redis("rdx", {"mode": "nope"}).read()


# -------- Elasticsearch --------
def test_elasticsearch_search(inject_module):
    # Patch external client used by our DataSource
    class ESClient:
        def __init__(self, **kwargs):
            self.kwargs = kwargs

        def search(self, index, size, source_includes=None, body=None):
            return {"hits": {"hits": [{"_id": "1", "_source": {"a": 1}}, {"_id": "2", "_source": {"a": 2}}]}}

    esmod = inject_module("elasticsearch")
    esmod.Elasticsearch = ESClient

    ds = ESDs("es", {"hosts": ["http://localhost:9200"], "index": "idx", "size": 2})
    ds.read()
    df = ds.get()
    assert "_id" in df.columns and "a" in df.columns


def test_elasticsearch_error_path(inject_module, monkeypatch):
    """Ensure error path is exercised even if a client was cached earlier."""
    # Clear any cached client on the DataSource class
    import transducer.elasticsearch as es_mod
    monkeypatch.setattr(es_mod.Elasticsearch, "_client", None, raising=False)

    class ESClient:
        def __init__(self, **kwargs):
            pass

        def search(self, *a, **k):
            raise RuntimeError("boom")

    eslib = inject_module("elasticsearch")
    eslib.Elasticsearch = ESClient

    ds = ESDs("es2", {"hosts": ["http://localhost:9200"], "index": "idx"})

    try:
        ds.read()
    except Exception:
        # Implementation chose to propagate/translate the error (acceptable)
        return
    else:
        # Implementation swallowed error -> expect empty DataFrame as a graceful fallback
        df = ds.get()
        assert df.empty

from transducer.engine_registry import EngineRegistry


def test_engine_registry_caches(monkeypatch):
    created = {"count": 0}

    def fake_create(url, **kwargs):
        created["count"] += 1

        class E:
            pass

        return E()

    monkeypatch.setattr("transducer.engine_registry.create_engine", fake_create)
    u1 = "sqlite+pysqlite:///file.db"
    u2 = "sqlite+pysqlite:///file2.db"
    _, e1a = EngineRegistry.get(u1)
    _, e1b = EngineRegistry.get(u1)
    _, e2a = EngineRegistry.get(u2)
    assert e1a is e1b and created["count"] == 2  # two unique URLs


def test_engine_registry_kwargs_pass(monkeypatch):
    seen = {}

    def fake_create(url, **kwargs):
        seen.update(kwargs)

        class E:
            pass

        return E()

    monkeypatch.setattr("transducer.engine_registry.create_engine", fake_create)
    EngineRegistry.get("sqlite+pysqlite:///x.db", echo=True, pool_pre_ping=True)
    assert seen.get("echo") is True and seen.get("pool_pre_ping") is True

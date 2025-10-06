# --- ensure src/ is importable (src-layout projects) ---
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))
# -------------------------------------------------------

import sys as _sys
from io import BytesIO
import types
import pytest
import pandas as pd


# ----------------- helpers -----------------
@pytest.fixture
def inject_module(monkeypatch):
    """Inject a fake module into sys.modules and clean it up after."""
    created = []

    def _inject(name: str, mod: object | None = None):
        if mod is None:
            mod = types.SimpleNamespace()
        monkeypatch.setitem(_sys.modules, name, mod)
        created.append(name)
        return mod

    yield _inject

    for name in created:
        _sys.modules.pop(name, None)


@pytest.fixture
def fake_engine():
    """Minimal SQLAlchemy-like Engine with connect()/begin() contexts."""
    class FakeConn:
        def __init__(self, rowcount=1, raise_on_exec=None):
            self._rowcount = rowcount
            self._raise = raise_on_exec

        def execute(self, *_a, **_k):
            if self._raise:
                raise self._raise
            return types.SimpleNamespace(rowcount=self._rowcount)

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    class FakeBegin:
        def __init__(self, rowcount=1, raise_on_exec=None, no_rowcount=False):
            self._rowcount = rowcount
            self._raise = raise_on_exec
            self._no = no_rowcount

        def execute(self, *_a, **_k):
            if self._raise:
                raise self._raise
            return object() if self._no else types.SimpleNamespace(rowcount=self._rowcount)

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    class Engine:
        def __init__(self):
            self._begin_kwargs = {}

        def connect(self):
            return FakeConn()

        def begin(self):
            return FakeBegin(**self._begin_kwargs)

    return Engine()


@pytest.fixture
def patch_registry_get(monkeypatch, fake_engine):
    """Patch EngineRegistry.get to return (url, fake_engine) and record calls."""
    calls = {"last_url": None, "kwargs": None}

    def fake_get(url: str, **kwargs):
        calls["last_url"] = url
        calls["kwargs"] = kwargs
        return url, fake_engine

    import transducer.engine_registry as er

    monkeypatch.setattr(er.EngineRegistry, "get", staticmethod(fake_get))
    return calls


# ---------- in-memory bytes for file readers ----------
@pytest.fixture
def as_bytesio_csv(monkeypatch):
    # Patch the canonical function...
    from transducer import io_utils as iou

    def fake_as_bytesio(_path, **_):
        # Delimiter |, quoted ~ with a doublequote present for replacement tests
        return BytesIO(b'id|name|note\n1|Alice|hello "~pipe~"\n2|Bob|x\n')

    monkeypatch.setattr(iou, "as_bytesio", fake_as_bytesio)
    # ...and also the bound symbol inside the reader module (safety)
    import transducer.csv as csvmod

    monkeypatch.setattr(csvmod, "as_bytesio", fake_as_bytesio, raising=False)
    return fake_as_bytesio


@pytest.fixture
def as_bytesio_json(monkeypatch):
    from transducer import io_utils as iou

    def fake_as_bytesio(_path, **_):
        return BytesIO(b'[{"a":1,"b":{"c":2}},{"a":3,"b":{"c":4}}]')

    monkeypatch.setattr(iou, "as_bytesio", fake_as_bytesio)
    import transducer.json as jsonmod

    monkeypatch.setattr(jsonmod, "as_bytesio", fake_as_bytesio, raising=False)
    return fake_as_bytesio


@pytest.fixture
def as_bytesio_json_lines(monkeypatch):
    from transducer import io_utils as iou

    content = b'{"a":1}\n{"a":2}\n{"a":3}\n'
    monkeypatch.setattr(iou, "as_bytesio", lambda *_a, **_k: BytesIO(content))
    import transducer.json as jsonmod

    monkeypatch.setattr(jsonmod, "as_bytesio", lambda *_a, **_k: BytesIO(content), raising=False)


@pytest.fixture
def as_bytesio_xlsx(monkeypatch):
    """Patch read_excel to avoid real parsing; return DF/dict directly."""
    import pandas as pd

    def fake_read_excel(_bio, sheet_name=0, **_):
        if sheet_name == ["S1", "S2"]:
            return {"S1": pd.DataFrame({"x": [1]}), "S2": pd.DataFrame({"x": [2]})}
        return pd.DataFrame({"s": [1, 2, 3]})

    monkeypatch.setattr(pd, "read_excel", fake_read_excel)
    from transducer import io_utils as iou

    monkeypatch.setattr(iou, "as_bytesio", lambda *_a, **_k: BytesIO(b"dummy"))
    import transducer.xlsx as xlsxmod

    monkeypatch.setattr(xlsxmod, "as_bytesio", lambda *_a, **_k: BytesIO(b"dummy"), raising=False)


@pytest.fixture
def as_bytesio_parquet(monkeypatch):
    """Patch read_parquet to return a DF (no pyarrow required)."""
    import pandas as pd

    def fake_read_parquet(_bio, columns=None, **_):
        base = pd.DataFrame({"a": [1, 2, 3], "b": [10, 20, 30]})
        return base[columns] if columns else base

    monkeypatch.setattr(pd, "read_parquet", fake_read_parquet)
    from transducer import io_utils as iou

    monkeypatch.setattr(iou, "as_bytesio", lambda *_a, **_k: BytesIO(b"dummy"))
    import transducer.parquet as pqmod

    monkeypatch.setattr(pqmod, "as_bytesio", lambda *_a, **_k: BytesIO(b"dummy"), raising=False)


# --- utility: reset Oracle thick init flag if present ---
@pytest.fixture
def reset_oracle_thick(monkeypatch):
    import transducer.oracle as oracle_mod

    monkeypatch.setattr(oracle_mod.Oracle, "_thick_init_done", False)

from __future__ import annotations
from typing import Tuple
from sqlalchemy.engine import Engine
from .base import DataSource, SQLEngineMixin
from .exceptions import ConnectionError

class SQLite(DataSource, SQLEngineMixin):
    # cfg: { path: "file.db" } or { path: ":memory:" }
    def create_engine(self) -> Tuple[str, Engine]:
        try:
            path = self.cfg.get("path", ":memory:")
            if path == ":memory:":
                url = "sqlite+pysqlite:///:memory:"
            else:
                url = f"sqlite+pysqlite:///{path}"
            return self._engine_from_url(url)
        except Exception as exc:
            raise ConnectionError(f"[{self.name}] Failed to create SQLite engine") from exc

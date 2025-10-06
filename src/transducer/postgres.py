from __future__ import annotations
from typing import Tuple
from urllib.parse import quote_plus, urlencode
from sqlalchemy.engine import Engine
import logging

from .base import DataSource, SQLEngineMixin
from .exceptions import ConnectionError

log = logging.getLogger(__name__)

class Postgres(DataSource, SQLEngineMixin):
    """
    cfg:
      user: "app"
      password: "secret"
      host: "db1.example.com"
      port: 5432
      database: "sales"
      params:
        sslmode: "require"                 # optional
        application_name: "transducer"     # optional
        options: "-c statement_timeout=60000"  # optional
    """
    def create_engine(self) -> Tuple[str, Engine]:
        try:
            user = self.cfg["user"]
            pwd  = self.cfg["password"]
            host = self.cfg.get("host", "localhost")
            port = int(self.cfg.get("port", 5432))
            db   = self.cfg.get("database", "")

            base = f"postgresql+psycopg://{user}:{quote_plus(pwd)}@{host}:{port}"
            if db:
                base += f"/{db}"

            params = self.cfg.get("params") or {}
            if params:
                base += f"?{urlencode(params)}"

            return self._engine_from_url(base)
        except KeyError as ke:
            raise ConnectionError(f"[{self.name}] Missing config key: {ke}") from ke
        except Exception as exc:
            raise ConnectionError(f"[{self.name}] Failed to create Postgres engine") from exc

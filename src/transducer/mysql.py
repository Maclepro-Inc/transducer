from __future__ import annotations
from typing import Tuple
from urllib.parse import quote_plus, urlencode
from sqlalchemy.engine import Engine
import logging

from .base import DataSource, SQLEngineMixin
from .exceptions import ConnectionError

log = logging.getLogger(__name__)

class MySQL(DataSource, SQLEngineMixin):
    """
    cfg:
      user: "app"
      password: "secret"
      host: "db1.example.com"
      port: 3306
      database: "sales"
      params:
        charset: "utf8mb4"
        ssl_ca: "/etc/ssl/certs/ca.pem"      # optional
        ssl_cert: "/etc/ssl/client.crt"      # optional
        ssl_key: "/etc/ssl/client.key"       # optional
    """
    def create_engine(self) -> Tuple[str, Engine]:
        try:
            user = self.cfg["user"]
            pwd  = self.cfg["password"]
            host = self.cfg.get("host", "localhost")
            port = int(self.cfg.get("port", 3306))
            db   = self.cfg.get("database", "")

            base = f"mysql+pymysql://{user}:{quote_plus(pwd)}@{host}:{port}"
            if db:
                base += f"/{db}"

            params = self.cfg.get("params") or {}
            if params:
                base += f"?{urlencode(params)}"

            return self._engine_from_url(base)
        except KeyError as ke:
            raise ConnectionError(f"[{self.name}] Missing config key: {ke}") from ke
        except Exception as exc:
            raise ConnectionError(f"[{self.name}] Failed to create MySQL engine") from exc

from __future__ import annotations
from typing import Tuple
from urllib.parse import quote_plus, urlencode
from sqlalchemy.engine import Engine
import logging

from .base import DataSource, SQLEngineMixin
from .exceptions import ConnectionError

log = logging.getLogger(__name__)

class Oracle(DataSource, SQLEngineMixin):
    """
    cfg:
      user: "scott"
      password: "tiger"
      host: "dbhost"
      port: 1521
      service_name: "orclpdb1"   # prefer service_name; alternatively provide 'sid'
      # sid: "ORCL"
      thick: false               # if true, attempt to init thick client (optional)
      lib_dir: "C:/oracle/instantclient_21_13"  # for thick mode (optional)
      params: { application_name: "transducer" }  # extra query string params
    """
    _thick_init_done: bool = False

    def _maybe_init_thick(self) -> None:
        if self.cfg.get("thick") and not Oracle._thick_init_done:
            try:
                import oracledb  # type: ignore
                lib_dir = self.cfg.get("lib_dir")
                oracledb.init_oracle_client(lib_dir=lib_dir)  # safe to call once
                Oracle._thick_init_done = True
                log.info("Oracle thick client initialized (lib_dir=%s)", lib_dir)
            except Exception as exc:
                raise ConnectionError(f"[{self.name}] Failed to init Oracle thick client") from exc

    def create_engine(self) -> Tuple[str, Engine]:
        try:
            self._maybe_init_thick()

            user = self.cfg["user"]
            pwd  = self.cfg["password"]
            host = self.cfg.get("host", "localhost")
            port = int(self.cfg.get("port", 1521))
            svc  = self.cfg.get("service_name")
            sid  = self.cfg.get("sid")

            if not svc and not sid:
                raise ConnectionError(f"[{self.name}] Provide 'service_name' or 'sid'")

            base = f"oracle+oracledb://{user}:{quote_plus(pwd)}@{host}:{port}/"
            q = dict(self.cfg.get("params") or {})
            if svc:
                q["service_name"] = svc
            elif sid:
                # SID form is appended directly to path (legacy), but SQLAlchemy oracledb also supports ?sid=...
                q["sid"] = sid

            qstr = f"?{urlencode(q)}" if q else ""
            url = base + qstr
            return self._engine_from_url(url)
        except KeyError as ke:
            raise ConnectionError(f"[{self.name}] Missing config key: {ke}") from ke
        except Exception as exc:
            raise ConnectionError(f"[{self.name}] Failed to create Oracle engine") from exc

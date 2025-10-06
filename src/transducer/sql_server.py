from __future__ import annotations
from typing import Any, Dict, Tuple
from urllib.parse import quote_plus
from sqlalchemy.engine import Engine
import logging

from .base import DataSource, SQLEngineMixin
from .exceptions import ConnectionError

log = logging.getLogger(__name__)


class SQLServer(DataSource, SQLEngineMixin):
    """
    cfg:
      host: "SERVERNAME" | "server.domain"
      port: 1433
      database: "MyDb"
      user: "sa"            # omit if using Trusted_Connection
      password: "..."
      odbc_driver: "ODBC Driver 18 for SQL Server"
      trusted_connection: false
      encrypt: true
      trust_server_certificate: true
      query: { applicationintent: "ReadOnly" }   # optional extra ODBC params
    """
    def create_engine(self) -> Tuple[str, Engine]:
        try:
            drv = self.cfg.get("odbc_driver", "ODBC Driver 17 for SQL Server")
            host = self.cfg["host"]
            port = int(self.cfg.get("port", 1433))
            db   = self.cfg.get("database", "")
            # trusted = bool(self.cfg.get("trusted_connection", False))
            trusted = self.cfg.get("trusted_connection", False)
            if isinstance(trusted, str):
                trusted = trusted.strip().lower() in ("1", "true", "yes", "y", "on")

            encrypt = "Yes" if self.cfg.get("encrypt", True) else "No"
            tsc = "Yes" if self.cfg.get("trust_server_certificate", True) else "No"

            parts = [
                f"DRIVER={{{drv}}}",
                f"SERVER={host},{port}",
            ]

            if db:
                parts.append(f"DATABASE={db}")
            if trusted:
                parts.append("Trusted_Connection=Yes")
            else:
                parts.append(f"UID={self.cfg['user']}")
                parts.append(f"PWD={self.cfg['password']}")
            parts.append(f"Encrypt={encrypt}")
            parts.append(f"TrustServerCertificate={tsc}")

            extra = self.cfg.get("query") or {}
            for k, v in extra.items():
                parts.append(f"{k}={v}")

            odbc = ";".join(parts)
            url = f"mssql+pyodbc:///?odbc_connect={quote_plus(odbc)}"
            log.info(url)
            return self._engine_from_url(url)
        except KeyError as ke:
            raise ConnectionError(f"[{self.name}] Missing config key: {ke}") from ke
        except Exception as exc:
            raise ConnectionError(f"[{self.name}] Failed to create SQL Server engine") from exc

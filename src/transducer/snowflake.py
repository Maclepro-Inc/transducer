from __future__ import annotations
from typing import Any, Dict, Tuple
from sqlalchemy.engine import Engine
import logging

from .base import DataSource, SQLEngineMixin
from .exceptions import ConnectionError

log = logging.getLogger(__name__)


class Snowflake(DataSource, SQLEngineMixin):
    """
    cfg supports two modes:

    1) Direct URL (used verbatim; nothing is parsed or altered):
       {
         "url": "snowflake://USER:PASSWORD@ACCOUNT/DB/SCHEMA?warehouse=WH&role=ROLE"
       }

    2) Structured fields (we assemble the URL for you):
       {
         "user": "...",
         "password": "...",
         "account": "myorg-myacct.us-east-1",  # required in structured mode
         "database": "DB",
         "schema": "PUBLIC",
         "warehouse": "COMPUTE_WH",
         "role": "SYSADMIN",
         "params": {"application": "transducer", "authenticator": "externalbrowser"}  # optional extras
       }
    """

    def create_engine(self) -> Tuple[str, Engine]:
        cfg = self.cfg or {}

        # --- MODE 2: structured fields -> build a correct Snowflake URL ---
        try:
            # Import only when needed
            from snowflake.sqlalchemy import URL  # type: ignore
        except Exception as imp_err:
            raise ConnectionError(
                f"[{self.name}] 'snowflake-sqlalchemy' is required to build the URL (install it) "
                "or provide a fully formed 'url' string."
            ) from imp_err

        try:
            user = cfg["user"]
            password = cfg["password"]
            account = cfg["account"]  # required in structured mode

            database = cfg.get("database")
            schema = cfg.get("schema")
            warehouse = cfg.get("warehouse")
            role = cfg.get("role")

            # Optional extra params passed through (e.g., application, authenticator, host, protocol, port)
            query: Dict[str, Any] = dict(cfg.get("params") or {})

            sf_url = URL(
                user=user,
                password=password,
                account=account,
                database=database,
                schema=schema,
                warehouse=warehouse,
                role=role,
                **({"query": query} if query else {}),
            )

            return self._engine_from_url(sf_url)

        except KeyError as ke:
            raise ConnectionError(f"[{self.name}] Missing config key: {ke}") from ke
        except Exception as exc:
            raise ConnectionError(f"[{self.name}] Failed to create Snowflake engine") from exc

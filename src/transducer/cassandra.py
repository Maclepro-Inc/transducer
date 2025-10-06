from __future__ import annotations
from typing import Any, Dict, Tuple
import logging, pandas as pd

from .base import DataSource
from .results import ResultSet
from .exceptions import ConnectionError, QueryError

log = logging.getLogger(__name__)

class Cassandra(DataSource):
    """
    cfg:
      contact_points: ["127.0.0.1"]
      port: 9042
      keyspace: "ks1"
      user: null
      password: null
      protocol_version: null
      # query:
      cql: "SELECT * FROM ks1.table WHERE id = :id"
      params: { "id": 1 }
      fetch_size: 5000
    """
    _session = None

    def create_engine(self):
        raise ConnectionError(f"[{self.name}] Cassandra is not a SQL engine")

    def _session_get(self):
        try:
            if Cassandra._session is not None:
                return Cassandra._session
            try:
                from cassandra.cluster import Cluster  # optional dep
                from cassandra.auth import PlainTextAuthProvider
            except Exception as exc:
                raise ConnectionError("cassandra-driver is required for Cassandra") from exc

            auth = None
            if self.cfg.get("user"):
                auth = PlainTextAuthProvider(username=self.cfg["user"], password=self.cfg.get("password", ""))
            cluster = Cluster(
                contact_points=self.cfg.get("contact_points", ["127.0.0.1"]),
                port=int(self.cfg.get("port", 9042)),
                auth_provider=auth,
                protocol_version=self.cfg.get("protocol_version", None),
            )
            session = cluster.connect(self.cfg.get("keyspace", None))
            if self.cfg.get("fetch_size"):
                session.default_fetch_size = int(self.cfg["fetch_size"])
            Cassandra._session = session
            return Cassandra._session
        except Exception as exc:
            raise ConnectionError(f"[{self.name}] Failed to create Cassandra session") from exc

    def read(self) -> ResultSet:
        s = self._session_get()
        try:
            cql = self.cfg["cql"]
            params = self.cfg.get("params", {})
            rows = s.execute(cql, params)
            records = [dict(r._asdict()) for r in rows]
            df = pd.DataFrame(records)
            self._last = ResultSet(df)
            log.info("[%s] Cassandra returned %d rows", self.name, len(df))
            return self._last
        except Exception as exc:
            raise QueryError(f"[{self.name}] Cassandra query failed") from exc

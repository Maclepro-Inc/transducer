from __future__ import annotations
from typing import Any, Dict, Iterable, List
import logging, pandas as pd

from .base import DataSource
from .results import ResultSet
from .exceptions import ConnectionError, QueryError

log = logging.getLogger(__name__)

class MongoDB(DataSource):
    """
    cfg:
      uri: "mongodb://user:pass@host:27017/?authSource=admin"  # or build from parts
      database: "mydb"
      collection: "events"
      # Optional (if no 'uri'):
      host: "localhost"; port: 27017; user: null; password: null; params: {}
      # Query:
      mode: "find" | "aggregate" | "command"
      find: { "type": "click" }           # for mode=find
      projection: { "_id": 0, "ts": 1 }
      limit: 1000
      aggregate: [ { "$match": {...} }, { "$limit": 100 } ]  # for mode=aggregate
      command: { "ping": 1 }               # for mode=command
      normalize: false                     # json_normalize if True
      sep: "."
    """
    _client = None

    def create_engine(self):
        raise ConnectionError(f"[{self.name}] MongoDB is not a SQL engine")

    def _client_get(self):
        try:
            if MongoDB._client is not None:
                return MongoDB._client
            try:
                from pymongo import MongoClient  # optional dep
            except Exception as exc:
                raise ConnectionError("pymongo is required for MongoDB") from exc

            if self.cfg.get("uri"):
                MongoDB._client = MongoClient(self.cfg["uri"])
            else:
                host = self.cfg.get("host", "localhost")
                port = int(self.cfg.get("port", 27017))
                user = self.cfg.get("user"); pwd = self.cfg.get("password")
                params = self.cfg.get("params") or {}
                auth = f"{user}:{pwd}@" if user else ""
                q = "&".join(f"{k}={v}" for k, v in params.items()) if params else ""
                uri = f"mongodb://{auth}{host}:{port}/" + (f"?{q}" if q else "")
                MongoClient = MongoClient  # type: ignore  # keep reference for type checkers
                MongoDB._client = MongoClient(uri)
            return MongoDB._client
        except Exception as exc:
            raise ConnectionError(f"[{self.name}] Failed to create Mongo client") from exc

    def read(self) -> ResultSet:
        try:
            client = self._client_get()
            db = client[self.cfg["database"]]
            mode = (self.cfg.get("mode") or "find").lower()

            if mode == "find":
                coll = db[self.cfg["collection"]]
                cur = coll.find(self.cfg.get("find", {}), projection=self.cfg.get("projection"))
                if self.cfg.get("limit"):
                    cur = cur.limit(int(self.cfg["limit"]))
                docs = list(cur)
            elif mode == "aggregate":
                coll = db[self.cfg["collection"]]
                pipeline = self.cfg.get("aggregate", [])
                docs = list(coll.aggregate(pipeline))
            elif mode == "command":
                res = db.command(self.cfg.get("command", {"ping": 1}))
                docs = [res]
            else:
                raise QueryError(f"Unsupported Mongo mode: {mode}")

            # convert ObjectId to str
            for d in docs:
                if "_id" in d:
                    d["_id"] = str(d["_id"])

            if self.cfg.get("normalize"):
                df = pd.json_normalize(docs, sep=self.cfg.get("sep", "."))
            else:
                df = pd.DataFrame(docs)
            self._last = ResultSet(df)
            log.info("[%s] Mongo returned %d docs", self.name, len(df))
            return self._last
        except Exception as exc:
            raise QueryError(f"[{self.name}] Mongo read failed") from exc

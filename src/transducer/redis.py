from __future__ import annotations
from typing import Any, Dict, List
import logging, json, pandas as pd

from .base import DataSource
from .results import ResultSet
from .exceptions import ConnectionError, QueryError

log = logging.getLogger(__name__)

class Redis(DataSource):
    """
    cfg:
      host: "localhost"; port: 6379; db: 0; password: null; params: {}
      mode: "scan"        # "scan" | "hash" | "list" (basic)
      pattern: "*"        # for scan
      count: 1000         # scan count hint
      decode_json: true   # attempt json.loads on string values
      hash_name: null     # for mode=hash
      list_name: null     # for mode=list (LRANGE)
      list_max: 1000
    """
    _client = None

    def create_engine(self):
        raise ConnectionError(f"[{self.name}] Redis is not a SQL engine")

    def _client_get(self):
        try:
            if Redis._client is not None:
                return Redis._client
            try:
                import redis  # optional dep
            except Exception as exc:
                raise ConnectionError("redis-py (redis) is required for Redis") from exc

            Redis._client = redis.Redis(
                host=self.cfg.get("host", "localhost"),
                port=int(self.cfg.get("port", 6379)),
                db=int(self.cfg.get("db", 0)),
                password=self.cfg.get("password"),
                **(self.cfg.get("params") or {}),
            )
            return Redis._client
        except Exception as exc:
            raise ConnectionError(f"[{self.name}] Failed to create Redis client") from exc

    def read(self) -> ResultSet:
        r = self._client_get()
        mode = (self.cfg.get("mode") or "scan").lower()
        try:
            rows: List[Dict[str, Any]] = []
            if mode == "scan":
                pattern = self.cfg.get("pattern", "*")
                count   = int(self.cfg.get("count", 1000))
                cursor = 0
                while True:
                    cursor, keys = r.scan(cursor=cursor, match=pattern, count=count)
                    for k in keys:
                        val = r.get(k)
                        if isinstance(k, bytes): k = k.decode("utf-8", "ignore")
                        if isinstance(val, bytes): val = val.decode("utf-8", "ignore")
                        if self.cfg.get("decode_json"):
                            try: val = json.loads(val)
                            except Exception: pass
                        rows.append({"key": k, "value": val})
                    if cursor == 0:
                        break
            elif mode == "hash":
                name = self.cfg["hash_name"]
                data = r.hgetall(name)
                row = { (k.decode() if isinstance(k, bytes) else k):
                        (v.decode() if isinstance(v, bytes) else v) for k, v in data.items() }
                rows.append({"hash": name, **row})
            elif mode == "list":
                name = self.cfg["list_name"]
                n = int(self.cfg.get("list_max", 1000))
                items = r.lrange(name, 0, n-1)
                items = [i.decode() if isinstance(i, bytes) else i for i in items]
                rows = [{"list": name, "index": i, "value": v} for i, v in enumerate(items)]
            else:
                raise QueryError(f"Unsupported Redis mode: {mode}")

            df = pd.DataFrame(rows)
            self._last = ResultSet(df)
            log.info("[%s] Redis %s returned %d rows", self.name, mode, len(df))
            return self._last
        except Exception as exc:
            raise QueryError(f"[{self.name}] Redis read failed") from exc

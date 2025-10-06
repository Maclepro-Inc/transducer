from __future__ import annotations
from typing import Any, Dict, List
import logging, pandas as pd

from .base import DataSource
from .results import ResultSet
from .exceptions import ConnectionError, QueryError

log = logging.getLogger(__name__)

class Elasticsearch(DataSource):
    """
    cfg:
      hosts: ["http://localhost:9200"]     # or cloud_id/api_key
      cloud_id: null
      api_key: null                        # "id:api_key"
      basic_auth: ["user","pass"]          # optional alternative to api_key
      verify_certs: true
      request_timeout: 30
      index: "logs-*"
      query: { "match_all": {} }           # DSL
      size: 1000
      source_includes: ["@timestamp","level","message"]  # optional
      normalize: false
    """
    _client = None

    def create_engine(self):
        raise ConnectionError(f"[{self.name}] Elasticsearch is not a SQL engine")

    def _client_get(self):
        try:
            if Elasticsearch._client is not None:
                return Elasticsearch._client
            try:
                from elasticsearch import Elasticsearch as ES  # optional dep
            except Exception as exc:
                raise ConnectionError("elasticsearch-py is required for Elasticsearch") from exc

            cfg = self.cfg
            kwargs: Dict[str, Any] = {
                "verify_certs": bool(cfg.get("verify_certs", True)),
                "request_timeout": cfg.get("request_timeout", 30),
            }
            if cfg.get("cloud_id"):
                kwargs["cloud_id"] = cfg["cloud_id"]
            else:
                kwargs["hosts"] = cfg.get("hosts", ["http://localhost:9200"])
            if cfg.get("api_key"):
                kwargs["api_key"] = cfg["api_key"]
            if cfg.get("basic_auth"):
                kwargs["basic_auth"] = tuple(cfg["basic_auth"])
            Elasticsearch._client = ES(**kwargs)
            return Elasticsearch._client
        except Exception as exc:
            raise ConnectionError(f"[{self.name}] Failed to create Elasticsearch client") from exc

    def read(self) -> ResultSet:
        es = self._client_get()
        try:
            idx = self.cfg["index"]
            body = {"query": self.cfg.get("query", {"match_all": {}})}
            _source_includes = self.cfg.get("source_includes")
            res = es.search(index=idx, size=int(self.cfg.get("size", 1000)),
                            source_includes=_source_includes, body=body)
            hits = res["hits"]["hits"]
            rows = [{**h.get("_source", {}), "_id": h.get("_id")} for h in hits]
            df = pd.json_normalize(rows) if self.cfg.get("normalize") else pd.DataFrame(rows)
            self._last = ResultSet(df)
            log.info("[%s] ES search returned %d docs", self.name, len(df))
            return self._last
        except Exception as exc:
            raise QueryError(f"[{self.name}] Elasticsearch read failed") from exc

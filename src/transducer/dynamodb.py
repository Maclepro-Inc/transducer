from __future__ import annotations
from typing import Any, Dict, List
import logging, pandas as pd

from .base import DataSource
from .results import ResultSet
from .exceptions import ConnectionError, QueryError

log = logging.getLogger(__name__)

class DynamoDB(DataSource):
    """
    cfg:
      table: "MyTable"
      region_name: "us-east-1"
      aws_access_key_id: null
      aws_secret_access_key: null
      aws_session_token: null
      endpoint_url: null
      mode: "scan"           # "scan" | "query"
      # For scan:
      scan_kwargs: {}        # passed as-is to Table.scan()
      # For query:
      key_condition: null    # Key('pk').eq('...') etc. (advanced; construct in code and pass via kwargs)
      query_kwargs: {}       # passed to Table.query(KeyConditionExpression=...)
    """
    _table = None

    def create_engine(self):
        raise ConnectionError(f"[{self.name}] DynamoDB is not a SQL engine")

    def _table_get(self):
        try:
            if DynamoDB._table is not None:
                return DynamoDB._table
            try:
                import boto3  # optional dep
            except Exception as exc:
                raise ConnectionError("boto3 is required for DynamoDB") from exc
            res = boto3.resource(
                "dynamodb",
                region_name=self.cfg.get("region_name"),
                aws_access_key_id=self.cfg.get("aws_access_key_id"),
                aws_secret_access_key=self.cfg.get("aws_secret_access_key"),
                aws_session_token=self.cfg.get("aws_session_token"),
                endpoint_url=self.cfg.get("endpoint_url"),
            )
            DynamoDB._table = res.Table(self.cfg["table"])
            return DynamoDB._table
        except Exception as exc:
            raise ConnectionError(f"[{self.name}] Failed to create DynamoDB table client") from exc

    def read(self) -> ResultSet:
        table = self._table_get()
        mode = (self.cfg.get("mode") or "scan").lower()
        try:
            items: List[Dict[str, Any]] = []
            if mode == "scan":
                kwargs = self.cfg.get("scan_kwargs", {}) or {}
                resp = table.scan(**kwargs)
                items.extend(resp.get("Items", []))
                while "LastEvaluatedKey" in resp:
                    resp = table.scan(ExclusiveStartKey=resp["LastEvaluatedKey"], **kwargs)
                    items.extend(resp.get("Items", []))
            elif mode == "query":
                kwargs = self.cfg.get("query_kwargs", {}) or {}
                resp = table.query(KeyConditionExpression=self.cfg.get("key_condition"), **kwargs)
                items.extend(resp.get("Items", []))
                while "LastEvaluatedKey" in resp:
                    resp = table.query(ExclusiveStartKey=resp["LastEvaluatedKey"],
                                       KeyConditionExpression=self.cfg.get("key_condition"), **kwargs)
                    items.extend(resp.get("Items", []))
            else:
                raise QueryError(f"Unsupported DynamoDB mode: {mode}")

            df = pd.DataFrame(items)
            self._last = ResultSet(df)
            log.info("[%s] DynamoDB %s returned %d items", self.name, mode, len(df))
            return self._last
        except Exception as exc:
            raise QueryError(f"[{self.name}] DynamoDB read failed") from exc

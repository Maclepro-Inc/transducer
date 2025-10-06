from __future__ import annotations
import pandas as pd, json as _json, logging
from .base import DataSource
from .results import ResultSet
from .exceptions import ConnectionError
from .io_utils import as_bytesio

log = logging.getLogger(__name__)

class JSON(DataSource):
    """
    cfg:
      path: "file.json" | "s3://..." | "https://..."
      orient: null
      lines: false
      dtype: null
      normalize: false
      record_path: null
      meta: null
      meta_prefix: null
      errors: "ignore"
      sep: "."
      s3: {...}   http: {...}
    """
    def create_engine(self):
        raise ConnectionError(f"[{self.name}] JSON source has no SQL engine")

    def read(self) -> ResultSet:
        path = self.cfg["path"]
        bio = as_bytesio(path, s3=self.cfg.get("s3"), http=self.cfg.get("http"))
        if self.cfg.get("normalize"):
            data = _json.load(bio)
            df = pd.json_normalize(
                data,
                record_path=self.cfg.get("record_path", None),
                meta=self.cfg.get("meta", None),
                meta_prefix=self.cfg.get("meta_prefix", None),
                errors=self.cfg.get("errors", "ignore"),
                sep=self.cfg.get("sep", "."),
            )
        else:
            df = pd.read_json(
                bio,
                orient=self.cfg.get("orient", None),
                lines=bool(self.cfg.get("lines", False)),
                dtype=self.cfg.get("dtype", None),
            )
        self._last = ResultSet(df)
        log.info("[%s] Loaded JSON (%d rows) from %s", self.name, len(df), path)
        return self._last

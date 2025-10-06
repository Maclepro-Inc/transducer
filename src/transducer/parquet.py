from __future__ import annotations
import pandas as pd, logging
from .base import DataSource
from .results import ResultSet
from .exceptions import ConnectionError
from .io_utils import as_bytesio

log = logging.getLogger(__name__)

class Parquet(DataSource):
    """
    cfg:
      path: "table.parquet" | "s3://..." | "https://..."
      columns: null
      engine: "pyarrow"
      s3: {...}   http: {...}
    """
    def create_engine(self):
        raise ConnectionError(f"[{self.name}] Parquet source has no SQL engine")

    def read(self) -> ResultSet:
        path = self.cfg["path"]
        # pyarrow can read from file-like buffers
        bio = as_bytesio(path, s3=self.cfg.get("s3"), http=self.cfg.get("http"))
        df = pd.read_parquet(
            bio,
            columns=self.cfg.get("columns", None),
            engine=self.cfg.get("engine", "pyarrow"),
        )
        self._last = ResultSet(df)
        log.info("[%s] Loaded Parquet (%d rows) from %s", self.name, len(df), path)
        return self._last

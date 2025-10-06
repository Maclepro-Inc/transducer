from __future__ import annotations
import pandas as pd, logging
from .base import DataSource
from .results import ResultSet
from .exceptions import ConnectionError
from .io_utils import as_bytesio

log = logging.getLogger(__name__)

class XLSX(DataSource):
    """
    cfg:
      path: "report.xlsx" | "s3://..." | "https://..."
      sheet_name: 0 | "Sheet1" | ["A","B"]
      header: 0
      dtype: null
      na_values: null
      engine: "openpyxl"
      s3: {...}   http: {...}
    """
    def create_engine(self):
        raise ConnectionError(f"[{self.name}] XLSX source has no SQL engine")

    def read(self) -> ResultSet:
        path = self.cfg["path"]
        bio = as_bytesio(path, s3=self.cfg.get("s3"), http=self.cfg.get("http"))
        df = pd.read_excel(
            bio,
            sheet_name=self.cfg.get("sheet_name", 0),
            header=self.cfg.get("header", 0),
            dtype=self.cfg.get("dtype", None),
            na_values=self.cfg.get("na_values", None),
            engine=self.cfg.get("engine", "openpyxl"),
        )
        if isinstance(df, dict):
            df = pd.concat(df.values(), ignore_index=True)
        self._last = ResultSet(df)
        log.info("[%s] Loaded XLSX (%d rows) from %s", self.name, len(df), path)
        return self._last

from __future__ import annotations
import pandas as pd, logging
from io import StringIO, TextIOWrapper
from .base import DataSource
from .results import ResultSet
from .exceptions import ConnectionError
from .io_utils import as_bytesio

log = logging.getLogger(__name__)

class CSV(DataSource):
    """
    cfg:
      path: "data/my.csv" | "s3://bucket/key.csv" | "https://host/file.csv"
      sep: ","                 # delimiter
      quotechar: '"'           # text qualifier
      escapechar: null
      doublequote: true
      encoding: "utf-8"
      header: "infer"
      dtype: null
      parse_dates: null
      na_values: null
      nrows: null
      s3: { region_name: "...", aws_access_key_id: "...", ... }   # optional
      http: { headers: {...}, params: {...}, timeout: 30 }        # optional
    """
    def create_engine(self):
        raise ConnectionError(f"[{self.name}] CSV source has no SQL engine")

    def read(self) -> ResultSet:
        path = self.cfg["path"]
        bio = as_bytesio(path, s3=self.cfg.get("s3"), http=self.cfg.get("http"))
        txt = TextIOWrapper(bio, encoding=self.cfg.get("encoding", "utf-8"))
        df = pd.read_csv(
            txt,
            sep=self.cfg.get("sep", ","),
            quotechar=self.cfg.get("quotechar", '"'),
            escapechar=self.cfg.get("escapechar", None),
            doublequote=bool(self.cfg.get("doublequote", True)),
            header=self.cfg.get("header", "infer"),
            dtype=self.cfg.get("dtype", None),
            parse_dates=self.cfg.get("parse_dates", None),
            na_values=self.cfg.get("na_values", None),
            nrows=self.cfg.get("nrows", None),
        )
        self._last = ResultSet(df)
        log.info("[%s] Loaded CSV (%d rows) from %s", self.name, len(df), path)
        return self._last

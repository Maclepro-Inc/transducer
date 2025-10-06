from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import Any, Dict, Optional

from datetime import datetime

from transducer.logging_setup import setup_logging


def init_logging() -> None:
    """
    Try loading logging.yaml from repo root (./logging.yaml).
    If not found, fall back to basicConfig at INFO level.
    """
    root = Path.cwd()
    yaml_candidates = [
        root / "logging.yaml",
        root / "config" / "logging.yaml",
        Path(__file__).resolve().parents[3] / "logging.yaml",  # repo root heuristic
    ]
    for p in yaml_candidates:
        if p.exists():
            try:
                setup_logging(str(p))
                return
            except Exception:
                pass

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")


def make_outdir(name: str) -> Path:
    out = Path("examples_output") / name / datetime.now().strftime("%Y%m%d_%H%M%S")
    out.mkdir(parents=True, exist_ok=True)
    return out


def write_text(path: Path, text: str) -> None:
    path.write_text(text, encoding="utf-8")


def safe_parquet(ds, path: Path) -> Optional[Path]:
    """
    Try to write parquet via ds.to_parquet(); if pyarrow fastparquet not installed
    we fall back to a pickle for demo purposes.
    """
    import pandas as pd

    try:
        ds.to_parquet(path)
        return path
    except Exception as e:
        logging.getLogger(__name__).warning("Parquet not available (%s). Writing pickle instead.", e)
        df = ds.get()
        df.to_pickle(str(path.with_suffix(".pkl")))
        return path.with_suffix(".pkl")


def print_json(obj: Dict[str, Any]) -> None:
    print(json.dumps(obj, indent=2, ensure_ascii=False))

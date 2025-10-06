from __future__ import annotations
import logging, logging.config, os, yaml

def setup_logging(cfg_path: str | None = None) -> None:
    """Load logging from YAML if present; otherwise basicConfig."""
    path = cfg_path or os.getenv("TRANSDUCER_LOGGING", "config/logging.yaml")
    try:
        if os.path.exists(path):
            with open(path, "rt", encoding="utf-8") as f:
                data = yaml.safe_load(f)
            logging.config.dictConfig(data)
        else:
            logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(name)s | %(message)s")
    except Exception:  # never fail app because of logging config
        logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(name)s | %(message)s")

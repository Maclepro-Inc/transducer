from __future__ import annotations
from typing import Dict, Tuple
from sqlalchemy.engine import Engine
from sqlalchemy import create_engine
from dataclasses import dataclass
import logging

log = logging.getLogger(__name__)

@dataclass(frozen=True, slots=True)
class EngineKey:
    url: str

class EngineRegistry:
    """Caches SQLAlchemy Engines per-URL."""
    _cache: Dict[EngineKey, Engine] = {}

    @classmethod
    def get(cls, url: str, **engine_kwargs) -> Tuple[str, Engine]:
        key = EngineKey(url=url)
        if key in cls._cache:
            return url, cls._cache[key]
        # sane defaults; can be overridden
        engine_kwargs.setdefault("pool_pre_ping", True)
        engine_kwargs.setdefault("echo", False)
        eng = create_engine(url, **engine_kwargs)
        cls._cache[key] = eng
        log.info("Created engine: %s", url.split("?")[0])
        return url, eng

from __future__ import annotations

class TransducerError(Exception):
    """Base exception for the transducer library."""

class ConfigError(TransducerError):
    """Configuration-related error."""

class ConnectionError(TransducerError):
    """Database connection/engine-related error."""

class QueryError(TransducerError):
    """Errors while executing queries."""

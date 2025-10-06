from __future__ import annotations
from typing import Any, Dict, Tuple
from urllib.parse import urlparse
from io import BytesIO
import os, logging

from .exceptions import ConnectionError

log = logging.getLogger(__name__)

def _load_local(path: str) -> bytes:
    with open(path, "rb") as f:
        return f.read()

def _load_http(url: str, http: Dict[str, Any] | None) -> bytes:
    try:
        import requests  # optional dep
    except Exception as exc:
        raise ConnectionError("requests is required for HTTP/HTTPS sources") from exc
    headers = (http or {}).get("headers")
    params  = (http or {}).get("params")
    timeout = (http or {}).get("timeout", 30)
    resp = requests.get(url, headers=headers, params=params, timeout=timeout)
    resp.raise_for_status()
    return resp.content

def _load_s3(url: str, s3: Dict[str, Any] | None) -> bytes:
    try:
        import boto3  # optional dep
    except Exception as exc:
        raise ConnectionError("boto3 is required for S3 sources") from exc
    p = urlparse(url)
    bucket = p.netloc
    key = p.path.lstrip("/")
    cfg = s3 or {}
    client = boto3.client(
        "s3",
        region_name=cfg.get("region_name"),
        aws_access_key_id=cfg.get("aws_access_key_id"),
        aws_secret_access_key=cfg.get("aws_secret_access_key"),
        aws_session_token=cfg.get("aws_session_token"),
        endpoint_url=cfg.get("endpoint_url"),
    )
    obj = client.get_object(Bucket=bucket, Key=key)
    return obj["Body"].read()

def load_bytes(path_or_uri: str, *, s3: Dict[str, Any] | None = None, http: Dict[str, Any] | None = None) -> bytes:
    """Return raw bytes from local file, http(s) or s3:// URL."""
    if path_or_uri.startswith(("http://", "https://")):
        log.info("Loading remote via HTTP: %s", path_or_uri)
        return _load_http(path_or_uri, http)
    if path_or_uri.startswith("s3://"):
        log.info("Loading remote via S3: %s", path_or_uri)
        return _load_s3(path_or_uri, s3)
    log.info("Loading local: %s", path_or_uri)
    return _load_local(path_or_uri)

def as_bytesio(path_or_uri: str, **kwargs) -> BytesIO:
    return BytesIO(load_bytes(path_or_uri, **kwargs))

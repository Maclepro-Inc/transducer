from io import BytesIO
import importlib
import sys
import pytest
from transducer.io_utils import load_bytes
from transducer.exceptions import ConnectionError


def test_local_load(tmp_path):
    f = tmp_path / "x.txt"
    f.write_text("abc", encoding="utf-8")
    assert load_bytes(str(f)) == b"abc"


def test_http_load(inject_module):
    req = inject_module("requests")

    class Resp:
        def __init__(self, content=b"ok"):
            self.content = content

        def raise_for_status(self):
            pass

    def fake_get(url, headers=None, params=None, timeout=30):
        assert headers == {"X": "1"} and params == {"q": "x"} and timeout == 5
        return Resp(b"web")

    req.get = fake_get
    assert load_bytes("https://ex", http={"headers": {"X": "1"}, "params": {"q": "x"}, "timeout": 5}) == b"web"


def test_s3_load(inject_module):
    boto3 = inject_module("boto3")

    class Body:
        def read(self):
            return b"s3"

    class Client:
        def get_object(self, Bucket, Key):
            return {"Body": Body()}

    boto3.client = lambda *a, **k: Client()
    assert load_bytes("s3://bucket/prefix/key.csv", s3={"region_name": "us-east-1"}) == b"s3"


def test_missing_requests_or_boto3_raises():
    import transducer.io_utils as iou

    # stash originals
    orig_requests = sys.modules.get("requests")
    orig_boto3 = sys.modules.get("boto3")
    try:
        sys.modules["requests"] = None
        sys.modules["boto3"] = None
        importlib.reload(iou)
        with pytest.raises(ConnectionError):
            iou.load_bytes("https://ex")
        with pytest.raises(ConnectionError):
            iou.load_bytes("s3://b/k")
    finally:
        # restore and reload
        if orig_requests is not None:
            sys.modules["requests"] = orig_requests
        else:
            sys.modules.pop("requests", None)
        if orig_boto3 is not None:
            sys.modules["boto3"] = orig_boto3
        else:
            sys.modules.pop("boto3", None)
        importlib.reload(iou)


def test_unsupported_scheme_defaults_to_local(tmp_path):
    f = tmp_path / "y.bin"
    f.write_bytes(b"ok")
    # anything else not http/https/s3 is treated as local path
    assert load_bytes(str(f)) == b"ok"

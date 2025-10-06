import pytest
from types import SimpleNamespace
from transducer import Cassandra, DynamoDB
from transducer.exceptions import QueryError


def test_cassandra_query(inject_module):
    class Row(SimpleNamespace):
        def _asdict(self):
            return dict(self.__dict__)

    class Session:
        default_fetch_size = None

        def execute(self, cql, params):
            return [Row(id=1), Row(id=2)]

    class Cluster:
        def __init__(self, **kwargs):
            pass

        def connect(self, ks=None):
            return Session()

    cas = inject_module("cassandra.cluster")
    cas.Cluster = Cluster
    auth = inject_module("cassandra.auth")
    auth.PlainTextAuthProvider = lambda username, password: object()

    ds = Cassandra(
        "ca",
        {
            "contact_points": ["127.0.0.1"],
            "keyspace": "ks",
            "cql": "SELECT * FROM t WHERE id=:id",
            "params": {"id": 1},
            "fetch_size": 500,
        },
    )
    ds.read()
    assert len(ds.get()) == 2


def test_dynamodb_scan_and_query(inject_module):
    class Table:
        def __init__(self):
            self.calls = 0

        def scan(self, **kwargs):
            if self.calls == 0:
                self.calls = 1
                return {"Items": [{"a": 1}], "LastEvaluatedKey": "x"}
            return {"Items": [{"a": 2}]}

        def query(self, **kwargs):
            if self.calls == 0:
                self.calls = 1
                return {"Items": [{"b": 1}], "LastEvaluatedKey": "x"}
            return {"Items": [{"b": 2}]}

    class Resource:
        def __init__(self, *a, **k):
            pass

        def Table(self, name):
            return Table()

    b3 = inject_module("boto3")
    b3.resource = lambda *_a, **_k: Resource()

    # scan
    DynamoDB("dy", {"table": "T", "region_name": "us-east-1", "mode": "scan"}).read()

    # query
    ds = DynamoDB(
        "dy2",
        {"table": "T", "region_name": "us-east-1", "mode": "query", "key_condition": "ignored"},
    )
    ds.read()
    assert "b" in ds.get().columns


def test_dynamodb_bad_mode_raises(inject_module):
    b3 = inject_module("boto3")
    b3.resource = lambda *_a, **_k: object()
    with pytest.raises(QueryError):
        DynamoDB("dyx", {"table": "T", "region_name": "us-east-1", "mode": "nope"}).read()

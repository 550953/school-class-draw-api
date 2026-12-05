from contextlib import contextmanager
import threading

import pytest
from fastapi.testclient import TestClient

from app.config import load_auth_config
from app.main import app


TEST_API_KEY = "unit-test-key-" + "x" * 40


class FakeResult:
    def __init__(self, rows):
        self._rows = rows

    def fetchall(self):
        return self._rows


class FakeConnection:
    def __init__(self, pool):
        self._pool = pool

    def execute(self, query, params=()):
        assert query == "SELECT * FROM edu.draw(%s)"
        assert len(params) == 1
        n = params[0]
        with self._pool._lock:
            self._pool.calls.append(params)
            start = len(self._pool.calls) * 100
        rows = [
            (
                start + index,
                0,
                index,
                8 + index % 4,
                1000 + index,
                f"Test school {index}",
                f"S{index}",
                "Test region",
                None,
                f"Test locality {index}",
                f"Test address {index}",
            )
            for index in range(n)
        ]
        return FakeResult(rows)


class FakePool:
    def __init__(self):
        self.calls = []
        self._lock = threading.Lock()

    @contextmanager
    def connection(self):
        yield FakeConnection(self)


@pytest.fixture
def test_api_key_value():
    return TEST_API_KEY


@pytest.fixture
def api_client(monkeypatch):
    monkeypatch.setenv("API_KEY", TEST_API_KEY)
    monkeypatch.delenv("API_KEY_PREV", raising=False)
    app.state.auth_config = load_auth_config()
    pool = FakePool()
    app.state.db_pool = pool
    client = TestClient(app)
    yield client, pool
    client.close()

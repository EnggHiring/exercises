import sqlite3
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import app

STORE_DB = Path(__file__).resolve().parent.parent / "data" / "store.db"


def empty_store(path):
    """A new database with every table of data/store.db and no rows. Each test adds only the rows it needs,
    naming the columns it sets; the others stay NULL."""
    src = sqlite3.connect(f"file:{STORE_DB}?mode=ro", uri=True)
    tables = [sql for (sql,) in src.execute("SELECT sql FROM sqlite_master WHERE type = 'table'")]
    src.close()
    conn = sqlite3.connect(path)
    for sql in tables:
        conn.execute(sql)
    return conn


@pytest.fixture
def client(tmp_path, monkeypatch):
    # The real tables with one order, so tests don't depend on the data in data/store.db.
    db = tmp_path / "store.db"
    conn = empty_store(db)
    conn.execute(
        "INSERT INTO orders (order_id, status, currency, placed_at, grand_total)"
        " VALUES (1, 'delivered', 'USD', '2025-11-01T00:00:00Z', '29.50')"
    )
    conn.commit()
    conn.close()
    monkeypatch.setenv("STORE_DB", str(db))
    return TestClient(app)


def test_health(client):
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.json() == {"status": "ok"}


def test_order_found(client):
    res = client.get("/api/orders/1")
    assert res.status_code == 200
    assert res.json() == {
        "order_id": 1,
        "status": "delivered",
        "currency": "USD",
        "placed_at": "2025-11-01T00:00:00Z",
        "grand_total": "29.50",  # money stays a string
    }


def test_order_not_found(client):
    res = client.get("/api/orders/999")
    assert res.status_code == 404
    assert res.json() == {"error": "order not found"}

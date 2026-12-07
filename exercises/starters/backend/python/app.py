"""HTTP service over the store database (data/store.db).

Run with:  uvicorn app:app --port 8080
"""
import os
import sqlite3

from fastapi import FastAPI
from fastapi.responses import JSONResponse

# Path to the SQLite database; override with the STORE_DB environment variable.
DEFAULT_DB = "../data/store.db"


def db_path() -> str:
    return os.environ.get("STORE_DB", DEFAULT_DB)


def connect() -> sqlite3.Connection:
    """Open the database read-only. Rows behave like dicts (row["status"])."""
    conn = sqlite3.connect(f"file:{db_path()}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def query_one(sql: str, params=()):
    """Run a query and return the first row as a dict, or None."""
    conn = connect()
    try:
        row = conn.execute(sql, params).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def parse_id(text: str):
    """Parse an id from the URL; None if it isn't a whole number SQLite can hold."""
    if not (text.isascii() and text.isdigit()) or int(text) >= 2**63:
        return None
    return int(text)


def error(status: int, message: str) -> JSONResponse:
    return JSONResponse(status_code=status, content={"error": message})


app = FastAPI()


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/api/orders/{order_id}")
def get_order(order_id: str):
    oid = parse_id(order_id)
    if oid is None:
        return error(404, "order not found")
    # Money columns are TEXT (e.g. "29.59") and are returned unchanged, as strings.
    order = query_one(
        "SELECT order_id, status, currency, placed_at, grand_total"
        " FROM orders WHERE order_id = ?",
        (oid,),
    )
    if order is None:
        return error(404, "order not found")
    return order


if __name__ == "__main__":
    # Alternative to the uvicorn command: `python app.py` (port from PORT, default 8080).
    import uvicorn

    uvicorn.run(app, port=int(os.environ.get("PORT", "8080")))

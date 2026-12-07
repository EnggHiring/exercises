"""Order audit v1 service: GET /findings runs the audit on store.db and returns the results."""
import os
from typing import Optional

from fastapi import FastAPI

from audit import run

DB_PATH = os.environ.get("STORE_DB", "../data/store.db")

app = FastAPI(title="Order audit v1")


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/findings")
def findings(since: Optional[str] = None):
    return {"findings": run(DB_PATH, since)}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=int(os.environ.get("PORT", "8080")))

# Service starter

A running HTTP server with a health check and one example endpoint that reads `../data/store.db` (read-only). Add your endpoints alongside the example. The server listens on port 8080 (change `--port` below, or run `python app.py`, which reads `PORT`) and reads the database path from `STORE_DB` (default `../data/store.db`), so run it from inside this folder.

The routes are in `app.py`; the test is `test_app.py`.

## Requirements

Python 3.9 or newer.

## Run

```
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app:app --port 8080 --reload
```

`--reload` restarts the server whenever you save a file.

## Test

```
pytest
```

The test's `empty_store()` makes a new database with every table of `../data/store.db` and no rows, so each test adds just the rows it needs (name the columns you set; the rest stay `NULL`). Your tests don't depend on the data, and they keep working when you load fresh data. The other tests check the example endpoint: change or replace them as you change it.

## Try it

```
curl localhost:8080/api/health
curl localhost:8080/api/orders/100001
```

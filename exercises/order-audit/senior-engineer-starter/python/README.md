# Order audit v1

A small service that checks store.db against the finance rules: GET /findings returns the results.

## Run

Python 3.9+.

```bash
cd audit
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
uvicorn app:app --port 8080
```

The database is `../data/store.db`; set `STORE_DB` to use another one.

Endpoints:
- `GET /api/health`: `{"status": "ok"}`
- `GET /findings`: runs the audit and returns `{"findings": {...}}`

Options (query parameters on `GET /findings`):
- `?since=<timestamp>`: only check orders placed on or after this time
- `?rules=a,b,c`: only run these rules

## Tests

```bash
cd audit && python -m pytest
```

## Rules

duplicate emails, orphan products, quantities, line totals, subtotals, grand totals, payment currency, late returns.

TODO: payments over the total, shipping before payment, delivery dates, stock.

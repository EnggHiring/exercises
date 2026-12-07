# Order audit v1

A small service that checks store.db against the finance rules: GET /findings returns the results.

## Run

Node 22.18 or later (runs the TypeScript directly; SQLite is built in).

```bash
cd audit
npm install
npm start
```

It listens on port 8080 (set `PORT` to change it) and reads `../data/store.db` (set `STORE_DB` to use another one).

Endpoints:
- `GET /api/health`: `{"status": "ok"}`
- `GET /findings`: runs the audit and returns `{"findings": {...}}`

Options (query parameters on `GET /findings`):
- `?since=<timestamp>`: only check orders placed on or after this time
- `?rules=a,b,c`: only run these rules

## Tests

```bash
cd audit && npm test
```

## Rules

duplicate emails, orphan products, quantities, line totals, subtotals, grand totals, payment currency, late returns.

TODO: payments over the total, shipping before payment, delivery dates, stock.

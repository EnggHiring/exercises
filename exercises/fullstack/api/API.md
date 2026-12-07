# Order Desk API

A small JSON API over `data/store.db`: which orders break the store's rules, and the detail of any order. TypeScript on Node 22.18 or later, using only what Node has built in (SQLite, HTTP), so there's nothing to install.

**Node runs the TypeScript directly** by stripping the types, so only TypeScript that erases cleanly works: no `enum`, no `namespace`, no constructor parameter properties (`constructor(private x: number)`). These fail at runtime with a syntax error, so watch for them in AI-written code too.

```bash
cd api && npm start          # http://localhost:8080
cd api && npm run start:flaky   # every /api call waits 1.5 s and 30% of them fail with 503
cd api && npm test
```

Options for `node src/server.ts`: `--db <path>` (default `../data/store.db`), `--findings <path>` (default `api_findings.json` next to the database), `--port <n>` (default 8080), `--delay <ms>` and `--fail-rate <0..1>` to make `/api/*` calls slow or failing.

It reads `store.db` read-only. The findings it serves were made with your data and are in `data/api_findings.json`: the API doesn't work out the rules itself. Code: `src/server.ts` (routes) and `src/rules.ts` (the rule list, and loading the findings).

Responses are JSON. Errors are `{"error": "<message>"}` with status 400 (bad request), 404 (not found) or 503 (simulated failure). CORS is open, so a dev server on another port can call it; a Vite proxy works too.

**Money is always a string with two decimals**, such as `"29.64"`, exactly as stored. Don't turn it into a JavaScript number to do arithmetic: `0.1 + 0.2` isn't `0.3`.

The JSON below shows the shape of each response; the values are examples, not what your data will return.

## `GET /api/rules`

Every rule the API checks, with how many findings it has.

```json
[{"id": "order_grand_total_mismatch", "description": "grand_total isn't subtotal - ...", "count": 15}, ...]
```

The rule ids and their meaning are in `data/README_DATA.md`.

## `GET /api/findings?rule=<id>&offset=0&limit=50`

One page of a rule's findings, sorted by id. `limit` is 1 to 200 (default 50).

```json
{"rule": "order_line_orphan_product", "total": 11, "offset": 0, "limit": 50,
 "items": [{"id": [100123, 2], "order_id": 100123}, ...]}
```

`id` is what identifies the finding: an order id, a payment id, or `[order_id, line_no]` for a line. `order_id` is always the order it belongs to.

## `GET /api/orders/<order_id>`

```json
{
  "order_id": 101116, "status": "delivered", "channel": "web", "currency": "USD",
  "placed_at": "2025-11-08T14:01:39Z",
  "customer": {"customer_id": 2137, "email": "..."},
  "totals": {"subtotal": "15.99", "discount_total": "0.00", "tax_total": "0.99",
             "shipping_total": "7.99", "grand_total": "24.97"},
  "lines": [{"line_no": 1, "product_id": 369, "sku": "...", "title": "...",
             "quantity": 1, "unit_price": "15.99", "line_total": "15.99"}],
  "shipments": [{"shipment_id": 700913, "carrier": "...", "tracking_no": "...",
                 "shipped_at": "...", "delivered_at": "..."}],
  "payments": [{"payment_id": 5001, "provider": "...", "amount": "24.97", "currency": "USD",
                "status": "captured", "created_at": "..."}],
  "issues": ["order_grand_total_mismatch"],
  "findings": [{"rule": "order_grand_total_mismatch", "id": 101116}]
}
```

`sku` and `title` are `null` when the product doesn't exist; `delivered_at` is `null` until the parcel arrives. `issues` lists the rules the order breaks; `findings` lists each of the order's findings with its `id` (the same ids as `GET /api/findings`), for example a payment id or `[order_id, line_no]`.

## `GET /findings`

Every rule's findings in the *Reporting findings* format of `data/README_DATA.md`, for our acceptance check:
`python3 tools/dqcheck.py findings -key acceptance_key.json -url http://localhost:8080/findings`.

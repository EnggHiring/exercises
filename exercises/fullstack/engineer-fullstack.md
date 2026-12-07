# Order Desk

**Format:** a 90-minute live coding session, on your laptop. There's more here than fits in 90 minutes: we'll build it together, one step at a time, and stop wherever time runs out. Finishing isn't expected. **Web app:** React + TypeScript with Vite, on Node 24 (or 22.22 or later).

The store's finance team needs a simple tool to see which orders break the store's rules and to look into each one, and to mark the ones they've looked at. You'll build both halves:

- `api/`: a service starter in your language. It already runs, answers a health check and reads `data/store.db`.
- `web/`: a web app starter. Its home page already calls the API's health check.

There's no single right answer here. We're interested in how you approach it, the choices you make and why. Use AI tools the way you would at work.

## Where it's heading

The rules are in `data/README_DATA.md`. Money is text with two decimals, such as `"29.64"`: keep it exact end to end.

**API** (errors as `{"error": "..."}` with a sensible status code):

| Endpoint | Returns |
|---|---|
| `GET /api/rules` | Both rules with their number of findings: `[{"id": "...", "description": "...", "count": 12}]` |
| `GET /api/findings?rule=<id>` | A rule's findings: `[{"id": ..., "order_id": 100123, "ack": null}]`. `id` is what the rule reports (see *Reporting findings*); `order_id` is the order it belongs to. |
| `POST /api/findings/{rule}/ack` | Records that someone has looked at a finding (below). |
| `GET /api/orders/{order_id}` | The order with its lines and payments, plus `"findings": [{"rule": "...", "id": ...}]`. 404 if there's no such order. |
| `GET /findings` | Both rules' findings in the *Reporting findings* format, for our acceptance check. |

**Acknowledging a finding** (`POST /api/findings/{rule}/ack`):
- The body is `{"id": ..., "note": "...", "by": "..."}`. `id` is the finding's id exactly as `GET /api/findings` shows it; `note` and `by` are required, non-empty strings. There's no login, so `by` is whatever name the person types in.
- It answers `{"rule": "...", "id": ..., "ack": {"note": "...", "by": "...", "at": "..."}}`, where `at` is when the acknowledgement was recorded, in the same UTC format as the data: `201` the first time, `200` if the finding was already acknowledged. There's never a second acknowledgement for the same finding; what happens to a different note is your call: tell us why.
- `400` for a body that isn't valid; `404` for a rule that doesn't exist, or an `id` that isn't one of that rule's findings.
- Acknowledgements survive a restart. Keep them in your own file or database; `store.db` stays read-only.
- In `GET /api/findings`, each finding has `"ack": null` or `{"note": "...", "by": "...", "at": "..."}`.

**Web app:**
- **A dashboard:** both rules with their counts; choosing one lists its findings, each linking to its order.
- **Acknowledging:** a way to acknowledge a finding with a note. The acknowledgement shows without reloading the page.
- **An order page:** the order, its lines and payments, and what's wrong with it.
- **Loading and error states**, and no crashes when the API is down.

**Tests** for both sides.

## The steps

We'll give you these one at a time. Each one should work before the next. Steps 6 and 7 are a stretch: few people get there in 90 minutes.

1. Read this README and `data/README_DATA.md`, and tell us how you'd start.
2. Get both halves running: install each starter's dependencies (their `README.md` files say how), start the API, then the web app, and show the home page saying the API is up.
3. API: both rules in `GET /findings`, with a test. Then run our acceptance check: `python3 tools/dqcheck.py findings -key acceptance_key.json -url http://localhost:8080/findings`.
4. `GET /api/rules`, and a dashboard that lists the rules with their counts. Show something sensible while it loads and when the API is down.
5. `GET /api/findings?rule=<id>`, and choosing a rule on the dashboard lists its findings.
6. Acknowledge end to end: `POST /api/findings/{rule}/ack` as described above, and a button with a note on each finding. The acknowledgement shows without reloading; if saving fails, the user can try again without losing their note.
7. The order page: `GET /api/orders/{order_id}`, and a page each finding links to.

Near the end we'll ask you to load fresh data (`python3 exercise.py new-data <your folder> --seed <n>`, from your clone of the exercises repo), restart your API and run the check again.

## At the end

We'll finish by talking through what's missing before finance could use this for real, roughly how long it would take, and the risks. Think about what you'd change if finance had 50 users and 5 million findings.

# Order Desk API

**Format:** a 90-minute live coding session, on your laptop. There's more here than fits in 90 minutes: we'll build it together, one step at a time, and stop wherever time runs out. Finishing isn't expected.

The store's finance team needs a simple tool to see which orders break the store's rules and to look into each one. Their web app will call an API that you build. A service starter in your language is in `api/`: it already runs, answers a health check and reads `data/store.db`. Build the API there.

There's no single right answer here. We're interested in how you approach it, the choices you make and why. Use AI tools the way you would at work.

## Where it's heading

The rules are in `data/README_DATA.md`. Money is text with two decimals, such as `"29.64"`: keep it exact, and return it as a string. Errors are `{"error": "..."}` with a sensible status code.

| Endpoint | Returns |
|---|---|
| `GET /api/rules` | Every rule with its number of findings: `[{"id": "...", "description": "...", "count": 12}]` |
| `GET /api/findings?rule=<id>&offset=0&limit=50` | One page of a rule's findings, sorted by id: `{"rule": "...", "total": 12, "offset": 0, "limit": 50, "items": [{"id": ..., "order_id": 100123}]}`. `id` is what the rule reports (see *Reporting findings*); `order_id` is the order it belongs to. |
| `POST /api/findings/{rule}/ack` | Records that someone has looked at a finding (below). |
| `GET /findings` | Every rule's findings in the *Reporting findings* format, for our acceptance check. |
| `GET /api/orders/{order_id}` | Not one of the steps: for later. The order with its lines, payments and shipments, plus `"findings": [{"rule": "...", "id": ...}]` for every finding on that order. 404 if there's no such order. |

**Acknowledging a finding** (`POST /api/findings/{rule}/ack`):
- The body is `{"id": ..., "note": "...", "by": "..."}`. `id` is the finding's id exactly as `GET /api/findings` shows it; `note` and `by` are required, non-empty strings.
- It answers `{"rule": "...", "id": ..., "ack": {"note": "...", "by": "...", "at": "..."}}`, where `at` is when the acknowledgement was recorded, in the same UTC format as the data: `201` the first time, `200` if the finding was already acknowledged. There's never a second acknowledgement for the same finding; what happens to a different note is your call: tell us why.
- `400` for a body that isn't valid; `404` for a rule that doesn't exist, or an `id` that isn't one of that rule's findings.
- Acknowledgements survive a restart. Keep them in your own file or database; `store.db` stays read-only.
- In `GET /api/findings`, each finding has `"ack": null` or `{"note": "...", "by": "...", "at": "..."}`. `?acknowledged=false` returns only the open ones.

**Tests** for the rules, the acknowledgements and the endpoints, including the edge cases you think matter.

## The steps

We'll give you these one at a time. Each one should work before the next.

1. Read this README and `data/README_DATA.md`, and tell us how you'd start.
2. Get the starter running: install its dependencies (its `README.md` says how), start it, and run its test.
3. The first rule, `order_grand_total_mismatch`: `GET /findings` returns its findings, with a test. Then run our acceptance check: `python3 tools/dqcheck.py findings -key acceptance_key.json -url http://localhost:8080/findings`. It scores each rule on its own, so the rules you haven't written yet show as missing.
4. The other three rules, `payment_captured_exceeds_total`, `shipment_before_payment` and `return_outside_window`, with tests for their edge cases. Run the check again.
5. `GET /api/rules` and `GET /api/findings`, paged and sorted by id, with `{"error": ...}` for a bad request.
6. `POST /api/findings/{rule}/ack` as described above, surviving a restart. `GET /api/findings` shows each finding's acknowledgement and takes `?acknowledged=false`.

Near the end we'll ask you to load fresh data (`python3 exercise.py new-data <your folder> --seed <n>`, from your clone of the exercises repo), restart your API and run the check again.

## At the end

We'll finish by talking through what's missing before this could run for real, roughly how long it would take, and the risks. Think about what you'd change if finance had 50 users and 5 million findings.

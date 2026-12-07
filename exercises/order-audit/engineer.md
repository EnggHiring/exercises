# Order Audit Service

**Format:** a 90-minute live coding session, on your laptop. There's more here than fits in 90 minutes: we'll build it together, one step at a time, and stop wherever time runs out. Finishing isn't expected.

The store's data-quality team wants a service that other teams can call to check order data against the business rules in `data/README_DATA.md`. Build a first version that you would be comfortable putting in front of a teammate.

## Where it's heading

An HTTP service on `localhost:8080`, reading `data/store.db` read-only and keeping its own results wherever you like. A service starter in your language is in `service/`: it answers a health check and reads `store.db`, and `service/README.md` says how to run it. Build from there, and change anything you like.

| Endpoint | What it does |
|---|---|
| `GET /rules` | Lists the rules it supports: id, short description, enabled or not |
| `POST /runs` | Starts a check run. Optional body `{"rules": ["..."]}` to run a subset. Returns `{"run_id": "..."}`. Honour an `Idempotency-Key` header: the same key returns the same run instead of starting another one. |
| `GET /runs/{run_id}` | Status (`running`, `succeeded`, `failed`), start and finish times, and the number of findings per rule |
| `GET /runs/{run_id}/findings` | That run's results in the *Reporting findings* format |
| `GET /findings` | The results of the latest completed run that covered **every** rule, in the same format: a run of only some rules doesn't replace it. Start a full run when the service starts (until it finishes, return `503`). |
| `GET /orders/{order_id}/issues` | The rule ids that order breaks in the latest completed run |

In the end it would cover **all the rules** in `data/README_DATA.md`. They're simple on purpose: the work is in the service around them.

Whatever you build:

- **Correct and exact:** money is stored as text (compare it exactly), and the README spells out the time windows.
- **Runs must not block the API**, and two runs started at the same moment must not mix up each other's results.
- **Speed:** a full run of all rules finishes in under 30 seconds on a laptop.
- **Tests:** unit tests for the rules, including the edge cases you think matter, and tests through the HTTP API once there is an API worth testing.

## The steps

We'll give you these one at a time. Commit as you go, in small steps.

1. Read this README and `data/README_DATA.md`, and tell us how you'd start.
2. Get the starter in `service/` running (install its dependencies) and call its health check.
3. Add `GET /findings`, returning `order_grand_total_mismatch` with exact money, in the *Reporting findings* format. Unit-test the rule both ways. Then run our acceptance check against it: `python3 tools/dqcheck.py findings -key acceptance_key.json -url http://localhost:8080/findings`. We'll read its report together. **This is where the acceptance check comes in.**
4. Add `return_outside_window`, with tests, including the edges of the 30 days. Rerun the check.
5. Turn checks into runs: `POST /runs` starts one in the background and returns its `run_id`, and `GET /runs/{run_id}` shows its status. `GET /findings` now serves the latest completed full run, starts one when the service starts, and returns `503` until it finishes. Add a test through the HTTP API.
6. Honour `Idempotency-Key` on `POST /runs`, and make sure a run of only some rules doesn't replace `GET /findings`. Test both.

Near the end we'll give you a new seed: you'll make fresh data with `python3 exercise.py new-data <your folder> --seed <n>`, restart the service and rerun the check.

## At the end

We'll make a change to what you built together, then talk through:

- your main decisions and their trade-offs;
- how you would change the design for 500 tables and a billion rows: where rules live, how checks run incrementally, and how people find out about new problems;
- what you'd do before this ran in production, and roughly how long it would take.

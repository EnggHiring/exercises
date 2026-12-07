# Order Audit: take over v1

**Format:** a 90-minute live coding session, on your laptop. There's more here than fits in 90 minutes: we'll build it together, one step at a time, and stop wherever time runs out. Finishing isn't expected. **Language:** the language of the code in `audit/` (Python, TypeScript, Go or Java: the one you chose).

The store's data-quality team runs an order audit service. It checks `data/store.db` against the business rules in `data/README_DATA.md`, and the finance team reads the results from its `GET /findings`. Its author has moved to another team, and you're taking it over as the tech lead.

The returns team has told you customers are being told their returns are late when they aren't. The code is in `audit/`. It runs, and its tests pass.

## Where it's heading

- **Taken over:** you can run it and its tests, and you know how it works and where it's weak. Its own `audit/README.md` says how to run it.
- **Fixed:** at least one rule gives wrong results. `data/README_DATA.md` is the specification: where the code and the README disagree, the README wins. A failing test shows the problem before the fix.
- **Ready to grow, then grown:** the **4 rules v1 doesn't have yet** are added:
  - `payment_captured_exceeds_total`
  - `shipment_before_payment`
  - `delivery_before_shipment`
  - `inventory_negative_available`

  Change the structure first if you think it needs it, and say why.

Whatever you change:

- **Same output:** `GET /findings` keeps the *Reporting findings* format in `data/README_DATA.md`.
- **One command** runs it, and one runs the tests.
- **Tests** for the fix and for every rule you add, including the edge cases you think matter.
- **Exact money:** amounts are stored as text; compare them exactly.
- **Commits that tell the story:** small, in the order you did things.

## The steps

We'll give you these one at a time. Commit as you go, in small steps.

1. Read this README and `data/README_DATA.md`, and tell us how you'd start.
2. Get v1 running (install its dependencies) and run its tests. Read the code the way you would in your first week, and tell us what you notice.
3. Run our acceptance check against v1: `python3 tools/dqcheck.py findings -key acceptance_key.json -url http://localhost:8080/findings`. Tell us what its report says. **This is where the acceptance check comes in.**
4. Find out what's wrong. Show it with a failing test, then fix it, and rerun the check.
5. Tell us what else you'd change, ranked by risk, and fix the one that matters most.
6. Add `shipment_before_payment`, with tests. Change the structure first if you think it needs it. Rerun the check.

Near the end we'll give you a new seed: you'll make fresh data with `python3 exercise.py new-data <your folder> --seed <n>`, restart the service and rerun the check.

## At the end

We'll make a change to the service together, then talk through the handover:

- what you found, ranked by risk;
- what you fixed, and what you'd deliberately leave alone and why;
- what you'd do next with a team of three for one quarter;
- how you'd run it in production: scheduling, monitoring, and how finance would know the numbers are right.

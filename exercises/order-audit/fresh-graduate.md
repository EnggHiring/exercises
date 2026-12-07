# Order Audit

**Format:** a 90-minute live coding session, on your laptop. There's more here than fits in 90 minutes: we'll build it together, one step at a time, and stop wherever time runs out. Finishing isn't expected. **Language:** Python, TypeScript, Go or Java.

An online store keeps its orders, payments, shipments, returns and stock in `data/store.db`. Its finance team needs to know where the data breaks the store's rules before month-end close. Build the checker.

## Where it's heading

A program that checks the business rules in `data/README_DATA.md` against `store.db` and writes `findings.json` in the *Reporting findings* format. In the end it would cover all 12 rule ids in the README.

Whatever you build:

- **Adding a rule should be easy.** Organise the code so the next rule doesn't mean editing a long `if/else`.
- **Exact money:** amounts are stored as text; compare them exactly, not as floating-point numbers.
- **Speed:** a full run finishes in under 60 seconds on a normal laptop.
- **Tests** for every rule you implement, with small made-up data, covering both a row that breaks the rule and a row that doesn't. The money and the time-window rules deserve a few edge cases.
- One command runs the whole check and writes `findings.json`.

## The steps

We'll give you these one at a time. Commit as you go, in small steps.

1. Read this README and `data/README_DATA.md`, and tell us how you'd start.
2. Open `data/store.db` and print how many orders, payments, shipments and returns it has.
3. Check `order_grand_total_mismatch`, with exact money. Test it both ways.
4. Write `findings.json` with one command. Then run our acceptance check: `python3 tools/dqcheck.py findings -key acceptance_key.json -file findings.json`. We'll read its report together. **This is where the acceptance check comes in.**
5. Add `payment_captured_exceeds_total` as its own unit, so adding it doesn't mean editing a long `if/else`. Test it both ways, and rerun the check.
6. Add `shipment_before_payment`, with tests. Rerun the check.
7. Add `return_outside_window`, with tests, including the edges of the 30 days. Rerun the check.

Near the end we'll give you a new seed: you'll make fresh data with `python3 exercise.py new-data <your folder> --seed <n>`, run your program again and rerun the check.

## At the end

We'll make a change to what you built together, then talk through what you'd do before finance relied on this every month: what's missing, roughly how long it would take, and what would get slow with a hundred times the data.

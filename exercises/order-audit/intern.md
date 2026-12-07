# Order Audit (early career)

**Format:** a 90-minute live coding session, on your laptop. There's more here than fits in 90 minutes: we'll build it together, one step at a time, and stop wherever time runs out. Finishing isn't expected. **Language:** Python, TypeScript, Go or Java.

An online store has a year of orders in `data/store.db`. Some of the data breaks the store's own rules. Write a small program that finds where.

## Where it's heading

A command-line program that:

1. Opens `data/store.db` (read-only is fine).
2. Checks these three rules from `data/README_DATA.md`:
   - `duplicate_customer_email`: two accounts with the same email, ignoring upper/lower case and spaces at either end
   - `order_line_orphan_product`: an order line whose product doesn't exist
   - `order_grand_total_mismatch`: an order whose `grand_total` doesn't equal `subtotal - discount_total + tax_total + shipping_total`
3. Writes `findings.json` in the format described under *Reporting findings* in `README_DATA.md`.
4. Prints a short summary, such as how many problems it found per rule.

Whatever you build:

- One command runs it, for example `python audit.py --db data/store.db --out findings.json`.
- **Tests** for each rule, using a few rows of data you make up in the test, not the real file. Include at least one case that should *not* be flagged.
- Money is stored as text (see *How values are stored*). Make sure your money arithmetic is exact.

## The steps

We'll give you these one at a time. Commit as you go, in small steps.

1. Read this README and `data/README_DATA.md`, and tell us how you'd start.
2. Open `data/store.db` and print how many customers, orders and order lines it has.
3. Check `order_grand_total_mismatch`, with exact money. Write a test with one order that breaks the rule and one that doesn't.
4. Write `findings.json` with one command, and print how many problems you found per rule. Then run our acceptance check: `python3 tools/dqcheck.py findings -key acceptance_key.json -file findings.json`. We'll read its report together. **This is where the acceptance check comes in.**
5. Add `duplicate_customer_email`, with a test that includes emails differing only in case or spaces. Rerun the check.
6. Add `order_line_orphan_product`, with a test. Rerun the check.

Near the end we'll give you a new seed: you'll make fresh data with `python3 exercise.py new-data <your folder> --seed <n>`, run your program again and rerun the check.

## At the end

We'll finish by changing something in what you built together, then talking through what you'd add before someone relied on this program, and roughly how long that would take.

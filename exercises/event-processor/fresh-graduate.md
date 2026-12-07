# Order Event Processor

**Format:** a 90-minute live coding session, on your laptop. There's more here than fits in 90 minutes: we'll build it together, one step at a time, and stop wherever time runs out. Finishing isn't expected. **Language:** Python, TypeScript, Go or Java.

The store's systems publish order events: placed, paid, shipped, delivered, refunded and so on. Treat `data/events/order_events.jsonl` as a message queue: read it in order, one message at a time, and keep the current state of every order up to date.

## Where it's heading

A processor that consumes the feed and keeps the state of every order in storage of your choice (SQLite, a file, anything). It reports:

- `event_malformed` and `event_duplicate`
- `order_status` for every order, using the status rule in `data/README_DATA.md` (the latest event by `occurred_at` wins)

The results go into `findings.json` in the *Reporting findings* format. One command runs it.

- **Damaged lines** go to a dead-letter file (`deadletter.jsonl`) with the line number and the reason. Processing carries on.
- **Duplicates don't change anything:** an event delivered twice is applied once.
- **It restarts safely:** a `--max-lines N` option stops after N lines, as if the process had crashed. Running again without it continues where it stopped and ends with exactly the same results as a single full run. Nothing is counted twice or skipped.

## The steps

We'll give you these one at a time. Commit as you go, in small steps.

1. Read this README and `data/README_DATA.md`, and tell us how you'd start.
2. Read the feed line by line. Send damaged lines (every kind the data README describes) to `deadletter.jsonl` with the line number and the reason, and carry on. Add a test for each kind of damaged line.
3. Apply each event once: an event delivered again changes nothing, and is reported as `event_duplicate`. Add a test.
4. Keep each order's status, following the status rule: the latest `occurred_at` wins, not the latest to arrive. Add a test with an event that arrives late.
5. Write `findings.json` with all three rules, and run the acceptance check (`tools/dqcheck.py`) on it. **This is where the acceptance check comes in.**
6. Make it restart safely: keep the state in storage, add `--max-lines N`, and show that stopping and running again gives exactly the results of one full run. Add a test for the stop-and-restart case.

Near the end we'll give you a new seed: you'll make fresh data with `python3 exercise.py new-data <your folder> --seed <n>`, run your program again and rerun the check.

## At the end

We'll finish by talking through what happens if the process dies in the middle of saving, and what would need to change before this ran against a real queue: what's missing, roughly how long it would take, and the risks.

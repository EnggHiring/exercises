# Event Feed Reader (early career)

**Format:** a 90-minute live coding session, on your laptop. There's more here than fits in 90 minutes: we'll build it together, one step at a time, and stop wherever time runs out. Finishing isn't expected. **Language:** Python, TypeScript, Go or Java.

The store's systems send a stream of order events: an order was placed, paid, shipped and so on. You have two weeks of them in `data/events/order_events.jsonl`, one JSON event per line. The feed isn't perfect: some events arrive twice and some lines are damaged.

## Where it's heading

A command-line program that reads the file line by line and:

1. Prints how many valid events there are of each `event_type`, counting each `event_id` once.
2. Finds the damaged lines (`event_malformed`) and the events delivered more than once (`event_duplicate`), exactly as defined in `data/README_DATA.md`.
3. Writes `findings.json` in the *Reporting findings* format with those two rules.
4. Writes the damaged lines to a separate file (`deadletter.jsonl`) with the line number and the reason.

It runs with one command, for example `node reader.js data/events/order_events.jsonl`, and **doesn't crash on bad input**: a damaged line is something to report, not an error that stops the program.

## The steps

We'll give you these one at a time. Commit as you go, in small steps.

1. Read this README and `data/README_DATA.md`, and tell us how you'd start.
2. Read the feed line by line and print how many events there are of each `event_type`.
3. Find the damaged lines: every kind `data/README_DATA.md` describes. The program reports them and carries on. Add a test with a hand-written line for each kind.
4. Count each `event_id` once, and find the events delivered more than once. Add a test with a duplicate.
5. Write `findings.json` with `event_malformed` and `event_duplicate`, and run the acceptance check (`tools/dqcheck.py`) on it. **This is where the acceptance check comes in.**
6. Write the damaged lines to `deadletter.jsonl`, each with its line number and the reason it's damaged.

Near the end we'll give you a new seed: you'll make fresh data with `python3 exercise.py new-data <your folder> --seed <n>`, run your program again and rerun the check.

## At the end

We'll finish by talking through what would need to change before this could read a real feed every day: what's missing, roughly how long it would take, and the risks.

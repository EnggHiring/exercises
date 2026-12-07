# Order Event Processor: take over v1

**Format:** a 90-minute live coding session, on your laptop. There's more here than fits in 90 minutes: we'll build it together, one step at a time, and stop wherever time runs out. Finishing isn't expected. **Language:** the language of the code in `processor/` (Python, TypeScript, Go or Java: the one you chose).

The store's order events (placed, paid, shipped, delivered, returned, refunded) arrive on a queue that delivers **at least once** and **not necessarily in order**: `data/events/order_events.jsonl` stands in for it. A consumer, v1, reads the feed and works out every order's state, and finance uses its payment and refund totals. Its author has moved to another team, and you're taking it over as the tech lead.

Finance has told you some payment totals don't match the payment provider's records. The code is in `processor/`. It runs, and its tests pass.

## Where it's heading

v1, taken over and made safe to run for real:

- **Correct:** `data/README_DATA.md` is the specification. Where the code and the README disagree, the README wins. At least one result is wrong today.
- **Same output:** `findings.json` keeps the *Reporting findings* format in `data/README_DATA.md`, with all six feed rules.
- **Exact money:** amounts are decimal strings; keep the totals exact.
- **Notifications:** when an order's refunds go above its captured payments, or an order ships before its payment is captured, append one line to `notifications.jsonl` with the order, the problem and the event that triggered it. A redelivered event never produces a second notification.
- **Restart safety:** v1 keeps everything in memory. `--max-lines N` stops after N lines, as if the process had crashed. Running it again continues and ends with exactly the results of one full run, notifications included.
- **One documented command** runs it from a clean checkout, and one runs the tests.

Change the structure first if you think it needs it, and say why.

## The steps

We'll give you these one at a time. Commit as you go, small and in the order you do things: we'll read the history together.

1. Read this README and `data/README_DATA.md`, and tell us how you'd start.
2. Get v1 running: install what it needs, run it and its tests, and read it the way you would in your first week (`processor/README.md` says how to run it). Tell us what you see.
3. Write `findings.json` with v1 and run the acceptance check (`tools/dqcheck.py`) on it. Read the report with us. **This is where the acceptance check comes in.**
4. Find out why the results are wrong. Show the problem with a failing test, then fix it and run the check again.
5. Add the two notifications, each firing once however often its event is delivered. Add tests.
6. Make it restart safely with `--max-lines N`, and show that stopping and running again gives exactly the results of one full run, notifications included.

Near the end we'll give you a new seed: you'll make fresh data with `python3 exercise.py new-data <your folder> --seed <n>`, run your program again and rerun the check.

## At the end

We'll finish with the handover you'd give your team, talked through rather than written: what you found, ranked by risk; what you fixed, and what you deliberately left alone and why; how you'd make two copies running at once safe, and what changes when the file becomes Kafka or Event Hubs with several partitions and consumers; and what you'd do next with a team of three for one quarter, including how you'd replay a week of events after fixing a bug like the one you found.

# Order Event Processor

**Format:** a 90-minute live coding session, on your laptop. There's more here than fits in 90 minutes: we'll build it together, one step at a time, and stop wherever time runs out. Finishing isn't expected. **Language:** Python, TypeScript, Go or Java.

The store's order events (placed, paid, shipped, delivered, returned, refunded) are published to a queue that delivers **at least once** and **not necessarily in order**. Treat `data/events/order_events.jsonl` as that queue and build the consumer that keeps every order's state correct.

## Where it's heading

A processor that reads the feed in order, one message at a time, and keeps each order's state in storage of your choice. It reports all six feed rules in `data/README_DATA.md`, in `findings.json` in the *Reporting findings* format:

- `event_malformed`, `event_duplicate`, `event_out_of_order`
- `order_status`, `order_captured_total`, `order_refunded_total`

It also raises **notifications**. When an order's refunds go above its captured payments, or an order ships before its payment is captured, append one line to `notifications.jsonl` with the order, the problem and the event that triggered it.

What it has to get right:

- **Exactly-once effects on top of at-least-once delivery:** a redelivered event changes nothing and never produces a second notification.
- **Out-of-order events:** state follows `occurred_at`, not arrival order. A late event can't overwrite newer information.
- **Exact money:** amounts are decimal strings; keep the totals exact.
- **Damaged lines** go to a dead-letter file with the reason. Processing continues.
- **Restart safely:** `--max-lines N` stops after N lines, as if the process had crashed. Restarting continues and ends with exactly the results of one full run, notifications included.
- **Two at once:** two copies started at the same time against the same state store produce the same results as one copy, with no duplicate notifications.
- **Speed:** the whole feed in under 10 seconds.

## The steps

We'll give you these one at a time. Commit as you go, in small steps.

1. Read this README and `data/README_DATA.md`, and tell us how you'd start.
2. Read the feed one line at a time. Send damaged lines to a dead-letter file with the reason, and apply each event once (`event_malformed`, `event_duplicate`). Add tests for a damaged line and a redelivered event.
3. Keep each order's status by `occurred_at`, so a late event can't overwrite newer state, and report `event_out_of_order`. Add a test with a late event.
4. Add the captured and refunded totals, exactly. Write `findings.json` with all six rules and run the acceptance check (`tools/dqcheck.py`) on it. **This is where the acceptance check comes in.**
5. Raise the two notifications. A redelivered event never produces a second one. Add a test for each rule, including a redelivery.
6. Make it restart safely: keep state and progress in storage, add `--max-lines N`, and show that stopping and running again gives exactly the results of one full run, notifications included. Tell us what happens if it's killed between two writes.
7. Start two copies at once against the same state store. Show what happens, and make it safe, or tell us exactly how you would and why.

Near the end we'll give you a new seed: you'll make fresh data with `python3 exercise.py new-data <your folder> --seed <n>`, run your program again and rerun the check.

## At the end

We'll finish by talking through your state model and how you make sure each effect happens once; what changes when the file becomes Kafka or Event Hubs with several partitions and consumers; how you'd replay a week of events after fixing a bug; and what's missing before this could run for real, roughly how long it would take, and the risks.

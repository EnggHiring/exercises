# Order event processor v1

Reads the order event feed and writes each order's status and payment totals to `findings.json`.

## Run

Node 22.18 or later (runs the TypeScript directly). No npm packages.

```bash
cd processor && npm start
```

or `node src/processor.ts ../data/events/order_events.jsonl --out ../findings.json`.

Options:
- `--out <path>`: where to write the findings (default `findings.json`)
- `--resume`: continue after a crash from where it stopped

Damaged lines go to `deadletter.jsonl`.

## Tests

```bash
cd processor && npm test
```

TODO: notifications, two workers.

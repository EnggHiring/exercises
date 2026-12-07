# Order event processor v1

Reads the order event feed and writes each order's status and payment totals to `findings.json`.

## Run

Go 1.22 or later. Standard library only.

```bash
cd processor && go run . --out ../findings.json ../data/events/order_events.jsonl
```

Options:
- `--out <path>`: where to write the findings (default `findings.json`)
- `--resume`: continue after a crash from where it stopped

Damaged lines go to `deadletter.jsonl`.

## Tests

```bash
cd processor && go test ./...
```

TODO: notifications, two workers.

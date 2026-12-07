# Order event processor v1

Reads the order event feed and writes each order's status and payment totals to `findings.json`.

## Run

```bash
python3 processor/processor.py data/events/order_events.jsonl --out findings.json
```

Options:
- `--out <path>`: where to write the findings (default `findings.json`)
- `--resume`: continue after a crash from where it stopped

Damaged lines go to `deadletter.jsonl`.

Python 3.9+, no dependencies.

## Tests

```bash
cd processor && python3 -m unittest
```

TODO: notifications, two workers.

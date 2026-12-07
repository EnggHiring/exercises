# Order event processor v1

Reads the order event feed and writes each order's status and payment totals to `findings.json`.

## Run

Java 17 or later and Maven 3.9.

```bash
cd processor && mvn -q compile exec:java -Dexec.args="../data/events/order_events.jsonl --out ../findings.json"
```

Options:
- `--out <path>`: where to write the findings (default `findings.json`)
- `--resume`: continue after a crash from where it stopped

Damaged lines go to `deadletter.jsonl`.

## Tests

```bash
cd processor && mvn test
```

TODO: notifications, two workers.

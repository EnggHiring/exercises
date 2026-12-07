#!/usr/bin/env python3
"""Order event processor v1: reads the order event feed and works out each order's state.

Usage: python3 processor/processor.py data/events/order_events.jsonl --out findings.json
"""
import argparse
import json
import sys
from decimal import Decimal

STATUS = {
    "OrderPlaced": "placed",
    "PaymentFailed": "payment_failed",
    "PaymentCaptured": "paid",
    "OrderCancelled": "cancelled",
    "OrderShipped": "shipped",
    "OrderDelivered": "delivered",
    "ReturnRequested": "return_requested",
    "RefundIssued": "refunded",
}


def process(feed_path, deadletter_path="deadletter.jsonl"):
    seen = set()
    duplicates = set()
    malformed = []
    status = {}
    latest = {}
    out_of_order = set()
    captured = {}
    refunded = {}

    dead = open(deadletter_path, "a")
    with open(feed_path) as f:
        for n, line in enumerate(f, start=1):
            try:
                e = json.loads(line)
                event_id = e["event_id"]
                event_type = e["event_type"]
                order_id = e["order_id"]
                occurred_at = e["occurred_at"]
                if event_type not in STATUS:
                    raise ValueError(event_type)
            except Exception:
                malformed.append(n)
                dead.write(line if line.endswith("\n") else line + "\n")
                continue

            if event_type == "PaymentCaptured":
                captured[order_id] = captured.get(order_id, Decimal("0")) + Decimal(e["payload"]["amount"])
            elif event_type == "RefundIssued":
                refunded[order_id] = refunded.get(order_id, Decimal("0")) + Decimal(e["payload"]["amount"])

            if event_id in seen:
                duplicates.add(event_id)
                continue
            seen.add(event_id)

            if order_id in latest and occurred_at < latest[order_id]:
                out_of_order.add(order_id)
            if order_id not in latest or occurred_at > latest[order_id]:
                latest[order_id] = occurred_at

            current = status.get(order_id)
            if current is None or occurred_at >= current[0]:
                status[order_id] = (occurred_at, STATUS[event_type])
    dead.close()

    return {
        "event_malformed": malformed,
        "event_duplicate": sorted(duplicates),
        "event_out_of_order": sorted(out_of_order),
        "order_status": [[oid, s[1]] for oid, s in sorted(status.items())],
        "order_captured_total": [[oid, str(v.quantize(Decimal("0.01")))] for oid, v in sorted(captured.items())],
        "order_refunded_total": [[oid, str(v.quantize(Decimal("0.01")))] for oid, v in sorted(refunded.items())],
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("feed")
    ap.add_argument("--out", default="findings.json")
    a = ap.parse_args()
    findings = process(a.feed)
    with open(a.out, "w") as f:
        json.dump({"findings": findings}, f, indent=1)
    for rule, ids in findings.items():
        print(f"{rule}: {len(ids)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

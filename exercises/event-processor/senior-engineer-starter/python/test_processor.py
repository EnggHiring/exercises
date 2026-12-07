import json
import os
import tempfile
import unittest

from processor import process


def feed(*events):
    fd, path = tempfile.mkstemp(suffix=".jsonl")
    with os.fdopen(fd, "w") as f:
        for e in events:
            f.write((e if isinstance(e, str) else json.dumps(e)) + "\n")
    return path


def ev(event_id, event_type, order_id, occurred_at, **payload):
    return {"event_id": event_id, "event_type": event_type, "order_id": order_id,
            "occurred_at": occurred_at, "source": "test", "payload": payload}


class ProcessorTest(unittest.TestCase):
    def setUp(self):
        self.dead = tempfile.mktemp(suffix=".jsonl")

    def test_status_follows_occurred_at(self):
        out = process(feed(ev("a", "OrderPlaced", 1, "2026-10-18T10:00:00Z"),
                           ev("c", "OrderShipped", 1, "2026-10-18T12:00:00Z"),
                           ev("b", "PaymentCaptured", 1, "2026-10-18T11:00:00Z", amount="10.00")), self.dead)
        self.assertEqual(out["order_status"], [[1, "shipped"]])
        self.assertEqual(out["event_out_of_order"], [1])

    def test_duplicate(self):
        out = process(feed(ev("a", "OrderPlaced", 1, "2026-10-18T10:00:00Z"),
                           ev("a", "OrderPlaced", 1, "2026-10-18T10:00:00Z")), self.dead)
        self.assertEqual(out["event_duplicate"], ["a"])

    def test_malformed(self):
        out = process(feed(ev("a", "OrderPlaced", 1, "2026-10-18T10:00:00Z"), "{not json",
                           {"event_id": "b", "event_type": "OrderPlaced"}), self.dead)
        self.assertEqual(out["event_malformed"], [2, 3])

    def test_totals(self):
        out = process(feed(ev("a", "PaymentCaptured", 1, "2026-10-18T10:00:00Z", amount="20.00"),
                           ev("b", "RefundIssued", 1, "2026-10-19T10:00:00Z", amount="5.50")), self.dead)
        self.assertEqual(out["order_captured_total"], [[1, "20.00"]])
        self.assertEqual(out["order_refunded_total"], [[1, "5.50"]])


if __name__ == "__main__":
    unittest.main()

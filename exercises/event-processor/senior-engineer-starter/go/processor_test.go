package main

import (
	"encoding/json"
	"os"
	"path/filepath"
	"testing"
)

func feed(t *testing.T, events ...any) string {
	path := filepath.Join(t.TempDir(), "feed.jsonl")
	var b []byte
	for _, e := range events {
		if s, ok := e.(string); ok {
			b = append(b, s...)
		} else {
			j, _ := json.Marshal(e)
			b = append(b, j...)
		}
		b = append(b, '\n')
	}
	if err := os.WriteFile(path, b, 0o644); err != nil {
		t.Fatal(err)
	}
	return path
}

func ev(eventID, eventType string, orderID int, occurredAt string, payload map[string]any) map[string]any {
	if payload == nil {
		payload = map[string]any{}
	}
	return map[string]any{"event_id": eventID, "event_type": eventType, "order_id": orderID,
		"occurred_at": occurredAt, "source": "test", "payload": payload}
}

func run(t *testing.T, path string) Findings {
	out, err := Process(path, filepath.Join(t.TempDir(), "deadletter.jsonl"))
	if err != nil {
		t.Fatal(err)
	}
	return out
}

func check(t *testing.T, out Findings, rule, want string) {
	got, _ := json.Marshal(out[rule])
	if string(got) != want {
		t.Errorf("%s: got %s, want %s", rule, got, want)
	}
}

func TestStatusFollowsOccurredAt(t *testing.T) {
	out := run(t, feed(t, ev("a", "OrderPlaced", 1, "2026-10-18T10:00:00Z", nil),
		ev("c", "OrderShipped", 1, "2026-10-18T12:00:00Z", nil),
		ev("b", "PaymentCaptured", 1, "2026-10-18T11:00:00Z", map[string]any{"amount": "10.00"})))
	check(t, out, "order_status", `[[1,"shipped"]]`)
	check(t, out, "event_out_of_order", `[1]`)
}

func TestDuplicate(t *testing.T) {
	out := run(t, feed(t, ev("a", "OrderPlaced", 1, "2026-10-18T10:00:00Z", nil),
		ev("a", "OrderPlaced", 1, "2026-10-18T10:00:00Z", nil)))
	check(t, out, "event_duplicate", `["a"]`)
}

func TestMalformed(t *testing.T) {
	out := run(t, feed(t, ev("a", "OrderPlaced", 1, "2026-10-18T10:00:00Z", nil), "{not json",
		map[string]any{"event_id": "b", "event_type": "OrderPlaced"}))
	check(t, out, "event_malformed", `[2,3]`)
}

func TestTotals(t *testing.T) {
	out := run(t, feed(t, ev("a", "PaymentCaptured", 1, "2026-10-18T10:00:00Z", map[string]any{"amount": "20.00"}),
		ev("b", "RefundIssued", 1, "2026-10-19T10:00:00Z", map[string]any{"amount": "5.50"})))
	check(t, out, "order_captured_total", `[[1,"20.00"]]`)
	check(t, out, "order_refunded_total", `[[1,"5.50"]]`)
}

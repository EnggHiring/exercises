import { test } from "node:test";
import assert from "node:assert/strict";
import { mkdtempSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { process } from "../src/processor.ts";

function feed(...events: unknown[]): string {
  const path = join(mkdtempSync(join(tmpdir(), "events-")), "feed.jsonl");
  writeFileSync(path, events.map((e) => (typeof e === "string" ? e : JSON.stringify(e)) + "\n").join(""));
  return path;
}

function ev(eventId: string, eventType: string, orderId: number, occurredAt: string, payload: object = {}) {
  return { event_id: eventId, event_type: eventType, order_id: orderId, occurred_at: occurredAt, source: "test", payload };
}

function dead(): string {
  return join(mkdtempSync(join(tmpdir(), "dead-")), "deadletter.jsonl");
}

test("status follows occurred_at", () => {
  const out = process(feed(ev("a", "OrderPlaced", 1, "2026-10-18T10:00:00Z"),
    ev("c", "OrderShipped", 1, "2026-10-18T12:00:00Z"),
    ev("b", "PaymentCaptured", 1, "2026-10-18T11:00:00Z", { amount: "10.00" })), dead());
  assert.deepEqual(out["order_status"], [[1, "shipped"]]);
  assert.deepEqual(out["event_out_of_order"], [1]);
});

test("duplicate", () => {
  const out = process(feed(ev("a", "OrderPlaced", 1, "2026-10-18T10:00:00Z"),
    ev("a", "OrderPlaced", 1, "2026-10-18T10:00:00Z")), dead());
  assert.deepEqual(out["event_duplicate"], ["a"]);
});

test("malformed", () => {
  const out = process(feed(ev("a", "OrderPlaced", 1, "2026-10-18T10:00:00Z"), "{not json",
    { event_id: "b", event_type: "OrderPlaced" }), dead());
  assert.deepEqual(out["event_malformed"], [2, 3]);
});

test("totals", () => {
  const out = process(feed(ev("a", "PaymentCaptured", 1, "2026-10-18T10:00:00Z", { amount: "20.00" }),
    ev("b", "RefundIssued", 1, "2026-10-19T10:00:00Z", { amount: "5.50" })), dead());
  assert.deepEqual(out["order_captured_total"], [[1, "20.00"]]);
  assert.deepEqual(out["order_refunded_total"], [[1, "5.50"]]);
});

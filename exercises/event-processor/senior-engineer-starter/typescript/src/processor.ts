// Order event processor v1: reads the order event feed and works out each order's state.
// Usage: node src/processor.ts ../data/events/order_events.jsonl --out ../findings.json
import { appendFileSync, closeSync, openSync, readFileSync, writeFileSync } from "node:fs";
import { argv } from "node:process";
import { pathToFileURL } from "node:url";

type Findings = Record<string, unknown[]>;

// an exact decimal: coef x 10^-scale
type Dec = { coef: bigint; scale: number };

const STATUS: Record<string, string> = {
  OrderPlaced: "placed",
  PaymentFailed: "payment_failed",
  PaymentCaptured: "paid",
  OrderCancelled: "cancelled",
  OrderShipped: "shipped",
  OrderDelivered: "delivered",
  ReturnRequested: "return_requested",
  RefundIssued: "refunded",
};

// "12.34" -> { coef: 1234n, scale: 2 }
function dec(v: unknown): Dec {
  const m = /^([+-])?(?:(\d+)(?:\.(\d*))?|\.(\d+))(?:[eE]([+-]?\d+))?$/.exec(String(v).trim());
  if (!m) throw new Error("invalid decimal: " + String(v));
  const frac = m[3] ?? m[4] ?? "";
  let coef = BigInt((m[2] ?? "") + frac || "0");
  let scale = frac.length - Number(m[5] ?? 0);
  if (scale < 0) {
    coef *= 10n ** BigInt(-scale);
    scale = 0;
  }
  return { coef: m[1] === "-" ? -coef : coef, scale };
}

function add(a: Dec, b: Dec): Dec {
  const scale = Math.max(a.scale, b.scale);
  return { coef: a.coef * 10n ** BigInt(scale - a.scale) + b.coef * 10n ** BigInt(scale - b.scale), scale };
}

// round half-even to 2 places: "123.40"
function money(v: Dec): string {
  let c = v.coef;
  if (v.scale <= 2) {
    c *= 10n ** BigInt(2 - v.scale);
  } else {
    const d = 10n ** BigInt(v.scale - 2);
    const neg = c < 0n;
    const a = neg ? -c : c;
    let q = a / d;
    const r = a % d;
    if (r * 2n > d || (r * 2n === d && q % 2n === 1n)) q += 1n;
    c = neg ? -q : q;
  }
  const neg = c < 0n;
  const s = (neg ? -c : c).toString().padStart(3, "0");
  return (neg ? "-" : "") + s.slice(0, -2) + "." + s.slice(-2);
}

export function process(feedPath: string, deadletterPath = "deadletter.jsonl"): Findings {
  const seen = new Set<unknown>();
  const duplicates = new Set<any>();
  const malformed: number[] = [];
  const status = new Map<any, [any, string]>();
  const latest = new Map<any, any>();
  const outOfOrder = new Set<any>();
  const captured = new Map<any, Dec>();
  const refunded = new Map<any, Dec>();

  const dead = openSync(deadletterPath, "a");
  const lines = readFileSync(feedPath, "utf8").replace(/\r\n|\r/g, "\n").split("\n");
  if (lines[lines.length - 1] === "") lines.pop();
  let n = 0;
  for (const line of lines) {
    n++;
    let e: any, eventId: any, eventType: any, orderId: any, occurredAt: any;
    try {
      e = JSON.parse(line);
      if (typeof e !== "object" || e === null || Array.isArray(e)) throw new Error("not an object");
      for (const k of ["event_id", "event_type", "order_id", "occurred_at"]) {
        if (!Object.hasOwn(e, k)) throw new Error(k);
      }
      eventId = e.event_id;
      eventType = e.event_type;
      orderId = e.order_id;
      occurredAt = e.occurred_at;
      if (typeof eventType !== "string" || !Object.hasOwn(STATUS, eventType)) throw new Error(eventType);
    } catch {
      malformed.push(n);
      appendFileSync(dead, line + "\n");
      continue;
    }

    if (eventType === "PaymentCaptured") {
      captured.set(orderId, add(captured.get(orderId) ?? dec("0"), dec(e.payload.amount)));
    } else if (eventType === "RefundIssued") {
      refunded.set(orderId, add(refunded.get(orderId) ?? dec("0"), dec(e.payload.amount)));
    }

    if (seen.has(eventId)) {
      duplicates.add(eventId);
      continue;
    }
    seen.add(eventId);

    if (latest.has(orderId) && occurredAt < latest.get(orderId)) {
      outOfOrder.add(orderId);
    }
    if (!latest.has(orderId) || occurredAt > latest.get(orderId)) {
      latest.set(orderId, occurredAt);
    }

    const current = status.get(orderId);
    if (current === undefined || occurredAt >= current[0]) {
      status.set(orderId, [occurredAt, STATUS[eventType]]);
    }
  }
  closeSync(dead);

  const cmp = (a: any, b: any) => {
    if (typeof a !== typeof b) throw new TypeError(`cannot compare ${typeof a} and ${typeof b}`);
    return a < b ? -1 : a > b ? 1 : 0;
  };
  return {
    event_malformed: malformed,
    event_duplicate: [...duplicates].sort(cmp),
    event_out_of_order: [...outOfOrder].sort(cmp),
    order_status: [...status.entries()].sort((a, b) => cmp(a[0], b[0])).map(([oid, s]) => [oid, s[1]]),
    order_captured_total: [...captured.entries()].sort((a, b) => cmp(a[0], b[0])).map(([oid, v]) => [oid, money(v)]),
    order_refunded_total: [...refunded.entries()].sort((a, b) => cmp(a[0], b[0])).map(([oid, v]) => [oid, money(v)]),
  };
}

function main(): void {
  const args = argv.slice(2);
  let feed = "";
  let out = "findings.json";
  for (let i = 0; i < args.length; i++) {
    if (args[i] === "--out") out = args[++i];
    else feed = args[i];
  }
  const findings = process(feed);
  writeFileSync(out, JSON.stringify({ findings }, null, 1));
  for (const [rule, ids] of Object.entries(findings)) console.log(`${rule}: ${ids.length}`);
}

if (argv[1] && import.meta.url === pathToFileURL(argv[1]).href) {
  main();
}

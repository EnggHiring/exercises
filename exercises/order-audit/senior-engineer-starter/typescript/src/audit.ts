// Order audit v1: checks store.db against the finance rules. src/server.ts serves the results at GET /findings.
import { DatabaseSync } from "node:sqlite";

type Findings = Record<string, unknown[]>;

// "12.34" -> 1234
function cents(s: string): number {
  const neg = s.startsWith("-");
  const [whole, frac = ""] = (neg ? s.slice(1) : s).split(".");
  const v = Number(whole) * 100 + Number((frac + "00").slice(0, 2));
  return neg ? -v : v;
}

const DAY_MS = 24 * 60 * 60 * 1000;

export function run(dbPath: string, since?: string): Findings {
  const db = new DatabaseSync(dbPath, { readOnly: true });
  const out: Findings = {};

  // duplicate emails
  const seen = new Map<string, number>();
  const dups: number[] = [];
  for (const r of db.prepare("SELECT customer_id, email FROM customers ORDER BY customer_id").all() as any[]) {
    let k: string;
    try {
      k = r.email.trim().toLowerCase();
    } catch {
      continue;
    }
    if (seen.has(k)) dups.push(r.customer_id);
    else seen.set(k, r.customer_id);
  }
  out["duplicate_customer_email"] = dups;

  // lines pointing at products that don't exist
  out["order_line_orphan_product"] = (db.prepare(
    "SELECT l.order_id, l.line_no FROM order_lines l " +
      "LEFT JOIN products p ON p.product_id = l.product_id WHERE p.product_id IS NULL").all() as any[])
    .map((r) => [r.order_id, r.line_no]);

  // quantity must be at least 1
  out["order_line_nonpositive_quantity"] = (db.prepare(
    "SELECT order_id, line_no FROM order_lines WHERE quantity <= 0").all() as any[])
    .map((r) => [r.order_id, r.line_no]);

  // line_total = quantity x unit_price
  const lineRows = db.prepare(
    "SELECT order_id, line_no, quantity, unit_price, line_total FROM order_lines").all() as any[];
  out["order_line_total_mismatch"] = lineRows
    .filter((r) => cents(r.unit_price) * r.quantity !== cents(r.line_total))
    .map((r) => [r.order_id, r.line_no]);

  let where = "";
  if (since) {
    where = " WHERE o.placed_at >= '" + since + "'";
  }

  // subtotal = sum of line totals
  const totals = new Map<number, number>();
  for (const r of lineRows) totals.set(r.order_id, (totals.get(r.order_id) ?? 0) + cents(r.line_total));
  out["order_subtotal_mismatch"] = (db.prepare("SELECT o.order_id, o.subtotal FROM orders o" + where).all() as any[])
    .filter((r) => cents(r.subtotal) !== (totals.get(r.order_id) ?? 0))
    .map((r) => r.order_id);

  // grand_total = subtotal - discount_total + tax_total + shipping_total
  const res: number[] = [];
  for (const r of db.prepare(
    "SELECT o.order_id, o.subtotal, o.discount_total, o.tax_total, o.shipping_total, o.grand_total FROM orders o" +
      where).all() as any[]) {
    const expected = Math.round(parseFloat(r.subtotal) * 100) - Math.round(parseFloat(r.discount_total) * 100) +
      Math.round(parseFloat(r.tax_total) * 100) + Math.round(parseFloat(r.shipping_total) * 100);
    if (Math.round(parseFloat(r.grand_total) * 100) !== expected) res.push(r.order_id);
  }
  out["order_grand_total_mismatch"] = res;

  // a return must be requested within 30 days of its parcel
  out["return_outside_window"] = (db.prepare(
    "SELECT r.return_id, r.requested_at, s.shipped_at FROM returns r " +
      "JOIN shipment_lines sl ON sl.order_id = r.order_id AND sl.line_no = r.line_no " +
      "JOIN shipments s ON s.shipment_id = sl.shipment_id WHERE s.delivered_at IS NOT NULL").all() as any[])
    .filter((r) => Date.parse(r.requested_at) > Date.parse(r.shipped_at) + 30 * DAY_MS)
    .map((r) => r.return_id);

  // payments use the order's currency
  out["payment_currency_mismatch"] = (db.prepare(
    "SELECT p.payment_id FROM payments p JOIN orders o ON o.order_id = p.order_id " +
      "WHERE p.currency != o.currency").all() as any[]).map((r) => r.payment_id);

  db.close();
  return out;
}

// The rules the API reports on. Their meaning is in data/README_DATA.md. The API doesn't work the rules out
// itself: it serves the findings in data/api_findings.json, which were made with your data.
import { readFileSync } from "node:fs";

export type FindingId = number | [number, number];
export type Finding = { id: FindingId; order_id: number };
export type Rule = { id: string; description: string };

export const RULES: Rule[] = [
  { id: "order_line_orphan_product", description: "Order line refers to a product that doesn't exist" },
  { id: "order_line_nonpositive_quantity", description: "Order line quantity is zero or negative" },
  { id: "order_line_total_mismatch", description: "line_total isn't quantity x unit_price" },
  { id: "order_subtotal_mismatch", description: "subtotal isn't the sum of the order's line totals" },
  { id: "order_grand_total_mismatch", description: "grand_total isn't subtotal - discount_total + tax_total + shipping_total" },
  { id: "delivery_before_shipment", description: "A parcel was delivered before it was shipped" },
  { id: "payment_captured_exceeds_total", description: "A captured payment is larger than the order's grand_total" },
  { id: "payment_currency_mismatch", description: "A payment uses a different currency from its order" },
];

const byId = (a: Finding, b: Finding) => {
  const x = Array.isArray(a.id) ? a.id : [a.id];
  const y = Array.isArray(b.id) ? b.id : [b.id];
  return x[0] - y[0] || (x[1] ?? 0) - (y[1] ?? 0);
};

// rule id -> findings, sorted by id. A rule missing from the file has no findings.
export function loadFindings(path: string): Map<string, Finding[]> {
  const doc = JSON.parse(readFileSync(path, "utf-8")) as Record<string, Finding[]>;
  const out = new Map<string, Finding[]>();
  for (const rule of RULES) out.set(rule.id, [...(doc[rule.id] ?? [])].sort(byId));
  return out;
}

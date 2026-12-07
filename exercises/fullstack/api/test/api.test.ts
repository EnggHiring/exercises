import { test, after } from "node:test";
import assert from "node:assert/strict";
import { DatabaseSync } from "node:sqlite";
import { mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import type { AddressInfo } from "node:net";
import { createApp } from "../src/server.ts";

// A tiny store with one clean order (1) and one whose grand total is wrong (2).
const dir = mkdtempSync(join(tmpdir(), "order-desk-"));
const dbPath = join(dir, "store.db");
const db = new DatabaseSync(dbPath);
db.exec(`
CREATE TABLE customers (customer_id INTEGER, email TEXT);
CREATE TABLE products (product_id INTEGER, sku TEXT, title TEXT);
CREATE TABLE orders (order_id INTEGER, customer_id INTEGER, channel TEXT, status TEXT, currency TEXT,
  subtotal TEXT, discount_total TEXT, tax_total TEXT, shipping_total TEXT, grand_total TEXT,
  placed_at TEXT);
CREATE TABLE shipments (shipment_id INTEGER, order_id INTEGER, carrier TEXT, tracking_no TEXT, shipped_at TEXT, delivered_at TEXT);
CREATE TABLE order_lines (order_id INTEGER, line_no INTEGER, product_id INTEGER, quantity INTEGER,
  unit_price TEXT, line_total TEXT);
CREATE TABLE payments (payment_id INTEGER, order_id INTEGER, provider TEXT, amount TEXT, currency TEXT,
  status TEXT, created_at TEXT);
INSERT INTO customers VALUES (1, 'ann@example.com');
INSERT INTO products VALUES (10, 'SKU-10', 'Mug');
INSERT INTO orders VALUES (1, 1, 'web', 'paid', 'USD', '20.00', '0.00', '1.65', '7.99', '29.64', '2026-03-01T10:00:00Z');
INSERT INTO orders VALUES (2, 1, 'web', 'paid', 'USD', '20.00', '0.00', '1.65', '7.99', '30.00', '2026-03-02T10:00:00Z');
INSERT INTO order_lines VALUES (1, 1, 10, 2, '10.00', '20.00');
INSERT INTO order_lines VALUES (2, 1, 10, 2, '10.00', '20.00');
INSERT INTO payments VALUES (500, 1, 'card', '29.64', 'USD', 'captured', '2026-03-01T10:00:05Z');
`);
db.close();
writeFileSync(join(dir, "api_findings.json"), JSON.stringify({ order_grand_total_mismatch: [{ id: 2, order_id: 2 }] }));

const server = createApp(dbPath).listen(0);
const base = `http://localhost:${(server.address() as AddressInfo).port}`;
after(() => {
  server.close();
  rmSync(dir, { recursive: true, force: true });
});

test("rules list the count of findings for each rule", async () => {
  const rules = await (await fetch(`${base}/api/rules`)).json();
  const grand = rules.find((r: any) => r.id === "order_grand_total_mismatch");
  assert.equal(grand.count, 1);
});

test("findings are paginated", async () => {
  const page = await (await fetch(`${base}/api/findings?rule=order_grand_total_mismatch&limit=10`)).json();
  assert.deepEqual(page.items, [{ id: 2, order_id: 2 }]);
  assert.equal(page.total, 1);
});

test("an order shows its issues, with money as exact strings", async () => {
  const order = await (await fetch(`${base}/api/orders/2`)).json();
  assert.deepEqual(order.issues, ["order_grand_total_mismatch"]);
  assert.deepEqual(order.findings, [{ rule: "order_grand_total_mismatch", id: 2 }]);
  assert.equal(order.totals.grand_total, "30.00");
  assert.equal((await fetch(`${base}/api/orders/999`)).status, 404);
});

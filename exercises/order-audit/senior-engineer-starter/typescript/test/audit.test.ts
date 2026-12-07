import { test } from "node:test";
import assert from "node:assert/strict";
import { DatabaseSync } from "node:sqlite";
import { mkdtempSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import type { AddressInfo } from "node:net";
import { run } from "../src/audit.ts";
import { app } from "../src/server.ts";

const SCHEMA = `
CREATE TABLE customers (customer_id INTEGER, email TEXT);
CREATE TABLE products (product_id INTEGER);
CREATE TABLE order_lines (order_id INTEGER, line_no INTEGER, product_id INTEGER, quantity INTEGER,
                          unit_price TEXT, line_total TEXT);
CREATE TABLE orders (order_id INTEGER, customer_id INTEGER, currency TEXT, subtotal TEXT, discount_total TEXT,
                     tax_total TEXT, shipping_total TEXT, grand_total TEXT, placed_at TEXT);
CREATE TABLE payments (payment_id INTEGER, order_id INTEGER, currency TEXT);
CREATE TABLE shipments (shipment_id INTEGER, order_id INTEGER, shipped_at TEXT, delivered_at TEXT);
CREATE TABLE shipment_lines (shipment_id INTEGER, order_id INTEGER, line_no INTEGER);
CREATE TABLE returns (return_id INTEGER, order_id INTEGER, line_no INTEGER, requested_at TEXT);
`;

const BASE = `
INSERT INTO customers VALUES (1, 'ann@example.com');
INSERT INTO products VALUES (10);
INSERT INTO order_lines VALUES (1, 1, 10, 2, '10.00', '20.00');
INSERT INTO payments VALUES (500, 1, 'USD');
INSERT INTO shipments VALUES (700, 1, '2026-03-02T09:00:00Z', '2026-03-02T17:00:00Z');
INSERT INTO shipment_lines VALUES (700, 1, 1);
`;

function makeDb(sql: string): string {
  const path = join(mkdtempSync(join(tmpdir(), "audit-")), "test.db");
  const db = new DatabaseSync(path);
  db.exec(SCHEMA + sql);
  db.close();
  return path;
}

test("clean order", () => {
  const out = run(makeDb(BASE + `INSERT INTO orders VALUES (1, 1, 'USD', '20.00', '0.00', '1.60', '7.99', '29.59',
    '2026-03-01T10:00:00Z');`));
  for (const [rule, ids] of Object.entries(out)) assert.deepEqual(ids, [], rule);
});

test("duplicate email", () => {
  const out = run(makeDb(BASE + `INSERT INTO customers VALUES (2, 'ANN@example.com');
    INSERT INTO orders VALUES (1, 1, 'USD', '20.00', '0.00', '1.60', '7.99', '29.59', '2026-03-01T10:00:00Z');`));
  assert.deepEqual(out["duplicate_customer_email"], [2]);
});

test("grand total", () => {
  const out = run(makeDb(BASE + `INSERT INTO orders VALUES (1, 1, 'USD', '20.00', '0.00', '1.60', '7.99', '30.00',
    '2026-03-01T10:00:00Z');`));
  assert.deepEqual(out["order_grand_total_mismatch"], [1]);
});

test("late return", () => {
  const out = run(makeDb(BASE + `INSERT INTO orders VALUES (1, 1, 'USD', '20.00', '0.00', '1.60', '7.99', '29.59',
    '2026-03-01T10:00:00Z');
    INSERT INTO returns VALUES (900, 1, 1, '2026-03-20T10:00:00Z');
    INSERT INTO returns VALUES (901, 1, 1, '2026-04-10T10:00:00Z');`));
  assert.deepEqual(out["return_outside_window"], [901]);
});

test("health", async () => {
  const server = app.listen(0);
  try {
    const { port } = server.address() as AddressInfo;
    const res = await fetch(`http://localhost:${port}/api/health`);
    assert.deepEqual(await res.json(), { status: "ok" });
  } finally {
    server.close();
  }
});

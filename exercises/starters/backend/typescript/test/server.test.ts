import { test, before, after } from "node:test";
import assert from "node:assert/strict";
import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import type { Server } from "node:http";
import type { AddressInfo } from "node:net";
import { DatabaseSync } from "node:sqlite";
import { createApp } from "../src/server.ts";

let dir: string;
let server: Server;
let baseUrl: string;

// A new database with every table of data/store.db and no rows. Each test adds only the rows it needs,
// naming the columns it sets; the others stay NULL.
function emptyStore(dbPath: string): DatabaseSync {
  const src = new DatabaseSync(fileURLToPath(new URL("../../data/store.db", import.meta.url)), { readOnly: true });
  const tables = src.prepare("SELECT sql FROM sqlite_master WHERE type = 'table'").all() as { sql: string }[];
  src.close();
  const db = new DatabaseSync(dbPath);
  for (const { sql } of tables) db.exec(sql);
  return db;
}

before(async () => {
  // The real tables with one order, so tests don't depend on the data in data/store.db.
  dir = mkdtempSync(join(tmpdir(), "service-test-"));
  const dbPath = join(dir, "store.db");
  const db = emptyStore(dbPath);
  db.exec(
    "INSERT INTO orders (order_id, status, currency, placed_at, grand_total) " +
      "VALUES (1, 'delivered', 'USD', '2025-11-01T00:00:00Z', '29.50')",
  );
  db.close();

  // Port 0 picks a free port.
  server = createApp(dbPath).listen(0);
  await new Promise((resolve) => server.once("listening", resolve));
  baseUrl = `http://localhost:${(server.address() as AddressInfo).port}`;
});

after(() => {
  server.close();
  rmSync(dir, { recursive: true, force: true });
});

test("health returns ok", async () => {
  const res = await fetch(`${baseUrl}/api/health`);
  assert.equal(res.status, 200);
  assert.deepEqual(await res.json(), { status: "ok" });
});

test("returns an order, with money as a string", async () => {
  const res = await fetch(`${baseUrl}/api/orders/1`);
  assert.equal(res.status, 200);
  assert.deepEqual(await res.json(), {
    order_id: 1,
    status: "delivered",
    currency: "USD",
    placed_at: "2025-11-01T00:00:00Z",
    grand_total: "29.50",
  });
});

test("unknown order is 404", async () => {
  const res = await fetch(`${baseUrl}/api/orders/999`);
  assert.equal(res.status, 404);
  assert.deepEqual(await res.json(), { error: "order not found" });
});

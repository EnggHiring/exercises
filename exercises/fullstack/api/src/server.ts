// Order Desk API: read-only JSON API over data/store.db. See API.md for the contract.
// Usage: node src/server.ts [--db ../data/store.db] [--findings ../data/api_findings.json] [--port 8080]
//        [--delay 1500] [--fail-rate 0.3]
import { createServer, type IncomingMessage, type Server, type ServerResponse } from "node:http";
import { DatabaseSync } from "node:sqlite";
import { argv } from "node:process";
import { dirname, join } from "node:path";
import { pathToFileURL } from "node:url";
import { RULES, loadFindings, type Finding } from "./rules.ts";

// findingsPath defaults to api_findings.json next to the database.
export type Options = { delayMs?: number; failRate?: number; findingsPath?: string };

function send(res: ServerResponse, status: number, body: unknown): void {
  res.writeHead(status, {
    "Content-Type": "application/json; charset=utf-8",
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Methods": "GET, POST, PATCH, DELETE, OPTIONS",
    "Access-Control-Allow-Headers": "Content-Type",
  });
  res.end(JSON.stringify(body));
}

function intParam(url: URL, name: string, dflt: number, min: number, max: number): number | null {
  const raw = url.searchParams.get(name);
  if (raw === null) return dflt;
  if (!/^\d+$/.test(raw)) return null;
  const n = Number(raw);
  return n < min || n > max ? null : n;
}

export function createApp(dbPath: string, opts: Options = {}): Server {
  const db = new DatabaseSync(dbPath, { readOnly: true });
  const findings = loadFindings(opts.findingsPath ?? join(dirname(dbPath), "api_findings.json"));
  const issuesByOrder = new Map<number, string[]>();
  const findingsByOrder = new Map<number, { rule: string; id: Finding["id"] }[]>();
  for (const [rule, list] of findings) {
    for (const f of list) {
      const issues = issuesByOrder.get(f.order_id) ?? [];
      if (!issues.includes(rule)) issues.push(rule);
      issuesByOrder.set(f.order_id, issues);
      findingsByOrder.set(f.order_id, [...(findingsByOrder.get(f.order_id) ?? []), { rule, id: f.id }]);
    }
  }
  const orderStmt = db.prepare(`SELECT o.*, c.email AS customer_email
    FROM orders o LEFT JOIN customers c ON c.customer_id = o.customer_id WHERE o.order_id = ?`);
  const linesStmt = db.prepare(`SELECT l.line_no, l.product_id, p.sku, p.title, l.quantity, l.unit_price, l.line_total
    FROM order_lines l LEFT JOIN products p ON p.product_id = l.product_id WHERE l.order_id = ? ORDER BY l.line_no`);
  const paymentsStmt = db.prepare(`SELECT payment_id, provider, amount, currency, status, created_at
    FROM payments WHERE order_id = ? ORDER BY payment_id`);
  const shipmentsStmt = db.prepare(`SELECT shipment_id, carrier, tracking_no, shipped_at, delivered_at
    FROM shipments WHERE order_id = ? ORDER BY shipment_id`);

  function route(req: IncomingMessage, res: ServerResponse): void {
    const url = new URL(req.url ?? "/", "http://localhost");
    if (req.method === "OPTIONS") return send(res, 204, null);
    if (req.method !== "GET") return send(res, 405, { error: "method not allowed" });

    if (url.pathname === "/findings") {
      const all: Record<string, unknown[]> = {};
      for (const [rule, list] of findings) all[rule] = list.map((f: Finding) => f.id);
      return send(res, 200, { findings: all });
    }
    if (url.pathname === "/api/rules") {
      return send(res, 200, RULES.map((r) => ({ id: r.id, description: r.description,
        count: findings.get(r.id)!.length })));
    }
    if (url.pathname === "/api/findings") {
      const rule = url.searchParams.get("rule");
      if (!rule || !findings.has(rule)) return send(res, 400, { error: "unknown or missing rule" });
      const offset = intParam(url, "offset", 0, 0, Number.MAX_SAFE_INTEGER);
      const limit = intParam(url, "limit", 50, 1, 200);
      if (offset === null || limit === null) return send(res, 400, { error: "offset must be >= 0, limit 1 to 200" });
      const list = findings.get(rule)!;
      return send(res, 200, { rule, total: list.length, offset, limit, items: list.slice(offset, offset + limit) });
    }
    const m = url.pathname.match(/^\/api\/orders\/(\d+)$/);
    if (m) {
      const id = Number(m[1]);
      const o = orderStmt.get(id) as any;
      if (!o) return send(res, 404, { error: "order not found" });
      return send(res, 200, {
        order_id: o.order_id, status: o.status, channel: o.channel, currency: o.currency, placed_at: o.placed_at,
        customer: { customer_id: o.customer_id, email: o.customer_email },
        totals: { subtotal: o.subtotal, discount_total: o.discount_total, tax_total: o.tax_total,
          shipping_total: o.shipping_total, grand_total: o.grand_total },
        lines: linesStmt.all(id),
        shipments: shipmentsStmt.all(id),
        payments: paymentsStmt.all(id),
        issues: issuesByOrder.get(id) ?? [],
        findings: findingsByOrder.get(id) ?? [],
      });
    }
    return send(res, 404, { error: "not found" });
  }

  return createServer((req, res) => {
    const chaos = (req.url ?? "").startsWith("/api/") && req.method !== "OPTIONS";
    const go = () => {
      if (chaos && opts.failRate && Math.random() < opts.failRate) {
        return send(res, 503, { error: "service unavailable (simulated)" });
      }
      try {
        route(req, res);
      } catch (e) {
        send(res, 500, { error: String(e) });
      }
    };
    if (chaos && opts.delayMs) setTimeout(go, opts.delayMs);
    else go();
  });
}

function main(): void {
  const opt = (name: string, dflt?: string) => {
    const i = argv.indexOf(name);
    return i >= 0 ? argv[i + 1] : dflt;
  };
  const port = Number(opt("--port", "8080"));
  const server = createApp(opt("--db", "../data/store.db")!, {
    findingsPath: opt("--findings"),
    delayMs: Number(opt("--delay", "0")),
    failRate: Number(opt("--fail-rate", "0")),
  });
  server.listen(port, () => console.log(`Order Desk API on http://localhost:${port}`));
}

if (argv[1] && import.meta.url === pathToFileURL(argv[1]).href) {
  main();
}

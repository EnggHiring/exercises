// HTTP routes over the store database (data/store.db).
import express from "express";
import type { Request, Response } from "express";
import { DatabaseSync } from "node:sqlite";

export function createApp(dbPath: string) {
  // Open the database read-only, once, and share it across requests.
  const db = new DatabaseSync(dbPath, { readOnly: true });

  const app = express();

  app.get("/api/health", (_req: Request, res: Response) => {
    res.json({ status: "ok" });
  });

  app.get("/api/orders/:orderId", (req: Request, res: Response) => {
    const id = req.params.orderId as string;
    if (!/^\d+$/.test(id)) {
      res.status(404).json({ error: "order not found" });
      return;
    }
    // Money columns are TEXT (e.g. "29.59") and are returned unchanged, as strings.
    const order = db
      .prepare(
        "SELECT order_id, status, currency, placed_at, grand_total FROM orders WHERE order_id = ?",
      )
      .get(Number(id));
    if (!order) {
      res.status(404).json({ error: "order not found" });
      return;
    }
    res.json(order);
  });

  return app;
}

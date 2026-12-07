// Order audit v1 service: GET /findings runs the audit on store.db and returns the results.
import express from "express";
import { pathToFileURL } from "node:url";
import { run } from "./audit.ts";

const DB_PATH = process.env.STORE_DB ?? "../data/store.db";

export const app = express();

app.get("/api/health", (_req, res) => {
  res.json({ status: "ok" });
});

app.get("/findings", (req, res) => {
  const since = typeof req.query.since === "string" ? req.query.since : undefined;
  res.json({ findings: run(DB_PATH, since) });
});

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const port = Number(process.env.PORT ?? 8080);
  app.listen(port, () => console.log(`order audit listening on http://localhost:${port}`));
}

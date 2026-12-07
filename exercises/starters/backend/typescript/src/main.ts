// Entry point: `npm start`.
import { createApp } from "./server.ts";

const dbPath = process.env.STORE_DB ?? "../data/store.db";
const port = Number(process.env.PORT ?? 8080);

createApp(dbPath).listen(port, () => {
  console.log(`Listening on http://localhost:${port} (database: ${dbPath})`);
});

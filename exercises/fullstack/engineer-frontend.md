# Order Desk

**Format:** a 90-minute live coding session, on your laptop. There's more here than fits in 90 minutes: we'll build it together, one step at a time, and stop wherever time runs out. Finishing isn't expected. **Stack:** React + TypeScript with Vite, on Node 24 (or 22.22 or later).

The store's finance team needs a simple tool to see which orders break the store's rules and to look into each one. The data-quality team already has an API that works out the problems: it's in `api/`, documented in `api/API.md`, and runs with nothing to install. A web app starter is in `web/`: it already talks to the API. Build the finance team's tool in `web/`.

There's no single right answer here. We're interested in how you approach it, the choices you make and why. Use AI tools the way you would at work.

## Where it's heading

- **A dashboard:** every rule with its number of findings. Choosing a rule shows its findings in a paged table (10 per page), each linking to its order.
- **An order page:** the order, its lines, payments and shipments, and which rules it breaks, so someone in finance can see what's wrong. Show money exactly as the API sends it.
- **Real-world behaviour:** the app stays usable with `npm run start:flaky` in `api/` (slow, failing calls): loading and error states, a way to retry, and no crashes. The address bar reflects what's on screen, so refresh and the back button work.
- **Tests** for the parts you think matter most.

Add any libraries you like.

## The steps

We'll give you these one at a time. Each one should work before the next.

1. Read this README, `api/API.md` and `data/README_DATA.md`, and tell us how you'd start.
2. Get it running: install the web app's dependencies (`npm install` in `web/`), start the API (`npm start` in `api/`) and the web app (`npm run dev` in `web/`), and show the home page saying the API is up.
3. The dashboard: list every rule with its number of findings, from `GET /api/rules`.
4. Choosing a rule shows its findings in a table, 10 per page with next and previous, each with its order id. Add a test for it.
5. The order page: each finding links to its order, which shows the order, its lines, payments and shipments, and which rules it breaks, with money exactly as the API sends it. The address bar reflects what's on screen (the rule and page on the dashboard, the order on the order page), so refresh and the back button work.
6. Switch to `npm run start:flaky`: loading and error states, a way to retry, and no crashes or out-of-date data when calls are slow or fail.

Near the end we'll ask you to load fresh data (`python3 exercise.py new-data <your folder> --seed <n>`, from your clone of the exercises repo), restart the API and check your app still works on it.

## At the end

We'll finish by talking through what's missing before finance could use this for real, roughly how long it would take, and the risks. Think about what you'd change if finance had 50 users and 5 million findings.

# Web app starter

React + TypeScript with Vite. The home page calls the API's health check, so you know both halves are talking. Build the app from `src/App.tsx`.

## Requirements

Node 24 (or 22.22 or later).

## Run

Start the API first (it listens on port 8080), then:

```bash
npm install
npm run dev
```

If `npm install` warns that an install script for `fsevents` was blocked, that's fine: nothing here needs it.

Open http://localhost:5173. Calls to `/api/...` are passed to the API on port 8080, so use relative URLs such as `fetch('/api/health')`. While the API is down, those calls get a `502` from the dev server rather than a network error, so check `res.ok`.

React Router (`react-router-dom`) is installed, if you want more than one page; nothing uses it yet.

## Test

```bash
npm test
```

Vitest with Testing Library; see `src/App.test.tsx`. Its tests check the starter's home page: change or replace them as you change it. `npm install` uses the versions in `package-lock.json`, so everyone gets the same ones. `npm run typecheck` checks the types, and `npm run build` makes a production build.

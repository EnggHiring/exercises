# Service starter

A running HTTP server with a health check and one example endpoint that reads `../data/store.db` (read-only). Add your endpoints alongside the example. The server listens on port 8080 (set `PORT` to change it) and reads the database path from `STORE_DB` (default `../data/store.db`), so run it from inside this folder.

Routes are registered in `handlers.go` (`main.go` opens the database and starts the server); the test is `handlers_test.go`.

## Requirements

Go 1.22 or newer.

## Run

```
go run .
```

## Test

```
go test ./...
```

The test's `emptyStore()` makes a new database with every table of `../data/store.db` and no rows, so each test adds just the rows it needs (name the columns you set; the rest stay `NULL`). Your tests don't depend on the data, and they keep working when you load fresh data. The other tests check the example endpoint: change or replace them as you change it.

## Try it

```
curl localhost:8080/api/health
curl localhost:8080/api/orders/100001
```

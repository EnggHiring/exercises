package main

import (
	"database/sql"
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"path/filepath"
	"reflect"
	"testing"
)

// emptyStore creates a database at path with every table of data/store.db
// and no rows. Each test adds only the rows it needs, naming the columns it
// sets; the others stay NULL.
func emptyStore(t *testing.T, path string) *sql.DB {
	t.Helper()
	src, err := sql.Open("sqlite", "file:../data/store.db?mode=ro")
	if err != nil {
		t.Fatal(err)
	}
	defer src.Close()
	rows, err := src.Query("SELECT sql FROM sqlite_master WHERE type = 'table'")
	if err != nil {
		t.Fatal(err)
	}
	var tables []string
	for rows.Next() {
		var s string
		if err := rows.Scan(&s); err != nil {
			t.Fatal(err)
		}
		tables = append(tables, s)
	}
	rows.Close()
	db, err := sql.Open("sqlite", path)
	if err != nil {
		t.Fatal(err)
	}
	for _, s := range tables {
		if _, err := db.Exec(s); err != nil {
			t.Fatal(err)
		}
	}
	return db
}

// newTestServer uses the real tables with one order, so tests don't depend on
// the data in data/store.db.
func newTestServer(t *testing.T) http.Handler {
	t.Helper()
	path := filepath.Join(t.TempDir(), "store.db")

	setup := emptyStore(t, path)
	_, err := setup.Exec(`INSERT INTO orders (order_id, status, currency, placed_at, grand_total)
		VALUES (1, 'delivered', 'USD', '2025-11-01T00:00:00Z', '29.50')`)
	if err != nil {
		t.Fatal(err)
	}
	setup.Close()

	db, err := openDB(path)
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { db.Close() })
	return newServer(db)
}

// get sends a GET request and decodes the JSON response.
func get(t *testing.T, h http.Handler, path string) (int, map[string]any) {
	t.Helper()
	rec := httptest.NewRecorder()
	h.ServeHTTP(rec, httptest.NewRequest("GET", path, nil))
	var body map[string]any
	if err := json.Unmarshal(rec.Body.Bytes(), &body); err != nil {
		t.Fatalf("invalid JSON %q: %v", rec.Body.String(), err)
	}
	return rec.Code, body
}

func TestHealth(t *testing.T) {
	code, body := get(t, newTestServer(t), "/api/health")
	if code != 200 || body["status"] != "ok" {
		t.Fatalf("got %d %v", code, body)
	}
}

func TestGetOrder(t *testing.T) {
	code, body := get(t, newTestServer(t), "/api/orders/1")
	want := map[string]any{
		"order_id":    float64(1), // JSON numbers decode as float64
		"status":      "delivered",
		"currency":    "USD",
		"placed_at":   "2025-11-01T00:00:00Z",
		"grand_total": "29.50", // money stays a string
	}
	if code != 200 || !reflect.DeepEqual(body, want) {
		t.Fatalf("got %d %v, want 200 %v", code, body, want)
	}
}

func TestGetOrderNotFound(t *testing.T) {
	code, body := get(t, newTestServer(t), "/api/orders/999")
	if code != 404 || body["error"] != "order not found" {
		t.Fatalf("got %d %v", code, body)
	}
}

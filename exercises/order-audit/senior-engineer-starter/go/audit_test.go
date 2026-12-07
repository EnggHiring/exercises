package main

import (
	"database/sql"
	"net/http"
	"net/http/httptest"
	"path/filepath"
	"strings"
	"testing"
)

const schema = `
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
`

const base = `
INSERT INTO customers VALUES (1, 'ann@example.com');
INSERT INTO products VALUES (10);
INSERT INTO order_lines VALUES (1, 1, 10, 2, '10.00', '20.00');
INSERT INTO payments VALUES (500, 1, 'USD');
INSERT INTO shipments VALUES (700, 1, '2026-03-02T09:00:00Z', '2026-03-02T17:00:00Z');
INSERT INTO shipment_lines VALUES (700, 1, 1);
`

func makeDB(t *testing.T, extra string) string {
	path := filepath.Join(t.TempDir(), "test.db")
	db, err := sql.Open("sqlite", path)
	if err != nil {
		t.Fatal(err)
	}
	if _, err := db.Exec(schema + base + extra); err != nil {
		t.Fatal(err)
	}
	db.Close()
	return path
}

func ids(t *testing.T, path, rule string) int {
	out, err := Run(path, "")
	if err != nil {
		t.Fatal(err)
	}
	return len(out[rule])
}

func TestCleanOrder(t *testing.T) {
	path := makeDB(t, `INSERT INTO orders VALUES (1, 1, 'USD', '20.00', '0.00', '1.60', '7.99', '29.59', '2026-03-01T10:00:00Z');`)
	out, err := Run(path, "")
	if err != nil {
		t.Fatal(err)
	}
	for rule, found := range out {
		if len(found) != 0 {
			t.Errorf("%s: %v", rule, found)
		}
	}
}

func TestDuplicateEmail(t *testing.T) {
	path := makeDB(t, `INSERT INTO customers VALUES (2, 'ANN@example.com');
		INSERT INTO orders VALUES (1, 1, 'USD', '20.00', '0.00', '1.60', '7.99', '29.59', '2026-03-01T10:00:00Z');`)
	if n := ids(t, path, "duplicate_customer_email"); n != 1 {
		t.Errorf("got %d", n)
	}
}

func TestGrandTotal(t *testing.T) {
	path := makeDB(t, `INSERT INTO orders VALUES (1, 1, 'USD', '20.00', '0.00', '1.60', '7.99', '30.00', '2026-03-01T10:00:00Z');`)
	if n := ids(t, path, "order_grand_total_mismatch"); n != 1 {
		t.Errorf("got %d", n)
	}
}

func TestLateReturn(t *testing.T) {
	path := makeDB(t, `INSERT INTO orders VALUES (1, 1, 'USD', '20.00', '0.00', '1.60', '7.99', '29.59', '2026-03-01T10:00:00Z');
		INSERT INTO returns VALUES (900, 1, 1, '2026-03-20T10:00:00Z');
		INSERT INTO returns VALUES (901, 1, 1, '2026-04-10T10:00:00Z');`)
	if n := ids(t, path, "return_outside_window"); n != 1 {
		t.Errorf("got %d", n)
	}
}

func TestHealth(t *testing.T) {
	rec := httptest.NewRecorder()
	newMux("").ServeHTTP(rec, httptest.NewRequest(http.MethodGet, "/api/health", nil))
	if rec.Code != http.StatusOK || strings.TrimSpace(rec.Body.String()) != `{"status":"ok"}` {
		t.Errorf("got %d %s", rec.Code, rec.Body.String())
	}
}

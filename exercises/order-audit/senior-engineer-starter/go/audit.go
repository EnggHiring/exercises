// Order audit v1: checks store.db against the finance rules. main.go serves the results at GET /findings.
package main

import (
	"database/sql"
	"math"
	"strconv"
	"strings"
	"time"

	_ "modernc.org/sqlite"
)

type Findings map[string][]any

// "12.34" -> 1234
func cents(s string) int64 {
	neg := strings.HasPrefix(s, "-")
	s = strings.TrimPrefix(s, "-")
	whole, frac, _ := strings.Cut(s, ".")
	w, _ := strconv.ParseInt(whole, 10, 64)
	f, _ := strconv.ParseInt((frac + "00")[:2], 10, 64)
	v := w*100 + f
	if neg {
		return -v
	}
	return v
}

func floatCents(s string) int64 {
	f, _ := strconv.ParseFloat(s, 64)
	return int64(math.Round(f * 100))
}

func Run(dbPath string, since string) (Findings, error) {
	db, err := sql.Open("sqlite", "file:"+dbPath+"?mode=ro")
	if err != nil {
		return nil, err
	}
	defer db.Close()
	out := Findings{}

	// duplicate emails
	rows, err := db.Query("SELECT customer_id, email FROM customers ORDER BY customer_id")
	if err != nil {
		return nil, err
	}
	seen := map[string]int64{}
	dups := []any{}
	for rows.Next() {
		var id int64
		var email sql.NullString
		if err := rows.Scan(&id, &email); err != nil || !email.Valid {
			continue
		}
		k := strings.ToLower(strings.TrimSpace(email.String))
		if _, ok := seen[k]; ok {
			dups = append(dups, id)
		} else {
			seen[k] = id
		}
	}
	rows.Close()
	out["duplicate_customer_email"] = dups

	// lines pointing at products that don't exist
	res := []any{}
	rows, _ = db.Query("SELECT l.order_id, l.line_no FROM order_lines l " +
		"LEFT JOIN products p ON p.product_id = l.product_id WHERE p.product_id IS NULL")
	for rows.Next() {
		var o, l int64
		rows.Scan(&o, &l)
		res = append(res, []int64{o, l})
	}
	rows.Close()
	out["order_line_orphan_product"] = res

	// quantity must be at least 1
	res = []any{}
	rows, _ = db.Query("SELECT order_id, line_no FROM order_lines WHERE quantity <= 0")
	for rows.Next() {
		var o, l int64
		rows.Scan(&o, &l)
		res = append(res, []int64{o, l})
	}
	rows.Close()
	out["order_line_nonpositive_quantity"] = res

	// line_total = quantity x unit_price, and subtotal = sum of line totals
	res = []any{}
	totals := map[int64]int64{}
	rows, _ = db.Query("SELECT order_id, line_no, quantity, unit_price, line_total FROM order_lines")
	for rows.Next() {
		var o, l, q int64
		var up, lt string
		rows.Scan(&o, &l, &q, &up, &lt)
		if cents(up)*q != cents(lt) {
			res = append(res, []int64{o, l})
		}
		totals[o] += cents(lt)
	}
	rows.Close()
	out["order_line_total_mismatch"] = res

	where := ""
	if since != "" {
		where = " WHERE o.placed_at >= '" + since + "'"
	}

	res = []any{}
	rows, _ = db.Query("SELECT o.order_id, o.subtotal FROM orders o" + where)
	for rows.Next() {
		var o int64
		var sub string
		rows.Scan(&o, &sub)
		if cents(sub) != totals[o] {
			res = append(res, o)
		}
	}
	rows.Close()
	out["order_subtotal_mismatch"] = res

	// grand_total = subtotal - discount_total + tax_total + shipping_total
	res = []any{}
	rows, _ = db.Query("SELECT o.order_id, o.subtotal, o.discount_total, o.tax_total, o.shipping_total, o.grand_total FROM orders o" + where)
	for rows.Next() {
		var o int64
		var sub, disc, tax, ship, gt string
		rows.Scan(&o, &sub, &disc, &tax, &ship, &gt)
		if floatCents(gt) != floatCents(sub)-floatCents(disc)+floatCents(tax)+floatCents(ship) {
			res = append(res, o)
		}
	}
	rows.Close()
	out["order_grand_total_mismatch"] = res

	// a return must be requested within 30 days of its parcel
	res = []any{}
	rows, _ = db.Query("SELECT r.return_id, r.requested_at, s.shipped_at FROM returns r " +
		"JOIN shipment_lines sl ON sl.order_id = r.order_id AND sl.line_no = r.line_no " +
		"JOIN shipments s ON s.shipment_id = sl.shipment_id WHERE s.delivered_at IS NOT NULL")
	for rows.Next() {
		var id int64
		var requested, shipped string
		rows.Scan(&id, &requested, &shipped)
		r, _ := time.Parse(time.RFC3339, requested)
		sh, _ := time.Parse(time.RFC3339, shipped)
		if r.After(sh.Add(30 * 24 * time.Hour)) {
			res = append(res, id)
		}
	}
	rows.Close()
	out["return_outside_window"] = res

	// payments use the order's currency
	res = []any{}
	rows, _ = db.Query("SELECT p.payment_id FROM payments p JOIN orders o ON o.order_id = p.order_id " +
		"WHERE p.currency != o.currency")
	for rows.Next() {
		var p int64
		rows.Scan(&p)
		res = append(res, p)
	}
	rows.Close()
	out["payment_currency_mismatch"] = res

	return out, nil
}

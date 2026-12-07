"""Order audit v1: checks store.db against the finance rules. app.py serves the results at GET /findings."""
import sqlite3
from datetime import datetime, timedelta
from decimal import Decimal


def parse_ts(s):
    return datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ")


def run(db_path, since=None):
    con = sqlite3.connect(db_path)
    out = {}

    # duplicate emails
    seen = {}
    dups = []
    for cid, email in con.execute("SELECT customer_id, email FROM customers ORDER BY customer_id"):
        try:
            k = email.strip().lower()
        except Exception:
            continue
        if k in seen:
            dups.append(cid)
        else:
            seen[k] = cid
    out["duplicate_customer_email"] = dups

    # lines pointing at products that don't exist
    rows = con.execute("SELECT l.order_id, l.line_no FROM order_lines l "
                       "LEFT JOIN products p ON p.product_id = l.product_id WHERE p.product_id IS NULL")
    out["order_line_orphan_product"] = [[r[0], r[1]] for r in rows]

    # quantity must be at least 1
    rows = con.execute("SELECT order_id, line_no FROM order_lines WHERE quantity <= 0")
    out["order_line_nonpositive_quantity"] = [[r[0], r[1]] for r in rows]

    # line_total = quantity x unit_price
    res = []
    for oid, ln, q, up, lt in con.execute("SELECT order_id, line_no, quantity, unit_price, line_total FROM order_lines"):
        if Decimal(up) * q != Decimal(lt):
            res.append([oid, ln])
    out["order_line_total_mismatch"] = res

    where = ""
    if since:
        where = " WHERE o.placed_at >= '" + since + "'"

    # subtotal = sum of line totals
    totals = {}
    for oid, lt in con.execute("SELECT order_id, line_total FROM order_lines"):
        totals[oid] = totals.get(oid, Decimal("0")) + Decimal(lt)
    res = []
    for oid, sub in con.execute("SELECT o.order_id, o.subtotal FROM orders o" + where):
        if Decimal(sub) != totals.get(oid, Decimal("0")):
            res.append(oid)
    out["order_subtotal_mismatch"] = res

    # grand_total = subtotal - discount_total + tax_total + shipping_total
    res = []
    for oid, sub, disc, tax, ship, gt in con.execute(
            "SELECT o.order_id, o.subtotal, o.discount_total, o.tax_total, o.shipping_total, o.grand_total FROM orders o" + where):
        expected = round(float(sub) * 100) - round(float(disc) * 100) + round(float(tax) * 100) + round(float(ship) * 100)
        if round(float(gt) * 100) != expected:
            res.append(oid)
    out["order_grand_total_mismatch"] = res

    # a return must be requested within 30 days of its parcel
    res = []
    for rid, requested, shipped in con.execute(
            "SELECT r.return_id, r.requested_at, s.shipped_at FROM returns r "
            "JOIN shipment_lines sl ON sl.order_id = r.order_id AND sl.line_no = r.line_no "
            "JOIN shipments s ON s.shipment_id = sl.shipment_id WHERE s.delivered_at IS NOT NULL"):
        if parse_ts(requested) > parse_ts(shipped) + timedelta(days=30):
            res.append(rid)
    out["return_outside_window"] = res

    # payments use the order's currency
    rows = con.execute("SELECT p.payment_id FROM payments p JOIN orders o ON o.order_id = p.order_id "
                       "WHERE p.currency != o.currency")
    out["payment_currency_mismatch"] = [r[0] for r in rows]

    con.close()
    return out


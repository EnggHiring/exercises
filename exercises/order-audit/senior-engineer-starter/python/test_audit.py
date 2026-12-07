import os
import sqlite3
import tempfile
import unittest

from fastapi.testclient import TestClient

from app import app
from audit import run

SCHEMA = """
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
"""


def make_db(sql):
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    con = sqlite3.connect(path)
    con.executescript(SCHEMA + sql)
    con.commit()
    con.close()
    return path


BASE = """
INSERT INTO customers VALUES (1, 'ann@example.com');
INSERT INTO products VALUES (10);
INSERT INTO order_lines VALUES (1, 1, 10, 2, '10.00', '20.00');
INSERT INTO payments VALUES (500, 1, 'USD');
INSERT INTO shipments VALUES (700, 1, '2026-03-02T09:00:00Z', '2026-03-02T17:00:00Z');
INSERT INTO shipment_lines VALUES (700, 1, 1);
"""


class AuditTest(unittest.TestCase):
    def test_clean_order(self):
        db = make_db(BASE + "INSERT INTO orders VALUES (1, 1, 'USD', '20.00', '0.00', '1.60', '7.99', '29.59', "
                            "'2026-03-01T10:00:00Z');")
        out = run(db)
        for rule, ids in out.items():
            self.assertEqual(ids, [], rule)

    def test_duplicate_email(self):
        db = make_db(BASE + "INSERT INTO customers VALUES (2, 'ANN@example.com');"
                            "INSERT INTO orders VALUES (1, 1, 'USD', '20.00', '0.00', '1.60', '7.99', '29.59', "
                            "'2026-03-01T10:00:00Z');")
        self.assertEqual(run(db)["duplicate_customer_email"], [2])

    def test_grand_total(self):
        db = make_db(BASE + "INSERT INTO orders VALUES (1, 1, 'USD', '20.00', '0.00', '1.60', '7.99', '30.00', "
                            "'2026-03-01T10:00:00Z');")
        self.assertEqual(run(db)["order_grand_total_mismatch"], [1])

    def test_late_return(self):
        db = make_db(BASE + "INSERT INTO orders VALUES (1, 1, 'USD', '20.00', '0.00', '1.60', '7.99', '29.59', "
                            "'2026-03-01T10:00:00Z');"
                            "INSERT INTO returns VALUES (900, 1, 1, '2026-03-20T10:00:00Z');"
                            "INSERT INTO returns VALUES (901, 1, 1, '2026-04-10T10:00:00Z');")
        self.assertEqual(run(db)["return_outside_window"], [901])

    def test_health(self):
        res = TestClient(app).get("/api/health")
        self.assertEqual(res.json(), {"status": "ok"})


if __name__ == "__main__":
    unittest.main()

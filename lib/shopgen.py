#!/usr/bin/env python3
"""
shopgen — seeded synthetic online-store dataset with planted data-quality defects.

  python3 shopgen.py --seed 42 --level all --out ./out
  python3 shopgen.py --seed 42 --level engineer --out ./out --scale 0.2
  python3 shopgen.py --seed 42 --level all --out ./out --with-postgres   # optional extras

Candidates get a single SQLite file (public/store.db), so they need nothing installed.
Each grade (intern to senior engineer) gets two folders:
  <out>/<grade>-seed<seed>/public/   -> copy into the candidate's repo
  <out>/<grade>-seed<seed>/private/  -> answer key; never share

Standard library only. Python 3.10+.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import random
import shutil
import unicodedata
import uuid
from datetime import date, datetime, timedelta, timezone
from decimal import ROUND_DOWN, ROUND_HALF_UP, Decimal
from pathlib import Path
from zoneinfo import ZoneInfo

from readme_data import STATUS_BY_EVENT, candidate_readme, data_rule_ids, event_rule_ids

# ---------------------------------------------------------------- constants
UTC = timezone.utc
CENT = Decimal("0.01")
WINDOW_START = datetime(2025, 11, 1, tzinfo=UTC)
WINDOW_END = datetime(2026, 11, 1, tzinfo=UTC)          # exclusive
LAST_ORDER_AT = WINDOW_END - timedelta(hours=1)
EVENTS_FROM = datetime(2026, 10, 18, tzinfo=UTC)
PRICE_EPOCH = datetime(2025, 1, 1, tzinfo=UTC)
FREE_SHIPPING_THRESHOLD = Decimal("75.00")
SHIPPING_FEE = Decimal("7.99")
RETURN_WINDOW = timedelta(days=30)
MARKETPLACE_TZ = "America/New_York"
CURRENCY = "USD"


def half_up(x: Decimal) -> Decimal:
    return x.quantize(CENT, ROUND_HALF_UP)


# ---------------------------------------------------------------- schema
SCHEMA: dict[str, list[tuple[str, str]]] = {
    "customers": [("customer_id", "bigint"), ("email", "text"), ("full_name", "text"), ("phone", "text"),
                  ("status", "text"), ("created_at", "timestamptz")],
    "addresses": [("address_id", "bigint"), ("customer_id", "bigint"), ("type", "text"), ("line1", "text"),
                  ("city", "text"), ("region", "text"), ("postal_code", "text"), ("country", "text"),
                  ("is_default", "boolean")],
    "categories": [("category_id", "int"), ("parent_id", "int"), ("name", "text")],
    "products": [("product_id", "bigint"), ("sku", "text"), ("title", "text"),
                 ("brand", "text"), ("status", "text"), ("created_at", "timestamptz")],
    "product_prices": [("product_id", "bigint"), ("price", "numeric(12,2)"), ("currency", "text"),
                       ("valid_from", "timestamptz"), ("valid_to", "timestamptz")],
    "warehouses": [("warehouse_id", "int"), ("name", "text"), ("region", "text")],
    "inventory": [("product_id", "bigint"), ("warehouse_id", "int"), ("on_hand", "int"), ("reserved", "int"),
                  ("updated_at", "timestamptz")],
    "tax_rates": [("region", "text"), ("rate", "numeric(6,4)"), ("valid_from", "timestamptz")],
    "discount_codes": [("code", "text"), ("type", "text"), ("value", "numeric(12,2)"),
                       ("valid_from", "timestamptz"), ("valid_to", "timestamptz"), ("stackable", "boolean"),
                       ("min_order_amount", "numeric(12,2)")],
    "carts": [("cart_id", "bigint"), ("customer_id", "bigint"), ("status", "text"), ("created_at", "timestamptz"),
              ("updated_at", "timestamptz")],
    "cart_items": [("cart_id", "bigint"), ("product_id", "bigint"), ("quantity", "int"),
                   ("unit_price_at_add", "numeric(12,2)"), ("added_at", "timestamptz")],
    "orders": [("order_id", "bigint"), ("customer_id", "bigint"), ("channel", "text"),
               ("status", "text"), ("currency", "text"), ("subtotal", "numeric(12,2)"),
               ("discount_total", "numeric(12,2)"), ("tax_total", "numeric(12,2)"),
               ("shipping_total", "numeric(12,2)"), ("grand_total", "numeric(12,2)"),
               ("placed_at", "timestamptz")],
    "order_lines": [("order_id", "bigint"), ("line_no", "int"), ("product_id", "bigint"), ("quantity", "int"),
                    ("unit_price", "numeric(12,2)"), ("line_total", "numeric(12,2)")],
    "order_discounts": [("order_id", "bigint"), ("code", "text"), ("amount", "numeric(12,2)")],
    "payments": [("payment_id", "bigint"), ("order_id", "bigint"), ("provider", "text"),
                 ("provider_txn_id", "text"), ("amount", "numeric(12,2)"), ("currency", "text"),
                 ("status", "text"), ("created_at", "timestamptz")],
    "refunds": [("refund_id", "bigint"), ("payment_id", "bigint"), ("order_id", "bigint"),
                ("amount", "numeric(12,2)"), ("reason", "text"), ("provider_txn_id", "text"),
                ("created_at", "timestamptz")],
    "shipments": [("shipment_id", "bigint"), ("order_id", "bigint"), ("carrier", "text"), ("tracking_no", "text"),
                  ("shipped_at", "timestamptz"), ("delivered_at", "timestamptz")],
    "shipment_lines": [("shipment_id", "bigint"), ("order_id", "bigint"), ("line_no", "int"), ("quantity", "int")],
    "returns": [("return_id", "bigint"), ("order_id", "bigint"), ("line_no", "int"), ("quantity", "int"),
                ("reason", "text"), ("requested_at", "timestamptz"), ("received_at", "timestamptz")],
    "order_events": [("seq", "bigint"), ("received_at", "timestamptz"), ("raw", "text")],
}
PRIMARY_KEYS = {
    "customers": "customer_id", "addresses": "address_id", "categories": "category_id", "products": "product_id",
    "product_prices": "product_id, valid_from", "warehouses": "warehouse_id", "inventory": "product_id, warehouse_id",
    "tax_rates": "region, valid_from", "discount_codes": "code", "carts": "cart_id", "cart_items": "cart_id, product_id",
    "orders": "order_id", "order_lines": "order_id, line_no", "order_discounts": "order_id, code",
    "payments": "payment_id", "refunds": "refund_id", "shipments": "shipment_id",
    "shipment_lines": "shipment_id, line_no", "returns": "return_id", "order_events": "seq",
}

LEVELS = ["intern", "fresh-graduate", "engineer", "senior-engineer"]
RANK = {lvl: i for i, lvl in enumerate(LEVELS)}
# One small store for every grade: seniority comes from what candidates build, not from a bigger domain.
# (The generator still builds tax, discounts, prices, carts and refunds internally, to keep the data realistic,
# but candidates only see these tables.)
STORE_TABLES = ["customers", "products", "orders", "order_lines", "payments", "warehouses", "inventory",
                "shipments", "shipment_lines", "returns"]
LEVEL_TABLES = {lvl: STORE_TABLES for lvl in LEVELS}
EXPORT_LEVELS: set[str] = set()  # channel exports are no longer part of the exercises

# check id -> (first level it appears at, base count, what the ids in the answer key are)
CHECKS: dict[str, tuple[str, int, str]] = {
    "duplicate_customer_email": ("intern", 23, "customer_id of each later account whose normalized email matches an earlier one"),
    "order_line_orphan_product": ("intern", 9, "[order_id, line_no] whose product_id is not in products"),
    "order_line_nonpositive_quantity": ("intern", 6, "[order_id, line_no] with quantity <= 0"),
    "order_subtotal_mismatch": ("intern", 10, "order_id where subtotal != sum(line_total)"),
    "order_grand_total_mismatch": ("intern", 19, "order_id where grand_total != subtotal - discount_total + tax_total + shipping_total"),
    "order_line_price_mismatch": ("fresh-graduate", 34, "[order_id, line_no] whose unit_price != price in effect at placed_at"),
    "order_line_discontinued_product": ("fresh-graduate", 11, "[order_id, line_no] ordered at/after the product's discontinued_at"),
    "discount_code_not_valid": ("fresh-graduate", 15, "order_id using a code outside its valid_from/valid_to window"),
    "discount_multiple_nonstackable": ("fresh-graduate", 7, "order_id with more than one non-stackable code"),
    "inventory_negative_available": ("intern", 5, "[product_id, warehouse_id] where on_hand - reserved < 0"),
    "order_tax_mismatch": ("fresh-graduate", 12, "order_id whose tax_total != round_half_up(rate x (subtotal - discount_total)); all are 1-cent rounding errors"),
    "payment_captured_exceeds_total": ("intern", 4, "payment_id of captured payments larger than the order's grand_total"),
    "payment_currency_mismatch": ("intern", 8, "payment_id whose currency differs from the order's currency"),
    "refund_exceeds_captured": ("engineer", 6, "order_id whose total refunds exceed the captured amount"),
    "refund_duplicate": ("engineer", 3, "refund_id of later rows repeating an earlier refund's provider_txn_id"),
    "shipment_before_payment": ("intern", 13, "shipment_id shipped before the order's payment was captured"),
    "delivery_before_shipment": ("intern", 5, "shipment_id with delivered_at < shipped_at"),
    "return_outside_window": ("intern", 17, "return_id requested more than 30 days after delivery"),
    "event_duplicate": ("intern", 120, "event_id delivered more than once (each listed once)"),
    "event_out_of_order": ("intern", 45, "order_id with an event received after a later-occurring event of the same order"),
    "event_malformed": ("intern", 3, "seq of lines that are not valid JSON, miss a required field, or have an unknown event_type"),
}

EVENT_TYPES = ["OrderPlaced", "PaymentFailed", "PaymentCaptured", "OrderCancelled", "OrderShipped",
               "OrderDelivered", "ReturnRequested", "RefundIssued"]

# ---------------------------------------------------------------- reference data
FIRST = ["James", "Mary", "Wei", "Aisha", "Carlos", "Sofia", "Liam", "Olivia", "Noah", "Emma", "Mateo",
         "Isabella", "Arjun", "Priya", "Kenji", "Yuki", "Omar", "Fatima", "Lucas", "Chloé", "José", "Zoë",
         "Søren", "Łukasz", "Björn", "Siobhán", "Aoife", "Mohammed", "Ana-María", "Hiroshi", "Amara", "Kwame",
         "Ingrid", "Diego", "Elena", "Raj", "Mei", "Tomás", "Hana", "Grace", "Daniel", "Leila", "Samuel", "Ava",
         "Ethan", "Zara", "Benjamin", "Nadia", "Felix", "Ivy", "Oscar", "Ruby", "Hugo", "Maya", "Leo", "Nora",
         "Elijah", "Sara", "Ibrahim", "Thanh"]
LAST = ["Smith", "Johnson", "Chen", "Khan", "Garcia", "Rossi", "Müller", "O'Brien", "Nakamura", "Patel", "Kim",
        "Nguyen", "Okafor", "Silva", "Andersson", "Kowalski", "Dubois", "Haddad", "Ivanova", "Martínez",
        "Hernández", "Brown", "Wilson", "Taylor", "Anderson", "Thomas", "Moore", "Lee", "Walker", "Hall",
        "Young", "King", "Wright", "López", "Hill", "Scott", "Green", "Adams", "Baker", "Nelson", "Carter",
        "Mitchell", "Pérez", "Roberts", "Turner", "Phillips", "Campbell", "Parker", "Evans", "Edwards",
        "Collins", "Stewart", "Sánchez", "Morris", "Rogers", "Reed", "Cook", "Morgan", "Bell", "Murphy"]
CJK_NAMES = ["李伟", "王芳", "张敏", "佐藤 健", "김민준", "陳美玲"]

TAX_BASE = [("TX", "0.0825"), ("CA", "0.0725"), ("NY", "0.0800"), ("WA", "0.0650"), ("FL", "0.0600"),
            ("IL", "0.0625"), ("OR", "0.0000"), ("CO", "0.0290"), ("GA", "0.0400"), ("MA", "0.0625")]
TAX_CHANGES = [("GA", "0.0450", datetime(2026, 1, 1, tzinfo=UTC)), ("CO", "0.0310", datetime(2026, 7, 1, tzinfo=UTC))]
CITIES = {"TX": ["Dallas", "Austin", "Houston", "Plano"], "CA": ["San Jose", "Fresno", "Oakland"],
          "NY": ["Buffalo", "Albany", "Rochester"], "WA": ["Seattle", "Spokane", "Tacoma"],
          "FL": ["Tampa", "Orlando", "Miami"], "IL": ["Chicago", "Naperville", "Peoria"],
          "OR": ["Portland", "Eugene", "Salem"], "CO": ["Denver", "Boulder", "Aurora"],
          "GA": ["Atlanta", "Savannah", "Athens"], "MA": ["Boston", "Worcester", "Lowell"]}
STREETS = ["Maple St", "Oak Ave", "Cedar Ln", "Pine Rd", "Elm St", "Lakeview Dr", "Sunset Blvd", "Hillcrest Way",
           "River Rd", "Park Pl"]

CATEGORY_TREE = {
    "Home & Kitchen": {"Mugs & Drinkware": ["Coffee Mug", "Travel Tumbler", "Glass Carafe"],
                       "Cookware": ["Skillet", "Saucepan", "Dutch Oven"],
                       "Storage": ["Food Container Set", "Pantry Jar", "Drawer Organizer"],
                       "Bedding": ["Duvet Cover", "Pillowcase Set", "Throw Blanket"]},
    "Electronics": {"Headphones": ["Wireless Earbuds", "Over-Ear Headphones", "Sport Earphones"],
                    "Chargers & Cables": ["USB-C Cable", "Wall Charger", "Portable Battery"],
                    "Smart Home": ["Smart Plug", "Motion Sensor", "Smart Bulb"],
                    "Speakers": ["Bluetooth Speaker", "Soundbar", "Shower Speaker"]},
    "Apparel": {"T-Shirts": ["Crew Tee", "V-Neck Tee", "Pocket Tee"],
                "Jackets": ["Rain Jacket", "Puffer Jacket", "Fleece Jacket"],
                "Shoes": ["Running Shoe", "Canvas Sneaker", "Trail Shoe"],
                "Accessories": ["Beanie", "Wool Scarf", "Leather Belt"]},
    "Books": {"Fiction": ["Mystery Novel", "Sci-Fi Novel", "Short Story Collection"],
              "Non-Fiction": ["History Book", "Science Book", "Biography"],
              "Children's Books": ["Picture Book", "Activity Book", "Bedtime Stories"],
              "Cookbooks": ["Baking Cookbook", "Weeknight Cookbook", "Vegetarian Cookbook"]},
    "Toys & Games": {"Board Games": ["Strategy Game", "Party Game", "Family Game"],
                     "Puzzles": ["1000-Piece Puzzle", "Wooden Puzzle", "3D Puzzle"],
                     "Building Sets": ["Building Block Set", "Marble Run", "Robot Kit"],
                     "Outdoor Toys": ["Kite", "Water Blaster", "Frisbee"]},
    "Sports & Outdoors": {"Yoga & Fitness": ["Yoga Mat", "Resistance Bands", "Foam Roller"],
                          "Camping": ["Tent", "Sleeping Bag", "Camp Lantern"],
                          "Cycling": ["Bike Light", "Bike Lock", "Cycling Gloves"],
                          "Water Bottles": ["Insulated Bottle", "Squeeze Bottle", "Filter Bottle"]},
    "Beauty": {"Skincare": ["Face Moisturizer", "Sunscreen SPF 30", "Cleanser"],
               "Hair Care": ["Shampoo", "Conditioner", "Hair Oil"],
               "Fragrance": ["Eau de Parfum", "Body Mist", "Solid Perfume"],
               "Bath": ["Bath Bomb Set", "Body Wash", "Bath Salts"]},
    "Office": {"Notebooks": ["Dotted Notebook", "Spiral Notebook", "Planner"],
               "Pens & Markers": ["Gel Pen Set", "Highlighter Set", "Fountain Pen"],
               "Desk Organizers": ["Desk Tray", "Monitor Stand", "Pen Cup"],
               "Backpacks": ["Laptop Backpack", "Daypack", "Messenger Bag"]},
}
PRICE_RANGE = {"Home & Kitchen": (8, 120), "Electronics": (12, 350), "Apparel": (10, 180), "Books": (6, 40),
               "Toys & Games": (8, 90), "Sports & Outdoors": (8, 250), "Beauty": (5, 80), "Office": (2, 90)}
BRANDS = ["Alder & Finch", "Brightpath", "Copperline", "Duneway", "Everfield", "Foxglove Co.", "Granite Peak",
          "Harbor Lane", "Ironbark", "Juniper Row", "Kestrel", "Lumen Works", "Maplewood", "Oakhaven", "Quillmark"]
ADJECTIVES = ["Classic", "Everyday", "Premium", "Compact", "Eco", "Deluxe", "Essential", "Ultra", "Vintage",
              "Modern", "Pro", "Lightweight"]
COLORS = ["Black", "White", "Navy", "Sage", "Coral", "Charcoal", "Sand", "Teal", "Plum", "Mustard"]
EMOJI = ["☀️", "🎉", "🌿", "⚡", "🔥", "✨"]
CARRIERS = [("Parcelline", "PL"), ("SwiftShip", "SS"), ("Ground Express", "GX")]
PROVIDERS = [("PayFlow", "pf"), ("CardVault", "cv"), ("WalletPay", "wp")]
RETURN_REASONS = ["damaged", "wrong size", "not as described", "changed mind", "arrived late"]


# ---------------------------------------------------------------- helpers
def ts_str(t: datetime | None) -> str:
    if t is None:
        return ""
    return t.astimezone(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


def ascii_fold(s: str) -> str:
    folded = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return "".join(ch for ch in folded if ch.isalnum())


def pick(rng: random.Random, items, n: int, what: str):
    items = list(items)
    if len(items) < n:
        raise SystemExit(f"Not enough candidates to plant '{what}': need {n}, found {len(items)}. Increase --scale.")
    return rng.sample(items, n)


def rand_between(rng: random.Random, a: datetime, b: datetime) -> datetime:
    """Random instant in [a, b], truncated to whole seconds so boundaries survive CSV round-trips."""
    t = a + timedelta(seconds=rng.uniform(0, (b - a).total_seconds()))
    t = t.replace(microsecond=0)
    return max(t, a.replace(microsecond=0))


class World:
    """Holds every generated entity plus the planted-defect answer key."""

    def __init__(self, seed: int, scale: float, fixed_counts: bool):
        self.seed, self.scale = seed, scale
        self.rng = random.Random(seed)
        count_rng = random.Random(f"counts-{seed}")
        self.counts = {}
        for check_id, (_, base, _) in CHECKS.items():
            self.counts[check_id] = base if fixed_counts else max(2, round(base * count_rng.uniform(0.7, 1.3)))
        self.planted: dict[str, list] = {k: [] for k in CHECKS}
        self.touched_orders: set[int] = set()
        self.extra: dict = {}

    # ------------------------------------------------------------ reference tables
    def build_reference(self):
        rng = self.rng
        self.categories, self.leaf_categories = [], []
        cid = 1
        for top, subs in CATEGORY_TREE.items():
            top_id = cid
            self.categories.append({"category_id": top_id, "parent_id": None, "name": top})
            cid += 1
            for sub, nouns in subs.items():
                self.categories.append({"category_id": cid, "parent_id": top_id, "name": sub})
                self.leaf_categories.append((cid, top, sub, nouns))
                cid += 1
        self.warehouses = [{"warehouse_id": 1, "name": "Dallas DC", "region": "TX"},
                           {"warehouse_id": 2, "name": "Reno DC", "region": "NV"},
                           {"warehouse_id": 3, "name": "Columbus DC", "region": "OH"}]
        self.tax_rates = [{"region": r, "rate": Decimal(v), "valid_from": PRICE_EPOCH} for r, v in TAX_BASE]
        self.tax_rates += [{"region": r, "rate": Decimal(v), "valid_from": t} for r, v, t in TAX_CHANGES]
        self.regions = [r for r, _ in TAX_BASE]
        # discount codes
        codes = [
            {"code": "WELCOME10", "type": "percent", "value": Decimal("10.00"), "valid_from": PRICE_EPOCH,
             "valid_to": None, "stackable": False, "min_order_amount": Decimal("0.00")},
            {"code": "FREESHIP", "type": "free_shipping", "value": Decimal("0.00"), "valid_from": PRICE_EPOCH,
             "valid_to": None, "stackable": True, "min_order_amount": Decimal("0.00")},
            {"code": "BLACKFRIDAY25", "type": "percent", "value": Decimal("25.00"),
             "valid_from": datetime(2025, 11, 27, tzinfo=UTC), "valid_to": datetime(2025, 12, 2, tzinfo=UTC),
             "stackable": False, "min_order_amount": Decimal("50.00")},
            {"code": "CYBER30", "type": "percent", "value": Decimal("30.00"),
             "valid_from": datetime(2025, 12, 1, tzinfo=UTC), "valid_to": datetime(2025, 12, 3, tzinfo=UTC),
             "stackable": False, "min_order_amount": Decimal("80.00")},
        ]
        month_names = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]
        cursor = date(2025, 11, 1)
        while cursor < date(2026, 11, 1):
            nxt = date(cursor.year + (cursor.month == 12), cursor.month % 12 + 1, 1)
            start = datetime(cursor.year, cursor.month, 1, tzinfo=UTC)
            end = datetime(nxt.year, nxt.month, 1, tzinfo=UTC)
            tag = f"{month_names[cursor.month - 1]}{str(cursor.year)[2:]}"
            pct = rng.choice([10, 15, 20])
            fixed = rng.choice([5, 10, 15, 20])
            codes.append({"code": f"SAVE{pct}-{tag}", "type": "percent", "value": Decimal(pct).quantize(CENT),
                          "valid_from": start, "valid_to": end, "stackable": False,
                          "min_order_amount": Decimal(rng.choice([0, 25, 40])).quantize(CENT)})
            codes.append({"code": f"TAKE{fixed}-{tag}", "type": "fixed", "value": Decimal(fixed).quantize(CENT),
                          "valid_from": start, "valid_to": end, "stackable": False,
                          "min_order_amount": Decimal(fixed * 6).quantize(CENT)})
            cursor = nxt
        self.discount_codes = codes
        self.code_by_name = {c["code"]: c for c in codes}

    def tax_rate(self, region: str, at: datetime) -> Decimal:
        best = None
        for r in self.tax_rates:
            if r["region"] == region and r["valid_from"] <= at and (best is None or r["valid_from"] > best["valid_from"]):
                best = r
        return best["rate"]

    @staticmethod
    def code_valid(code: dict, at: datetime) -> bool:
        return code["valid_from"] <= at and (code["valid_to"] is None or at < code["valid_to"])

    # ------------------------------------------------------------ products
    def build_products(self):
        rng = self.rng
        n = max(200, int(1000 * self.scale))
        self.products, self.prices = [], {}
        for pid in range(1, n + 1):
            cat_id, top, sub, nouns = rng.choice(self.leaf_categories)
            brand = rng.choice(BRANDS)
            title = f"{brand} {rng.choice(ADJECTIVES)} {rng.choice(nouns)} – {rng.choice(COLORS)}"
            if rng.random() < 0.015:
                title += " " + rng.choice(EMOJI)
            discontinued_at = None
            if rng.random() < 0.08:
                discontinued_at = rand_between(rng, datetime(2026, 1, 1, tzinfo=UTC), datetime(2026, 9, 30, tzinfo=UTC))
            self.products.append({
                "product_id": pid, "sku": f"SKU-{cat_id:02d}-{pid:05d}", "title": title, "category_id": cat_id,
                "brand": brand, "status": "discontinued" if discontinued_at else "active",
                "discontinued_at": discontinued_at,
                "created_at": rand_between(rng, datetime(2023, 1, 1, tzinfo=UTC), datetime(2024, 12, 31, tzinfo=UTC)),
            })
            lo, hi = PRICE_RANGE[top]
            price = Decimal(int(rng.uniform(lo, hi))) + Decimal("0.99")
            change_dates = sorted(rand_between(rng, WINDOW_START, LAST_ORDER_AT)
                                  for _ in range(rng.choice([0, 0, 1, 1, 2, 3])))
            periods, start = [], PRICE_EPOCH
            for cd in change_dates:
                periods.append([start, cd, price])
                start = cd
                price = max(Decimal("1.99"), Decimal(int(float(price) * rng.uniform(0.75, 1.25))) + Decimal("0.99"))
            periods.append([start, None, price])
            self.prices[pid] = periods
        # one absurdly long title
        long_p = rng.choice(self.products)
        filler = " ".join(rng.choice(ADJECTIVES + COLORS + ["durable", "giftable", "bestseller", "new"]) for _ in range(400))
        long_p["title"] = (long_p["title"] + " " + filler)[:2000]
        self.extra["long_title_product_id"] = long_p["product_id"]
        self.product_by_id = {p["product_id"]: p for p in self.products}
        self.max_product_id = n
        ranks = list(range(1, n + 1))
        rng.shuffle(ranks)
        self.product_weights = [1 / (r ** 0.8) for r in ranks]

    def price_at(self, pid: int, at: datetime) -> Decimal:
        for vf, vt, price in self.prices[pid]:
            if vf <= at and (vt is None or at < vt):
                return price
        raise ValueError(f"no price for {pid} at {at}")

    def orderable(self, pid: int, at: datetime) -> bool:
        d = self.product_by_id[pid]["discontinued_at"]
        return d is None or at < d

    # ------------------------------------------------------------ customers
    def build_customers(self):
        rng = self.rng
        n = max(500, int(5000 * self.scale))
        people = []
        for i in range(n):
            if rng.random() < 0.02:
                full = rng.choice(CJK_NAMES)
                local = f"customer{i}"
            else:
                first, last = rng.choice(FIRST), rng.choice(LAST)
                full = f"{first} {last}"
                local = f"{ascii_fold(first) or 'c'}.{ascii_fold(last) or 'x'}{i}"
            people.append({"email": f"{local}@example.com", "full_name": full,
                           "phone": f"+1-{rng.choice([214, 469, 512, 646, 312, 206, 303, 404, 617, 503])}-555-01{rng.randint(0, 99):02d}",
                           "status": "closed" if rng.random() < 0.03 else "active",
                           "created_at": rand_between(rng, datetime(2022, 1, 1, tzinfo=UTC), datetime(2025, 10, 15, tzinfo=UTC)),
                           "dup_of": None})
        # planted: duplicate accounts with case/space variants of an existing email
        originals = pick(rng, range(n), self.counts["duplicate_customer_email"], "duplicate_customer_email")
        for idx in originals:
            o = people[idx]
            local, domain = o["email"].split("@")
            variants = [o["email"].upper(), local.capitalize() + "@" + domain, " " + o["email"], o["email"] + " ",
                        local.upper() + "@" + domain.capitalize()]
            variant = rng.choice([v for v in variants if v != o["email"]])
            created = min(o["created_at"] + timedelta(days=rng.uniform(30, 400)), datetime(2025, 10, 30, tzinfo=UTC))
            if created <= o["created_at"]:
                created = o["created_at"] + timedelta(hours=1)
            people.append({**o, "email": variant, "created_at": created, "dup_of": idx})
        people.sort(key=lambda p: p["created_at"])
        self.customers = []
        for cid, p in enumerate(people, start=1):
            p["customer_id"] = cid
            self.customers.append(p)
        self.planted["duplicate_customer_email"] = sorted(p["customer_id"] for p in self.customers if p["dup_of"] is not None)
        # addresses
        self.addresses, self.default_ship, self.alt_ship = [], {}, {}
        aid = 1
        for c in self.customers:
            region = rng.choice(self.regions)
            entries = [("shipping", True, region)]
            if rng.random() < 0.25:
                entries.append(("shipping", False, rng.choice(self.regions)))
            if rng.random() < 0.40:
                entries.append(("billing", True, region))
            for typ, default, reg in entries:
                self.addresses.append({"address_id": aid, "customer_id": c["customer_id"], "type": typ,
                                       "line1": f"{rng.randint(10, 9999)} {rng.choice(STREETS)}",
                                       "city": rng.choice(CITIES[reg]), "region": reg,
                                       "postal_code": f"{rng.randint(10000, 99999)}", "country": "US",
                                       "is_default": default})
                if typ == "shipping" and default:
                    self.default_ship[c["customer_id"]] = aid
                elif typ == "shipping":
                    self.alt_ship[c["customer_id"]] = aid
                aid += 1
        self.address_by_id = {a["address_id"]: a for a in self.addresses}
        self.customer_weights = [rng.paretovariate(1.5) for _ in self.customers]

    # ------------------------------------------------------------ orders
    @staticmethod
    def day_factor(d: date) -> float:
        wd = [1.0, 0.95, 0.95, 1.0, 1.05, 1.15, 1.2][d.weekday()]
        s = 1.1 if (d.year == 2025 and d.month == 11) else 1.0
        if d == date(2025, 11, 28):
            s = 4.0
        elif d in (date(2025, 11, 29), date(2025, 11, 30)):
            s = 2.5
        elif d == date(2025, 12, 1):
            s = 3.5
        elif date(2025, 12, 2) <= d <= date(2025, 12, 20):
            s = 1.6
        elif date(2025, 12, 21) <= d <= date(2025, 12, 24):
            s = 1.2
        elif d == date(2025, 12, 25):
            s = 0.5
        elif d.month == 1:
            s = 0.85
        elif d.month in (2, 3):
            s = 0.9
        elif d in (date(2026, 7, 14), date(2026, 7, 15)):
            s = 1.8
        elif d.month == 8:
            s = 1.1
        return wd * s

    def compute_totals(self, o: dict, stored_subtotal: Decimal | None = None):
        sub = stored_subtotal if stored_subtotal is not None else sum((l["line_total"] for l in o["lines"]), Decimal("0.00"))
        disc, free_ship = Decimal("0.00"), False
        for c in o["codes"]:
            code = self.code_by_name[c["code"]]
            if code["type"] == "percent":
                c["amount"] = half_up(sub * code["value"] / Decimal(100))
            elif code["type"] == "fixed":
                c["amount"] = min(code["value"], sub)
            else:
                c["amount"] = Decimal("0.00")
                free_ship = True
            disc += c["amount"]
        base = sub - disc
        shipping = Decimal("0.00") if (free_ship or base >= FREE_SHIPPING_THRESHOLD) else SHIPPING_FEE
        region = self.address_by_id[o["shipping_address_id"]]["region"]
        tax = half_up(base * self.tax_rate(region, o["placed_at"]))
        o.update(subtotal=sub, discount_total=disc, tax_total=tax, shipping_total=shipping,
                 grand_total=base + tax + shipping)

    def build_orders(self):
        rng = self.rng
        target = max(4000, int(50000 * self.scale))
        days = [(WINDOW_START + timedelta(days=i)).date() for i in range((WINDOW_END - WINDOW_START).days)]
        factors = [self.day_factor(d) for d in days]
        base = target / sum(factors)
        hour_w = [1, 1, 1, 1, 1, 1, 2, 3, 4, 5, 6, 7, 8, 8, 7, 6, 6, 7, 8, 9, 9, 8, 5, 3]
        outage_day, spike_day = date(2026, 3, 17), date(2026, 8, 5)
        slots = []  # (ts, channel, forced product)
        for d, f in zip(days, factors):
            n = int(round(base * f * rng.uniform(0.9, 1.1)))
            weights = (55, 35, 10)
            if d == outage_day:
                n = int(n * 0.5)
                weights = (5, 80, 15)
            for _ in range(n):
                h = rng.choices(range(24), hour_w)[0]
                t = datetime(d.year, d.month, d.day, h, tzinfo=UTC) + timedelta(seconds=rng.randint(0, 3599))
                if t <= LAST_ORDER_AT:
                    slots.append((t, rng.choices(["web", "mobile", "marketplace"], weights)[0], None))
        spike_product = rng.choice([p["product_id"] for p in self.products if p["discontinued_at"] is None])
        for _ in range(max(40, int(250 * self.scale))):
            t = datetime(2026, 8, 5, tzinfo=UTC) + timedelta(seconds=rng.randint(10 * 3600, 16 * 3600))
            slots.append((t, rng.choice(["web", "mobile"]), spike_product))
        # two marketplace orders in the DST fall-back hour: both read 01:30 local in New York
        dst_slots = [(datetime(2025, 11, 2, 5, 30, tzinfo=UTC), "marketplace", None),
                     (datetime(2025, 11, 2, 6, 30, tzinfo=UTC), "marketplace", None)]
        slots += dst_slots
        slots.sort(key=lambda s: s[0])
        self.extra["ml"] = {
            "normal_peaks": ["2025-11-28 Black Friday (x4)", "2025-11-29/30 weekend (x2.5)", "2025-12-01 Cyber Monday (x3.5)",
                             "2025-12-02..20 holiday season (x1.6)", "2026-07-14/15 summer sale (x1.8)"],
            "anomalies": [{"date": "2026-03-17", "type": "web_channel_outage", "detail": "web orders down ~90%, total ~50%"},
                          {"date": "2026-08-05", "type": "single_product_spike", "product_id": spike_product,
                           "detail": "extra single-line orders for one product between 10:00 and 16:00 UTC"}],
        }
        n_products = len(self.products)
        product_ids = [p["product_id"] for p in self.products]
        cust_ids = [c["customer_id"] for c in self.customers]
        self.orders = []
        dst_ids = []
        for oid, (t, channel, forced) in enumerate(slots, start=100001):
            cust = rng.choices(cust_ids, self.customer_weights)[0]
            ship_addr = self.default_ship[cust]
            if cust in self.alt_ship and rng.random() < 0.10:
                ship_addr = self.alt_ship[cust]
            lines = []
            if forced:
                chosen = [forced]
            else:
                k = rng.choices([1, 2, 3, 4, 5], [45, 28, 15, 8, 4])[0]
                chosen = []
                while len(chosen) < k:
                    pid = rng.choices(product_ids, self.product_weights)[0]
                    if pid not in chosen and self.orderable(pid, t):
                        chosen.append(pid)
            for ln, pid in enumerate(chosen, start=1):
                qty = rng.choices([1, 2, 3], [80, 15, 5])[0]
                price = self.price_at(pid, t)
                lines.append({"line_no": ln, "product_id": pid, "quantity": qty, "unit_price": price,
                              "line_total": price * qty})
            o = {"order_id": oid, "customer_id": cust, "channel": channel, "currency": CURRENCY, "placed_at": t,
                 "shipping_address_id": ship_addr, "lines": lines, "codes": []}
            sub = sum(l["line_total"] for l in lines)
            if not forced and rng.random() < 0.15:
                options = [c for c in self.discount_codes
                           if not c["stackable"] and self.code_valid(c, t) and sub >= c["min_order_amount"]]
                if options:
                    o["codes"].append({"code": rng.choice(options)["code"]})
                    if rng.random() < 0.03:
                        o["codes"].append({"code": "FREESHIP"})
            elif not forced and rng.random() < 0.02:
                o["codes"].append({"code": "FREESHIP"})
            self.compute_totals(o)
            self.orders.append(o)
            if (t, channel, forced) in dst_slots:
                dst_ids.append(oid)
        self.order_by_id = {o["order_id"]: o for o in self.orders}
        self.extra["dst_order_ids"] = dst_ids
        self.extra["spike_product_id"] = spike_product
        _ = n_products

    # ------------------------------------------------------------ order-level planted defects
    def _free_orders(self, pred):
        return [o for o in self.orders if o["order_id"] not in self.touched_orders and pred(o)]

    def _take(self, orders, n, what):
        chosen = pick(self.rng, orders, n, what)
        for o in chosen:
            self.touched_orders.add(o["order_id"])
        return sorted(chosen, key=lambda o: o["order_id"])

    def plant_order_defects(self):
        rng = self.rng
        dst = set(self.extra["dst_order_ids"])
        plain = lambda o: not o["codes"] and o["order_id"] not in dst and len(o["lines"]) >= 2  # noqa: E731

        for o in self._take(self._free_orders(plain), self.counts["order_line_orphan_product"], "orphan"):
            line = rng.choice(o["lines"])
            line["product_id"] = self.max_product_id + rng.randint(1000, 9000)
            self.planted["order_line_orphan_product"].append([o["order_id"], line["line_no"]])

        for o in self._take(self._free_orders(plain), self.counts["order_line_nonpositive_quantity"], "nonpositive qty"):
            line = min(o["lines"], key=lambda l: l["line_total"])
            rest = sum(l["line_total"] for l in o["lines"] if l is not line)
            line["quantity"] = rng.choice([0, -1]) if rest > line["unit_price"] else 0
            line["line_total"] = line["unit_price"] * line["quantity"]
            self.compute_totals(o)
            self.planted["order_line_nonpositive_quantity"].append([o["order_id"], line["line_no"]])

        for o in self._take(self._free_orders(plain), self.counts["order_line_price_mismatch"], "price mismatch"):
            line = rng.choice(o["lines"])
            factor = rng.choice([rng.uniform(0.6, 0.95), rng.uniform(1.05, 1.4)])
            new_price = half_up(line["unit_price"] * Decimal(str(round(factor, 3))))
            if new_price == line["unit_price"]:
                new_price += Decimal("1.00")
            line["unit_price"] = new_price
            line["line_total"] = new_price * line["quantity"]
            self.compute_totals(o)
            self.planted["order_line_price_mismatch"].append([o["order_id"], line["line_no"]])

        discontinued = [p for p in self.products if p["discontinued_at"] is not None]
        cands = self._free_orders(lambda o: plain(o) and any(p["discontinued_at"] < o["placed_at"] for p in discontinued))
        for o in self._take(cands, self.counts["order_line_discontinued_product"], "discontinued"):
            in_order = {l["product_id"] for l in o["lines"]}
            options = [p for p in discontinued if p["discontinued_at"] < o["placed_at"] and p["product_id"] not in in_order]
            p = rng.choice(options)
            line = rng.choice(o["lines"])
            line["product_id"] = p["product_id"]
            line["unit_price"] = self.price_at(p["product_id"], o["placed_at"])
            line["line_total"] = line["unit_price"] * line["quantity"]
            self.compute_totals(o)
            self.planted["order_line_discontinued_product"].append([o["order_id"], line["line_no"]])

        def invalid_codes_for(o):
            sub = o["subtotal"]
            return [c for c in self.discount_codes if not c["stackable"] and not self.code_valid(c, o["placed_at"])
                    and sub >= c["min_order_amount"] and (c["type"] != "fixed" or c["value"] < sub)]
        cands = self._free_orders(lambda o: not o["codes"] and o["order_id"] not in dst and invalid_codes_for(o))
        for o in self._take(cands, self.counts["discount_code_not_valid"], "invalid code"):
            o["codes"].append({"code": rng.choice(invalid_codes_for(o))["code"]})
            self.compute_totals(o)
            self.planted["discount_code_not_valid"].append(o["order_id"])

        def second_codes_for(o):
            used = {c["code"] for c in o["codes"]}
            return [c for c in self.discount_codes if c["type"] == "percent" and not c["stackable"]
                    and c["code"] not in used and self.code_valid(c, o["placed_at"]) and c["value"] <= 20
                    and o["subtotal"] >= c["min_order_amount"]]
        cands = self._free_orders(lambda o: len(o["codes"]) == 1 and not self.code_by_name[o["codes"][0]["code"]]["stackable"]
                                  and self.code_by_name[o["codes"][0]["code"]]["type"] == "percent" and second_codes_for(o))
        for o in self._take(cands, self.counts["discount_multiple_nonstackable"], "multiple codes"):
            o["codes"].append({"code": rng.choice(second_codes_for(o))["code"]})
            self.compute_totals(o)
            self.planted["discount_multiple_nonstackable"].append(o["order_id"])

        simple = lambda o: not o["codes"] and o["order_id"] not in dst  # noqa: E731
        for o in self._take(self._free_orders(simple), self.counts["order_subtotal_mismatch"], "subtotal mismatch"):
            true_sub = sum(l["line_total"] for l in o["lines"])
            delta = Decimal(rng.choice([-1, 1]) * rng.randint(100, 3000)) / 100
            if true_sub + delta <= 0:
                delta = abs(delta)
            self.compute_totals(o, stored_subtotal=true_sub + delta)
            self.planted["order_subtotal_mismatch"].append(o["order_id"])

        for o in self._take(self._free_orders(simple), self.counts["order_grand_total_mismatch"], "grand mismatch"):
            delta = Decimal(rng.choice([-1, 1]) * rng.randint(50, 2500)) / 100
            o["grand_total"] += delta
            self.planted["order_grand_total_mismatch"].append(o["order_id"])

        def half_cent_case(o):
            region = self.address_by_id[o["shipping_address_id"]]["region"]
            exact = (o["subtotal"] - o["discount_total"]) * self.tax_rate(region, o["placed_at"])
            return exact.quantize(CENT, ROUND_DOWN) != half_up(exact)
        for o in self._take(self._free_orders(lambda o: simple(o) and half_cent_case(o)),
                            self.counts["order_tax_mismatch"], "tax rounding"):
            region = self.address_by_id[o["shipping_address_id"]]["region"]
            exact = (o["subtotal"] - o["discount_total"]) * self.tax_rate(region, o["placed_at"])
            o["tax_total"] = exact.quantize(CENT, ROUND_DOWN)
            o["grand_total"] = o["subtotal"] - o["discount_total"] + o["tax_total"] + o["shipping_total"]
            self.planted["order_tax_mismatch"].append(o["order_id"])

        for k in ["order_line_orphan_product", "order_line_nonpositive_quantity", "order_line_price_mismatch",
                  "order_line_discontinued_product"]:
            self.planted[k].sort()
        for k in ["discount_code_not_valid", "discount_multiple_nonstackable", "order_subtotal_mismatch",
                  "order_grand_total_mismatch", "order_tax_mismatch"]:
            self.planted[k].sort()

    # ------------------------------------------------------------ lifecycle
    def build_lifecycle(self):
        rng = self.rng
        self.payments, self.shipments, self.shipment_lines, self.returns, self.refunds = [], [], [], [], []
        pay_id, ship_id = 500001, 700001
        for o in self.orders:
            t = o["placed_at"]
            o["payments"], o["shipments"], o["returns"], o["refunds"] = [], [], [], []
            provider, prefix = rng.choice(PROVIDERS)

            def add_payment(status, when):
                nonlocal pay_id
                p = {"payment_id": pay_id, "order_id": o["order_id"], "provider": provider,
                     "provider_txn_id": f"{prefix}_{rng.getrandbits(64):016x}", "amount": o["grand_total"],
                     "currency": CURRENCY, "status": status, "created_at": when}
                pay_id += 1
                self.payments.append(p)
                o["payments"].append(p)
                return p

            if rng.random() < 0.02:
                add_payment("failed", t + timedelta(minutes=rng.uniform(1, 5)))
                o["status"] = "cancelled"
                o["cancelled_at"] = o["payments"][0]["created_at"] + timedelta(minutes=rng.uniform(30, 120))
                if o["cancelled_at"] >= WINDOW_END:
                    o["cancelled_at"] = None
                continue
            if rng.random() < 0.06:
                add_payment("failed", t + timedelta(minutes=rng.uniform(1, 5)))
                cap = add_payment("captured", t + timedelta(minutes=rng.uniform(10, 50)))
            else:
                cap = add_payment("captured", t + timedelta(minutes=rng.uniform(1, 15)))
            o["captured"] = cap
            shippable = [l for l in o["lines"] if l["quantity"] >= 1]
            groups = [shippable]
            if len(shippable) >= 2 and rng.random() < 0.05:
                cut = rng.randint(1, len(shippable) - 1)
                groups = [shippable[:cut], shippable[cut:]]
            shipped_at = cap["created_at"] + timedelta(hours=rng.uniform(2, 72))
            for gi, group in enumerate(groups):
                if gi > 0:
                    shipped_at = shipped_at + timedelta(days=rng.uniform(1, 5))
                if shipped_at >= WINDOW_END:
                    break
                delivered_at = shipped_at + timedelta(days=rng.uniform(1, 6))
                carrier, cpre = rng.choice(CARRIERS)
                s = {"shipment_id": ship_id, "order_id": o["order_id"], "carrier": carrier,
                     "tracking_no": f"{cpre}{rng.randint(10**11, 10**12 - 1)}", "shipped_at": shipped_at,
                     "delivered_at": delivered_at if delivered_at < WINDOW_END else None,
                     "line_nos": [l["line_no"] for l in group]}
                ship_id += 1
                self.shipments.append(s)
                o["shipments"].append(s)
                for l in group:
                    self.shipment_lines.append({"shipment_id": s["shipment_id"], "order_id": o["order_id"],
                                                "line_no": l["line_no"], "quantity": l["quantity"]})
            shipped_lines = sum(len(s["line_nos"]) for s in o["shipments"])
            if not o["shipments"]:
                o["status"] = "paid"
            elif shipped_lines < len(shippable):
                o["status"] = "partially_shipped"
            elif all(s["delivered_at"] for s in o["shipments"]):
                o["status"] = "delivered"
            else:
                o["status"] = "shipped"
            # normal returns
            if (len(o["shipments"]) == 1 and o["shipments"][0]["delivered_at"] and rng.random() < 0.04
                    and o["order_id"] not in self.touched_orders):
                s = o["shipments"][0]
                options = [l for l in o["lines"] if l["quantity"] >= 1 and l["product_id"] in self.product_by_id]
                requested = s["delivered_at"] + timedelta(days=rng.uniform(1, 28))
                if options and requested < WINDOW_END:
                    line = rng.choice(options)
                    qty = rng.randint(1, line["quantity"])
                    received = requested + timedelta(days=rng.uniform(3, 10))
                    r = {"order_id": o["order_id"], "line_no": line["line_no"], "quantity": qty,
                         "reason": rng.choice(RETURN_REASONS), "requested_at": requested,
                         "received_at": received if received < WINDOW_END else None}
                    self.returns.append(r)
                    o["returns"].append(r)
                    if r["received_at"]:
                        created = r["received_at"] + timedelta(days=rng.uniform(1, 3))
                        if created < WINDOW_END:
                            amount = min(line["unit_price"] * qty, cap["amount"])
                            ref = {"payment_id": cap["payment_id"], "order_id": o["order_id"], "amount": amount,
                                   "reason": "return", "provider_txn_id": f"re_{rng.getrandbits(64):016x}",
                                   "created_at": created}
                            self.refunds.append(ref)
                            o["refunds"].append(ref)

    def plant_lifecycle_defects(self):
        rng = self.rng

        def captured_orders(extra=lambda o: True):
            return self._free_orders(lambda o: o.get("captured") is not None and extra(o))

        for o in self._take(captured_orders(lambda o: not o["refunds"]), self.counts["payment_captured_exceeds_total"], "captured>total"):
            o["captured"]["amount"] = o["grand_total"] + Decimal(rng.randint(100, 4000)) / 100
            self.planted["payment_captured_exceeds_total"].append(o["captured"]["payment_id"])

        for o in self._take(captured_orders(), self.counts["payment_currency_mismatch"], "currency"):
            o["captured"]["currency"] = "EUR"
            self.planted["payment_currency_mismatch"].append(o["captured"]["payment_id"])

        one_refund = lambda o: len(o["refunds"]) == 1  # noqa: E731
        for o in self._take(captured_orders(one_refund), self.counts["refund_exceeds_captured"], "refund>captured"):
            o["refunds"][0]["amount"] = o["captured"]["amount"] + Decimal(rng.randint(50, 3000)) / 100
            self.planted["refund_exceeds_captured"].append(o["order_id"])

        dup_ok = lambda o: one_refund(o) and o["refunds"][0]["amount"] * 2 <= o["captured"]["amount"]  # noqa: E731
        dup_rows = []
        for o in self._take(captured_orders(dup_ok), self.counts["refund_duplicate"], "duplicate refund"):
            orig = o["refunds"][0]
            copy = {**orig, "created_at": orig["created_at"] + timedelta(minutes=rng.uniform(1, 120)), "dup": True}
            if copy["created_at"] >= WINDOW_END:
                copy["created_at"] = orig["created_at"] + timedelta(seconds=30)
            self.refunds.append(copy)
            o["refunds"].append(copy)
            dup_rows.append(copy)

        single = lambda o: (len(o["shipments"]) == 1 and len(o["payments"]) == 1 and not o["returns"]  # noqa: E731
                            and o["shipments"][0]["delivered_at"] is not None)
        for o in self._take(captured_orders(lambda o: single(o) and o["shipments"][0]["shipped_at"] + timedelta(days=2) < WINDOW_END),
                            self.counts["shipment_before_payment"], "ship before pay"):
            s = o["shipments"][0]
            o["captured"]["created_at"] = s["shipped_at"] + timedelta(hours=rng.uniform(1, 48))
            self.planted["shipment_before_payment"].append(s["shipment_id"])

        for o in self._take(captured_orders(single), self.counts["delivery_before_shipment"], "deliver before ship"):
            s = o["shipments"][0]
            s["delivered_at"] = s["shipped_at"] - timedelta(hours=rng.uniform(2, 72))
            self.planted["delivery_before_shipment"].append(s["shipment_id"])

        late_rows = []
        late_ok = lambda o: (single(o) and o["shipments"][0]["delivered_at"] + timedelta(days=61) < WINDOW_END  # noqa: E731
                             and any(l["quantity"] >= 1 and l["product_id"] in self.product_by_id for l in o["lines"]))
        for o in self._take(captured_orders(late_ok), self.counts["return_outside_window"], "late return"):
            s = o["shipments"][0]
            line = rng.choice([l for l in o["lines"] if l["quantity"] >= 1 and l["product_id"] in self.product_by_id])
            r = {"order_id": o["order_id"], "line_no": line["line_no"], "quantity": 1,
                 "reason": rng.choice(RETURN_REASONS),
                 "requested_at": s["delivered_at"] + timedelta(days=rng.uniform(31, 60)), "received_at": None,
                 "late": True}
            self.returns.append(r)
            o["returns"].append(r)
            late_rows.append(r)

        late_rows += self.plant_edge_cases(single, late_ok)

        # ids by creation time, so planted rows don't cluster at the end
        self.refunds.sort(key=lambda r: (r["created_at"], r.get("dup", False)))
        for i, r in enumerate(self.refunds, start=900001):
            r["refund_id"] = i
        self.planted["refund_duplicate"] = sorted(r["refund_id"] for r in dup_rows)
        self.returns.sort(key=lambda r: r["requested_at"])
        for i, r in enumerate(self.returns, start=800001):
            r["return_id"] = i
        self.planted["return_outside_window"] = sorted(r["return_id"] for r in late_rows)
        for k in ["payment_captured_exceeds_total", "payment_currency_mismatch", "refund_exceeds_captured",
                  "shipment_before_payment", "delivery_before_shipment"]:
            self.planted[k].sort()

    def plant_edge_cases(self, single, late_ok) -> list[dict]:
        """Boundary cases that separate a careful reading of the rules from a careless one. Some are defects (added
        to the answer key), some are traps that look like defects but aren't. Uses its own random stream, so the
        rest of the data for a seed doesn't change. Returns the late return rows it added."""
        rng = random.Random(f"edges-{self.seed}")

        def take(pred, n, what):
            chosen = pick(rng, sorted(self._free_orders(lambda o: o.get("captured") is not None and pred(o)),
                                      key=lambda o: o["order_id"]), n, what)
            for o in chosen:
                self.touched_orders.add(o["order_id"])
            return chosen

        def bump(check_id, n):
            self.counts[check_id] += n

        # Captured more than the total, where comparing the amounts as text gets it wrong ("104.10" < "62.40")...
        for o in take(lambda o: not o["refunds"] and Decimal("50") <= o["grand_total"] < Decimal("99"), 1, "edge: captured>total"):
            o["captured"]["amount"] = (Decimal(rng.randint(10000, 10999)) / 100).quantize(CENT)
            self.planted["payment_captured_exceeds_total"].append(o["captured"]["payment_id"])
            bump("payment_captured_exceeds_total", 1)
        # ...and a partial capture that is less than the total but sorts higher as text ("64.20" > "120.00").
        for o in take(lambda o: not o["refunds"] and Decimal("100") <= o["grand_total"] < Decimal("200"), 1, "edge: partial capture"):
            o["captured"]["amount"] = (Decimal(rng.randint(2000, 9999)) / 100).quantize(CENT)

        # Shipped although the only payment failed: reported.
        for o in take(single, 2, "edge: shipped unpaid"):
            o["captured"]["status"] = "failed"
            o["captured"] = None
            self.planted["shipment_before_payment"].append(o["shipments"][0]["shipment_id"])
            bump("shipment_before_payment", 1)
        # Shipped in the same second as the capture: not reported.
        for o in take(single, 1, "edge: shipped at capture"):
            o["captured"]["created_at"] = o["shipments"][0]["shipped_at"]

        # Returns at the edge of the 30-day window. One second over, and an hour over (still the same calendar day
        # as day 30, so counting whole dates misses it): reported. Exactly 30 days: not reported.
        rows = []
        for i, o in enumerate(take(late_ok, 3, "edge: return window")):
            s = o["shipments"][0]
            line = rng.choice([l for l in o["lines"] if l["quantity"] >= 1 and l["product_id"] in self.product_by_id])
            day30 = s["delivered_at"] + timedelta(days=30)
            over = [timedelta(seconds=1), timedelta(hours=1), timedelta(0)][i]
            if i == 1 and (day30 + over).date() != day30.date():
                over = timedelta(seconds=59)
            r = {"order_id": o["order_id"], "line_no": line["line_no"], "quantity": 1,
                 "reason": rng.choice(RETURN_REASONS), "requested_at": day30 + over, "received_at": None}
            self.returns.append(r)
            o["returns"].append(r)
            if over:
                r["late"] = True
                rows.append(r)
                bump("return_outside_window", 1)
        return rows

    # ------------------------------------------------------------ inventory and carts
    def build_inventory(self):
        rng = self.rng
        self.inventory = []
        for p in self.products:
            for w in self.warehouses:
                on_hand = 0 if p["discontinued_at"] else rng.randint(0, 500)
                self.inventory.append({"product_id": p["product_id"], "warehouse_id": w["warehouse_id"],
                                       "on_hand": on_hand, "reserved": rng.randint(0, min(on_hand, 40)),
                                       "updated_at": rand_between(rng, datetime(2026, 10, 25, tzinfo=UTC), LAST_ORDER_AT)})
        for row in pick(rng, [r for r in self.inventory if r["on_hand"] > 0], self.counts["inventory_negative_available"], "inventory"):
            row["reserved"] = row["on_hand"] + rng.randint(1, 10)
            self.planted["inventory_negative_available"].append([row["product_id"], row["warehouse_id"]])
        self.planted["inventory_negative_available"].sort()

    def build_carts(self):
        rng = self.rng
        carts = []
        product_ids = [p["product_id"] for p in self.products]
        for o in self.orders:
            created = o["placed_at"] - timedelta(minutes=rng.uniform(5, 2880))
            items = []
            for l in o["lines"]:
                if l["product_id"] in self.product_by_id and l["quantity"] >= 1:
                    added = rand_between(rng, created, o["placed_at"] - timedelta(minutes=1))
                    items.append({"product_id": l["product_id"], "quantity": l["quantity"],
                                  "unit_price_at_add": self.price_at(l["product_id"], added), "added_at": added})
            carts.append({"customer_id": o["customer_id"], "status": "converted", "created_at": created,
                          "updated_at": o["placed_at"], "items": items, "order": o})
        cust_ids = [c["customer_id"] for c in self.customers]
        for _ in range(int(15000 * self.scale)):
            created = rand_between(rng, WINDOW_START, LAST_ORDER_AT)
            items, used = [], set()
            for _ in range(rng.randint(1, 4)):
                pid = rng.choices(product_ids, self.product_weights)[0]
                added = created + timedelta(minutes=rng.uniform(0, 90))
                if pid in used or not self.orderable(pid, added) or added >= WINDOW_END:
                    continue
                used.add(pid)
                items.append({"product_id": pid, "quantity": rng.choices([1, 2], [85, 15])[0],
                              "unit_price_at_add": self.price_at(pid, added), "added_at": added})
            if not items:
                continue
            carts.append({"customer_id": None if rng.random() < 0.12 else rng.choice(cust_ids),
                          "status": "abandoned" if created < WINDOW_END - timedelta(days=7) else "open",
                          "created_at": created, "updated_at": max(i["added_at"] for i in items),
                          "items": items, "order": None})
        carts.sort(key=lambda c: c["created_at"])
        self.carts, self.cart_items = [], []
        for cid, c in enumerate(carts, start=300001):
            c["cart_id"] = cid
            if c["order"]:
                c["order"]["cart_id"] = cid
            self.carts.append(c)
            for i in c["items"]:
                self.cart_items.append({"cart_id": cid, **i})

    # ------------------------------------------------------------ events
    def build_events(self):
        rng = self.rng

        def eid():
            return str(uuid.UUID(int=rng.getrandbits(128), version=4))

        events = []  # dicts with internal keys: _order, _received
        for o in self.orders:
            if o["placed_at"] < EVENTS_FROM - timedelta(days=120):
                continue  # nothing of theirs can happen inside the feed window
            oid = o["order_id"]
            evs = [("OrderPlaced", o["placed_at"], "checkout-service",
                    {"customer_id": o["customer_id"], "channel": o["channel"], "currency": o["currency"],
                     "grand_total": str(o["grand_total"]), "line_count": len(o["lines"])})]
            for p in o["payments"]:
                typ = "PaymentCaptured" if p["status"] == "captured" else "PaymentFailed"
                evs.append((typ, p["created_at"], "payment-service",
                            {"payment_id": p["payment_id"], "amount": str(p["amount"]), "currency": p["currency"],
                             "provider": p["provider"]}))
            if o["status"] == "cancelled" and o.get("cancelled_at"):
                evs.append(("OrderCancelled", o["cancelled_at"], "checkout-service", {"reason": "payment_failed"}))
            for s in o["shipments"]:
                evs.append(("OrderShipped", s["shipped_at"], "fulfillment-service",
                            {"shipment_id": s["shipment_id"], "carrier": s["carrier"], "tracking_no": s["tracking_no"],
                             "line_nos": s["line_nos"]}))
                if s["delivered_at"]:
                    evs.append(("OrderDelivered", s["delivered_at"], "fulfillment-service",
                                {"shipment_id": s["shipment_id"]}))
            for r in o["returns"]:
                evs.append(("ReturnRequested", r["requested_at"], "returns-service",
                            {"return_id": r["return_id"], "line_no": r["line_no"], "quantity": r["quantity"],
                             "reason": r["reason"]}))
            for r in o["refunds"]:
                evs.append(("RefundIssued", r["created_at"], "payment-service",
                            {"refund_id": r["refund_id"], "payment_id": r["payment_id"], "amount": str(r["amount"])}))
            for typ, when, source, payload in evs:
                if when >= WINDOW_END or when < EVENTS_FROM:
                    continue
                events.append({"event_id": eid(), "event_type": typ, "order_id": oid, "occurred_at": when,
                               "source": source, "payload": payload,
                               "_received": when + timedelta(seconds=rng.uniform(0.05, 3.0))})
        by_order: dict[int, list] = {}
        for e in events:
            by_order.setdefault(e["order_id"], []).append(e)

        # planted: payment captured, but delivered after the shipment event
        def ooo_pair(evs):
            cap = [e for e in evs if e["event_type"] == "PaymentCaptured"]
            shp = [e for e in evs if e["event_type"] == "OrderShipped"]
            if cap and shp and shp[0]["occurred_at"] > cap[0]["occurred_at"] and shp[0]["occurred_at"] + timedelta(hours=3) < WINDOW_END:
                return cap[0], shp[0]
            return None
        cands = [oid for oid, evs in by_order.items() if ooo_pair(evs) and oid not in self.touched_orders]
        ooo_orders = pick(rng, cands, self.counts["event_out_of_order"], "event_out_of_order")
        for oid in ooo_orders:
            cap, shp = ooo_pair(by_order[oid])
            cap["_received"] = shp["occurred_at"] + timedelta(seconds=rng.uniform(60, 3 * 3600))
        self.planted["event_out_of_order"] = sorted(ooo_orders)

        # planted: redelivered events (at-least-once delivery)
        ooo_set = set(ooo_orders)
        dup_src = pick(rng, [e for e in events if e["order_id"] not in ooo_set], self.counts["event_duplicate"], "event_duplicate")
        dups = []
        for e in dup_src:
            dups.append({**e, "_received": e["_received"] + timedelta(seconds=rng.uniform(1, 6 * 3600))})
        self.planted["event_duplicate"] = sorted(e["event_id"] for e in dup_src)
        events += dups

        def raw(e):
            body = {k: v for k, v in e.items() if not k.startswith("_")}
            body["occurred_at"] = ts_str(body["occurred_at"])
            return json.dumps(body, ensure_ascii=False, separators=(",", ":"))

        for e in events:
            e["_raw"] = raw(e)
        # planted: malformed lines
        n_bad = self.counts["event_malformed"]
        bad = []
        kinds = ["truncated", "missing_order_id", "unknown_type"]
        for i in range(n_bad):
            kind = kinds[i % 3]
            base_e = rng.choice(events)
            when = rand_between(rng, EVENTS_FROM, WINDOW_END - timedelta(hours=1))
            if kind == "truncated":
                text = base_e["_raw"][: int(len(base_e["_raw"]) * 0.6)]
            elif kind == "missing_order_id":
                text = json.dumps({"event_id": eid(), "event_type": "OrderShipped", "occurred_at": ts_str(when),
                                   "source": "fulfillment-service", "payload": {"carrier": "SwiftShip"}},
                                  separators=(",", ":"))
            else:
                text = json.dumps({"event_id": eid(), "event_type": "OrderTeleported", "order_id": base_e["order_id"],
                                   "occurred_at": ts_str(when), "source": "unknown", "payload": {}},
                                  separators=(",", ":"))
            bad.append({"_raw": text, "_received": when, "_bad": True})
        events += bad
        events.sort(key=lambda e: e["_received"])
        self.events = []
        for seq, e in enumerate(events, start=1):
            self.events.append({"seq": seq, "received_at": e["_received"], "raw": e["_raw"]})
            if e.get("_bad"):
                self.planted["event_malformed"].append(seq)

    # ------------------------------------------------------------ build all
    def build(self):
        self.build_reference()
        self.build_products()
        self.build_customers()
        self.build_orders()
        self.plant_order_defects()
        self.build_lifecycle()
        self.plant_lifecycle_defects()
        self.build_inventory()
        self.build_carts()
        self.build_events()
        for k, v in self.planted.items():
            assert len(v) == self.counts[k], (k, len(v), self.counts[k])
        return self

    # ------------------------------------------------------------ rows for output
    def rows(self, table: str):
        if table == "customers":
            return self.customers
        if table == "addresses":
            return self.addresses
        if table == "categories":
            return self.categories
        if table == "products":
            return self.products
        if table == "product_prices":
            return [{"product_id": pid, "price": price, "currency": CURRENCY, "valid_from": vf, "valid_to": vt}
                    for pid, periods in self.prices.items() for vf, vt, price in periods]
        if table == "warehouses":
            return self.warehouses
        if table == "inventory":
            return self.inventory
        if table == "tax_rates":
            return self.tax_rates
        if table == "discount_codes":
            return self.discount_codes
        if table == "carts":
            return self.carts
        if table == "cart_items":
            return self.cart_items
        if table == "orders":
            return self.orders
        if table == "order_lines":
            return [{"order_id": o["order_id"], **l} for o in self.orders for l in o["lines"]]
        if table == "order_discounts":
            return [{"order_id": o["order_id"], **c} for o in self.orders for c in o["codes"]]
        if table == "payments":
            return self.payments
        if table == "refunds":
            return self.refunds
        if table == "shipments":
            return self.shipments
        if table == "shipment_lines":
            return self.shipment_lines
        if table == "returns":
            return self.returns
        if table == "order_events":
            return self.events
        raise KeyError(table)


# ---------------------------------------------------------------- writers
def fmt(v) -> str:
    if v is None:
        return ""
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, datetime):
        return ts_str(v)  # one fixed format everywhere, so text comparison works in SQLite
    return str(v)


SQLITE_TYPES = {"bigint": "INTEGER", "int": "INTEGER", "text": "TEXT", "timestamptz": "TEXT", "boolean": "BOOLEAN"}


def sqlite_type(pg_type: str) -> str:
    return "TEXT" if pg_type.startswith("numeric") else SQLITE_TYPES[pg_type]


def sqlite_value(v):
    if v is None:
        return None
    if isinstance(v, bool):
        return 1 if v else 0
    if isinstance(v, int):
        return v
    if isinstance(v, datetime):
        return ts_str(v)
    return str(v)  # Decimal stays exact as text


def write_sqlite(path: Path, world: "World", tables):
    import sqlite3
    if path.exists():
        path.unlink()
    con = sqlite3.connect(path)
    con.execute("PRAGMA journal_mode = OFF")
    for t in tables:
        cols = ",\n".join(f"  {c} {sqlite_type(typ)}" for c, typ in SCHEMA[t])
        con.execute(f"CREATE TABLE {t} (\n{cols},\n  PRIMARY KEY ({PRIMARY_KEYS[t]})\n)")
        names = [c for c, _ in SCHEMA[t]]
        con.executemany(f"INSERT INTO {t} VALUES ({', '.join('?' * len(names))})",
                        ([sqlite_value(r.get(c)) for c in names] for r in world.rows(t)))
    con.commit()
    con.execute("VACUUM")
    con.close()


def write_csv(path: Path, table: str, rows):
    cols = [c for c, _ in SCHEMA[table]]
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(cols)
        for r in rows:
            w.writerow([fmt(r.get(c)) for c in cols])


def schema_sql(tables) -> str:
    out = ["-- Store dataset schema. Foreign keys are intentionally not enforced.", ""]
    for t in tables:
        cols = ",\n".join(f"  {c} {typ}" for c, typ in SCHEMA[t])
        out.append(f"CREATE TABLE {t} (\n{cols},\n  PRIMARY KEY ({PRIMARY_KEYS[t]})\n);\n")
    return "\n".join(out)


def load_sql(tables) -> str:
    lines = ["-- Loads the CSVs mounted at /data/csv (see docker-compose.yml)."]
    for t in tables:
        lines.append(f"COPY {t} FROM '/data/csv/{t}.csv' WITH (FORMAT csv, HEADER true);")
    return "\n".join(lines) + "\n"


COMPOSE = """services:
  db:
    image: postgres:16
    environment:
      POSTGRES_USER: shop
      POSTGRES_PASSWORD: shop
      POSTGRES_DB: shop
    ports:
      - "5432:5432"
    volumes:
      - ./postgres:/docker-entrypoint-initdb.d:ro
      - ./csv:/data/csv:ro
"""


def write_exports(world: World, folder: Path, rng: random.Random):
    folder.mkdir(parents=True, exist_ok=True)
    cust = {c["customer_id"]: c for c in world.customers}
    ny = ZoneInfo(MARKETPLACE_TZ)

    def sku(pid):
        p = world.product_by_id.get(pid)
        return p["sku"] if p else f"SKU-UNKNOWN-{pid}"

    variants = 0
    with (folder / "web_orders.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["order_id", "line_no", "customer_email", "placed_at", "sku", "quantity", "unit_price",
                    "order_grand_total", "currency"])
        for o in world.orders:
            if o["channel"] != "web":
                continue
            for l in o["lines"]:
                w.writerow([o["order_id"], l["line_no"], cust[o["customer_id"]]["email"], ts_str(o["placed_at"]),
                            sku(l["product_id"]), l["quantity"], l["unit_price"], o["grand_total"], o["currency"]])
    with (folder / "mobile_orders.jsonl").open("w", encoding="utf-8") as f:
        for o in world.orders:
            if o["channel"] != "mobile":
                continue
            doc = {"orderId": o["order_id"], "customer": {"email": cust[o["customer_id"]]["email"].strip().lower()},
                   "placedAtEpochMs": int(o["placed_at"].timestamp() * 1000),
                   "lines": [{"lineNo": l["line_no"], "sku": sku(l["product_id"]), "qty": l["quantity"],
                              "price": str(l["unit_price"])} for l in o["lines"]],
                   "totals": {"subtotal": str(o["subtotal"]), "discount": str(o["discount_total"]),
                              "tax": str(o["tax_total"]), "shipping": str(o["shipping_total"]),
                              "grand": str(o["grand_total"])},
                   "currency": o["currency"]}
            f.write(json.dumps(doc, ensure_ascii=False) + "\n")
    with (folder / "marketplace_orders.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["order_ref", "buyer_email", "order_date_local", "sku", "qty", "item_price", "order_total"])
        for o in world.orders:
            if o["channel"] != "marketplace":
                continue
            email = cust[o["customer_id"]]["email"].strip()
            if rng.random() < 0.3:
                email = rng.choice([email.upper(), email.capitalize(), email.title()])
                variants += 1
            local = o["placed_at"].astimezone(ny).strftime("%m/%d/%Y %I:%M:%S %p")
            for l in o["lines"]:
                w.writerow([f"MKT-{o['order_id']}", email, local, sku(l["product_id"]), l["quantity"],
                            l["unit_price"], o["grand_total"]])
    return {"marketplace_timezone": MARKETPLACE_TZ,
            "dst_ambiguous_order_ids": world.extra["dst_order_ids"],
            "dst_note": "These two marketplace orders both show 11/02/2025 01:30:00 AM local; they are an hour apart in UTC.",
            "marketplace_email_case_variant_orders": variants,
            "mobile_note": "mobile export lower-cases emails; web keeps them as stored; marketplace keeps what the buyer typed"}


def write_level(world: World, level: str, out_root: Path, readme_text: str, with_csv: bool, with_postgres: bool):
    base = out_root / f"{level}-seed{world.seed}"
    if base.exists():
        shutil.rmtree(base)
    pub, priv = base / "public", base / "private"
    pub.mkdir(parents=True)
    priv.mkdir()
    tables = LEVEL_TABLES[level]
    write_sqlite(pub / "store.db", world, tables)
    if with_csv or with_postgres:
        (pub / "csv").mkdir()
        for t in tables:
            write_csv(pub / "csv" / f"{t}.csv", t, world.rows(t))
    if with_postgres:
        (pub / "postgres").mkdir()
        (pub / "postgres" / "01_schema.sql").write_text(schema_sql(tables), encoding="utf-8")
        (pub / "postgres" / "02_load.sql").write_text(load_sql(tables), encoding="utf-8")
        (pub / "docker-compose.yml").write_text(COMPOSE, encoding="utf-8")
    (pub / "README_DATA.md").write_text(readme_text, encoding="utf-8")
    (pub / "events").mkdir()
    with (pub / "events" / "order_events.jsonl").open("w", encoding="utf-8") as f:
        for e in world.events:
            f.write(e["raw"] + "\n")
    key = {"seed": world.seed, "scale": world.scale, "level": level,
           "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
           "row_counts": {t: len(world.rows(t)) for t in tables}, "checks": {}}
    visible = set(data_rule_ids(level)) | set(event_rule_ids(level))
    for check_id, (min_level, _, ids_are) in CHECKS.items():
        if check_id in visible:  # defects of concepts candidates don't see (tax, discounts...) stay internal
            key["checks"][check_id] = {"count": len(world.planted[check_id]), "ids_are": ids_are,
                                       "ids": world.planted[check_id]}
    if level in EXPORT_LEVELS:
        key["exports"] = write_exports(world, pub / "exports", random.Random(f"exports-{world.seed}"))
    state = event_state(world)
    key["event_state"] = {rid: state[rid] for rid in event_rule_ids(level) if rid in state}
    key["ml"] = world.extra["ml"]
    key["notes"] = {"long_title_product_id": world.extra["long_title_product_id"]}
    (priv / "answer_key.json").write_text(json.dumps(key, indent=2, ensure_ascii=False), encoding="utf-8")
    groups = [("data", {rid: world.planted.get(rid, []) for rid in data_rule_ids(level)}),
              ("events", {rid: world.planted[rid] if rid in world.planted else state[rid] for rid in event_rule_ids(level)})]
    write_acceptance_key(world, level, priv / "acceptance_key.json", groups)
    # The same answers in plain form, in the format a findings.json uses. Order Desk's provided API serves these.
    plain = {rid: ids for _, by_rule in groups for rid, ids in by_rule.items()}
    (priv / "expected_findings.json").write_text(json.dumps({"findings": plain}, indent=1, default=str),
                                                 encoding="utf-8")
    return base


def event_state(world: World) -> dict[str, list]:
    """Order state the feed implies, following the README rules (first delivery of each event_id, no damaged lines)."""
    status_of = dict(STATUS_BY_EVENT)
    seen, latest, captured, refunded = set(), {}, {}, {}
    for e in world.events:
        try:
            ev = json.loads(e["raw"])
        except json.JSONDecodeError:
            continue
        if not all(k in ev for k in ("event_id", "event_type", "order_id", "occurred_at")) or ev["event_type"] not in status_of:
            continue
        if ev["event_id"] in seen:
            continue
        seen.add(ev["event_id"])
        oid = ev["order_id"]
        if oid not in latest or ev["occurred_at"] >= latest[oid][0]:
            latest[oid] = (ev["occurred_at"], status_of[ev["event_type"]])
        if ev["event_type"] == "PaymentCaptured":
            captured[oid] = captured.get(oid, Decimal("0")) + Decimal(ev["payload"]["amount"])
        if ev["event_type"] == "RefundIssued":
            refunded[oid] = refunded.get(oid, Decimal("0")) + Decimal(ev["payload"]["amount"])
    return {"order_status": sorted([oid, st] for oid, (_, st) in latest.items()),
            "order_captured_total": sorted([oid, str(v.quantize(CENT))] for oid, v in captured.items()),
            "order_refunded_total": sorted([oid, str(v.quantize(CENT))] for oid, v in refunded.items())}


def canonical_id(x) -> str:
    """Shared with dqcheck: ints as decimal text, strings as-is, multi-part ids joined with '|'."""
    if isinstance(x, list):
        return "|".join(canonical_id(e) for e in x)
    return str(x)


def write_acceptance_key(world: World, level: str, path: Path, groups):
    """Hashed key for dqcheck: every rule id for the level, with expected ids hashed so the file doesn't read as answers."""
    salt = hashlib.sha256(f"dqcheck-{world.seed}-{level}".encode()).hexdigest()[:16]
    rules = {}
    for group, by_rule in groups:
        for rid, ids in by_rule.items():
            hashes = sorted(hashlib.sha256(f"{salt}:{canonical_id(i)}".encode()).hexdigest()[:20] for i in ids)
            rules[rid] = {"group": group, "count": len(ids), "hashes": hashes}
    doc = {"format": 1, "seed": world.seed, "level": level, "salt": salt, "order": list(rules), "rules": rules}
    path.write_text(json.dumps(doc, indent=1), encoding="utf-8")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--seed", type=int, required=True, help="change every hiring round")
    ap.add_argument("--level", default="all", choices=LEVELS + ["all"])
    ap.add_argument("--out", default="out")
    ap.add_argument("--scale", type=float, default=1.0, help="1.0 = ~50k orders; 0.2 for quick tests")
    ap.add_argument("--fixed-counts", action="store_true", help="use the base defect counts instead of seed-varied ones")
    ap.add_argument("--with-csv", action="store_true", help="also write every table as CSV")
    ap.add_argument("--with-postgres", action="store_true", help="also write CSVs plus a Postgres schema/loader and docker-compose.yml")
    args = ap.parse_args()
    world = World(args.seed, args.scale, args.fixed_counts).build()
    levels = LEVELS if args.level == "all" else [args.level]
    has_csv = args.with_csv or args.with_postgres
    for lvl in levels:
        readme = candidate_readme(lvl, LEVEL_TABLES[lvl], lvl in EXPORT_LEVELS, has_csv, args.with_postgres)
        path = write_level(world, lvl, Path(args.out), readme, args.with_csv, args.with_postgres)
        print(f"wrote {path}")
    print("planted:", ", ".join(f"{k}={len(v)}" for k, v in world.planted.items()))


if __name__ == "__main__":
    main()

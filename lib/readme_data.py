"""Builds the candidate-facing README_DATA.md. No defects are described here, only the rules.

scoped_readme() writes a README that mentions only what one candidate's exercise uses: the tables in their
store.db, the rules in scope and, if they get it, the event feed. Nothing about other grades or exercises.
"""
from __future__ import annotations

TABLE_DOCS = {
    "customers": "Store accounts. `email` is the login; `status` is `active` or `closed`.",
    "products": "The catalog. `status` is `active` or `discontinued`.",
    "orders": "One row per order. All money columns are stored as they were calculated at checkout.",
    "order_lines": "The items in an order.",
    "payments": "Payment attempts. `status` is `captured` or `failed`.",
    "warehouses": "Fulfilment centres.",
    "inventory": "Stock per product per warehouse. Available stock = `on_hand - reserved`.",
    "shipments": "Parcels. An order can ship in more than one parcel. `delivered_at` is empty until delivery.",
    "shipment_lines": "Which order lines went in which parcel.",
    "returns": "Return requests for an order line. `received_at` is empty until the item arrives back.",
}
TABLE_ORDER = list(TABLE_DOCS)

# rule id -> (rule text, what to report). One sentence per rule id, so any subset reads naturally.
RULES = {
    "duplicate_customer_email": (
        "Each customer's email is unique, ignoring upper/lower case and spaces at either end.",
        "`customer_id` of each account whose email matches an account with a lower `customer_id`"),
    "order_line_orphan_product": ("Every order line refers to a product that exists.", "`[order_id, line_no]`"),
    "order_line_nonpositive_quantity": ("Every order line's `quantity` is at least 1.", "`[order_id, line_no]`"),
    "order_line_total_mismatch": ("`line_total = quantity x unit_price`.", "`[order_id, line_no]`"),
    "order_subtotal_mismatch": ("`subtotal` = the sum of the order's `line_total` values.", "`order_id`"),
    "order_grand_total_mismatch": (
        "`grand_total = subtotal - discount_total + tax_total + shipping_total`. (Discount, tax and shipping are "
        "stored amounts: you don't need to work them out.)", "`order_id`"),
    "payment_captured_exceeds_total": (
        "A `captured` payment can't be more than the order's `grand_total`. Compare the amounts as stored, whatever "
        "the payment's `currency`.", "`payment_id`"),
    "payment_currency_mismatch": ("Every payment uses the order's currency.", "`payment_id`"),
    "shipment_before_payment": (
        "An order can't ship before its payment is captured. Report a shipment if its order has no `captured` "
        "payment, or if its `shipped_at` is earlier than the captured payment's `created_at` (the same second is "
        "fine). An order has at most one captured payment; failed payments don't count.", "`shipment_id`"),
    "delivery_before_shipment": ("`delivered_at`, when present, is not earlier than `shipped_at`.", "`shipment_id`"),
    "return_outside_window": (
        "A return must be requested within 30 days of the delivery of the parcel that contained its line. Report it "
        "if `requested_at` is more than 30 x 24 hours after that parcel's `delivered_at`; exactly 30 days is still "
        "in time. Each order line ships in one parcel, and every returned line has been delivered.", "`return_id`"),
    "inventory_negative_available": ("Available stock (`on_hand - reserved`) is never below zero.",
                                     "`[product_id, warehouse_id]`"),
}
MONEY_RULES = {"order_line_total_mismatch", "order_subtotal_mismatch", "order_grand_total_mismatch",
               "payment_captured_exceeds_total"}

EVENT_RULES = {
    "event_malformed": "line number (1 = first line) of each line that isn't valid JSON, is missing `event_id`, `event_type`, `order_id` or `occurred_at`, or has an unknown `event_type`",
    "event_duplicate": "`event_id` of each event delivered more than once (list it once)",
    "order_status": "`[order_id, status]` for every order in the feed, using the status rule above",
    "event_out_of_order": "`order_id` of each order where an event arrived after another event of that order that occurred later (count each `event_id` only the first time it arrives; skip malformed lines)",
    "order_captured_total": "`[order_id, amount]` for every order with a `PaymentCaptured` event: the sum of their `payload.amount`, as a string with two decimals such as `\"243.29\"`",
    "order_refunded_total": "`[order_id, amount]` for every order with a `RefundIssued` event: the sum of their `payload.amount`, as a string with two decimals",
}
STATUS_BY_EVENT = [("OrderPlaced", "placed"), ("PaymentFailed", "payment_failed"), ("PaymentCaptured", "paid"),
                   ("OrderCancelled", "cancelled"), ("OrderShipped", "shipped"), ("OrderDelivered", "delivered"),
                   ("ReturnRequested", "return_requested"), ("RefundIssued", "refunded")]
RANK = {"intern": 0, "fresh-graduate": 1, "engineer": 2, "senior-engineer": 3}

OPEN_DB = {
    "python": ("Python", "`import sqlite3` (built in)"),
    "typescript": ("TypeScript / JavaScript", "`import { DatabaseSync } from 'node:sqlite'` (built in, Node 22.13 or later)"),
    "go": ("Go", "`modernc.org/sqlite` (pure Go, no C compiler needed)"),
    "java": ("Java", "`org.xerial:sqlite-jdbc` (one Maven/Gradle dependency)"),
}


def scoped_readme(tables: list[str], rules: list[str], event_rules: list[str], *, money_advice: bool = True,
                  language: str | None = None, has_csv: bool = False, has_postgres: bool = False) -> str:
    """README_DATA.md for exactly these tables, data rules and feed rules, in the order given."""
    tables = [t for t in TABLE_ORDER if t in tables]
    rules = [r for r in RULES if r in rules]
    event_rules = [r for r in EVENT_RULES if r in event_rules]
    out = ["# Store dataset", "",
           "Synthetic data for a fictional online store, covering **November 2025 to October 2026**. Every name, "
           "email, phone number and address is made up.", ""]
    if tables:
        langs = [language] if language in OPEN_DB else list(OPEN_DB)
        out += ["## Getting at the data", "",
                "Everything is in one SQLite file, **`store.db`**. There is no database server to install or start: "
                "open the file from your code.", "",
                "| Language | How to open `store.db` |", "|---|---|"]
        out += [f"| {OPEN_DB[l][0]} | {OPEN_DB[l][1]} |" for l in langs]
        out += ["", "To browse it by hand, the `sqlite3` command-line tool (preinstalled on macOS and most Linux) or "
                "any SQLite viewer works.", ""]
        if has_csv:
            out += ["Every table is also in `csv/` (one CSV per table, with a header row) if you'd rather load it "
                    "elsewhere.", ""]
        if has_postgres:
            out += ["Prefer Postgres? `docker compose up -d` starts Postgres 16 on `localhost:5432` (database, user "
                    "and password are all `shop`) and loads every table on first start. `docker compose down -v` "
                    "resets it.", ""]
        out += ["### How values are stored", ""]
        out += ["- **Money** is stored as **text with exactly two decimals** (for example `113.99`), because "
                "SQLite has no exact decimal type. Orders are in USD; each payment records its own `currency`." + (" Convert to exact decimals or whole cents before doing "
                                                       "arithmetic; floating-point numbers will give you wrong answers."
                                                       if money_advice else "")]
        out += ["- **Timestamps** are UTC, stored as text in one fixed format: `YYYY-MM-DDTHH:MM:SSZ`.",
                "- **True/false** columns are `1`/`0`. Empty values are `NULL`.",
                "- Foreign keys are **not** enforced. That's on purpose.", "",
                "## Tables", ""]
        out += [f"- **`{t}`**: {TABLE_DOCS[t]}" for t in tables]
        out += ["", "Run `.schema` in the `sqlite3` tool (or read `sqlite_master`) to see every column.", ""]
    if rules:
        out += ["## Business rules", "",
                "Each rule has an id in brackets, used when you report problems (see *Reporting findings* below).", ""]
        if "order_grand_total_mismatch" in rules and "order_subtotal_mismatch" in rules:
            out += ["Rules use the values **as stored**: the grand-total rule uses the order's stored `subtotal`, "
                    "even when the subtotal is itself wrong, so each mistake is reported once.", ""]
        out += [f"{n}. {RULES[r][0]} [`{r}`]" for n, r in enumerate(rules, start=1)]
        out += [""]
    if event_rules:
        out += ["## Event feed", "",
                "`events/order_events.jsonl` holds every event that happened from **2026-10-18** onward, one JSON "
                "object per line, in the order they were **received**. Orders placed earlier show up partway through "
                "their life. Each event has `event_id`, `event_type`, `order_id`, `occurred_at`, `source` and "
                "`payload`.", "",
                "Event types: " + ", ".join(f"`{e}`" for e, _ in STATUS_BY_EVENT) + ".", "",
                "Delivery is at-least-once, and events are not guaranteed to arrive in the order they occurred. Some "
                "lines may be damaged.", ""]
        if "order_status" in event_rules:
            out += ["**Order status from the feed:** an order's status comes from its event with the latest "
                    "`occurred_at` (if two share a time, the one received later wins). Ignore damaged lines and "
                    "repeated deliveries. " + ", ".join(f"`{e}` → `{st}`" for e, st in STATUS_BY_EVENT) + ".", ""]
    reported = rules + event_rules
    if reported:
        ex = reported[:2]
        out += ["## Reporting findings", "",
                "Report problems as one JSON document in this shape:", "", "```json", "{", '  "findings": {']
        out += [f'    "{r}": []' + ("," if i < len(ex) - 1 else "") for i, r in enumerate(ex)]
        out += ["  }", "}", "```", "",
                "- One key per rule you checked. An empty list means \"I checked and found nothing\". Leave out rules "
                "you didn't implement.",
                "- Ids that have more than one part are a JSON array in the order shown below. Report each id once.", "",
                "| Rule id | Report |", "|---|---|"]
        out += [f"| `{r}` | {RULES[r][1]} |" for r in rules]
        out += [f"| `{r}` | {EVENT_RULES[r]} |" for r in event_rules]
        out += [""]
    return "\n".join(out)


def data_rule_ids(level: str) -> list[str]:
    """Every grade uses the same store: all data rule ids."""
    return list(RULES)


def event_rule_ids(level: str) -> list[str]:
    return list(EVENT_RULES)


def rule_catalog(level: str) -> list[str]:
    return data_rule_ids(level) + event_rule_ids(level)


def candidate_readme(level: str, tables: list[str], exports: bool, has_csv: bool = False, has_postgres: bool = False) -> str:
    """The full README for a generated grade folder (out/<grade>-seed<seed>/public): everything in it."""
    return scoped_readme(tables, list(RULES), list(EVENT_RULES), money_advice=RANK[level] <= RANK["fresh-graduate"],
                         has_csv=has_csv, has_postgres=has_postgres)

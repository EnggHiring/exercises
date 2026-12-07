"""Builds one candidate's exercise folder: the same folder whether a candidate makes it themselves from the public
exercises repo (exercise.py there) or an interviewer builds a zip in the private kit (make_candidate_zip.py).

  profile()       what one exercise uses: tables, rules, starters, whether the acceptance check applies
  generate()      runs the data generator (shopgen.py) for a seed
  assemble()      writes the folder: README, guide, notes, starters, data, check tool, git repo
  install_data()  puts a generated dataset into a folder, replacing what's there (also used for fresh data)

Standard library only. Python 3.9+.
"""
from __future__ import annotations

import json
import re
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path

from readme_data import scoped_readme

LANGUAGES = ["python", "typescript", "go", "java"]
EXERCISES = {"order-audit": ["intern", "fresh-graduate", "engineer", "senior-engineer"], "event-processor": ["intern", "fresh-graduate", "engineer", "senior-engineer"], "order-desk": ["engineer"]}
TRACKS = ["frontend", "backend", "fullstack"]
ALL_TABLES = ["customers", "products", "orders", "order_lines", "payments", "warehouses", "inventory",
              "shipments", "shipment_lines", "returns"]
ALL_RULES = ["duplicate_customer_email", "order_line_orphan_product", "order_line_nonpositive_quantity",
             "order_line_total_mismatch", "order_subtotal_mismatch", "order_grand_total_mismatch",
             "payment_captured_exceeds_total", "payment_currency_mismatch", "shipment_before_payment",
             "delivery_before_shipment", "return_outside_window", "inventory_negative_available"]
ALL_FEED = ["event_malformed", "event_duplicate", "order_status", "event_out_of_order", "order_captured_total",
            "order_refunded_total"]
BACKEND_STARTER = "starters/backend/{lang}"
SETTINGS = ".exercise.json"  # in the candidate's folder: which exercise it is, so fresh data can be made later

# Data is never committed: it's large, and the seed recreates it exactly.
GITIGNORE = ["data/*", "!data/README_DATA.md", "acceptance_key.json", "__pycache__/", ".venv/", "node_modules/",
             "target/", "dist/", ".DS_Store"]


def profile(exercise: str, level: str, track: str | None) -> dict:
    """Exactly what one exercise uses. Anything not listed here stays out of the folder."""
    base = dict(tables=[], rules=[], feed=[], check=None, language=False, folders=[], readme=f"{exercise}/{level}.md",
                solution=f"{exercise}/solutions/{level}", api_findings=False)
    if exercise == "order-audit":
        base.update(tables=ALL_TABLES, rules=ALL_RULES, check="file")
        if level == "intern":
            base.update(tables=["customers", "products", "orders", "order_lines"],
                        rules=["duplicate_customer_email", "order_line_orphan_product", "order_line_nonpositive_quantity",
                               "order_line_total_mismatch", "order_subtotal_mismatch", "order_grand_total_mismatch"])
        if level == "engineer":
            base.update(check="url", language=True, folders=[(BACKEND_STARTER, "service")])
        if level == "senior-engineer":
            base.update(check="url", language=True, folders=[("order-audit/senior-engineer-starter/{lang}", "audit")])
    elif exercise == "event-processor":
        feed = {"intern": ["event_malformed", "event_duplicate"],
                "fresh-graduate": ["event_malformed", "event_duplicate", "order_status"]}.get(level, ALL_FEED)
        base.update(feed=feed, check="file")
        if level == "senior-engineer":
            base.update(language=True, folders=[("event-processor/senior-engineer-starter/{lang}", "processor")])
    elif exercise == "order-desk":
        base["readme"] = f"fullstack/engineer-{track}.md"
        base["solution"] = f"fullstack/solutions/{track}"
        if track == "frontend":
            base.update(tables=["customers", "products", "orders", "order_lines", "payments", "shipments"],
                        rules=["order_line_orphan_product", "order_line_nonpositive_quantity", "order_line_total_mismatch",
                               "order_subtotal_mismatch", "order_grand_total_mismatch", "delivery_before_shipment",
                               "payment_captured_exceeds_total", "payment_currency_mismatch"],
                        folders=[("fullstack/api", "api"), ("starters/web", "web")], api_findings=True)
        elif track == "backend":
            base.update(tables=["products", "orders", "order_lines", "payments", "shipments", "shipment_lines", "returns"],
                        rules=["order_grand_total_mismatch", "payment_captured_exceeds_total", "shipment_before_payment",
                               "return_outside_window"],
                        check="url", language=True, folders=[(BACKEND_STARTER, "api")])
        else:
            base.update(tables=["products", "orders", "order_lines", "payments"],
                        rules=["order_grand_total_mismatch", "payment_captured_exceeds_total"],
                        check="url", language=True, folders=[(BACKEND_STARTER, "api"), ("starters/web", "web")])
    return base


def render_guide(template: str, flags: set[str]) -> str:
    """Keep only the sections whose <!-- if x --> conditions hold, then renumber ordered lists."""
    out, stack = [], []
    for line in template.splitlines():
        m = re.match(r"\s*<!--\s*if\s+(!?)([\w-]+)\s*-->\s*$", line)
        if m:
            stack.append((m.group(2) in flags) != (m.group(1) == "!"))
            continue
        if re.match(r"\s*<!--\s*end\s*-->\s*$", line):
            stack.pop()
            continue
        if all(stack):
            out.append(line)
    text = "\n".join(out)
    text = re.sub(r"\A<!--.*?-->\n", "", text, flags=re.S)  # the template's own comment
    text = re.sub(r"\n{3,}", "\n\n", text)
    lines, n = text.splitlines(), 0
    for i, line in enumerate(lines):  # renumber "1. 2. 4." into "1. 2. 3." after sections were removed
        m = re.match(r"^(\d+)\. ", line)
        if m:
            n += 1
            lines[i] = f"{n}. " + line[m.end():]
        elif line.strip() and not line.startswith(" "):
            n = 0
    return "\n".join(lines).strip() + "\n"


def run(cmd: list, **kw):
    return subprocess.run(cmd, check=True, **kw)


def generate(shopgen: Path, seed: int, level: str, work: Path) -> Path:
    """Generate one dataset into work/; returns its folder (public/ and private/ inside)."""
    run([sys.executable, str(shopgen), "--seed", str(seed), "--level", level, "--out", str(work)],
        stdout=subprocess.DEVNULL)
    return work / f"{level}-seed{seed}"


def scoped_key(gen: Path, p: dict) -> dict | None:
    """The acceptance key, cut down to the rules this exercise uses."""
    if not p["check"]:
        return None
    key = json.loads((gen / "private" / "acceptance_key.json").read_text())
    scope = [r for r in key["order"] if r in set(p["rules"]) | set(p["feed"])]
    key["rules"] = {r: key["rules"][r] for r in scope}
    key["order"] = scope
    return key


def api_findings(db: Path, gen: Path, rules: list[str]) -> dict:
    """For Order Desk's provided API: each rule's findings with the order each belongs to, from the generator's
    answers. The API serves these; it doesn't work out the rules itself."""
    plain = json.loads((gen / "private" / "expected_findings.json").read_text())["findings"]
    con = sqlite3.connect(db)
    order_of = {"payment": dict(con.execute("SELECT payment_id, order_id FROM payments")),
                "shipment": dict(con.execute("SELECT shipment_id, order_id FROM shipments"))}
    con.close()
    out = {}
    for rule in rules:
        items = []
        for i in plain.get(rule, []):
            if isinstance(i, list):  # [order_id, line_no]
                oid = i[0]
            elif rule.startswith("payment_"):
                oid = order_of["payment"][i]
            elif rule in ("shipment_before_payment", "delivery_before_shipment"):
                oid = order_of["shipment"][i]
            else:
                oid = i
            items.append({"id": i, "order_id": oid})
        out[rule] = items
    return out


def install_data(dest: Path, gen: Path, p: dict, seed: int | None = None) -> dict | None:
    """Put a generated dataset into dest/data (replacing any data there, but not README_DATA.md) and return the
    scoped acceptance key. Records the seed in data/SEED when given."""
    data = dest / "data"
    data.mkdir(parents=True, exist_ok=True)
    for f in data.iterdir():
        if f.name != "README_DATA.md":
            shutil.rmtree(f) if f.is_dir() else f.unlink()
    if p["tables"]:
        db = data / "store.db"
        shutil.copy(gen / "public" / "store.db", db)
        con = sqlite3.connect(db)
        for (t,) in con.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall():
            if t not in p["tables"]:
                con.execute(f"DROP TABLE {t}")
        con.commit()
        con.execute("VACUUM")
        con.close()
        if p["api_findings"]:
            (data / "api_findings.json").write_text(json.dumps(api_findings(db, gen, p["rules"])))
    if p["feed"]:
        shutil.copytree(gen / "public" / "events", data / "events")
    if seed is not None:
        (data / "SEED").write_text(f"{seed}\n")
    return scoped_key(gen, p)


def assemble(dest: Path, gen: Path, ex_root: Path, dqcheck: Path, exercise: str, level: str, track: str | None,
             language: str | None, guide_flags: set[str] = frozenset(),
             seed: int | None = None) -> tuple[dict, dict | None]:
    """Write a candidate's folder at dest (which must not exist) as a git repo with one first commit.
    Returns (profile, scoped acceptance key or None)."""
    p = profile(exercise, level, track)
    dest.mkdir(parents=True)
    shutil.copy(ex_root / p["readme"], dest / "README.md")
    flags = set(guide_flags)
    if p["tables"]:
        flags.add("db")
    if p["check"]:
        flags |= {"check", f"check-{p['check']}"}
    (dest / "CANDIDATE_GUIDE.md").write_text(render_guide((ex_root / "CANDIDATE_GUIDE.md").read_text(), flags))
    for src, to in p["folders"]:
        shutil.copytree(ex_root / src.format(lang=language), dest / to, ignore=shutil.ignore_patterns(
            "node_modules", "target", "dist", ".venv", "__pycache__", "*.db", "findings.json", "*.jsonl"))
    (dest / "data").mkdir()
    (dest / "data" / "README_DATA.md").write_text(scoped_readme(
        p["tables"], p["rules"], p["feed"], money_advice=level in ("intern", "fresh-graduate"), language=language))
    key = install_data(dest, gen, p, seed)
    if p["check"]:
        (dest / "tools").mkdir()
        shutil.copy(dqcheck, dest / "tools" / "dqcheck.py")
    ignore = list(GITIGNORE)
    if exercise == "event-processor":
        ignore += ["deadletter.jsonl", "notifications.jsonl", "*.state"]
    (dest / ".gitignore").write_text("\n".join(ignore) + "\n")
    (dest / SETTINGS).write_text(json.dumps({"exercise": exercise, "level": level, "track": track,
                                             "language": language}, indent=1) + "\n")
    git = ["git", "-C", str(dest), "-c", "user.name=Exercise", "-c", "user.email=exercise@example.invalid",
           "-c", "commit.gpgsign=false"]
    run(["git", "init", "-q", "-b", "main", str(dest)])
    run(git + ["add", "-A"])
    run(git + ["commit", "-q", "-m", "Exercise starting point"])
    return p, key

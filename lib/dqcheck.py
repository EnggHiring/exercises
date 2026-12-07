#!/usr/bin/env python3
"""
dqcheck.py: scores a candidate's findings.json against the round's acceptance key.
The candidate runs it on their laptop in the interview session. Standard library only, Python 3.9+.

  python3 dqcheck.py findings -key acceptance_key.json -file findings.json
  python3 dqcheck.py findings -key acceptance_key.json -url http://localhost:8080/findings
"""
import argparse
import hashlib
import json
import re
import sys
import urllib.request
from decimal import Decimal

DIGITS = re.compile(r"^-?[0-9]+$")


def canonical(v):
    if isinstance(v, bool) or v is None:
        raise ValueError(f"{v!r} is not an id")
    if isinstance(v, int):
        return str(v)
    if isinstance(v, Decimal):
        return str(int(v)) if v == v.to_integral_value() and abs(v) < Decimal("1e15") else str(v)
    if isinstance(v, str):
        return str(int(v)) if DIGITS.match(v) else v
    if isinstance(v, list):
        if any(isinstance(e, list) for e in v):
            raise ValueError("ids can't contain nested arrays")
        return "|".join(canonical(e) for e in v)
    if isinstance(v, dict):
        raise ValueError("multi-part ids must be arrays like [order_id, line_no], not objects")
    raise ValueError(f"unsupported id value {v!r}")


def main() -> int:
    ap = argparse.ArgumentParser(prog="dqcheck.py")
    sub = ap.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("findings")
    f.add_argument("-key", default="acceptance_key.json")
    f.add_argument("-file")
    f.add_argument("-url")
    f.add_argument("-show", type=int, default=5)
    a = ap.parse_args()
    if bool(a.file) == bool(a.url):
        print("give exactly one of -file or -url", file=sys.stderr)
        return 2
    key = json.load(open(a.key, encoding="utf-8"))
    try:
        if a.file:
            raw = open(a.file, encoding="utf-8").read()
        else:
            with urllib.request.urlopen(a.url, timeout=60) as resp:
                raw = resp.read().decode("utf-8")
        doc = json.loads(raw, parse_float=Decimal)
        findings = doc["findings"]
        assert isinstance(findings, dict)
    except Exception as e:  # noqa: BLE001
        print(f"couldn't read findings: {e}", file=sys.stderr)
        return 2

    salt = key["salt"]
    group_of = {r: key["rules"][r].get("group", "data") for r in key["order"]}
    active = {group_of[r] for r in key["order"] if r in findings}
    groups = [g for g in dict.fromkeys(group_of[r] for r in key["order"]) if g in active]
    total_ok = total_exp = total_fa = reported = full = available = 0
    lines, notes, failed = [], [], False
    for rule in key["order"]:
        k = key["rules"][rule]
        if group_of[rule] not in active:
            continue
        available += 1
        if rule not in findings:
            lines.append(f"{rule:34} {'':>8} {'':>8} {'':>7} {'':>7}   not reported")
            continue
        reported += 1
        want, seen, ok, fa, rep = set(k["hashes"]), set(), 0, [], 0
        for id_ in findings[rule]:
            try:
                c = canonical(id_)
            except ValueError as e:
                print(f"rule {rule}, id {json.dumps(id_, default=str)}: {e}", file=sys.stderr)
                return 2
            h = hashlib.sha256(f"{salt}:{c}".encode()).hexdigest()[:20]
            if h in seen:
                rep += 1
                continue
            seen.add(h)
            if h in want:
                ok += 1
            else:
                fa.append(json.dumps(id_, default=str, separators=(",", ":")))
        missed = k["count"] - ok
        passed = missed == 0 and not fa
        full += passed
        failed |= not passed
        result = "PASS" if passed else ("FAIL" if ok == 0 and k["count"] > 0 else "PARTIAL")
        lines.append(f"{rule:34} {k['count']:>8} {ok:>8} {missed:>7} {len(fa):>7}   {result}")
        total_ok, total_exp, total_fa = total_ok + ok, total_exp + k["count"], total_fa + len(fa)
        if fa:
            shown = fa if a.show < 0 else fa[: a.show]
            more = f" ... and {len(fa) - len(shown)} more" if len(shown) < len(fa) else ""
            notes.append(f"  {rule}: {len(fa)} reported id(s) aren't expected: {' '.join(shown)}{more}")
        if rep:
            notes.append(f"  {rule}: {rep} id(s) were reported more than once")
        if missed:
            notes.append(f"  {rule}: {missed} expected id(s) missing (the key doesn't say which)")

    print(f"dqcheck.py   level {key['level']}   seed {key['seed']}\nsource: {a.file or a.url}\n")
    if not groups:
        print("The findings don't use any rule id from this key. Check the rule names against the README.")
        return 1
    print(f"{'rule':34} {'expected':>8} {'correct':>8} {'missed':>7} {'extra':>7}   result")
    print("-" * 82)
    print("\n".join(lines))
    print("-" * 82)
    recall = 100 * total_ok / total_exp if total_exp else 100.0
    precision = 100 * total_ok / (total_ok + total_fa) if (total_ok + total_fa) else 100.0
    print(f"rules reported: {reported} of {available} ({', '.join(groups)})   fully correct: {full}   "
          f"recall: {recall:.1f}%   precision: {precision:.1f}%")
    if notes:
        print("\nThings to look at together:")
        print("\n".join(notes))
    unknown = sorted(set(findings) - set(key["rules"]))
    if unknown:
        print(f"\nUnknown rule ids (typo?): {', '.join(unknown)}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())

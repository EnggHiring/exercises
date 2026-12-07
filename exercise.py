#!/usr/bin/env python3
"""
Set up your coding exercise, with data generated on your laptop.

  python3 exercise.py start

asks which exercise, grade and language we tell you in the coding session, then creates your exercise folder next
to this repo: a git repo with the README, the starter code, your own data and the acceptance check. Or pass them:

  python3 exercise.py start --exercise order-audit --level engineer --language go

Fresh data for an existing folder (we'll ask for this near the end of the coding session, with a seed we give you):

  python3 exercise.py new-data ../order-audit-engineer --seed 4821

Standard library only. Needs Python 3.9+ and git.
"""
from __future__ import annotations

import argparse
import json
import secrets
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "lib"))

from workspace import EXERCISES, LANGUAGES, SETTINGS, TRACKS, assemble, generate, install_data, profile  # noqa: E402

SHOPGEN = ROOT / "lib" / "shopgen.py"
DQCHECK = ROOT / "lib" / "dqcheck.py"


def ask(prompt: str, choices: list[str]) -> str:
    for i, c in enumerate(choices, start=1):
        print(f"  {i}. {c}")
    while True:
        a = input(f"{prompt} [1-{len(choices)}]: ").strip()
        if a.isdigit() and 1 <= int(a) <= len(choices):
            return choices[int(a) - 1]
        if a in choices:
            return a


def new_seed() -> int:
    return secrets.randbelow(1_000_000_000)


def write_key(dest: Path, key: dict | None) -> None:
    if key:
        (dest / "acceptance_key.json").write_text(json.dumps(key, indent=1) + "\n")


def start(a, after=None) -> int:
    exercise = a.exercise or ask("Exercise", list(EXERCISES))
    levels = EXERCISES[exercise]
    level = a.level or (levels[0] if len(levels) == 1 else ask("Grade", levels))
    if level not in levels:
        sys.exit(f"{exercise} has no {level} exercise (available: {', '.join(levels)})")
    track = (a.track or ask("Order Desk track", TRACKS)) if exercise == "order-desk" else None
    p = profile(exercise, level, track)
    language = (a.language or ask("Language", LANGUAGES)) if p["language"] else None
    name = "-".join(x for x in [exercise, level, track] if x)
    dest = Path(a.out).expanduser().resolve() if a.out else ROOT.parent / name
    if dest.exists():
        sys.exit(f"{dest} already exists. Choose another place with --out, or delete it to start again.")
    if ROOT in dest.parents:
        sys.exit("Put your exercise outside this repo (--out), so it's a git repo of its own.")
    if shutil.which("git") is None:
        sys.exit("git is needed: install it, then run this again")
    seed = a.seed if a.seed is not None else new_seed()
    work = Path(tempfile.mkdtemp())
    try:
        print(f"Generating your data (seed {seed}, about 30 seconds)...")
        gen = generate(SHOPGEN, seed, level, work)
        p, key = assemble(dest, gen, ROOT / "exercises", DQCHECK, exercise, level, track, language, seed=seed)
        write_key(dest, key)
        if after:
            after(dest, gen, p)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    print(f"\nReady: {dest}")
    print("  Start with CANDIDATE_GUIDE.md, then README.md.")
    return 0


def new_data(a, after=None) -> int:
    dest = Path(a.folder).expanduser().resolve()
    settings = dest / SETTINGS
    if not settings.exists():
        sys.exit(f"{dest} isn't an exercise folder (it has no {SETTINGS})")
    s = json.loads(settings.read_text())
    p = profile(s["exercise"], s["level"], s.get("track"))
    seed = a.seed if a.seed is not None else new_seed()
    work = Path(tempfile.mkdtemp())
    try:
        print(f"Generating new data (seed {seed}, about 30 seconds)...")
        gen = generate(SHOPGEN, seed, s["level"], work)
        write_key(dest, install_data(dest, gen, p, seed))
        if after:
            after(dest, gen, p)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    print(f"Done: {dest / 'data'} now has the data for seed {seed}.")
    if p["check"]:
        print("acceptance_key.json was replaced too. Re-run your code before the check: your old results are for the "
              "old data.")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("start", help="create your exercise folder")
    s.add_argument("--exercise", choices=list(EXERCISES))
    s.add_argument("--level", choices=["intern", "fresh-graduate", "engineer", "senior-engineer"])
    s.add_argument("--track", choices=TRACKS, help="Order Desk only")
    s.add_argument("--language", choices=LANGUAGES, help="for exercises with a starter")
    s.add_argument("--out", help="where to create it (default: next to this repo)")
    s.add_argument("--seed", type=int, help="default: a random one")
    n = sub.add_parser("new-data", help="replace an exercise folder's data with fresh data")
    n.add_argument("folder")
    n.add_argument("--seed", type=int, help="default: a random one")
    a = ap.parse_args()
    return start(a) if a.cmd == "start" else new_data(a)


if __name__ == "__main__":
    sys.exit(main())

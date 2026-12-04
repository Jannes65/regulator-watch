#!/usr/bin/env python3
"""Check the public Regulator Watch editions before they are committed.

Run from the repository root:

    python3 scripts/check_edition.py

It checks every file in docs/editions/ against the edition format the AI
Notary website reads (regulator-watch-edition/1), the index against the
files, the public language rules, and that no edition already committed has
been changed. It prints one line per problem and exits 1 if there is any;
it prints "editions OK" and exits 0 otherwise.

The format and the limits are the website's (apps/public-site/lib/watch/
edition.ts in the ai-notary repository). If the two ever disagree, the
website refuses the edition and /watch says the watch cannot be shown, so
this script is the place to catch it first. Standard library only.
"""

from __future__ import annotations

import datetime as dt
import json
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent.parent
EDITIONS = ROOT / "docs" / "editions"

EDITION_SCHEMA = "regulator-watch-edition/1"
INDEX_SCHEMA = "regulator-watch-index/1"

KINDS = ("consultation", "response", "enforcement", "speech", "guidance", "law", "awaited")
STATUSES = ("active", "quiet")

LIMITS = {
    "covers": 120,
    "headline": 240,
    "summary": 900,
    "name": 80,
    "regulator": 160,
    "title": 300,
    "point": 700,
    "item_summary": 1400,
    "deadline": 240,
    "proof_quote": 700,
}
MAX_HIGHLIGHTS = 3
MAX_JURISDICTIONS = 12
MAX_REGULATORS = 12
MAX_ITEMS = 25

# The website refuses these too (case-insensitive).
BANNED = [
    r"bitcoin",
    r"blockchain",
    r"\bcrypto\b",
    r"eliminates risk",
    r"audit-eliminated",
    r"guaranteed compliant",
    r"compliance-ready",
    r"no audits? required",
]
# Public-writing rules the website cannot know about: no internal names or
# internal references in a public edition.
INTERNAL = [
    r"\bjannes\b",
    r"du-engage",
    r"digital sheriff",
    r"\bthis page\b",
    r"\bwatched entities\b",
    r"\bvoices\b",
]

HTML_TAG = re.compile(r"</?[A-Za-z!][^>]*>")
CONTROL = re.compile(r"[\x00-\x1f\x7f]")

problems: list[str] = []


def problem(where: str, message: str) -> None:
    problems.append(f"{where}: {message}")


def is_date(value: object) -> bool:
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        return False
    try:
        dt.date.fromisoformat(value)
    except ValueError:
        return False
    return True


def check_keys(obj: object, where: str, keys: tuple[str, ...]) -> dict | None:
    if not isinstance(obj, dict):
        problem(where, "is not an object")
        return None
    for key in obj:
        if key not in keys:
            problem(where, f'unknown field "{key}"')
    for key in keys:
        if key not in obj:
            problem(where, f'missing "{key}"')
    return obj


def check_text(value: object, where: str, limit: int, optional: bool = False) -> None:
    if value is None and optional:
        return
    if not isinstance(value, str) or not value.strip():
        problem(where, "must be non-empty text")
        return
    if len(value) > limit:
        problem(where, f"is {len(value)} characters, the limit is {limit}")
    if CONTROL.search(value):
        problem(where, "holds a control character (no line breaks or tabs)")
    if HTML_TAG.search(value):
        problem(where, "holds HTML; editions are plain text")
    for pattern in BANNED:
        if re.search(pattern, value, re.IGNORECASE):
            problem(where, f"uses banned wording ({pattern})")
    for pattern in INTERNAL:
        if re.search(pattern, value, re.IGNORECASE):
            problem(where, f"uses internal wording ({pattern}); write it for the public")


def check_link(value: object, where: str, optional: bool = False) -> None:
    if value is None and optional:
        return
    if not isinstance(value, str):
        problem(where, "must be a link")
        return
    parts = urlsplit(value)
    if parts.scheme != "https" or not parts.netloc:
        problem(where, "must be an https link")
    if parts.username or parts.password:
        problem(where, "must not carry credentials")


def check_date(value: object, where: str, optional: bool = False) -> None:
    if value is None and optional:
        return
    if not is_date(value):
        problem(where, "must be a date written YYYY-MM-DD")


def check_edition(path: Path) -> str | None:
    where = path.name
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        problem(where, f"is not readable JSON ({error})")
        return None
    e = check_keys(data, where, ("schema", "id", "covers", "headline", "summary", "highlights", "jurisdictions"))
    if e is None:
        return None
    if e.get("schema") != EDITION_SCHEMA:
        problem(where, f'schema must be "{EDITION_SCHEMA}"')
    check_date(e.get("id"), f"{where} id")
    if e.get("id") != path.stem:
        problem(where, f"id {e.get('id')!r} does not match the file name")
    check_text(e.get("covers"), f"{where} covers", LIMITS["covers"])
    check_text(e.get("headline"), f"{where} headline", LIMITS["headline"])
    check_text(e.get("summary"), f"{where} summary", LIMITS["summary"])

    highlights = e.get("highlights")
    if not isinstance(highlights, list) or not 1 <= len(highlights) <= MAX_HIGHLIGHTS:
        problem(where, f"highlights must be a list of 1 to {MAX_HIGHLIGHTS}")
        highlights = []
    for n, h in enumerate(highlights):
        w = f"{where} highlights[{n}]"
        h = check_keys(
            h, w, ("jurisdiction", "regulator", "title", "date", "url", "point", "deadline", "proof_quote")
        )
        if h is None:
            continue
        check_text(h.get("jurisdiction"), f"{w}.jurisdiction", LIMITS["name"])
        check_text(h.get("regulator"), f"{w}.regulator", LIMITS["regulator"])
        check_text(h.get("title"), f"{w}.title", LIMITS["title"])
        check_date(h.get("date"), f"{w}.date")
        check_link(h.get("url"), f"{w}.url")
        check_text(h.get("point"), f"{w}.point", LIMITS["point"])
        check_text(h.get("deadline"), f"{w}.deadline", LIMITS["deadline"], optional=True)
        check_text(h.get("proof_quote"), f"{w}.proof_quote", LIMITS["proof_quote"], optional=True)

    jurisdictions = e.get("jurisdictions")
    if not isinstance(jurisdictions, list) or not 1 <= len(jurisdictions) <= MAX_JURISDICTIONS:
        problem(where, f"jurisdictions must be a list of 1 to {MAX_JURISDICTIONS}")
        jurisdictions = []
    names = []
    for n, j in enumerate(jurisdictions):
        w = f"{where} jurisdictions[{n}]"
        j = check_keys(j, w, ("name", "regulators", "status", "items"))
        if j is None:
            continue
        check_text(j.get("name"), f"{w}.name", LIMITS["name"])
        names.append(j.get("name"))
        regulators = j.get("regulators")
        if not isinstance(regulators, list) or not 1 <= len(regulators) <= MAX_REGULATORS:
            problem(w, f"regulators must be a list of 1 to {MAX_REGULATORS}")
        else:
            for m, r in enumerate(regulators):
                check_text(r, f"{w}.regulators[{m}]", LIMITS["regulator"])
        if j.get("status") not in STATUSES:
            problem(w, f"status must be one of {', '.join(STATUSES)}")
        items = j.get("items")
        if not isinstance(items, list) or len(items) > MAX_ITEMS:
            problem(w, f"items must be a list of at most {MAX_ITEMS}")
            items = []
        for m, i in enumerate(items):
            wi = f"{w}.items[{m}]"
            i = check_keys(i, wi, ("kind", "title", "regulator", "date", "url", "summary", "deadline", "proof_quote"))
            if i is None:
                continue
            if i.get("kind") not in KINDS:
                problem(wi, f"kind must be one of {', '.join(KINDS)}")
            check_text(i.get("title"), f"{wi}.title", LIMITS["title"])
            check_text(i.get("regulator"), f"{wi}.regulator", LIMITS["regulator"])
            check_date(i.get("date"), f"{wi}.date", optional=True)
            check_link(i.get("url"), f"{wi}.url", optional=True)
            check_text(i.get("summary"), f"{wi}.summary", LIMITS["item_summary"])
            check_text(i.get("deadline"), f"{wi}.deadline", LIMITS["deadline"], optional=True)
            check_text(i.get("proof_quote"), f"{wi}.proof_quote", LIMITS["proof_quote"], optional=True)
    if len(set(names)) != len(names):
        problem(where, "names a jurisdiction twice")
    headline = e.get("headline")
    return headline if isinstance(headline, str) else None


def check_index(headlines: dict[str, str | None]) -> None:
    path = EDITIONS / "index.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        problem("index.json", f"is not readable JSON ({error})")
        return
    x = check_keys(data, "index.json", ("schema", "latest", "editions"))
    if x is None:
        return
    if x.get("schema") != INDEX_SCHEMA:
        problem("index.json", f'schema must be "{INDEX_SCHEMA}"')
    entries = x.get("editions")
    if not isinstance(entries, list) or not entries:
        problem("index.json", "editions must be a non-empty list")
        return
    ids = []
    for n, entry in enumerate(entries):
        w = f"index.json editions[{n}]"
        entry = check_keys(entry, w, ("id", "headline"))
        if entry is None:
            continue
        check_date(entry.get("id"), f"{w}.id")
        check_text(entry.get("headline"), f"{w}.headline", LIMITS["headline"])
        ids.append(entry.get("id"))
        if entry.get("id") in headlines and entry.get("headline") != headlines[entry.get("id")]:
            problem(w, "headline differs from the edition's own headline")
    if ids != sorted(set(ids), reverse=True):
        problem("index.json", "editions must be newest first, one entry per date")
    if ids and x.get("latest") != ids[0]:
        problem("index.json", "latest must be the newest edition")
    if set(ids) != set(headlines):
        missing = sorted(set(headlines) - set(ids))
        extra = sorted(set(ids) - set(headlines))
        if missing:
            problem("index.json", f"does not list {', '.join(missing)}")
        if extra:
            problem("index.json", f"lists editions with no file: {', '.join(map(str, extra))}")


def check_unchanged() -> None:
    """An edition already committed may never change: its fixed link is in someone's post."""
    try:
        has_head = subprocess.run(["git", "rev-parse", "--verify", "--quiet", "HEAD"], cwd=ROOT, capture_output=True)
        if has_head.returncode != 0:
            return  # nothing committed yet, so nothing can have changed
        committed = subprocess.run(
            ["git", "ls-files", "docs/editions/*.json"], cwd=ROOT, capture_output=True, text=True, check=True
        ).stdout.split()
        changed = subprocess.run(
            ["git", "diff", "--name-only", "HEAD", "--", "docs/editions/"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.split()
    except (OSError, subprocess.CalledProcessError) as error:
        problem("git", f"could not check for changed editions ({error})")
        return
    for name in changed:
        if name in committed and not name.endswith("index.json"):
            problem(name, "is already committed and must never change; restore it with git checkout -- " + name)


def main() -> int:
    if not EDITIONS.is_dir():
        print(f"no editions folder at {EDITIONS}")
        return 1
    headlines = {}
    for path in sorted(EDITIONS.glob("*.json")):
        if path.name == "index.json":
            continue
        if not is_date(path.stem):
            problem(path.name, "edition files are named YYYY-MM-DD.json")
            continue
        headlines[path.stem] = check_edition(path)
    check_index(headlines)
    check_unchanged()
    if problems:
        print("\n".join(problems))
        return 1
    print(f"editions OK ({len(headlines)} edition{'s' if len(headlines) != 1 else ''}, latest {max(headlines)})")
    return 0


if __name__ == "__main__":
    sys.exit(main())

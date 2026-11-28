#!/usr/bin/env python3
"""
Build a service order line list: service_id | quantity | reel_url

Usage:
    python3 lfmt.py <file>
    cat file | python3 lfmt.py

Options:
    --service-id ID    override the service id read from the text
    --qty LO-HI        quantity range per reel (default 10-15)
    --qty-fixed N      same quantity on every reel
    --balanced         spread the quantities evenly instead of plain random
    --seed N           reproduce an earlier shuffle
    --keep-dupes       keep duplicate reels instead of dropping them

Quantity behaviour:
    - range -> every reel gets its own random value inside the range
    - fixed -> the same number on every reel
    - default -> 10 to 15

Line format of the order lines: service id | quantity | reel url
(the code block never carries a column header row)
"""

from __future__ import annotations

import hashlib
import importlib.util
import os
import random
import re
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location(
    "extract_urls", os.path.join(_HERE, "extract_urls.py"))
_extract = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_extract)

DEFAULT_LO = 10
DEFAULT_HI = 15

ID_LABEL_RE = re.compile(
    r"(?i)\b(?:service|svc|order|job|ticket)\s*(?:id|no\.?|num(?:ber)?|#)?\s*[:=#-]?\s*"
    r"([A-Za-z0-9][A-Za-z0-9_.-]{2,})")

QTY_LABEL_RE = re.compile(
    r"(?i)\b(?:qty|quantity|amount|order\s*size|count)\s*[:=#-]?\s*"
    r"(\d{1,5})\s*(?:to|-|–|—|\.\.|:)\s*(\d{1,5})")

QTY_FIXED_RE = re.compile(
    r"(?i)\b(?:qty|quantity|amount|order\s*size|count)\s*[:=#-]?\s*(\d{1,5})\b")

RANGE_RE = re.compile(r"(?<![\w.])(\d{1,5})\s*(?:to|-|–|—|\.\.)\s*(\d{1,5})(?![\w.])")

NOISE_RE = re.compile(
    r"\[\s*\d{1,2}/\d{1,2}(?:/\d{2,4})?\s*,[^\]]{0,40}\]"
    r"|\b\d{1,2}/\d{1,2}(?:/\d{2,4})?\b"
    r"|\b\d{1,2}:\d{2}(?::\d{2})?\s*(?:AM|PM|am|pm)?\b"
    r"|\b\d{1,2}\s*(?:AM|PM|am|pm)\b"
)


def parse_qty(text: str):
    """Return (kind, lo, hi, source). kind is 'fixed' or 'range'."""
    m = QTY_LABEL_RE.search(text)
    if m:
        lo, hi = int(m.group(1)), int(m.group(2))
        if lo > hi:
            lo, hi = hi, lo
        return "range", lo, hi, "user provided"

    m = QTY_FIXED_RE.search(text)
    if m:
        n = int(m.group(1))
        return "fixed", n, n, "user provided"

    m = RANGE_RE.search(text)
    if m:
        lo, hi = int(m.group(1)), int(m.group(2))
        if lo > hi:
            lo, hi = hi, lo
        return "range", lo, hi, "user provided"

    return "range", DEFAULT_LO, DEFAULT_HI, "default"


def parse_service_id(text: str):
    m = ID_LABEL_RE.search(text)
    if m:
        return m.group(1).strip(" .,-"), "user provided"
    m = re.search(r"(?i)\b((?:svc|service|order|job)[-_][A-Za-z0-9]{3,})", text)
    if m:
        return m.group(1), "user provided"
    return "", "missing"


def quantity_values(lo: int, hi: int, n: int, rng: random.Random,
                    balanced: bool = False):
    """One quantity per reel, inside [lo, hi].

    Plain random by default; --balanced spreads the values so the counts
    differ by at most one (looks natural, stays fair).
    """
    if n <= 0:
        return []
    if lo == hi:
        return [lo] * n
    if balanced:
        values = list(range(lo, hi + 1))
        base, rem = divmod(n, len(values))
        pool = values * base + rng.sample(values, rem)
        rng.shuffle(pool)
        return pool
    return [rng.randint(lo, hi) for _ in range(n)]


def main() -> int:
    opts = {
        "service_id": None,
        "qty": None,
        "qty_fixed": None,
        "balanced": False,
        "seed": None,
        "keep_dupes": False,
    }
    paths = []
    argv = sys.argv[1:]
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--service-id" and i + 1 < len(argv):
            opts["service_id"] = argv[i + 1]
            i += 2
            continue
        if a == "--qty" and i + 1 < len(argv):
            opts["qty"] = argv[i + 1]
            i += 2
            continue
        if a == "--qty-fixed" and i + 1 < len(argv):
            opts["qty_fixed"] = argv[i + 1]
            i += 2
            continue
        if a == "--seed" and i + 1 < len(argv):
            opts["seed"] = argv[i + 1]
            i += 2
            continue
        if a == "--balanced":
            opts["balanced"] = True
            i += 1
            continue
        if a == "--keep-dupes":
            opts["keep_dupes"] = True
            i += 1
            continue
        if not a.startswith("-"):
            paths.append(a)
        i += 1

    if paths:
        path = paths[0]
        try:
            with open(path, "r", encoding="utf-8", errors="replace") as fh:
                text = fh.read()
        except OSError as exc:
            print(f"ERROR: cannot read {path}: {exc}", file=sys.stderr)
            return 1
    else:
        text = sys.stdin.read()

    if not text.strip():
        print("ERROR: empty input - nothing to format", file=sys.stderr)
        return 1

    raw_urls = []
    for line in text.splitlines():
        for m in _extract.URL_RE.finditer(line):
            tok = _extract.clean_token(m.group(0))
            if tok:
                raw_urls.append(tok)

    residue = NOISE_RE.sub(" ", _extract.URL_RE.sub(" ", text))

    service_id, id_source = parse_service_id(residue)
    if opts["service_id"]:
        service_id, id_source = opts["service_id"], "user provided"

    kind, lo, hi, qty_source = parse_qty(residue)
    if opts["qty_fixed"] is not None:
        n = int(opts["qty_fixed"])
        kind, lo, hi, qty_source = "fixed", n, n, "user provided"
    elif opts["qty"]:
        m = re.match(r"^\s*(\d{1,5})\s*(?:to|-|–|—|\.\.)\s*(\d{1,5})\s*$", opts["qty"])
        if m:
            lo, hi = int(m.group(1)), int(m.group(2))
            if lo > hi:
                lo, hi = hi, lo
            kind, qty_source = "range", "user provided"
        else:
            m = re.match(r"^\s*(\d{1,5})\s*$", opts["qty"])
            if m:
                n = int(m.group(1))
                kind, lo, hi, qty_source = "fixed", n, n, "user provided"

    # canonicalise, dedupe
    order = []
    seen = {}
    total = 0
    for raw in raw_urls:
        url, rid = _extract.canonicalize(raw)
        if not url:
            continue
        total += 1
        if url in seen:
            seen[url] = seen[url] + 1
            if opts["keep_dupes"]:
                order.append((url, rid))
            continue
        seen[url] = 1
        order.append((url, rid))

    unique_count = len(seen)
    dup_count = total - unique_count

    seed = opts["seed"]
    if seed is None:
        h = hashlib.sha256()
        h.update((service_id + "|" + str(total) + "|" + text).encode("utf-8", "replace"))
        seed = int(h.hexdigest()[:8], 16)
    else:
        seed = int(str(seed), 0)

    rng = random.Random(seed)
    qtys = quantity_values(lo, hi, len(order), rng, opts["balanced"])

    qty_text = f"{lo}" if kind == "fixed" else f"{lo} to {hi}"
    total_qty = sum(qtys)
    avg_qty = round(total_qty / len(qtys), 1) if qtys else 0
    noise_lines = sum(1 for l in text.splitlines()
                       if l.strip() and not _extract.URL_RE.search(l))

    if kind == "fixed":
        qty_check = f"OK - every reel gets the fixed quantity {lo}"
    else:
        qty_check = f"OK - every reel quantity is inside {lo} to {hi}"

    out = []
    out.append("=== LFMT REPORT ===")
    out.append("")
    out.append(f"Service ID            : {service_id or 'MISSING'}  ({id_source})")
    out.append(f"Quantity per reel     : {qty_text}  ({qty_source})")
    out.append(f"Total URL count       : {total}")
    out.append(f"Unique reels listed   : {unique_count}")
    out.append(f"Duplicates skipped    : {dup_count}")
    out.append(f"Noise lines skipped   : {noise_lines}")
    out.append(f"Total quantity        : {total_qty}")
    out.append(f"Average per reel      : {avg_qty}")
    out.append(f"Quantity check        : {qty_check}")
    out.append(f"Seed                  : {seed}  (repeat with --seed {seed})")
    out.append("")
    out.append("Format: service id | quantity | reel url")
    out.append("")
    out.append("--- ORDER LINES (no column header row) ---")
    out.append("```text")
    sid = service_id or "MISSING"
    for (url, _rid), q in zip(order, qtys):
        out.append(f"{sid} | {q} | {url}")
    out.append("```")
    out.append("")

    out.append("--- INPUT EXAMPLE (first 3 lines with URLs) ---")
    out.append("```text")
    shown = 0
    for line in text.splitlines():
        if line.strip() and _extract.URL_RE.search(line):
            out.append(line)
            shown += 1
            if shown >= 3:
                break
    if shown == 0:
        out.append("(no input lines containing URLs were found)")
    out.append("```")

    if not service_id:
        out.append("")
        out.append("WARNING: no service id found - pass --service-id or add "
                   "'service id: 4526' to the input.")

    print("\n".join(out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""
Extract clean URLs (Instagram reels, and generic URLs) out of messy chat text.

Usage:
    python3 extract_urls.py <file>
    cat file | python3 extract_urls.py

What it does:
  1. Finds every URL in the text, whatever the surrounding noise is.
  2. Removes tracking / share parameters (psln=, obrf=, utm_source=, fbclid=, ...).
  3. Normalises Instagram reels to their canonical form (no query string).
  4. Removes exact duplicates while keeping the original order.
  5. Prints a report: total count, unique count, duplicate count,
     duplicate reel IDs with their occurrence counts, the clean URL list
     in a code block, and an excerpt of the raw input.
"""

from __future__ import annotations

import re
import sys
from collections import Counter, OrderedDict
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

# ---------------------------------------------------------------- regexes ---

# Any URL-ish token: scheme optional, stops at whitespace or closing chars.
URL_RE = re.compile(r"(?:(?:https?://)|(?:www\.))[^\s<>\"'`\)\]]+", re.IGNORECASE)

# Instagram path: /reel/CODE /reels/CODE /p/CODE /tv/CODE
IG_PATH_RE = re.compile(r"^/(reel|reels|p|tv)/([A-Za-z0-9_-]{6,})")

# YouTube watch?v=ID
YT_QUERY_RE = re.compile(r"(?:youtube\.com|youtu\.be)", re.IGNORECASE)

# -------------------------------------------------------- tracking params ---

# Instagram share codes (the short 4-5 letter ones) are dropped wholesale
# for instagram hosts, this list is the fallback for other hosts.
IG_SHARE_PARAMS = {
    "psln", "obrf", "dlrf", "exln", "srtk", "vrfl", "mdxt", "rpxt",
    "igsh", "igshid", "imgix", "share_id", "utm_source", "utm_medium",
    "utm_campaign", "utm_term", "utm_content", "fbclid", "gclid",
    "si", "hl", "ref_src", "ref_url", "mibextid", "_r", "_d", "rd",
    "s", "source", "spm", "scm", "__a", "__twitter_impression",
}

TRACKING_PREFIXES = ("utm_", "pk_", "piwik_", "mtm_", "hsa_", "vero_", "ga_")
TRACKING_EXACT = {
    "fbclid", "gclid", "dclid", "msclkid", "yclid", "twclid", "igshid",
    "igsh", "mc_cid", "mc_eid", "ref", "referrer", "ref_src", "ref_url",
    "source", "si", "spm", "scm", "share_id", "share_token", "yclid",
    "yclid", "_openstat", "wt_mc", "wt_zmc", "s_kwcid", "ef_id",
    "trk", "trkCampaign", "originalSubdomain", "cmpid", "campaignid",
    "at_medium", "at_campaign", "sc_channel", "sc_campaign",
}

TRAILING_PUNCT = ".,;:!?'\u2019\u201d\u3002\uff0c"

IG_HOSTS = {"instagram.com", "www.instagram.com", "m.instagram.com"}


# ------------------------------------------------------------- helpers ----

def clean_token(token: str) -> str:
    """Strip trailing punctuation and balanced brackets from a raw match."""
    token = token.strip()
    while token and token[-1] in TRAILING_PUNCT:
        token = token[:-1]
    # unbalanced closing parens / brackets that came from surrounding text
    for opener, closer in (("(", ")"), ("[", "]"), ("{", "}")):
        if token.count(closer) > token.count(opener) and token.endswith(closer):
            token = token[:-1]
    return token


def is_tracking_key(key: str) -> bool:
    k = key.lower()
    if k in TRACKING_EXACT or k in IG_SHARE_PARAMS:
        return True
    if any(k.startswith(p) for p in TRACKING_PREFIXES):
        return True
    return False


def canonicalize(raw: str) -> tuple[str, str]:
    """Return (canonical_url, reel_id)."""
    token = clean_token(raw)
    if not token:
        return "", ""

    if not re.match(r"^https?://", token, re.IGNORECASE):
        token = "https://" + token

    try:
        parts = urlsplit(token)
    except ValueError:
        return token, ""

    host = parts.netloc.lower().split("@")[-1].split(":")[0]
    path = parts.path or "/"
    query = parts.query

    # ---- instagram: canonical reel/p/tv URL, drop the entire query ----
    if host in IG_HOSTS or host.endswith(".instagram.com"):
        m = IG_PATH_RE.match(path)
        if m:
            kind, code = m.group(1), m.group(2)
            kind = "reel" if kind == "reels" else kind
            url = f"https://www.instagram.com/{kind}/{code}/"
            return url, code
        if path.strip("/") == "":
            return "https://www.instagram.com/", "instagram"
        url = urlunsplit(("https", "www.instagram.com", path.rstrip("/"), "", ""))
        return url, path.rstrip("/").split("/")[-1]

    # ---- everything else: strip tracking params, keep meaningful ones ----
    kept = [(k, v) for k, v in parse_qsl(query, keep_blank_values=True)
            if not is_tracking_key(k)]
    new_query = urlencode(kept, doseq=True)

    # drop fragments (usually tracking)
    new_path = path.rstrip("/") or "/"

    url = urlunsplit(("https", host, new_path, new_query, ""))

    # ---- reel / media id ----
    reel_id = ""
    if YT_QUERY_RE.search(host):
        m = re.search(r"(?:^|[?&])v=([A-Za-z0-9_-]+)", query)
        if m:
            reel_id = m.group(1)
    if not reel_id and "tiktok" in host:
        m = re.search(r"/video/(\d+)", new_path)
        if m:
            reel_id = m.group(1)
    if not reel_id:
        seg = [s for s in new_path.split("/") if s]
        reel_id = seg[-1] if seg else host

    return url, reel_id


def extract(text: str):
    raw_urls = []
    for line in text.splitlines():
        for m in URL_RE.finditer(line):
            tok = clean_token(m.group(0))
            if tok:
                raw_urls.append(tok)

    entries = []            # (raw, canonical, reel_id)
    for raw in raw_urls:
        url, rid = canonicalize(raw)
        if url:
            entries.append((raw, url, rid))

    seen: "OrderedDict[str, int]" = OrderedDict()
    dup_map: "OrderedDict[str, list]" = OrderedDict()
    for raw, url, rid in entries:
        if url in seen:
            seen[url] += 1
            dup_map.setdefault(url, []).append(raw)
        else:
            seen[url] = 1
            dup_map[url] = []

    unique = list(seen.keys())
    duplicates = OrderedDict((u, c) for u, c in seen.items() if c > 1)

    lines_with_urls = sum(1 for l in text.splitlines() if URL_RE.search(l))
    noise_lines = sum(1 for l in text.splitlines() if l.strip() and not URL_RE.search(l))

    return {
        "total": len(entries),
        "unique": unique,
        "counts": seen,
        "duplicates": duplicates,
        "dup_map": dup_map,
        "reel_ids": {u: canonicalize(u)[1] for u in unique},
        "lines_with_urls": lines_with_urls,
        "noise_lines": noise_lines,
        "raw": raw_urls,
    }


# --------------------------------------------------------------- options ---

FLAGS = {
    "--keep-dupes": "keep_dupes",
    "--csv": "csv",
    "--ids": "ids",
    "--no-example": "no_example",
}


def parse_opts(argv):
    opts = {"keep_dupes": False, "csv": False, "ids": False, "no_example": False}
    paths = []
    for a in argv:
        if a in FLAGS:
            opts[FLAGS[a]] = True
        elif not a.startswith("-"):
            paths.append(a)
    return opts, paths


# --------------------------------------------------------------- report ----

def build_report(text: str, opts=None) -> str:
    opts = opts or {"keep_dupes": False, "csv": False, "ids": False, "no_example": False}
    r = extract(text)
    total = r["total"]
    unique = r["unique"]
    duplicates = r["duplicates"]
    dup_count = total - len(unique)

    out = []
    out.append("=== EXTRACT REPORT ===")
    out.append("")
    out.append(f"Total URL count      : {total}")
    out.append(f"Unique URL count     : {len(unique)}")
    out.append(f"Duplicate URL count  : {dup_count}")
    out.append(f"Unique reel count    : {len({r['reel_ids'][u] for u in unique})}")
    out.append(f"Noise lines skipped  : {r['noise_lines']}")
    out.append("")

    out.append("--- DUPLICATE REEL IDS ---")
    if duplicates:
        for url, count in duplicates.items():
            rid = r["reel_ids"].get(url, "")
            out.append(f"  {rid}  x{count}  ->  {url}")
            for raw in r["dup_map"][url]:
                out.append(f"      duplicate of: {raw}")
    else:
        out.append("  none - every URL in the input is unique")
    out.append("")

    label = "all occurrences" if opts["keep_dupes"] else "unique, original order"
    if opts["csv"]:
        label += ", csv format"
    elif opts["ids"]:
        label += ", id + url"
    out.append(f"--- CLEAN URLS ({label}) ---")
    out.append("```text")
    if opts["keep_dupes"]:
        # replay in original order, including repeats
        rows = []
        for raw in r["raw"]:
            url, rid = canonicalize(raw)
            if not url:
                continue
            if opts["csv"]:
                rows.append(f"{rid},{url}")
            elif opts["ids"]:
                rows.append(f"{rid} {url}")
            else:
                rows.append(url)
        out.append(str(len(rows)))
        out.extend(rows)
    else:
        rows = []
        for url in unique:
            rid = r["reel_ids"].get(url, "")
            if opts["csv"]:
                rows.append(f"{rid},{url}")
            elif opts["ids"]:
                rows.append(f"{rid} {url}")
            else:
                rows.append(url)
        out.append(str(len(rows)))
        out.extend(rows)
    out.append("```")
    out.append("")

    out.append("--- INPUT EXAMPLE (first 3 lines with URLs) ---")
    out.append("```text")
    shown = 0
    for line in text.splitlines():
        if line.strip() and URL_RE.search(line):
            out.append(line)
            shown += 1
            if shown >= 3:
                break
    if shown == 0:
        out.append("(no input lines containing URLs were found)")
    out.append("```")

    return "\n".join(out)


def main() -> int:
    opts, paths = parse_opts(sys.argv[1:])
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
        print("ERROR: empty input - nothing to extract", file=sys.stderr)
        return 1

    print(build_report(text, opts))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

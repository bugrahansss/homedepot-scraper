"""Command line entry point.

    homedepot-scraper category "https://www.homedepot.com/b/Tools-Power-Tools-Drills-Hammer-Drills/N-5yc1vZc8wt" -f csv -o drills.csv
    homedepot-scraper product 204279858 [ID or URL ...]
    homedepot-scraper product -i drills.csv --limit 10 -f csv -o details.csv
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from typing import List, Optional

from . import __version__
from .client import TOKEN_ENV, HomeDepotScraper, ScrapeError
from .parser import DETAIL_FIELDS, PRODUCT_FIELDS, PageError


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="homedepot-scraper", description="Scrape Home Depot category and product pages into JSON or CSV.")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    c = sub.add_parser("category", help="Products of a /b/ category URL")
    c.add_argument("url", help="A homedepot.com/b/... URL, with any filters set on the site")
    c.add_argument("--max-products", type=int, default=0, help="Stop after this many products (0 = all)")
    c.add_argument("--max-pages", type=int, default=20, help="Most pages to read (12 products, 10 credits each)")
    c.add_argument("--include-sponsored", action="store_true", help="Keep sponsored tiles")

    p = sub.add_parser("product", help="Details for item IDs or /p/ URLs")
    p.add_argument("ids", nargs="*")
    p.add_argument("-i", "--input", help="CSV with a 'url' or 'item_id' column, or a text file with one per line")
    p.add_argument("--limit", type=int, default=0)

    for s in (c, p):
        s.add_argument("-t", "--token", help=f"Scrape.do API token (default: ${TOKEN_ENV})")
        s.add_argument("--delay", type=float, default=1.0, help="Seconds between requests")
        s.add_argument("-f", "--format", choices=("json", "csv"), default="json")
        s.add_argument("-o", "--output", help="Write to this file instead of stdout")
    return parser


def _read_ids(args) -> List[str]:
    ids = list(args.ids)
    if args.input:
        with open(args.input, encoding="utf-8", newline="") as handle:
            if args.input.endswith(".csv"):
                for row in csv.DictReader(handle):
                    ids.append(row.get("url") or row.get("item_id") or "")
            else:
                ids.extend(line.strip() for line in handle if line.strip() and not line.startswith("#"))
    ids = [i for i in ids if i]
    return ids[: args.limit] if args.limit else ids


def _write(rows, fields, fmt, stream) -> None:
    if fmt == "csv":
        writer = csv.DictWriter(stream, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        for r in rows:
            r = dict(r)
            if isinstance(r.get("specifications"), dict):
                r["specifications"] = json.dumps(r["specifications"], ensure_ascii=False)
            writer.writerow(r)
    else:
        json.dump(rows, stream, indent=2, ensure_ascii=False)
        stream.write("\n")


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        scraper = HomeDepotScraper(token=args.token, delay=args.delay)
    except ValueError as exc:
        print(exc, file=sys.stderr)
        return 2
    rows: List[dict] = []
    failures = 0
    if args.command == "category":
        fields = PRODUCT_FIELDS
        try:
            for row in scraper.iter_category(args.url, max_products=args.max_products, max_pages=args.max_pages,
                                             include_sponsored=args.include_sponsored):
                rows.append(row)
        except (ScrapeError, PageError, ValueError) as exc:
            failures += 1
            print(exc, file=sys.stderr)
    else:
        fields = DETAIL_FIELDS
        for ref in _read_ids(args):
            try:
                rows.append(scraper.product(ref))
            except (ScrapeError, PageError, ValueError) as exc:
                failures += 1
                print(f"{ref}: {exc}", file=sys.stderr)
    if args.output:
        with open(args.output, "w", encoding="utf-8", newline="") as handle:
            _write(rows, fields, args.format, handle)
    else:
        _write(rows, fields, args.format, sys.stdout)
    print(f"{len(rows)} rows, {scraper.requests} requests", file=sys.stderr)
    return 1 if failures and not rows else 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Offline, standard-library research and budget helpers for an Etsy challenge.

This tool NEVER connects to Etsy, GitHub, OpenAI, or a payment provider.
No real customer, credential, financial, or listing data is bundled.
"""

import argparse
import csv
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import json
from pathlib import Path
import sys

CAP = Decimal("20.00")
CENT = Decimal("0.01")
MAX_CSV_BYTES = 2_000_000


def money(value, field):
    if isinstance(value, bool) or value is None:
        raise ValueError(f"{field} must be a nonnegative monetary amount")
    try:
        amount = Decimal(str(value))
    except InvalidOperation as exc:
        raise ValueError(f"{field} must be a nonnegative monetary amount") from exc
    if not amount.is_finite() or amount < 0:
        raise ValueError(f"{field} must be a nonnegative finite monetary amount")
    if amount != amount.quantize(CENT, rounding=ROUND_HALF_UP):
        raise ValueError(f"{field} cannot contain fractions of a cent")
    return amount


def validate_snapshot(raw):
    if not isinstance(raw, dict) or raw.get("schemaVersion") != 1:
        raise ValueError("Expected a version 1 Challenge Lab JSON snapshot")
    for key in ("shopName", "observedAtLabel", "statsPeriod", "sourceNote"):
        if not isinstance(raw.get(key), str) or not raw[key].strip():
            raise ValueError(f"Snapshot requires {key}")
    challenge, finances = raw.get("challenge"), raw.get("finances")
    if not isinstance(challenge, dict) or not isinstance(finances, dict):
        raise ValueError("Snapshot requires challenge and finances objects")
    if money(challenge.get("authorizedCapUSD"), "authorizedCapUSD") != CAP:
        raise ValueError("This competition has a strict $20.00 total cap")
    fields = ("postedFeesUSD", "postedMarketingUSD", "knownChatGPTFeesUSD", "unassignedFeesUSD")
    amounts = {key: money(finances.get(key), key) for key in fields}
    if amounts["knownChatGPTFeesUSD"] + amounts["unassignedFeesUSD"] != amounts["postedFeesUSD"]:
        raise ValueError("Posted fee allocation does not reconcile; do not double count")
    return raw, amounts


def budget_report(snapshot, new_listings=0, fee="0.20", ads="0", other="0"):
    raw, amounts = validate_snapshot(snapshot)
    if isinstance(new_listings, bool) or not isinstance(new_listings, int) or not 0 <= new_listings <= 1000:
        raise ValueError("new_listings must be a whole number from 0 to 1000")
    new_listing_total = money(fee, "listing_fee") * new_listings
    new_ads, new_other = money(ads, "new_ads"), money(other, "new_other")
    already = amounts["postedFeesUSD"] + amounts["postedMarketingUSD"]
    planned = new_listing_total + new_ads + new_other
    return {
        "shop": raw["shopName"],
        "observedAt": raw["observedAtLabel"],
        "statsPeriod": raw["statsPeriod"],
        "sourceNote": raw["sourceNote"],
        "authorizedCapUSD": str(CAP),
        "postedShopFeesUSD": str(amounts["postedFeesUSD"]),
        "postedShopMarketingUSD": str(amounts["postedMarketingUSD"]),
        "knownAssistantFeesUSD": str(amounts["knownChatGPTFeesUSD"]),
        "unassignedFeesUSD": str(amounts["unassignedFeesUSD"]),
        "alreadyPostedTotalUSD": str(already),
        "newListingFeesUSD": str(new_listing_total),
        "newAdsUSD": str(new_ads),
        "newOtherUSD": str(new_other),
        "plannedAdditionalUSD": str(planned),
        "remainingAfterPlanUSD": str(CAP - already - planned),
        "overCap": already + planned > CAP,
        "verificationStatus": "historical imported snapshot, NOT live Etsy data",
        "action": "Reconcile new Etsy account charges before any paid action"
    }


def _safe_title(title):
    cleaned = title.strip()[:500]
    # When exported CSVs are opened in spreadsheet software, text beginning
    # with these characters can be treated as a spreadsheet formula.
    if cleaned.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + cleaned
    return cleaned


def _numeric_price(value):
    if not isinstance(value, str) or not value.strip():
        return ""
    try:
        candidate = Decimal(value.strip())
        if candidate.is_finite() and Decimal("0") < candidate < Decimal("100000"):
            if candidate == candidate.quantize(CENT, rounding=ROUND_HALF_UP):
                return str(candidate)
    except InvalidOperation:
        pass
    return ""


def prepare_csv(input_path, output_path, max_rows=1000):
    """Copy only title/price from a provided CSV; no scraping or price verification."""
    source = Path(input_path).resolve()
    destination = Path(output_path).resolve()
    if source == destination:
        raise ValueError("Input and output paths must be different")
    if not isinstance(max_rows, int) or not 1 <= max_rows <= 1000:
        raise ValueError("max_rows must be between 1 and 1000")
    with source.open("r", encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        header = reader.fieldnames or []
        names = [name.strip().lower() if isinstance(name, str) else "" for name in header]
        title_key = next((header[i] for i, key in enumerate(names)
                          if key in ("title", "listing_title", "product_title")), None)
        price_key = next((header[i] for i, key in enumerate(names)
                          if key in ("price", "listing_price")), None)
        if title_key is None:
            raise ValueError("Source CSV must have a title column")
        rows = []
        skipped = 0
        for item in reader:
            if len(rows) >= max_rows:
                break
            title = item.get(title_key)
            if not isinstance(title, str) or not title.strip():
                skipped += 1
                continue
            price = item.get(price_key) if price_key else None
            rows.append((_safe_title(title), _numeric_price(price)))
    # Build in memory and write only after passing validation, preserving input.
    from io import StringIO
    buffer = StringIO(newline="")
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(("title", "price"))
    writer.writerows(rows)
    data = buffer.getvalue().encode("utf-8")
    if len(data) > MAX_CSV_BYTES:
        raise ValueError("Export exceeds 2 MB; lower --max-rows")
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(data)
    return {"exported": len(rows), "skippedEmptyTitles": skipped, "sizeBytes": len(data)}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="command", required=True)
    budget = subs.add_parser("budget", help="Audit a manually exported Challenge Lab JSON snapshot")
    budget.add_argument("snapshot", type=Path)
    budget.add_argument("--new-listings", type=int, default=0)
    budget.add_argument("--listing-fee", default="0.20")
    budget.add_argument("--ads", default="0")
    budget.add_argument("--other", default="0")
    csv_cmd = subs.add_parser("prepare-csv", help="Shrink historical competitor CSV data for Challenge Lab")
    csv_cmd.add_argument("input", type=Path)
    csv_cmd.add_argument("output", type=Path)
    csv_cmd.add_argument("--max-rows", type=int, default=1000)
    args = parser.parse_args(argv)
    try:
        if args.command == "budget":
            with args.snapshot.open("r", encoding="utf-8") as stream:
                value = json.load(stream)
            result = budget_report(value, args.new_listings, args.listing_fee, args.ads, args.other)
        else:
            result = prepare_csv(args.input, args.output, args.max_rows)
    except (ValueError, OSError, json.JSONDecodeError) as exc:
        parser.exit(2, f"Error: {exc}\n")
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())

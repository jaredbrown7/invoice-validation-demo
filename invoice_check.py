"""Check a synthetic invoice CSV and report ordered findings as JSON Lines."""

import csv
from decimal import Decimal
import json
import re
import sys

REQUIRED = ("invoice_id", "customer", "amount")
AMOUNT = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)")


def check(source):
    reader = csv.reader(source, strict=True)
    header = next(reader, [])
    if not set(REQUIRED).issubset(header):
        raise ValueError("header must include invoice_id, customer and amount")
    if len(set(header)) != len(header) or any(not name.strip() for name in header):
        raise ValueError("blank or duplicate column name")
    positions = [header.index(name) for name in REQUIRED]
    seen = set()
    for number, row in enumerate(reader, start=2):
        if len(row) != len(header):
            raise ValueError(f"record {number}: expected {len(header)} fields, got {len(row)}")
        values = [row[index].strip() for index in positions]
        for field, value in zip(REQUIRED, values):
            if not value:
                yield number, field, "MISSING_VALUE"
        invoice_id, _, amount = values
        if invoice_id:
            if invoice_id in seen:
                yield number, "invoice_id", "DUPLICATE_ID"
            seen.add(invoice_id)
        if amount:
            if not AMOUNT.fullmatch(amount):
                yield number, "amount", "INVALID_AMOUNT"
            elif Decimal(amount) <= 0:
                yield number, "amount", "NONPOSITIVE_AMOUNT"


def main(args):
    if len(args) != 1:
        print("Usage: python3 invoice_check.py INPUT.csv", file=sys.stderr)
        return 2
    try:
        with open(args[0], encoding="utf-8-sig", newline="") as source:
            # A later fatal error must suppress all earlier validation findings.
            findings = list(check(source))
    except (OSError, ValueError, csv.Error) as error:
        print(f"Invalid input: {error}", file=sys.stderr)
        return 2
    for row, field, reason in findings:
        print(json.dumps({"row": row, "field": field, "reason": reason}))
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

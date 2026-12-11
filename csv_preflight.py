"""Validate a synthetic CSV import using declarative JSON rules."""
import csv
import io
import json
import os
import re
import stat
import sys
from decimal import Decimal

CONFIG_BYTES = 64 * 1024
CSV_BYTES = 8 * 1024 * 1024
FIELD_CHARS = 32768
AMOUNT = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)")


def read_text(path, limit):
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NONBLOCK), "rb") as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_size > limit:
            raise ValueError
        data = stream.read(limit + 1)
        if len(data) > limit:
            raise ValueError
    return data.decode("utf-8-sig")


def distinct_object(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError
    return result


def reject_constant(_):
    raise ValueError


def named(value):
    return isinstance(value, str) and bool(value.strip())


def load_rules(text):
    config = json.loads(text, object_pairs_hook=distinct_object, parse_constant=reject_constant)
    if not isinstance(config, dict) or config.keys() != {"rules"}:
        raise ValueError
    rules = config["rules"]
    if not isinstance(rules, list) or not 1 <= len(rules) <= 10:
        raise ValueError
    pairs = set()
    for rule in rules:
        if not isinstance(rule, dict) or not named(rule.get("field")):
            raise ValueError
        kind = rule.get("type")
        if kind not in ("required", "unique", "positive_decimal", "allowed_values"):
            raise ValueError
        keys = {"field", "type"}
        if kind == "allowed_values":
            keys.add("values")
            values = rule.get("values")
            if not isinstance(values, list) or not 1 <= len(values) <= 100:
                raise ValueError
            if any(not named(v) or v.strip() != v for v in values) or len(set(values)) != len(values):
                raise ValueError
        pair = (rule["field"], kind)
        if rule.keys() != keys or pair in pairs:
            raise ValueError
        pairs.add(pair)
    return rules


def reason(rule, value, seen):
    kind = rule["type"]
    if not value:
        return "MISSING_VALUE" if kind == "required" else None
    if kind == "unique":
        if value in seen:
            return "DUPLICATE_VALUE"
        seen.add(value)
    if kind == "positive_decimal":
        if not AMOUNT.fullmatch(value):
            return "INVALID_AMOUNT"
        if Decimal(value) <= 0:
            return "NONPOSITIVE_AMOUNT"
    if kind == "allowed_values" and value not in rule["values"]:
        return "NOT_ALLOWED"
    return None


def validate(text, rules):
    csv.field_size_limit(FIELD_CHARS)
    rows = csv.reader(io.StringIO(text, newline=""), strict=True)
    header = next(rows, [])
    if not 1 <= len(header) <= 30 or not all(map(named, header)) or len(set(header)) != len(header):
        raise ValueError
    checks = [(header.index(r["field"]), r, set()) for r in rules]
    findings = []
    for number, row in enumerate(rows, 2):
        if number > 10001 or len(row) != len(header):
            raise ValueError
        for column, rule, seen in checks:
            failure = reason(rule, row[column].strip(), seen)
            if failure:
                findings.append((number, rule["field"], failure))
    return findings


def main(args):
    if len(args) != 2:
        print("Usage: csv_preflight.py RULES.json INPUT.csv", file=sys.stderr)
        return 2
    try:
        rules = load_rules(read_text(args[0], CONFIG_BYTES))
        findings = validate(read_text(args[1], CSV_BYTES), rules)
    except (OSError, ValueError, RecursionError, csv.Error):
        print("Invalid rules or CSV input.", file=sys.stderr)
        return 2
    for row, field, failure in findings:
        print(json.dumps({"row": row, "field": field, "reason": failure}))
    return int(bool(findings))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

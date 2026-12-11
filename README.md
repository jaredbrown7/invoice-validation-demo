# Invoice CSV quality checker

Check a synthetic UTF-8 invoice CSV before import. Run from the repository root with Python 3.11 or later and its standard library.

```sh
python3 invoice_check.py examples/mixed.csv
```

Supply one path. The required column names are `invoice_id`, `customer`, and `amount` in any order. Extra named columns, a UTF-8 BOM, and quoted multiline fields are supported. The checker trims field values, treats invoice IDs as case-sensitive, and accepts positive ASCII decimals such as `+10.` and `.50`. Each JSON Lines finding identifies a logical record (header = 1), field, and reason. Findings within a record list missing values in required-column order, then duplicate ID, then amount errors.

| Exit | Meaning |
|---|---|
| 0 | Clean file. Standard output is empty. |
| 1 | Validation findings on standard output. |
| 2 | Invalid usage or unreadable, malformed, or structurally invalid CSV. A diagnostic goes to standard error and standard output is empty. |

Input is opened read-only. Compare the clean and mixed examples with their adjacent `.expected.jsonl` files. The clean expected file is empty. Run the developer suite with `python3 -m unittest -v tests.test_invoice_check`.

Fictional demonstration using synthetic data. [Pilot specification](https://github.com/jaredbrown7/invoice-validation-demo/issues/1).

## Configurable catalog preflight

From the repository root, run with Python 3.11:

    python3 csv_preflight.py examples/catalog/rules.json examples/catalog/mixed.csv

Compare stdout with `examples/catalog/mixed.expected.jsonl`. Substitute
`clean.csv` for an example with no findings. Exit 0 means clean, 1 means
findings, and 2 means invalid usage, configuration or input (stderr diagnostic,
empty stdout). Each finding names the logical record (header = 1), configured
field and reason, in record order and then rule order.

Supply UTF-8 regular files (optional BOM). Limits including BOM are 64 KiB
for rules and 8 MiB for CSV. CSV allows a header plus 10,000 logical records,
30 columns and 32,768 characters per field before trimming. Header names are
exact, distinct and nonblank. Every configured column must exist. Extra named
columns are allowed. Blank records, inconsistent widths and malformed CSV fail.

The rules object contains a list of 1–10 rules. Each has an exact field name
and type. Required flags blanks, unique flags every repeated nonblank value,
positive_decimal requires a signed or unsigned ASCII decimal greater than zero,
and allowed_values requires membership in its values list (1–100 distinct,
trimmed, nonblank strings). Values are trimmed and compared case-sensitively.
Only required flags blanks. Duplicate field/type pairs and extra keys fail.
The CLI reads its inputs and prints findings after structural validation.
Large reports can be substantial. This synthetic demonstration makes no
compatibility claim for any real import system.

Run developer tests with:

    python3 -m unittest -v tests.test_invoice_check tests.test_csv_preflight

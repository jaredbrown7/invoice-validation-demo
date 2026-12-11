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

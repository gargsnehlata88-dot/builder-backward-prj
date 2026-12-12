# Builder Backward

A small tool for one job: copy data between two Google Sheets workbooks and
build the "PRJ Lock BB" list. It runs on your own computer. It talks to Google
Sheets and to your MariaDB server. Nothing else.

- No web page. No login screen. No telemetry.
- It only changes the tabs named in `config.toml`.
- You can run it by hand or on a schedule.

## The six steps it runs

1. Read the SOURCE tab `Critical`, columns A and B (PRG ID, locality). Clear
   `PRJ`. Write those values at A1. Values only, no formulas.
2. Read the SQL text in `Nearby Lock` D1. Run it on MariaDB. Clear the old
   results. Write the result set at AB1 and further columns.
3. On `PRJ`, read the formula in C1 and in D1. Copy each one down its column
   for every row that has a locality in B. Leave them as formulas.
4. Read the values of column D. Paste them into column E as plain values. Clean
   the text (see below).
5. On `PRJ`, read the formula in F2. Copy it down column F for every row that
   has a locality in B.
6. Read column F. Split each cell on commas, then each record on the hyphen.
   Clear `PRJ Lock BB`. Write the header `PRG ID`, `locality ID` and one row per
   pair. Duplicates are removed.

The step 4 clean-up, in this order:

1. `>|` becomes `|`
2. `|` becomes `,`
3. `>,` becomes `,`
4. remove one comma at the start
5. remove one comma at the end

Rules 4 and 5 run on the whole cell and on each line inside the cell, so no line
starts or ends with a comma.

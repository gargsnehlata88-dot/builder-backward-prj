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

## What you need

1. A Google account that owns both workbooks.
2. A Google Cloud project with a service account. You make this once.
3. Python 3.10 or newer.
4. The login details of your MariaDB server. The user only needs to read.
5. The query for `Nearby Lock` D1, already written by you.

## Setup, once

### 1. Make the service account

A service account is a robot Google account. The tool logs in as the robot.

1. Open the Google Cloud console and sign in.
2. Make a project: click the project list at the top, then **New project**.
   Name it `builder-backward`. Click **Create**.
3. Turn on the API: **APIs & Services**, then **Library**. Search for **Google
   Sheets API**, open it, click **Enable**.
4. **APIs & Services**, then **Credentials**, then **Create credentials**, then
   **Service account**.
5. Name it `builder-backward`. Click **Create and continue**, then **Done**.
6. Click the new service account. Open the **Keys** tab. Click **Add key**,
   **Create new key**, **JSON**, **Create**. A JSON file downloads.
7. Move that JSON file into the project folder, for example to
   `secrets/service-account.json`.
8. Copy the address shown as **Email** on the service account page. It ends with
   `iam.gserviceaccount.com`.

Do not share the JSON file. It is the robot's password.

### 2. Share both workbooks

Open the SOURCE workbook ("AS Targets"). Click **Share**. Paste the service
account email. Choose **Editor**. Click **Send**. Do the same for the TARGET
workbook ("Builder Backward").

Google may warn that the robot is not a person. That is fine. Without this step
the tool cannot open the workbook, and the error message will remind you.

### 3. Install the tool

The repository is private. Clone it with your GitHub login, or download it as a
ZIP from the repository page and unpack it.

    cd builder-backward-prj
    python -m venv .venv
    .venv\Scripts\activate
    pip install -r requirements.txt

On macOS or Linux the activate line is `source .venv/bin/activate`.

### 4. Fill in the configuration

1. Copy `config.example.toml` to `config.toml`.
2. Open `config.toml` in Notepad and fill in every `CHANGE ME` value. Paste the
   full Google Sheets link. The tool takes the id out of the link. Check the tab
   names: they must match exactly, with spaces.
3. Do not put the database password in `config.toml`. Copy `.env.example` to
   `.env` and set `BB_DB_PASSWORD` there.

`config.toml`, `.env` and the key file are in `.gitignore`. They are never
committed.

### 5. Test with a dry run

    python run.py --dry-run

A dry run reads everything and writes nothing. It prints one line per step with
the row counts. Check the counts, then read the sheet. Nothing should change.

## Run it

    python run.py

Add the dry-run flag to look without writing. Add the verbose flag for more
detail. Add the config flag to use another config file. Run it twice: the
result is the same, because the tool clears its own output before it writes.

## Run it on a schedule (Windows Task Scheduler)

1. Save this as `run_daily.bat` in the project folder. Make the `logs` folder
   first. Change the path to your own.

       @echo off
       cd /d "C:\Users\YourName\builder-backward-prj"
       ".venv\Scripts\python.exe" run.py >> logs\run.log 2>&1

2. Open **Task Scheduler**. Click **Create Task**.
3. **General**: name it `Builder Backward`. Choose **Run whether user is logged
   on or not**.
4. **Triggers**: **New**, **Daily**, pick a time, **OK**.
5. **Actions**: **New**, **Start a program**. Program:
   `C:\Users\YourName\builder-backward-prj\run_daily.bat`. Start in:
   `C:\Users\YourName\builder-backward-prj`.
6. Click **OK**. Enter your Windows password when Windows asks.
7. Right-click the task, **Run**. Then open `logs\run.log`.

## When a step fails

The tool stops at the failed step. It does not go on. The message tells you what
to change.

- `cannot find config.toml`: copy `config.example.toml` to `config.toml` next to
  `run.py`.
- `cannot open workbook ... Is it shared with ...?`: open the workbook, click
  **Share**, add the service account email as **Editor**.
- `no database password found`: set `BB_DB_PASSWORD` in `.env` or in Windows.
- `MariaDB refused the login for user ...`: check the user and the password.
- `PRJ!C1 does not hold a formula`: put your formula back in C1. The tool copies
  the formula; it does not create it.
- `column B on tab 'PRJ' is empty`: check that the source tab has data in column
  B, and that `source.tab` is the right tab name.
- `Google was busy`: wait a few minutes. The tool already retried.

Add the verbose flag to see more detail.

## Safety

- The tool only touches the tabs named in `config.toml`: the source tab, `PRJ`,
  `Nearby Lock` and `PRJ Lock BB`. No other tab changes.
- It only writes the cells it owns: A and B on `PRJ`, C, D and E from row 2, F
  from row 3, the result area from AB1 on `Nearby Lock`, and all of
  `PRJ Lock BB`.
- It keeps the formula cells C1, D1 and F2 on `PRJ` in place. They are the
  templates for steps 3 and 5.
- The database user only needs `SELECT` rights. The tool does not write to the
  database.
- It never logs the key file, the database password or the query result.
- Writes go in batches of about 5,000 cells. Busy answers (HTTP 429 and 5xx)
  are retried with backoff.

## Run the tests

    .venv\Scripts\python -m pytest tests -q

The tests cover the step 4 clean-up and the step 6 parsing. They use no network
and no files.

## Files

    run.py                  start here
    config.example.toml     copy to config.toml and fill in
    .env.example            copy to .env for the database password
    requirements.txt        packages to install
    builder_backward/
      cli.py                flags, logging, error messages
      config.py             reads and checks config.toml
      auth.py               service account login
      sheets.py             Google Sheets calls, retries, chunking
      db.py                 MariaDB query for step 2
      textclean.py          step 4 text clean-up
      parse.py              step 6 parsing
      steps.py              the six steps
    tests/                  pytest tests

## Choices made where the request was open

- **Clearing `PRJ`:** the request says clear the tab, but steps 3 and 5 read the
  formulas from C1, D1 and F2. If the tab were emptied, those formulas would be
  gone. So the tool clears A:B, C2:E and F3:F and keeps C1, D1 and F2. That is
  every data cell and every old output cell. It never rewrites the formula text.
- **Hyphen split:** `123-45-67` becomes PRG ID `123` and locality ID `45-67`
  when `prg_id_side = "first"`. The split is at the first hyphen only.
- **Records without a hyphen** are skipped and counted in the step 6 log line.
- **Newlines in column F** are treated like commas, because a multi-line cell
  usually holds one combination per line.
- **Values** are read and written unformatted, so the tool copies what the cell
  holds, not what the cell shows.

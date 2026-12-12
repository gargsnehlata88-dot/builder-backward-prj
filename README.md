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

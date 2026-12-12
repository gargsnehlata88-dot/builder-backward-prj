"""Builder Backward — fill the PRJ, Nearby Lock and PRJ Lock BB tabs.

The package is small on purpose:

    config.py     read and check config.toml
    sheets.py     Google Sheets calls (batch, retries, chunking)
    db.py         MariaDB query for step 2
    textclean.py  the text clean-up of step 4
    parse.py      the "PRG-ID-LOCALITY" parsing of step 6
    steps.py      the six steps, in order
    cli.py        command line flags and logging
"""

__version__ = "1.0.0"

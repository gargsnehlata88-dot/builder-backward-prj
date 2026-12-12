"""Google Sheets v4 access, in one small class.

* One call per batch where possible (values.batchGet / values.batchClear /
  values.batchUpdate), so a run is a handful of API calls.
* Writes are split into chunks of about 5000 cells per request.
* 429 and 5xx answers are retried with exponential backoff.
* With dry_run=True, nothing is written and nothing is cleared.
"""

from __future__ import annotations

import logging
import random
import re
import time
from typing import Any, Iterable, Sequence

from googleapiclient.errors import HttpError

log = logging.getLogger("builder_backward")

RETRY_STATUS = {429, 500, 502, 503, 504}
MAX_ATTEMPTS = 6

_CELL_RE = re.compile(r"^([A-Za-z]{1,3})([1-9][0-9]*)$")


class SheetError(Exception):
    """A Sheets call failed. The text says what to do."""


# --------------------------------------------------------------------------
# A1 helpers
# --------------------------------------------------------------------------
def col_to_index(letters: str) -> int:
    """'A' -> 1, 'Z' -> 26, 'AB' -> 28."""
    number = 0
    for char in letters.upper():
        if not ("A" <= char <= "Z"):
            raise ValueError(f"not a column: {letters!r}")
        number = number * 26 + (ord(char) - 64)
    return number


def index_to_col(index: int) -> str:
    """1 -> 'A', 28 -> 'AB'."""
    if index < 1:
        raise ValueError(f"column index must be 1 or more, got {index}")
    letters = ""
    while index:
        index, rest = divmod(index - 1, 26)
        letters = chr(65 + rest) + letters
    return letters


def parse_cell(cell: str) -> tuple[int, int]:
    """'AB1' -> (row 1, column 28)."""
    match = _CELL_RE.match(cell.strip())
    if not match:
        raise SheetError(f"'{cell}' is not a cell. Use a cell like A1 or AB1.")
    return int(match.group(2)), col_to_index(match.group(1))


def quote_tab(tab: str) -> str:
    """Quote a tab name for A1 notation."""
    return "'" + tab.replace("'", "''") + "'"


# --------------------------------------------------------------------------
# The sheet
# --------------------------------------------------------------------------
class Sheet:
    """One spreadsheet."""

    def __init__(
        self,
        service: Any,
        spreadsheet_id: str,
        label: str,
        *,
        account_email: str = "",
        dry_run: bool = False,
        verbose: bool = False,
        max_cells: int = 5000,
    ) -> None:
        self.service = service
        self.id = spreadsheet_id
        self.label = label
        self.account_email = account_email
        self.dry_run = dry_run
        self.verbose = verbose
        self.max_cells = max(100, int(max_cells))

    # -- low level ---------------------------------------------------------
    def _explain(self, exc: HttpError, status: int | None) -> str:
        detail = ""
        try:
            payload = exc.error_details  # type: ignore[attr-defined]
        except Exception:  # noqa: BLE001
            payload = None
        if payload:
            detail = f"\n  Google said: {payload[0].get('message', '') if isinstance(payload[0], dict) else payload[0]}"
        if status == 404:
            return (
                f"cannot open workbook {self.label} (id {self.id}).\n"
                f"  Is it shared with {self.account_email or 'the service account'}?\n"
                "  Open the workbook, press Share, and add that address as an Editor."
            )
        if status == 403:
            return (
                f"Google refused access to workbook {self.label}."
                f"{detail}\n"
                f"  Check that {self.account_email or 'the service account'} is shared as an Editor,\n"
                "  and that the Google Sheets API is turned on for your Google Cloud project."
            )
        if status in RETRY_STATUS:
            return (
                f"Google was busy or asked us to slow down (HTTP {status}) while using "
                f"workbook {self.label}.{detail}\n"
                "  Wait a few minutes and run the tool again."
            )
        return f"Google returned HTTP {status} for workbook {self.label}.{detail}"

    def _execute(self, request: Any) -> dict:
        delay = 1.0
        letzte = ""
        for attempt in range(1, MAX_ATTEMPTS + 1):
            try:
                return request.execute()
            except HttpError as exc:
                status = getattr(getattr(exc, "resp", None), "status", None)
                try:
                    status = int(status) if status is not None else None
                except (TypeError, ValueError):
                    status = None
                if status not in RETRY_STATUS or attempt == MAX_ATTEMPTS:
                    raise SheetError(self._explain(exc, status)) from exc
                wait = delay + random.uniform(0, delay / 2)
                log.warning(
                    "Google is busy (HTTP %s). Waiting %.0f seconds, then try %d of %d.",
                    status, wait, attempt + 1, MAX_ATTEMPTS,
                )
                time.sleep(wait)
                delay = min(delay * 2, 30.0)
                letzte = self._explain(exc, status)
        raise SheetError(letzte or f"Google did not answer for workbook {self.label}.")

    def _values(self):
        return self.service.spreadsheets().values()

    # -- reads -------------------------------------------------------------
    def get(
        self,
        ranges: str | Sequence[str],
        render: str = "UNFORMATTED_VALUE",
        value_render: str | None = None,
    ) -> list[list[list[str]]]:
        """Read one or more A1 ranges in one batchGet call.

        Always returns one list of rows per input range. Missing values are "".
        """
        wanted = [ranges] if isinstance(ranges, str) else list(ranges)
        if not wanted:
            return []
        response = self._execute(
            self._values().batchGet(
                spreadsheetId=self.id,
                ranges=wanted,
                valueRenderOption=value_render or render,
            )
        )
        out: list[list[list[str]]] = []
        for value_range in response.get("valueRanges", []):
            out.append([[_text(cell) for cell in row] for row in value_range.get("values", [])])
        while len(out) < len(wanted):
            out.append([])
        return out

    def get_one(self, a1: str, value_render: str = "UNFORMATTED_VALUE") -> list[list[str]]:
        return self.get(a1, value_render=value_render)[0]

    # -- writes ------------------------------------------------------------
    def clear(self, ranges: Iterable[str]) -> int:
        """Clear values in one batchClear call. Returns the number of ranges."""
        wanted = [r for r in ranges if r]
        if not wanted:
            return 0
        if self.dry_run:
            log.info("DRY RUN: would clear %d range(s) in %s: %s", len(wanted), self.label, ", ".join(wanted))
            return len(wanted)
        self._execute(
            self._values().batchClear(spreadsheetId=self.id, body={"ranges": wanted})
        )
        if self.verbose:
            log.info("cleared %s", ", ".join(wanted))
        return len(wanted)

    def write_block(
        self,
        tab: str,
        start_row: int,
        start_col: int,
        block: Sequence[Sequence[Any]],
        value_input: str = "RAW",
        what: str = "",
    ) -> int:
        """Write a block of rows at (start_row, start_col).

        The block is split so one request holds about max_cells cells.
        Returns the number of cells written (or that would be written).
        """
        rows = [list(row) for row in block]
        if not rows:
            return 0
        width = max(len(row) for row in rows)
        if width == 0:
            return len(rows)
        padded = [row + [""] * (width - len(row)) for row in rows]

        per_request = max(1, self.max_cells // width)
        total_cells = len(padded) * width

        if self.dry_run:
            first = f"{index_to_col(start_col)}{start_row}"
            last = f"{index_to_col(start_col + width - 1)}{start_row + len(padded) - 1}"
            log.info(
                "DRY RUN: would write %d row(s) x %d column(s) to %s!%s:%s (%s)",
                len(padded), width, quote_tab(tab), first, last, what or "values",
            )
            return total_cells

        start_col_letters = index_to_col(start_col)
        end_col_letters = index_to_col(start_col + width - 1)
        written = 0
        for offset in range(0, len(padded), per_request):
            chunk = padded[offset : offset + per_request]
            row_from = start_row + offset
            row_to = row_from + len(chunk) - 1
            a1 = f"{quote_tab(tab)}!{start_col_letters}{row_from}:{end_col_letters}{row_to}"
            body = {
                "valueInputOption": value_input,
                "data": [{"range": a1, "values": chunk}],
            }
            self._execute(
                self._values().batchUpdate(spreadsheetId=self.id, body=body)
            )
            written += len(chunk) * width
            if self.verbose:
                log.info("wrote %s (%d cells, %s)", a1, len(chunk) * width, value_input)
        return written


def _text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "TRUE" if value else "FALSE"
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)


def last_used_row(rows: Sequence[Sequence[Any]]) -> int:
    """The 1-based number of the last row that holds any text."""
    last = 0
    for number, row in enumerate(rows, start=1):
        if any(str(cell).strip() for cell in row):
            last = number
    return last

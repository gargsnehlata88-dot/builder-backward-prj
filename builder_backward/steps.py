"""The six steps, in order.

Each step logs one plain-language line with the row counts. The steps share a
little state (the PRJ rows read in step 1, the last row that has a value in
column B), so they live in one small class.

Only the tabs named in config.toml are touched: the source tab and the three
target tabs. No other tab and no other workbook is changed.
"""

from __future__ import annotations

import logging

from .config import Config
from .db import run_query, to_text
from .parse import parse_rows
from .sheets import Sheet, index_to_col, last_used_row, parse_cell, quote_tab
from .textclean import clean_cell_text

log = logging.getLogger("builder_backward")

HEADER_LOCK = ["PRG ID", "locality ID"]


class StepError(Exception):
    """A step cannot go on. The text says what the user must change."""


class Pipeline:
    def __init__(self, cfg: Config, service, account_email: str = "", verbose: bool = False) -> None:
        self.cfg = cfg
        self.verbose = verbose
        self.dry = cfg.dry_run
        self.source = Sheet(
            service,
            cfg.source_id,
            "the SOURCE workbook (AS Targets)",
            account_email=account_email,
            dry_run=cfg.dry_run,
            verbose=verbose,
            max_cells=cfg.max_cells,
        )
        self.target = Sheet(
            service,
            cfg.target_id,
            "the TARGET workbook (Builder Backward)",
            account_email=account_email,
            dry_run=cfg.dry_run,
            verbose=verbose,
            max_cells=cfg.max_cells,
        )
        # Filled by step 1: one [prg_id, locality] pair per row, starting at A1.
        self.rows: list[list[str]] = []
        # Last row of PRJ that has a value in column B.
        self.last_row = 0

    # ------------------------------------------------------------------
    # helpers
    # ------------------------------------------------------------------
    @property
    def prj(self) -> str:
        return quote_tab(self.cfg.tab_prj)

    @property
    def nearby(self) -> str:
        return quote_tab(self.cfg.tab_nearby)

    @property
    def lock(self) -> str:
        return quote_tab(self.cfg.tab_lock)

    def _prefix(self) -> str:
        return "DRY RUN: " if self.dry else ""

    def _b_rows(self) -> set[int]:
        return {number for number, row in enumerate(self.rows, start=1) if row[1].strip()}

    def _formula(self, a1: str, step: str) -> str:
        """Read one cell with the FORMULA render option and check it is =..."""
        values = self.target.get_one(a1, value_render="FORMULA")
        cell = values[0][0] if values and values[0] else ""
        if not cell.strip().startswith("="):
            raise StepError(
                f"{a1.replace(quote_tab(self.cfg.tab_prj), self.cfg.tab_prj)} does not hold a formula.\n"
                f"  Step {step} copies whatever formula is there. Put your formula in that cell first."
            )
        if self.verbose:
            log.debug("%s formula: %s", a1, cell[:120])
        return cell

    # ------------------------------------------------------------------
    # step 1
    # ------------------------------------------------------------------
    def step1_copy_source(self) -> None:
        raw = self.source.get_one(f"{quote_tab(self.cfg.source_tab)}!A1:B")
        rows: list[list[str]] = []
        for row in raw:
            prg_id = row[0] if len(row) > 0 else ""
            locality = row[1] if len(row) > 1 else ""
            if not prg_id.strip() and not locality.strip():
                continue  # drop fully empty rows
            rows.append([prg_id, locality])
        self.rows = rows

        # Clear the data area we own on PRJ. The formula cells C1, D1 and F2 are
        # the templates for steps 3 and 5, so they must stay in place.
        self.target.clear([
            f"{self.prj}!A:B",
            f"{self.prj}!C2:E",
            f"{self.prj}!F3:F",
        ])
        self.target.write_block(self.cfg.tab_prj, 1, 1, rows, "RAW", "PRG ID and locality")

        log.info(
            "Step 1: %sread %d row(s) from SOURCE '%s'; cleared tab '%s'; wrote %d row(s) to A1:B%d.",
            self._prefix(), len(rows), self.cfg.source_tab, self.cfg.tab_prj,
            len(rows), max(1, len(rows)),
        )

    # ------------------------------------------------------------------
    # step 2
    # ------------------------------------------------------------------
    def step2_nearby_query(self) -> None:
        cell_rows = self.target.get_one(f"{self.nearby}!D1")
        sql = cell_rows[0][0] if cell_rows and cell_rows[0] else ""
        if self.dry:
            log.info(
                "Step 2: %scleared old results at %s!%s and ran the query from D1 against MariaDB.",
                self._prefix(), self.cfg.tab_nearby, self.cfg.query_output_cell,
            )
        columns, rows = run_query(self.cfg.db, sql)
        block = [[to_text(value) for value in row] for row in rows]
        if not columns:
            block = []

        start_row, start_col = parse_cell(self.cfg.query_output_cell)
        width = max(len(columns), max((len(row) for row in block), default=0), 1)
        end_col = max(start_col + width - 1, 702)  # ZZ

        # Clear the old output area so no stale row stays behind.
        existing = self.target.get_one(f"{self.nearby}!AB1:ZZ")
        last = last_used_row(existing)
        if last:
            self.target.clear([f"{self.nearby}!AB1:{index_to_col(end_col)}{last}"])

        if block:
            self.target.write_block(
                self.cfg.tab_nearby, start_row, start_col, block, "RAW", "query results"
            )

        log.info(
            "Step 2: %sran the query from '%s'!D1; wrote %d row(s) x %d column(s) at %s.",
            self._prefix(), self.cfg.tab_nearby, len(block), width if block else 0,
            self.cfg.query_output_cell,
        )

    # ------------------------------------------------------------------
    # step 3
    # ------------------------------------------------------------------
    def step3_copy_formulas_c_d(self) -> None:
        b_rows = self._b_rows()
        if not b_rows:
            raise StepError(
                f"column B on tab '{self.cfg.tab_prj}' is empty. Check the source tab "
                f"'{self.cfg.source_tab}' — column B holds the locality."
            )
        self.last_row = max(b_rows)

        formula_c = self._formula(f"{self.prj}!C1", "3")
        formula_d = self._formula(f"{self.prj}!D1", "3")

        block_c = [[formula_c if row in b_rows else ""] for row in range(1, self.last_row + 1)]
        block_d = [[formula_d if row in b_rows else ""] for row in range(1, self.last_row + 1)]
        self.target.write_block(self.cfg.tab_prj, 1, 3, block_c, "USER_ENTERED", "column C formulas")
        self.target.write_block(self.cfg.tab_prj, 1, 4, block_d, "USER_ENTERED", "column D formulas")

        log.info(
            "Step 3: %scopied the C1 formula down %d row(s) in column C and the D1 formula "
            "down %d row(s) in column D (rows 1-%d with a locality).",
            self._prefix(), len(b_rows), len(b_rows), self.last_row,
        )

    # ------------------------------------------------------------------
    # step 4
    # ------------------------------------------------------------------
    def step4_clean_e(self) -> None:
        if self.last_row < 1:
            log.info("Step 4: no rows to clean.")
            return
        values = self.target.get_one(f"{self.prj}!D1:D{self.last_row}")
        block: list[list[str]] = []
        filled = 0
        for index in range(self.last_row):
            cell = values[index][0] if index < len(values) and values[index] else ""
            cleaned = clean_cell_text(cell)
            if cleaned.strip():
                filled += 1
            block.append([cleaned])
        self.target.write_block(self.cfg.tab_prj, 1, 5, block, "RAW", "cleaned text")
        note = " (values from the previous run; formulas were not written in dry run)" if self.dry else ""
        log.info(
            "Step 4: %scleaned %d cell(s) from column D into column E, rows 1-%d, %d with text%s.",
            self._prefix(), len(block), self.last_row, filled, note,
        )

    # ------------------------------------------------------------------
    # step 5
    # ------------------------------------------------------------------
    def step5_copy_formula_f(self) -> None:
        if self.last_row < 2:
            log.info("Step 5: only one row with a locality; nothing to copy to column F.")
            return
        formula_f = self._formula(f"{self.prj}!F2", "5")
        b_rows = self._b_rows()
        block = [[formula_f if row in b_rows else ""] for row in range(2, self.last_row + 1)]
        self.target.write_block(self.cfg.tab_prj, 2, 6, block, "USER_ENTERED", "column F formulas")
        log.info(
            "Step 5: %scopied the F2 formula down %d row(s) in column F (rows 2-%d).",
            self._prefix(), len(b_rows - {1}), self.last_row,
        )

    # ------------------------------------------------------------------
    # step 6
    # ------------------------------------------------------------------
    def step6_parse_lock(self) -> None:
        cells: list[str] = []
        if self.last_row >= 2:
            values = self.target.get_one(f"{self.prj}!F2:F{self.last_row}")
            cells = [row[0] if row else "" for row in values]

        all_rows, skipped = parse_rows(cells, self.cfg.prg_id_side, dedupe=False)
        rows, _ = parse_rows(cells, self.cfg.prg_id_side, dedupe=self.cfg.dedupe)
        duplicates = len(all_rows) - len(rows)

        self.target.clear([self.lock])
        self.target.write_block(
            self.cfg.tab_lock, 1, 1, [HEADER_LOCK] + rows, "RAW", "PRG ID and locality ID"
        )

        note = " (values from the previous run; formulas were not written in dry run)" if self.dry else ""
        log.info(
            "Step 6: %sread %d cell(s) from column F, found %d pair(s), wrote %d row(s) to "
            "'%s' (dropped %d duplicate(s), skipped %d record(s) without a hyphen)%s.",
            self._prefix(), len(cells), len(all_rows), len(rows), self.cfg.tab_lock,
            duplicates if self.cfg.dedupe else 0, skipped, note,
        )

    # ------------------------------------------------------------------
    # all steps
    # ------------------------------------------------------------------
    def run(self) -> None:
        log.info(
            "%sStarting: source '%s' -> target '%s' (PRG ID side: %s, dedupe: %s).",
            self._prefix(), self.cfg.source_tab, self.cfg.tab_prj,
            self.cfg.prg_id_side, "on" if self.cfg.dedupe else "off",
        )
        self.step1_copy_source()
        self.step2_nearby_query()
        self.step3_copy_formulas_c_d()
        self.step4_clean_e()
        self.step5_copy_formula_f()
        self.step6_parse_lock()
        log.info("%sAll 6 steps finished.", "DRY RUN: " if self.dry else "")

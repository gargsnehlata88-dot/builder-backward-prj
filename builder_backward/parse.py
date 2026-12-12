"""Parse the F column of PRJ into PRG ID / locality ID pairs (step 6).

One cell holds many combinations, for example:
    123-45,123-46,124-88

Each comma is a new record. Each record splits on the hyphen into two fields.
`prg_id_side` says which field is the PRG ID.

Soft hyphen-free records are dropped and counted, so the log can say how many
were skipped.
"""

from __future__ import annotations

from typing import Iterable


def split_records(text: object) -> list[str]:
    """Split one cell into records. Comma and newline both start a record."""
    if text is None:
        return []
    raw = str(text).replace("\r\n", "\n").replace("\r", "\n")
    parts: list[str] = []
    for chunk in raw.split("\n"):
        for part in chunk.split(","):
            part = part.strip()
            if part:
                parts.append(part)
    return parts


def split_record(record: str, prg_id_side: str = "first") -> tuple[str, str] | None:
    """Split 'PRG-ID-LOCALITY' into (prg_id, locality_id). None if malformed."""
    if "-" not in record:
        return None
    left, right = record.split("-", 1)
    left, right = left.strip(), right.strip()
    if not left or not right:
        return None
    return (left, right) if prg_id_side == "first" else (right, left)


def parse_rows(
    cells: Iterable[object], prg_id_side: str = "first", dedupe: bool = True
) -> tuple[list[list[str]], int]:
    """Turn F column cells into output rows.

    Returns (rows, skipped) where rows are [prg_id, locality_id] lists in the
    original order, and skipped counts records without a hyphen.
    """
    rows: list[list[str]] = []
    seen: set[tuple[str, str]] = set()
    skipped = 0
    for cell in cells:
        for record in split_records(cell):
            pair = split_record(record, prg_id_side)
            if pair is None:
                skipped += 1
                continue
            if dedupe:
                if pair in seen:
                    continue
                seen.add(pair)
            rows.append([pair[0], pair[1]])
    return rows, skipped

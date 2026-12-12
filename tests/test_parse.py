"""Tests for step 6 parsing of the F column. No network, no files."""

from builder_backward.parse import parse_rows, split_record, split_records


def test_split_records_on_comma():
    assert split_records("123-45,123-46,124-88") == ["123-45", "123-46", "124-88"]


def test_split_records_ignores_spaces_and_empty_parts():
    assert split_records(" 123-45 , ,124-88,") == ["123-45", "124-88"]


def test_split_records_treats_newline_as_separator():
    assert split_records("123-45\n124-88") == ["123-45", "124-88"]


def test_split_records_empty_cell():
    assert split_records("") == []
    assert split_records(None) == []


def test_split_record_first_side():
    assert split_record("123-45", "first") == ("123", "45")


def test_split_record_second_side():
    assert split_record("123-45", "second") == ("45", "123")


def test_split_record_keeps_extra_hyphens_in_second_field():
    assert split_record("123-45-67", "first") == ("123", "45-67")
    assert split_record("123-45-67", "second") == ("45-67", "123")


def test_split_record_rejects_malformed():
    assert split_record("12345") is None
    assert split_record("-45") is None
    assert split_record("123-") is None
    assert split_record("") is None


def test_parse_rows_builds_two_columns():
    rows, skipped = parse_rows(["123-45,124-88"], "first")
    assert rows == [["123", "45"], ["124", "88"]]
    assert skipped == 0


def test_parse_rows_dedupes_and_keeps_order():
    rows, _ = parse_rows(["123-45,124-88,123-45", "124-88,999-11"], "first", dedupe=True)
    assert rows == [["123", "45"], ["124", "88"], ["999", "11"]]


def test_parse_rows_keeps_duplicates_when_off():
    rows, _ = parse_rows(["123-45,123-45"], "first", dedupe=False)
    assert rows == [["123", "45"], ["123", "45"]]


def test_parse_rows_counts_malformed_records():
    rows, skipped = parse_rows(["123-45,oops"], "first")
    assert rows == [["123", "45"]]
    assert skipped == 1


def test_parse_rows_second_side_swaps_fields():
    rows, _ = parse_rows(["123-45"], "second")
    assert rows == [["45", "123"]]


def test_parse_rows_strips_spaces_around_fields():
    rows, _ = parse_rows([" 123 - 45 , 9 - 8 "], "first")
    assert rows == [["123", "45"], ["9", "8"]]


def test_parse_rows_multiline_cell():
    rows, _ = parse_rows(["123-45\n124-88"], "first")
    assert rows == [["123", "45"], ["124", "88"]]

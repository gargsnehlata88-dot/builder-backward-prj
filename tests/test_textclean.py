"""Tests for step 4 text clean-up. No network, no files."""

from builder_backward.textclean import clean_cell_text, clean_line


def test_pipe_becomes_comma():
    assert clean_cell_text("12|34|56") == "12,34,56"


def test_gt_pipe_becomes_comma_in_one_step():
    # a: ">|" -> "|", then b: "|" -> ","
    assert clean_cell_text("12>|34") == "12,34"
    # b runs before c, so this never becomes ">," inside the text
    assert clean_cell_text("a>|b>|c") == "a,b,c"


def test_gt_comma_becomes_comma():
    # ">," is what is left when the pipe was already gone
    assert clean_cell_text("12>,34") == "12,34"


def test_leading_and_trailing_comma_removed():
    assert clean_cell_text(",12,34,") == "12,34"


def test_only_one_comma_removed_per_side():
    assert clean_cell_text(",,12,34,,") == ",12,34,"


def test_empty_values():
    assert clean_cell_text("") == ""
    assert clean_cell_text(None) == ""


def test_plain_text_untouched():
    assert clean_cell_text("Delhi NCR") == "Delhi NCR"


def test_multiline_cleaned_line_by_line():
    assert clean_cell_text(",12,34,\n,56,78,\n90,11") == "12,34\n56,78\n90,11"


def test_rules_apply_before_line_split():
    value = "12|34|56\n>|78,90,"
    assert clean_cell_text(value) == "12,34,56\n78,90"


def test_clean_line_keeps_inner_commas():
    assert clean_line(",a,b,") == "a,b"


def test_trailing_newline_keeps_both_lines():
    assert clean_cell_text(",a,\n") == "a\n"


def test_numbers_are_text():
    assert clean_cell_text(123) == "123"
    assert clean_cell_text(12.5) == "12.5"

"""Text clean-up for step 4.

Rules, in this order:
    a. ">|"  ->  "|"
    b. "|"   ->  ","
    c. ">,"  ->  ","
    d. remove one leading comma
    e. remove one trailing comma

Rules d and e apply to the whole cell text and to every line inside the cell.
"""

from __future__ import annotations


def _strip_one(text: str, char: str, left: bool) -> str:
    if left:
        return text[1:] if text.startswith(char) else text
    return text[:-1] if text.endswith(char) else text


def clean_line(line: str) -> str:
    """Remove one leading and one trailing comma from a single line."""
    return _strip_one(_strip_one(line, ",", left=True), ",", left=False)


def clean_cell_text(value: object) -> str:
    """Clean one cell. Rules a-c run on the whole text, d-e on each line."""
    text = "" if value is None else str(value)
    text = text.replace(">|", "|")   # a
    text = text.replace("|", ",")    # b
    text = text.replace(">,", ",")   # c
    # A leading comma at the start of the text is also the start of line 1,
    # so cleaning every line covers the whole text too.
    return "\n".join(clean_line(line) for line in text.split("\n"))

SPEC = {
    "slug": "format-table-helper",
    "title": "Add click.format_table for aligned text tables",
    "category": "output-formatting",
    "difficulty": "medium",
    "absent_symbols": [("src/click", "format_table")],
    "instruction": r'''# Add `click.format_table`

Printing aligned columns is a common need for CLI output (`ls`-like listings, status
tables). Click has `HelpFormatter` for help pages but nothing for application output.
Add a small public helper.

## Required API

In `click.formatting`, and exported as `click.format_table`:

```python
click.format_table(rows, headers=None, *, align="left", padding=2) -> str
```

* `rows`: any iterable (it may be a generator, consume it once) of rows; each row is a
  sequence of cells.
* `headers`: optional sequence of header cells.
* `align`: either one of `"left"`, `"right"`, `"center"` (applied to every column) or a
  sequence with one such value per column.
* `padding`: number of spaces between adjacent columns (`>= 0`).
* Returns one string. Lines are joined with `"\n"` and there is **no** trailing newline.
  It never prints anything.

## Rules

* Every cell is converted with `str()`; `None` becomes the empty string `""` (not
  `"None"`).
* The number of columns is the largest row length (headers included). Shorter rows are
  padded with empty cells.
* A column is as wide as its widest cell **as displayed**: ANSI escape sequences (for
  example from `click.style`) take no space. Use Click's existing helper for measuring
  (`click._compat.term_len`). Styled cells keep their escape codes in the output.
* Cells are padded to the column width according to `align`. For `"center"`, the extra
  space is split with the smaller half on the left: left padding is `pad // 2`, right
  padding is `pad - pad // 2`.
* Columns are separated by exactly `padding` spaces, then every output line has its
  trailing whitespace removed (`rstrip()`).
* If `headers` is given, the output starts with the header line, followed by a rule
  line made of `-` repeated to each column's width (columns separated by `padding`
  spaces), followed by the data rows. Headers are aligned like the column data.
* With no columns at all (no rows and no headers, or only empty rows) return `""`.
  With headers but no rows, return just the header line and the rule line.
* Invalid `align` (unknown name, or a sequence whose length is not the number of
  columns) and negative `padding` raise `ValueError`.

## Example

```python
>>> print(click.format_table([("alice", 30), ("bob", 4)], headers=("name", "age")))
name   age
-----  ---
alice  30
bob    4
```
''',
    "edits": [
        ("src/click/formatting.py",
         "def measure_table(rows: cabc.Iterable[tuple[str, str]]) -> tuple[int, ...]:\n",
         '''def format_table(
    rows: cabc.Iterable[cabc.Sequence[t.Any]],
    headers: cabc.Sequence[t.Any] | None = None,
    *,
    align: str | cabc.Sequence[str] = "left",
    padding: int = 2,
) -> str:
    """Format rows as a plain text table with aligned columns.

    :param rows: An iterable of rows, each a sequence of cells. Cells are
        converted with :func:`str`, ``None`` becomes an empty string.
    :param headers: Optional header cells. A rule line is added below them.
    :param align: ``"left"``, ``"right"`` or ``"center"`` for all columns, or one
        value per column.
    :param padding: Number of spaces between columns.
    :return: The table as a string without a trailing newline.
    """
    if padding < 0:
        raise ValueError("padding must not be negative.")

    def cell_text(cell: t.Any) -> str:
        return "" if cell is None else str(cell)

    body = [[cell_text(c) for c in row] for row in rows]
    head = None if headers is None else [cell_text(c) for c in headers]
    all_rows = ([head] if head is not None else []) + body
    ncols = max((len(r) for r in all_rows), default=0)

    if ncols == 0:
        return ""

    aligns = [align] * ncols if isinstance(align, str) else list(align)

    if len(aligns) != ncols:
        raise ValueError(f"Expected {ncols} alignment values, got {len(aligns)}.")

    for a in aligns:
        if a not in ("left", "right", "center"):
            raise ValueError(f"Unknown alignment {a!r}.")

    all_rows = [r + [""] * (ncols - len(r)) for r in all_rows]
    widths = [max(term_len(r[i]) for r in all_rows) for i in range(ncols)]
    gap = " " * padding

    def render(row: list[str]) -> str:
        cells = []

        for cell, width, how in zip(row, widths, aligns, strict=True):
            pad = width - term_len(cell)

            if how == "left":
                cells.append(cell + " " * pad)
            elif how == "right":
                cells.append(" " * pad + cell)
            else:
                left = pad // 2
                cells.append(" " * left + cell + " " * (pad - left))

        return gap.join(cells).rstrip()

    lines = [render(r) for r in all_rows]

    if head is not None:
        lines.insert(1, gap.join("-" * w for w in widths).rstrip())

    return "\\n".join(lines)


def measure_table(rows: cabc.Iterable[tuple[str, str]]) -> tuple[int, ...]:
'''),
        ("src/click/formatting.py",
         "import collections.abc as cabc\nfrom contextlib import contextmanager\n",
         "import collections.abc as cabc\nimport typing as t\nfrom contextlib import contextmanager\n"),
        ("src/click/__init__.py",
         "from .formatting import HelpFormatter as HelpFormatter\n",
         "from .formatting import format_table as format_table\nfrom .formatting import HelpFormatter as HelpFormatter\n"),
    ],
    "tests_file": "test_feature_format_table.py",
    "tests": r'''import pytest

import click


def test_example_from_spec():
    out = click.format_table([("alice", 30), ("bob", 4)], headers=("name", "age"))
    assert out == "name   age\n-----  ---\nalice  30\nbob    4"


def test_no_trailing_newline_or_trailing_spaces():
    out = click.format_table([("a", "b"), ("ccc", "d")])
    assert not out.endswith("\n")
    assert all(line == line.rstrip() for line in out.split("\n"))
    assert out == "a    b\nccc  d"


def test_right_align():
    out = click.format_table(
        [("alice", 30), ("bob", 4)], headers=("name", "age"), align="right"
    )
    assert out == " name  age\n-----  ---\nalice   30\n  bob    4"


def test_center_align_even_and_odd_padding():
    out = click.format_table([("a", "bcd"), ("abc", "d")], align="center", padding=1)
    assert out == " a  bcd\nabc  d"
    # odd padding: smaller half goes left
    out = click.format_table([("a", "z"), ("abcd", "z")], align="center", padding=1)
    assert out.split("\n") == [" a   z", "abcd z"]


def test_per_column_alignment():
    out = click.format_table([("ab", "1"), ("c", "22")], align=["left", "right"])
    assert out == "ab   1\nc   22"


def test_headers_follow_alignment_and_rule_uses_padding():
    out = click.format_table(
        [("x", "yyyy")], headers=("hhhh", "h"), align=("right", "center"), padding=3
    )
    assert out.split("\n") == ["hhhh    h", "----   ----", "   x   yyyy"]


def test_padding_zero_and_large():
    assert click.format_table([("ab", "c")], padding=0) == "abc"
    assert click.format_table([("ab", "c")], padding=5) == "ab     c"


def test_none_and_non_string_cells():
    out = click.format_table([("a", None), (1.5, True), (None, 7)])
    assert out.split("\n") == ["a", "1.5  True", "     7"]


def test_ragged_rows():
    assert click.format_table([("a", "b", "c"), ("d",)]) == "a  b  c\nd"
    out = click.format_table([("x",)], headers=("h1", "h2", "h3"))
    assert out.split("\n") == ["h1  h2  h3", "--  --  --", "x"]


def test_generator_input():
    rows = ((i, i * i) for i in range(1, 4))
    assert click.format_table(rows, headers="ab") == "a  b\n-  -\n1  1\n2  4\n3  9"


def test_empty_cases():
    assert click.format_table([]) == ""
    assert click.format_table([[]]) == ""
    assert click.format_table([], headers=[]) == ""
    assert click.format_table([], headers=["ab", "c"]) == "ab  c\n--  -"


def test_ansi_styles_do_not_count_towards_width():
    styled = click.style("ab", fg="red", bold=True)
    out = click.format_table([(styled, "1"), ("abcd", "2")])
    assert styled in out
    assert click.unstyle(out) == "ab    1\nabcd  2"
    right = click.format_table([(styled, "1"), ("abcd", "2")], align="right")
    assert click.unstyle(right) == "  ab  1\nabcd  2"


@pytest.mark.parametrize(
    "kwargs",
    [
        {"align": "middle"},
        {"align": ["left"]},
        {"align": ["left", "left", "left"]},
        {"align": ["left", "diagonal"]},
        {"padding": -1},
    ],
)
def test_invalid_arguments(kwargs):
    with pytest.raises(ValueError):
        click.format_table([("a", "b")], **kwargs)


def test_exported_and_pure():
    from click.formatting import format_table

    assert click.format_table is format_table
    assert isinstance(click.format_table([("a",)]), str)


def test_does_not_print(capsys):
    click.format_table([("a", "b")], headers=("x", "y"))
    captured = capsys.readouterr()
    assert captured.out == "" and captured.err == ""
''',
    "mutants": {
        "ignores-padding-argument": [
            ("src/click/formatting.py", 'gap = " " * padding', 'gap = "  "')],
        "no-rstrip": [
            ("src/click/formatting.py", "return gap.join(cells).rstrip()", "return gap.join(cells)")],
        "none-rendered-as-None": [
            ("src/click/formatting.py",
             'return "" if cell is None else str(cell)', "return str(cell)")],
        "len-instead-of-term_len": [
            ("src/click/formatting.py",
             "widths = [max(term_len(r[i]) for r in all_rows) for i in range(ncols)]",
             "widths = [max(len(r[i]) for r in all_rows) for i in range(ncols)]")],
        "center-bigger-half-left": [
            ("src/click/formatting.py", "left = pad // 2", "left = pad - pad // 2")],
        "rule-ignores-padding": [
            ("src/click/formatting.py",
             'lines.insert(1, gap.join("-" * w for w in widths).rstrip())',
             'lines.insert(1, "  ".join("-" * w for w in widths).rstrip())')],
        "negative-padding-accepted": [
            ("src/click/formatting.py", "if padding < 0:", "if False:")],
    },
}

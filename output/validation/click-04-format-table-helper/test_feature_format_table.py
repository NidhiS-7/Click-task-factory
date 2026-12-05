import pytest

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

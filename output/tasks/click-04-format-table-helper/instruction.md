# Add `click.format_table`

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

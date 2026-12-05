# Add a `click.ByteSize` parameter type

Command line tools constantly accept sizes ("`--max-upload 10MB`", "`--cache 512MiB`").
Today every Click user has to write their own converter. Add a built-in parameter type
that turns human-readable sizes into an integer number of bytes.

## Required API

Add a class `ByteSize` in `click.types` and export it as `click.ByteSize`
(it must be importable with `from click import ByteSize`).

```python
click.ByteSize(min=None, max=None)
```

* `min` / `max`: optional inclusive bounds, expressed in **bytes** (integers).
* `ByteSize.name` is the string `"bytesize"`.
* `ByteSize(...).to_info_dict()` returns the usual `param_type` / `name` keys plus
  `min` and `max` (so `{"param_type": "ByteSize", "name": "bytesize", "min": 1, "max": 9}`).

## Conversion rules (`convert(value, param, ctx)`)

* The result is always an `int`.
* A string is a non-negative decimal number (digits, optionally with a fractional part
  like `1.5`), optionally followed by a unit. Whitespace around the whole string and
  between the number and the unit is allowed. Units are case-insensitive.
* A missing unit or `B` means bytes.
* Decimal (SI) units use powers of 1000: `KB`, `MB`, `GB`, `TB`.
* Binary units use powers of 1024: `KiB`, `MiB`, `GiB`, `TiB`.
* Examples: `"10"` -> 10, `"1kb"` -> 1000, `"1.5KiB"` -> 1536, `"2 MB"` -> 2000000,
  `"  7 kib "` -> 7168.
* The final byte count must be a whole number. `"1.5KB"` is fine (1500) but `"0.5B"` or
  `"1.0001KB"` (1000.1 bytes) are rejected. Do not use binary floating point for this
  decision: `"0.1KB"` must give exactly `100`.
* An `int` value is accepted as a byte count as-is if it is not negative. A negative
  `int` is rejected.
* Anything else is rejected: empty strings, a unit without a number (`"KB"`), unknown
  units (`"1XB"`), negative numbers (`"-1KB"`), scientific notation (`"1e3"`), malformed
  numbers (`"1.5.2KB"`), and spaces inside a unit (`"1 K B"`).
* Rejections raise `click.BadParameter` (via `self.fail`). For an invalid string the
  message is `"{value!r} is not a valid byte size."`; for a valid number whose byte
  count is not whole it is `"{value!r} is not a whole number of bytes."`.
* After conversion, if `min` / `max` are set and the byte count is outside the inclusive
  range, raise `click.BadParameter` as well.

## Integration

The type must work as a regular option/argument type, e.g.
`@click.option("--limit", type=click.ByteSize(), default="1KB")` yields `1000` when the
option is omitted, and `--limit 2MiB` yields `2097152`. Invalid input must produce
Click's normal usage error (exit code 2, `Invalid value for '--limit'`).

Do not change behaviour of any existing type or command.

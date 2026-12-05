SPEC = {
    "slug": "bytesize-param-type",
    "title": "Add a human-readable ByteSize parameter type",
    "category": "parameter-types",
    "difficulty": "medium",
    "absent_symbols": [("src/click", "ByteSize")],
    "instruction": r'''# Add a `click.ByteSize` parameter type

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
''',
    "edits": [
        ("src/click/types.py",
         "import enum\nimport os\nimport stat\n",
         "import enum\nimport os\nimport re\nimport stat\n"),
        ("src/click/types.py",
         "class UUIDParameterType(ParamType[uuid.UUID]):\n",
         '''class ByteSizeInfoDict(ParamTypeInfoDict):
    min: int | None
    max: int | None


class ByteSize(ParamType[int]):
    """Converts a human readable size such as ``"10KB"`` or ``"1.5 MiB"`` to an
    integer number of bytes.

    Decimal units (``KB``, ``MB``, ``GB``, ``TB``) are powers of 1000, binary units
    (``KiB``, ``MiB``, ``GiB``, ``TiB``) are powers of 1024. Units are case
    insensitive and a missing unit means bytes. The result must be a whole number of
    bytes.

    :param min: Minimum allowed size in bytes (inclusive).
    :param max: Maximum allowed size in bytes (inclusive).
    """

    name = "bytesize"

    _UNITS: t.ClassVar[dict[str, int]] = {
        "": 1,
        "b": 1,
        "kb": 1000,
        "mb": 1000**2,
        "gb": 1000**3,
        "tb": 1000**4,
        "kib": 1024,
        "mib": 1024**2,
        "gib": 1024**3,
        "tib": 1024**4,
    }
    _PATTERN: t.ClassVar[re.Pattern[str]] = re.compile(
        r"(\\d+)(?:\\.(\\d+))?\\s*([a-z]*)", re.IGNORECASE
    )

    def __init__(self, min: int | None = None, max: int | None = None) -> None:
        self.min = min
        self.max = max

    def to_info_dict(self) -> ByteSizeInfoDict:  # type: ignore[override]
        info_dict = super().to_info_dict()
        info_dict.update(min=self.min, max=self.max)  # type: ignore[typeddict-unknown-key]
        return t.cast("ByteSizeInfoDict", info_dict)

    def convert(
        self, value: t.Any, param: Parameter | None, ctx: Context | None
    ) -> int:
        if isinstance(value, int) and not isinstance(value, bool):
            size = value
            if size < 0:
                self.fail(
                    _("{value!r} is not a valid byte size.").format(value=value),
                    param,
                    ctx,
                )
        else:
            text = str(value).strip()
            match = self._PATTERN.fullmatch(text)
            multiplier = self._UNITS.get(match.group(3).lower()) if match else None

            if match is None or multiplier is None:
                self.fail(
                    _("{value!r} is not a valid byte size.").format(value=value),
                    param,
                    ctx,
                )

            # Exact integer arithmetic: "1.5KB" is 15 * 1000 / 10 bytes.
            fraction = match.group(2) or ""
            numerator = int(match.group(1) + fraction) * multiplier
            denominator = 10 ** len(fraction)

            if numerator % denominator:
                self.fail(
                    _("{value!r} is not a whole number of bytes.").format(value=value),
                    param,
                    ctx,
                )

            size = numerator // denominator

        if (self.min is not None and size < self.min) or (
            self.max is not None and size > self.max
        ):
            self.fail(
                _("{value!r} is out of range ({size} bytes).").format(
                    value=value, size=size
                ),
                param,
                ctx,
            )

        return size

    def __repr__(self) -> str:
        return "ByteSize()"


class UUIDParameterType(ParamType[uuid.UUID]):
'''),
        ("src/click/__init__.py",
         "from .types import BOOL as BOOL\n",
         "from .types import BOOL as BOOL\nfrom .types import ByteSize as ByteSize\n"),
    ],
    "tests_file": "test_feature_bytesize.py",
    "tests": r'''import pytest

import click
from click.testing import CliRunner


def conv(value, **kw):
    return click.ByteSize(**kw).convert(value, None, None)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("0", 0),
        ("10", 10),
        ("10B", 10),
        ("10b", 10),
        ("1KB", 1000),
        ("1kb", 1000),
        ("1Kb", 1000),
        ("1KiB", 1024),
        ("1kib", 1024),
        ("1.5KB", 1500),
        ("1.5KiB", 1536),
        ("2 MB", 2_000_000),
        ("2MiB", 2 * 1024**2),
        ("1GB", 10**9),
        ("1GiB", 1024**3),
        ("1TB", 10**12),
        ("1TiB", 1024**4),
        ("  7 kib ", 7168),
        ("0.1KB", 100),
        ("1.0KB", 1000),
        ("0.001TB", 10**9),
    ],
)
def test_valid_sizes(text, expected):
    result = conv(text)
    assert result == expected
    assert type(result) is int


def test_int_passthrough():
    assert conv(5) == 5
    assert conv(0) == 0
    assert type(conv(5)) is int


def test_negative_int_rejected():
    with pytest.raises(click.BadParameter):
        conv(-1)


@pytest.mark.parametrize(
    "text", ["", "   ", "abc", "KB", "-1KB", "1XB", "1.5.2KB", "1 K B", "1e3", ".5KB", "1,5KB", "5 5"]
)
def test_invalid_strings(text):
    with pytest.raises(click.BadParameter) as exc:
        conv(text)
    assert "is not a valid byte size." in exc.value.message
    assert repr(text) in exc.value.message


@pytest.mark.parametrize("text", ["0.5B", "1.0001KB", "0.0001KiB", "1.5B"])
def test_fractional_bytes_rejected(text):
    with pytest.raises(click.BadParameter) as exc:
        conv(text)
    assert "is not a whole number of bytes." in exc.value.message


def test_bounds_are_inclusive():
    assert conv("10", min=10, max=100) == 10
    assert conv("100B", min=10, max=100) == 100
    assert conv("50", min=10, max=100) == 50


@pytest.mark.parametrize("text", ["9", "101", "1KB"])
def test_out_of_range(text):
    with pytest.raises(click.BadParameter):
        conv(text, min=10, max=100)


def test_only_min_or_only_max():
    assert conv("1TB", min=5) == 10**12
    assert conv("0", max=5) == 0
    with pytest.raises(click.BadParameter):
        conv("4", min=5)
    with pytest.raises(click.BadParameter):
        conv("6", max=5)


def test_info_dict_and_name():
    assert click.ByteSize.name == "bytesize"
    assert click.ByteSize(min=1, max=9).to_info_dict() == {
        "param_type": "ByteSize",
        "name": "bytesize",
        "min": 1,
        "max": 9,
    }
    assert click.ByteSize().to_info_dict()["min"] is None


def test_exported():
    assert click.ByteSize is click.types.ByteSize
    assert issubclass(click.ByteSize, click.ParamType)


def make_cli(**option_kw):
    @click.command()
    @click.option("--limit", type=click.ByteSize(), **option_kw)
    def cli(limit):
        click.echo(repr(limit))

    return cli


def test_option_integration():
    runner = CliRunner()
    cli = make_cli(default="1KB")
    assert runner.invoke(cli, []).output.strip() == "1000"
    assert runner.invoke(cli, ["--limit", "2MiB"]).output.strip() == "2097152"
    assert runner.invoke(cli, ["--limit=1.5 kb"]).output.strip() == "1500"


def test_option_int_default_and_error():
    runner = CliRunner()
    assert runner.invoke(make_cli(default=1024), []).output.strip() == "1024"
    result = runner.invoke(make_cli(), ["--limit", "lots"])
    assert result.exit_code == 2
    assert "Invalid value for '--limit'" in result.output
    assert "is not a valid byte size." in result.output


def test_argument_and_help_metavar():
    @click.command()
    @click.argument("size", type=click.ByteSize(max=2048))
    def cli(size):
        click.echo(size)

    runner = CliRunner()
    assert runner.invoke(cli, ["2KiB"]).output.strip() == "2048"
    assert runner.invoke(cli, ["3KiB"]).exit_code == 2
    assert "SIZE" in runner.invoke(cli, ["--help"]).output
''',
    "mutants": {
        "decimal-kb-uses-1024": [
            ("src/click/types.py", '"kb": 1000,', '"kb": 1024,')],
        "accept-fractional-bytes": [
            ("src/click/types.py", "if numerator % denominator:", "if False:")],
        "case-sensitive-units": [
            ("src/click/types.py", "match.group(3).lower()", "match.group(3)")],
        "min-bound-exclusive": [
            ("src/click/types.py", "size < self.min", "size <= self.min")],
        "fraction-digits-ignored": [
            ("src/click/types.py", "int(match.group(1) + fraction)", "int(match.group(1))")],
        "negative-int-accepted": [
            ("src/click/types.py", "            if size < 0:\n                self.fail(", "            if False:\n                self.fail(")],
    },
}

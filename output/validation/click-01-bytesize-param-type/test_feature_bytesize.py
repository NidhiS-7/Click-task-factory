import pytest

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

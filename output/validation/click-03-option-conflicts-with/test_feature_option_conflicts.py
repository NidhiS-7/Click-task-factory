import pytest

import click
from click.testing import CliRunner


def flags_cli(**kw):
    @click.command()
    @click.option("--json", "json_", is_flag=True, conflicts_with=["csv"], **kw)
    @click.option("--csv", is_flag=True)
    def cli(json_, csv):
        click.echo(f"json={json_} csv={csv}")

    return cli


def test_conflict_detected():
    result = CliRunner().invoke(flags_cli(), ["--json", "--csv"])
    assert result.exit_code == 2
    assert "Usage:" in result.output
    assert "Option '--json' cannot be used together with option '--csv'." in result.output


def test_symmetric_order_independent():
    result = CliRunner().invoke(flags_cli(), ["--csv", "--json"])
    assert result.exit_code == 2
    assert "Option '--json' cannot be used together with option '--csv'." in result.output


@pytest.mark.parametrize("args", [[], ["--json"], ["--csv"]])
def test_single_or_no_option_is_fine(args):
    result = CliRunner().invoke(flags_cli(), args)
    assert result.exit_code == 0, result.output


def test_defaults_do_not_conflict():
    @click.command()
    @click.option("--stdout", is_flag=True, conflicts_with=["out"])
    @click.option("--out", default="result.txt")
    def cli(stdout, out):
        click.echo(f"{stdout} {out}")

    result = CliRunner().invoke(cli, ["--stdout"])
    assert result.exit_code == 0, result.output
    assert result.output == "True result.txt\n"
    assert CliRunner().invoke(cli, ["--stdout", "--out", "x"]).exit_code == 2


def test_environment_does_not_conflict():
    @click.command()
    @click.option("--stdout", is_flag=True, conflicts_with=["out"])
    @click.option("--out", envvar="OUT_FILE")
    def cli(stdout, out):
        click.echo(f"{stdout} {out}")

    result = CliRunner().invoke(cli, ["--stdout"], env={"OUT_FILE": "from-env"})
    assert result.exit_code == 0, result.output
    assert result.output == "True from-env\n"
    # the other direction: env on the declaring option, CLI on the other
    @click.command()
    @click.option("--stdout", is_flag=True, envvar="TO_STDOUT", conflicts_with=["out"])
    @click.option("--out")
    def cli2(stdout, out):
        click.echo(f"{stdout} {out}")

    result = CliRunner().invoke(cli2, ["--out", "f"], env={"TO_STDOUT": "1"})
    assert result.exit_code == 0, result.output


def test_default_map_does_not_conflict():
    cli = flags_cli()
    result = CliRunner().invoke(cli, ["--json"], default_map={"csv": True})
    assert result.exit_code == 0, result.output


def test_message_uses_first_declared_name():
    @click.command()
    @click.option("-j", "--json", "json_", is_flag=True, conflicts_with=["fmt"])
    @click.option("--format", "-f", "fmt")
    def cli(json_, fmt):
        pass

    result = CliRunner().invoke(cli, ["--json", "-f", "x"])
    assert result.exit_code == 2
    assert "Option '-j' cannot be used together with option '--format'." in result.output


def test_first_conflict_in_given_order():
    @click.command()
    @click.option("--a", is_flag=True, conflicts_with=("c", "b"))
    @click.option("--b", is_flag=True)
    @click.option("--c", is_flag=True)
    def cli(a, b, c):
        pass

    result = CliRunner().invoke(cli, ["--a", "--b", "--c"])
    assert "Option '--a' cannot be used together with option '--c'." in result.output


def test_first_conflict_in_parameter_order():
    @click.command()
    @click.option("--x", is_flag=True, conflicts_with=["z"])
    @click.option("--y", is_flag=True, conflicts_with=["z"])
    @click.option("--z", is_flag=True)
    def cli(x, y, z):
        pass

    # decorators apply bottom-up, so parameter order is --z, --y, --x ... the
    # declaring option checked first is the first one in command.params
    names = [p.name for p in cli.params]
    first = next(n for n in names if n in ("x", "y"))
    result = CliRunner().invoke(cli, ["--x", "--y", "--z"])
    assert f"Option '--{first}' cannot" in result.output


def test_string_form_and_attribute():
    opt = click.Option(["--a"], conflicts_with="b")
    assert opt.conflicts_with == ("b",)
    assert click.Option(["--a"]).conflicts_with == ()
    assert click.Option(["--a"], conflicts_with=["b", "c"]).conflicts_with == ("b", "c")
    assert click.Option(["--a"], conflicts_with=None).conflicts_with == ()


def test_self_conflict_rejected():
    # a different name is fine ...
    click.Option(["--a"], conflicts_with=["b"])
    click.Option(["--dry-run"], conflicts_with=["force"])
    # ... but the option's own name is not
    with pytest.raises(TypeError, match="conflict with itself"):
        click.Option(["--a"], conflicts_with=["a"])
    with pytest.raises(TypeError):
        click.Option(["--dry-run"], conflicts_with=["x", "dry_run"])


def test_unknown_name_is_programming_error():
    @click.command()
    @click.option("--a", is_flag=True, conflicts_with=["nonexistent"])
    def cli(a):
        pass

    with pytest.raises(RuntimeError, match="nonexistent"):
        cli.main(["--a"], standalone_mode=False)
    with pytest.raises(RuntimeError, match="nonexistent"):
        cli.main([], standalone_mode=False)


def test_resilient_parsing_skips_check():
    cli = flags_cli()
    ctx = cli.make_context("cli", ["--json", "--csv"], resilient_parsing=True)
    assert ctx.params["json_"] is True and ctx.params["csv"] is True


def test_group_level_options():
    @click.group()
    @click.option("--quiet", is_flag=True, conflicts_with=["verbose"])
    @click.option("--verbose", is_flag=True)
    def cli(quiet, verbose):
        pass

    @cli.command()
    def run():
        click.echo("ok")

    runner = CliRunner()
    assert runner.invoke(cli, ["--quiet", "run"]).output == "ok\n"
    result = runner.invoke(cli, ["--quiet", "--verbose", "run"])
    assert result.exit_code == 2
    assert "Option '--quiet' cannot be used together with option '--verbose'." in result.output


def test_subcommand_options_and_underscore_names():
    @click.group()
    def cli():
        pass

    @cli.command()
    @click.option("--dry-run", is_flag=True, conflicts_with=["force_it"])
    @click.option("--force-it", is_flag=True)
    def apply(dry_run, force_it):
        click.echo("applied")

    runner = CliRunner()
    assert runner.invoke(cli, ["apply", "--dry-run"]).output == "applied\n"
    result = runner.invoke(cli, ["apply", "--dry-run", "--force-it"])
    assert result.exit_code == 2
    assert "Option '--dry-run' cannot be used together with option '--force-it'." in result.output


def test_info_dict_unchanged():
    info = click.Option(["--a"], conflicts_with=["b"]).to_info_dict()
    assert "conflicts_with" not in info

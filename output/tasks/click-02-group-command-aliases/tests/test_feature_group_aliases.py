import pytest

import click
from click.testing import CliRunner


def named_group():
    @click.group()
    def cli():
        pass

    seen = {}

    @cli.command(name="list", aliases=["ls", "l"], help="List things.")
    @click.pass_context
    def list_cmd(ctx):
        seen["info_name"] = ctx.info_name
        seen["invoked"] = ctx.parent.invoked_subcommand
        click.echo("listing")

    @cli.command(help="Remove things.")
    def remove():
        click.echo("removing")

    return cli, seen


@pytest.mark.parametrize("name", ["list", "ls", "l"])
def test_all_names_invoke(name):
    cli, seen = named_group()
    result = CliRunner().invoke(cli, [name])
    assert result.exit_code == 0, result.output
    assert result.output == "listing\n"
    assert seen == {"info_name": "list", "invoked": "list"}


def test_aliases_mapping_and_lookup():
    cli, _ = named_group()
    assert cli.aliases == {"ls": "list", "l": "list"}
    ctx = click.Context(cli)
    assert cli.get_command(ctx, "ls") is cli.commands["list"]
    assert cli.get_command(ctx, "l") is cli.commands["list"]
    assert cli.get_command(ctx, "nope") is None
    assert sorted(cli.commands) == ["list", "remove"]
    assert cli.list_commands(ctx) == ["list", "remove"]
    assert sorted(cli.to_info_dict(ctx)["commands"]) == ["list", "remove"]


def test_group_starts_without_aliases():
    assert click.Group("x").aliases == {}


def test_usage_line_uses_canonical_name():
    cli, _ = named_group()
    result = CliRunner().invoke(cli, ["ls", "--help"])
    assert result.exit_code == 0
    assert "Usage: cli list [OPTIONS]" in result.output
    result = CliRunner().invoke(cli, ["ls", "--bogus"])
    assert result.exit_code == 2
    assert "Usage: cli list [OPTIONS]" in result.output


def test_help_lists_aliases_in_one_row():
    cli, _ = named_group()
    out = CliRunner().invoke(cli, ["--help"]).output
    lines = [ln.strip() for ln in out.splitlines()]
    assert any(ln.startswith("list, ls, l ") and ln.endswith("List things.") for ln in lines)
    assert any(ln.startswith("remove ") for ln in lines)
    assert sum("ls" in ln.split() or "ls," in ln.split() for ln in lines) == 1


def test_hidden_command_aliases_stay_hidden():
    @click.group()
    def cli():
        pass

    @cli.command(hidden=True, aliases=["sec"])
    def secret():
        click.echo("shh")

    out = CliRunner().invoke(cli, ["--help"]).output
    assert "secret" not in out and "sec" not in out
    assert CliRunner().invoke(cli, ["sec"]).output == "shh\n"


def test_unknown_command_still_errors():
    cli, _ = named_group()
    result = CliRunner().invoke(cli, ["lss"])
    assert result.exit_code == 2
    assert "No such command 'lss'." in result.output


def test_group_decorator_aliases_and_nesting():
    @click.group()
    def cli():
        pass

    @cli.group(name="config", aliases=["cfg"])
    def config():
        pass

    @config.command(name="show", aliases=["s"])
    def show():
        click.echo("show!")

    runner = CliRunner()
    assert cli.aliases == {"cfg": "config"}
    assert config.aliases == {"s": "show"}
    assert runner.invoke(cli, ["cfg", "s"]).output == "show!\n"
    assert runner.invoke(cli, ["config", "show"]).output == "show!\n"


def test_chain_mode():
    @click.group(chain=True)
    def cli():
        pass

    @cli.command(name="build", aliases=["b"])
    def build_cmd():
        click.echo("build")

    @cli.command(name="test", aliases=["t"])
    def test_cmd():
        click.echo("test")

    result = CliRunner().invoke(cli, ["b", "t", "build"])
    assert result.exit_code == 0, result.output
    assert result.output.split() == ["build", "test", "build"]


def test_add_command_aliases_argument():
    cli = click.Group("cli")
    cmd = click.Command("run", callback=lambda: click.echo("ran"))
    cli.add_command(cmd, aliases=("r",))
    cli.add_command(cmd, name="go", aliases=("g",))
    assert cli.aliases == {"r": "run", "g": "go"}
    assert CliRunner().invoke(cli, ["g"]).output == "ran\n"


def test_aliases_does_not_reach_command_constructor():
    @click.group()
    def cli():
        pass

    @cli.command(aliases=["x"], short_help="hi")
    def cmd():
        pass

    assert not hasattr(cli.commands["cmd"], "aliases")


@pytest.mark.parametrize(
    ("aliases", "bad"),
    [
        (["run"], "run"),        # same as own name
        (["other"], "other"),    # existing command
        (["o"], "o"),            # existing alias
        (["z", "z"], "z"),       # repeated in same call
    ],
)
def test_conflicts_raise_before_mutating(aliases, bad):
    cli = click.Group("cli")
    cli.add_command(click.Command("other"), aliases=["o"])
    before_cmds, before_aliases = dict(cli.commands), dict(cli.aliases)
    with pytest.raises(ValueError, match=repr(bad)):
        cli.add_command(click.Command("run"), aliases=aliases)
    assert cli.commands == before_cmds
    assert cli.aliases == before_aliases


def test_command_name_conflicting_with_alias():
    cli = click.Group("cli")
    cli.add_command(click.Command("other"), aliases=["o"])
    with pytest.raises(ValueError, match="'o'"):
        cli.add_command(click.Command("o"))
    assert "o" not in cli.commands


def test_group_without_aliases_unchanged():
    @click.group()
    def cli():
        pass

    @cli.command()
    def a():
        click.echo("a")

    out = CliRunner().invoke(cli, ["--help"]).output
    assert "Commands:\n  a\n" in out
    assert CliRunner().invoke(cli, ["a"]).output == "a\n"

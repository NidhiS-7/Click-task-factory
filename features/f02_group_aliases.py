SPEC = {
    "slug": "group-command-aliases",
    "title": "Support command aliases on groups",
    "category": "command-dispatch",
    "difficulty": "medium",
    "absent_symbols": [("src/click/core.py", "aliases")],
    "instruction": r'''# Command aliases for `click.Group`

Many CLIs let a subcommand be reached under several names (`git co`, `docker ls`).
Click groups only know one name per command. Add alias support to `click.Group`.

## Required API

1. `Group.command(...)` and `Group.group(...)` accept a new keyword `aliases`, an
   iterable of extra names:

   ```python
   @cli.command(aliases=["ls", "l"])
   def list_(): ...
   ```
   (`aliases` is consumed by the group; it must **not** be passed on to the `Command`
   constructor.)

2. `Group.add_command(cmd, name=None, aliases=())` takes the same optional iterable.

3. `Group.aliases` is a dict mapping each alias to the **canonical command name**
   it stands for (`{"ls": "list", "l": "list"}`). It starts empty.

## Behaviour

* Invoking an alias runs the command exactly like its canonical name. The sub-context's
  `info_name`, the parent's `ctx.invoked_subcommand`, and the "Usage:" line of the
  command's help/error output all use the **canonical** name, not the alias.
* `Group.get_command(ctx, alias)` returns the command.
* Aliases are **not** listed by `list_commands()` and are not separate keys of
  `Group.commands` or of `to_info_dict()["commands"]`.
* In the group's `--help`, the "Commands" section lists a command that has aliases
  under a single row whose label is the canonical name followed by its aliases in the
  order they were registered, separated by `", "` (for example `list, ls, l`). Hidden
  commands (and therefore their aliases) stay hidden. Commands without aliases are
  listed as before.
* Aliases work with chained groups and nested groups the same way.
* Unknown names still raise the normal "No such command" error.
* Registration errors: `add_command` (and therefore the decorators) must raise
  `ValueError` — **before** changing any state — if an alias is equal to the command's
  own name, equal to an already registered command name or alias, or repeated within
  the same call; it must also raise `ValueError` when the command's own name is already
  used as an alias. The error message must contain the `repr` of the offending name
  (for example `'ls'`).

Existing behaviour of groups without aliases must be unchanged.
''',
    "edits": [
        ("src/click/core.py",
         "        #: The registered subcommands by their exported names.\n"
         "        self.commands = commands\n",
         "        #: The registered subcommands by their exported names.\n"
         "        self.commands = commands\n"
         "        #: Maps each alias to the canonical name of the command it stands for.\n"
         "        self.aliases: dict[str, str] = {}\n"),
        ("src/click/core.py",
         "    def add_command(self, cmd: Command, name: str | None = None) -> None:\n"
         '        """Registers another :class:`Command` with this group.  If the name\n'
         "        is not provided, the name of the command is used.\n"
         '        """\n'
         "        name = name or cmd.name\n"
         "        if name is None:\n"
         '            raise TypeError("Command has no name.")\n'
         "        _check_nested_chain(self, name, cmd, register=True)\n"
         "        self.commands[name] = cmd\n",
         "    def add_command(\n"
         "        self,\n"
         "        cmd: Command,\n"
         "        name: str | None = None,\n"
         "        aliases: cabc.Iterable[str] = (),\n"
         "    ) -> None:\n"
         '        """Registers another :class:`Command` with this group.  If the name\n'
         "        is not provided, the name of the command is used.\n\n"
         "        :param aliases: Additional names under which the command can be\n"
         "            invoked. They must not collide with existing names or aliases.\n"
         '        """\n'
         "        name = name or cmd.name\n"
         "        if name is None:\n"
         '            raise TypeError("Command has no name.")\n'
         "        alias_list = list(aliases)\n"
         "        if name in self.aliases:\n"
         "            raise ValueError(\n"
         '                f"Command name {name!r} conflicts with an existing alias."\n'
         "            )\n"
         "        taken = set(self.commands) | set(self.aliases)\n"
         "        for alias in alias_list:\n"
         "            if alias == name or alias in taken:\n"
         "                raise ValueError(\n"
         '                    f"Alias {alias!r} conflicts with an existing command or alias."\n'
         "                )\n"
         "            taken.add(alias)\n"
         "        _check_nested_chain(self, name, cmd, register=True)\n"
         "        self.commands[name] = cmd\n"
         "        for alias in alias_list:\n"
         "            self.aliases[alias] = name\n"),
        ("src/click/core.py",
         "        if self.command_class and kwargs.get(\"cls\") is None:\n"
         "            kwargs[\"cls\"] = self.command_class\n\n"
         "        def decorator(f: t.Callable[..., t.Any]) -> Command:\n"
         "            cmd: Command = command(*args, **kwargs)(f)\n"
         "            self.add_command(cmd)\n"
         "            return cmd\n",
         "        if self.command_class and kwargs.get(\"cls\") is None:\n"
         "            kwargs[\"cls\"] = self.command_class\n\n"
         "        aliases = kwargs.pop(\"aliases\", ())\n\n"
         "        def decorator(f: t.Callable[..., t.Any]) -> Command:\n"
         "            cmd: Command = command(*args, **kwargs)(f)\n"
         "            self.add_command(cmd, aliases=aliases)\n"
         "            return cmd\n"),
        ("src/click/core.py",
         "        def decorator(f: t.Callable[..., t.Any]) -> Group:\n"
         "            cmd: Group = group(*args, **kwargs)(f)\n"
         "            self.add_command(cmd)\n"
         "            return cmd\n",
         "        aliases = kwargs.pop(\"aliases\", ())\n\n"
         "        def decorator(f: t.Callable[..., t.Any]) -> Group:\n"
         "            cmd: Group = group(*args, **kwargs)(f)\n"
         "            self.add_command(cmd, aliases=aliases)\n"
         "            return cmd\n"),
        ("src/click/core.py",
         "        return self.commands.get(cmd_name)\n\n    def list_commands",
         "        cmd = self.commands.get(cmd_name)\n"
         "        if cmd is None and cmd_name in self.aliases:\n"
         "            cmd = self.commands.get(self.aliases[cmd_name])\n"
         "        return cmd\n\n    def list_commands"),
        ("src/click/core.py",
         "        # allow for 3 times the default spacing\n"
         "        if len(commands):\n"
         "            limit = formatter.width - 6 - max(len(cmd[0]) for cmd in commands)\n\n"
         "            rows = []\n"
         "            for subcommand, cmd in commands:\n"
         "                help = cmd.get_short_help_str(limit)\n"
         "                rows.append((subcommand, help))\n",
         "        # allow for 3 times the default spacing\n"
         "        if len(commands):\n"
         "            labels = [\n"
         "                \", \".join(\n"
         "                    [\n"
         "                        name,\n"
         "                        *(a for a, target in self.aliases.items() if target == name),\n"
         "                    ]\n"
         "                )\n"
         "                for name, _cmd in commands\n"
         "            ]\n"
         "            limit = formatter.width - 6 - max(len(label) for label in labels)\n\n"
         "            rows = []\n"
         "            for label, (_name, cmd) in zip(labels, commands, strict=True):\n"
         "                help = cmd.get_short_help_str(limit)\n"
         "                rows.append((label, help))\n"),
        ("src/click/core.py",
         "        return cmd_name if cmd else None, cmd, args[1:]\n",
         "        canonical = self.aliases.get(cmd_name, cmd_name) if cmd else None\n"
         "        return canonical, cmd, args[1:]\n"),
    ],
    "tests_file": "test_feature_group_aliases.py",
    "tests": r'''import pytest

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
''',
    "mutants": {
        "canonical-name-not-used": [
            ("src/click/core.py",
             "canonical = self.aliases.get(cmd_name, cmd_name) if cmd else None",
             "canonical = cmd_name if cmd else None")],
        "no-conflict-check-with-existing-commands": [
            ("src/click/core.py",
             "taken = set(self.commands) | set(self.aliases)",
             "taken = set(self.aliases)")],
        "help-omits-aliases": [
            ("src/click/core.py",
             "*(a for a, target in self.aliases.items() if target == name),",
             "")],
        "mutate-before-validating": [
            ("src/click/core.py",
             "        taken = set(self.commands) | set(self.aliases)\n        for alias in alias_list:\n            if alias == name or alias in taken:",
             "        taken = set(self.commands) | set(self.aliases)\n        self.commands[name] = cmd\n        for alias in alias_list:\n            if alias == name or alias in taken:")],
        "aliases-leak-into-list-commands": [
            ("src/click/core.py",
             "        return sorted(self.commands)",
             "        return sorted([*self.commands, *self.aliases])")],
    },
}

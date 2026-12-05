SPEC = {
    "slug": "option-conflicts-with",
    "title": "Declare mutually exclusive options with conflicts_with",
    "category": "option-validation",
    "difficulty": "medium",
    "absent_symbols": [("src/click/core.py", "conflicts_with")],
    "instruction": r'''# Mutually exclusive options: `Option(conflicts_with=...)`

Users regularly need "`--json` or `--csv`, never both". Click has no declarative way to
say so; everyone writes the check by hand inside the command. Add one.

## Required API

`click.Option` (and therefore `@click.option`) accepts a new keyword argument:

```python
@click.option("--stdout", is_flag=True, conflicts_with=["out"])
@click.option("--out", default="result.txt")
```

* `conflicts_with` is a sequence of **parameter names** (the Python names as they
  appear in `ctx.params`, e.g. `"out"` for `--out`, `"dry_run"` for `--dry-run`), or a
  single `str` which is treated as a one-element sequence. Default: no conflicts.
* It is stored on the option as `Option.conflicts_with`, a **tuple** of names
  (`()` when not given).
* Declaring it on one option is enough: the conflict applies in both directions, no
  matter which of the two options appears first on the command line.

## Behaviour

* A conflict exists only when **both** options were given explicitly **on the command
  line** (their parameter source is `ParameterSource.COMMANDLINE`). A value that comes
  from a default, an environment variable, `default_map`, or a prompt never triggers a
  conflict. Giving only one of the two options is fine.
* On conflict, parsing fails with `click.UsageError` (exit code 2, with the usual
  `Usage:` block) and the message
  `Option '<A>' cannot be used together with option '<B>'.`
  where `<A>` is the **first** declared name (`opts[0]`) of the option that declares
  `conflicts_with`, and `<B>` the first declared name of the other option. For example
  `@click.option("-j", "--json", conflicts_with=["csv"])` combined with `--csv` gives
  `Option '-j' cannot be used together with option '--csv'.`
* If several conflicts apply, report the first one, checking options in the command's
  parameter order and, for each option, its `conflicts_with` names in the order given.
* The check runs for any command, including groups (group-level options) and
  subcommands, after all parameters were processed.
* While `ctx.resilient_parsing` is true (shell completion) no conflict check is done.
* Programming errors:
  * `Option(["--a"], conflicts_with=["a"])` (an option conflicting with itself)
    raises `TypeError` at construction.
  * If a name in `conflicts_with` is not the name of any parameter of the command that
    owns the option, processing the command line raises `RuntimeError` whose message
    contains that unknown name.

Do not change `Option.to_info_dict()` output and do not change behaviour for options that
do not use the new argument.
''',
    "edits": [
        ("src/click/core.py",
         "        deprecated: bool | str = False,\n"
         "        **attrs: t.Any,\n"
         "    ) -> None:\n"
         "        super().__init__(\n"
         "            param_decls,\n"
         "            type=type,\n"
         "            multiple=multiple,\n"
         "            deprecated=deprecated,\n"
         "            help=help,\n"
         "            **attrs,\n"
         "        )\n",
         "        deprecated: bool | str = False,\n"
         "        conflicts_with: cabc.Sequence[str] | str | None = None,\n"
         "        **attrs: t.Any,\n"
         "    ) -> None:\n"
         "        super().__init__(\n"
         "            param_decls,\n"
         "            type=type,\n"
         "            multiple=multiple,\n"
         "            deprecated=deprecated,\n"
         "            help=help,\n"
         "            **attrs,\n"
         "        )\n\n"
         "        # Names of parameters that must not be given together with this one.\n"
         "        if isinstance(conflicts_with, str):\n"
         "            conflicts_with = [conflicts_with]\n\n"
         "        self.conflicts_with: tuple[str, ...] = tuple(conflicts_with or ())\n\n"
         "        if self.name is not None and self.name in self.conflicts_with:\n"
         "            raise TypeError(\n"
         '                f"Option {self.name!r} cannot conflict with itself."\n'
         "            )\n"),
        ("src/click/core.py",
         "            if value is UNSET:\n"
         "                ctx.params[name] = None\n\n",
         "            if value is UNSET:\n"
         "                ctx.params[name] = None\n\n"
         "        if not ctx.resilient_parsing:\n"
         "            self._check_option_conflicts(ctx)\n\n"),
        ("src/click/core.py",
         "        ctx.args = args\n"
         "        ctx._opt_prefixes.update(parser._opt_prefixes)\n"
         "        return args\n\n"
         "    def invoke(self, ctx: Context) -> t.Any:\n",
         "        ctx.args = args\n"
         "        ctx._opt_prefixes.update(parser._opt_prefixes)\n"
         "        return args\n\n"
         "    def _check_option_conflicts(self, ctx: Context) -> None:\n"
         '        """Fail if two options that declare a conflict were both given on\n'
         "        the command line.\n\n"
         "        :meta private:\n"
         '        """\n'
         "        params = {p.name: p for p in self.get_params(ctx) if p.name is not None}\n\n"
         "        for param in params.values():\n"
         "            if not isinstance(param, Option) or not param.conflicts_with:\n"
         "                continue\n\n"
         "            for other_name in param.conflicts_with:\n"
         "                if other_name not in params:\n"
         "                    raise RuntimeError(\n"
         '                        f"Option {param.name!r} conflicts with unknown"\n'
         '                        f" parameter {other_name!r}."\n'
         "                    )\n\n"
         "            if ctx.get_parameter_source(param.name) is not (\n"
         "                ParameterSource.COMMANDLINE\n"
         "            ):\n"
         "                continue\n\n"
         "            for other_name in param.conflicts_with:\n"
         "                other = params[other_name]\n\n"
         "                if ctx.get_parameter_source(other_name) is (\n"
         "                    ParameterSource.COMMANDLINE\n"
         "                ):\n"
         "                    ctx.fail(\n"
         "                        _(\n"
         '                            "Option {a!r} cannot be used together with"\n'
         '                            " option {b!r}."\n'
         "                        ).format(a=param.opts[0], b=other.opts[0])\n"
         "                    )\n\n"
         "    def invoke(self, ctx: Context) -> t.Any:\n"),
    ],
    "tests_file": "test_feature_option_conflicts.py",
    "tests": r'''import pytest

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
''',
    "mutants": {
        "defaults-count-as-conflicts": [
            ("src/click/core.py",
             "                if ctx.get_parameter_source(other_name) is (\n                    ParameterSource.COMMANDLINE\n                ):",
             "                if ctx.get_parameter_source(other_name) is not None:")],
        "wrong-name-in-message": [
            ("src/click/core.py", "a=param.opts[0]", "a=param.opts[-1]")],
        "no-self-conflict-check": [
            ("src/click/core.py",
             "if self.name is not None and self.name in self.conflicts_with:",
             "if False:")],
        "declaring-side-default-counts": [
            ("src/click/core.py",
             "            if ctx.get_parameter_source(param.name) is not (\n                ParameterSource.COMMANDLINE\n            ):\n                continue\n",
             "")],
        "check-runs-in-resilient-mode": [
            ("src/click/core.py",
             "        if not ctx.resilient_parsing:\n            self._check_option_conflicts(ctx)",
             "        if True:\n            self._check_option_conflicts(ctx)")],
        "unknown-name-silently-ignored": [
            ("src/click/core.py",
             "                if other_name not in params:\n                    raise RuntimeError(",
             "                if False:\n                    raise RuntimeError(")],
    },
}

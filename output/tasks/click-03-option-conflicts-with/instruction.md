# Mutually exclusive options: `Option(conflicts_with=...)`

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

# Command aliases for `click.Group`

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

# `click.prompt(..., max_attempts=N)`

`click.prompt` re-asks forever when the answer is invalid (or when a confirmation does
not match). In scripts and CI-like pipes that can mean an endless loop of error messages
if the input is garbage. Add an optional limit on failed attempts.

## Required API

```python
click.prompt(text, ..., max_attempts=None)
```

`max_attempts` is a new keyword-only-in-practice parameter (add it as the last
parameter, after `show_choices`, in the real signature and in both `typing.overload`
signatures).

* `None` (the default) keeps today's behaviour: unlimited attempts.
* Otherwise it must be an `int >= 1`; any other value makes `prompt` raise
  `ValueError("max_attempts must be at least 1.")` **immediately**, before anything is
  printed or read.

## What counts as a failed attempt

* An answer that the type / `value_proc` rejects with a `UsageError` (Click prints the
  usual `Error: ...` line, as before).
* A confirmation (`confirmation_prompt`) whose second value does not match the first
  (Click prints `Error: The two entered values do not match.`, as before).
* An **empty** answer when there is no default does **not** count: it just asks again,
  silently, as it does today.
* A default used for empty input is not a failure.

## Behaviour

* Failed attempts are counted over the whole call. As soon as the number of failed
  attempts reaches `max_attempts`, print the normal error message for that last failure
  and then raise `click.Abort` (so a command run with `standalone_mode=True` ends with
  `Aborted!` and exit code 1). `prompt` does not ask a further time.
* A valid answer on the `max_attempts`-th attempt or earlier returns normally. For
  example with `max_attempts=3`: invalid, invalid, valid -> returns the value; invalid,
  invalid, invalid -> `Abort`.
* With `max_attempts=1`, the first failed attempt aborts.

Existing behaviour without `max_attempts` must not change. Update the docstring to
document the new parameter.

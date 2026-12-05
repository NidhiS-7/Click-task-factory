SPEC = {
    "slug": "prompt-max-attempts",
    "title": "Limit invalid answers in click.prompt with max_attempts",
    "category": "interactive-input",
    "difficulty": "easy",
    "absent_symbols": [("src/click/termui.py", "max_attempts")],
    "instruction": r'''# `click.prompt(..., max_attempts=N)`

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
''',
    "edits": [
        ("src/click/termui.py",
         "    show_choices: bool = True,\n) -> str: ...\n",
         "    show_choices: bool = True,\n    max_attempts: int | None = None,\n) -> str: ...\n"),
        ("src/click/termui.py",
         "    show_choices: bool = True,\n) -> V: ...\n",
         "    show_choices: bool = True,\n    max_attempts: int | None = None,\n) -> V: ...\n"),
        ("src/click/termui.py",
         '    show_choices: bool = True,\n) -> V:\n    """Prompts a user for input.',
         '    show_choices: bool = True,\n    max_attempts: int | None = None,\n) -> V:\n    """Prompts a user for input.'),
        ("src/click/termui.py",
         '                         prompt will be "Group by (day, week): ".\n',
         '                         prompt will be "Group by (day, week): ".\n'
         "    :param max_attempts: the maximum number of failed attempts (invalid\n"
         "        values or mismatching confirmations) before :exc:`Abort` is raised.\n"
         "        ``None`` means unlimited.\n"),
        ("src/click/termui.py",
         "    if value_proc is None:\n        value_proc = convert_type(type, default)\n",
         "    if max_attempts is not None and max_attempts < 1:\n"
         '        raise ValueError("max_attempts must be at least 1.")\n\n'
         "    if value_proc is None:\n        value_proc = convert_type(type, default)\n"),
        ("src/click/termui.py",
         "    while True:\n        while True:\n            value = prompt_func(prompt)\n",
         "    attempts = 0\n\n    while True:\n        while True:\n            value = prompt_func(prompt)\n"),
        ("src/click/termui.py",
         '            echo(_("Error: {message}").format(message=message), err=err)\n            continue\n',
         '            echo(_("Error: {message}").format(message=message), err=err)\n'
         "            attempts += 1\n\n"
         "            if max_attempts is not None and attempts >= max_attempts:\n"
         "                raise Abort() from None\n\n"
         "            continue\n"),
        ("src/click/termui.py",
         '        echo(_("Error: The two entered values do not match."), err=err)\n',
         '        echo(_("Error: The two entered values do not match."), err=err)\n'
         "        attempts += 1\n\n"
         "        if max_attempts is not None and attempts >= max_attempts:\n"
         "            raise Abort()\n"),
    ],
    "tests_file": "test_feature_prompt_max_attempts.py",
    "tests": r'''import pytest

import click
from click.testing import CliRunner


def run(input_text, **prompt_kw):
    @click.command()
    def cli():
        click.echo(f"RESULT={click.prompt('Value', **prompt_kw)!r}")

    return CliRunner().invoke(cli, input=input_text)


def test_default_is_unlimited():
    result = run("x\n" * 10 + "5\n", type=int)
    assert result.exit_code == 0, result.output
    assert "RESULT=5" in result.output
    assert result.output.count("Error:") == 10


def test_valid_before_limit_returns():
    result = run("x\ny\n7\n", type=int, max_attempts=3)
    assert result.exit_code == 0, result.output
    assert "RESULT=7" in result.output


def test_valid_on_last_attempt_returns():
    result = run("x\ny\n7\n", type=int, max_attempts=3)
    assert "RESULT=7" in result.output
    result = run("x\n7\n", type=int, max_attempts=2)
    assert "RESULT=7" in result.output


def test_abort_after_max_failures():
    result = run("x\ny\nz\n9\n", type=int, max_attempts=3)
    assert result.exit_code == 1
    assert "Aborted!" in result.output
    assert result.output.count("Error:") == 3
    assert "RESULT" not in result.output


def test_does_not_prompt_again_after_abort():
    result = run("x\ny\n", type=int, max_attempts=2)
    assert result.exit_code == 1
    # exactly two prompts were shown
    assert result.output.count("Value: ") == 2


def aborted(result):
    return result.exit_code == 1 and "Aborted!" in result.output


def test_max_attempts_one():
    assert aborted(run("x\n5\n", type=int, max_attempts=1))
    ok = run("5\n", type=int, max_attempts=1)
    assert ok.exit_code == 0 and "RESULT=5" in ok.output


@pytest.mark.parametrize("bad", [0, -1, -100])
def test_invalid_max_attempts_raises_immediately(bad):
    result = run("5\n", type=int, max_attempts=bad)
    assert isinstance(result.exception, ValueError)
    assert str(result.exception) == "max_attempts must be at least 1."
    assert "Value:" not in result.output


def test_empty_answers_do_not_count():
    result = run("\n\n\nx\n5\n", type=int, max_attempts=2)
    assert result.exit_code == 0, result.output
    assert "RESULT=5" in result.output
    assert result.output.count("Error:") == 1


def test_default_used_for_empty_input_is_not_a_failure():
    result = run("\n", default=7, type=int, max_attempts=1)
    assert result.exit_code == 0, result.output
    assert "RESULT=7" in result.output


def test_confirmation_mismatch_counts():
    result = run("a\nb\nc\nd\ne\ne\n", confirmation_prompt=True, max_attempts=2)
    assert result.exit_code == 1
    assert "Aborted!" in result.output
    assert result.output.count("do not match") == 2


def test_confirmation_success_within_limit():
    result = run("a\nb\nc\nc\n", confirmation_prompt=True, max_attempts=2)
    assert result.exit_code == 0, result.output
    assert "RESULT='c'" in result.output
    assert result.output.count("do not match") == 1


def test_mixed_invalid_and_mismatch_share_one_budget():
    result = run("x\n1\n2\n3\n3\n", type=int, confirmation_prompt=True, max_attempts=2)
    assert result.exit_code == 1
    assert result.output.count("Error:") == 2
    ok = run("x\n1\n2\n3\n3\n", type=int, confirmation_prompt=True, max_attempts=3)
    assert ok.exit_code == 0 and "RESULT=3" in ok.output


def test_hidden_input_still_masked():
    result = run("abc\nabc2\n", type=int, hide_input=True, max_attempts=1)
    assert aborted(result)
    assert "abc" not in result.output


def test_choice_type():
    result = run("x\ny\nred\n", type=click.Choice(["red", "blue"]), max_attempts=3)
    assert result.exit_code == 0 and "RESULT='red'" in result.output
    result = run("x\ny\n", type=click.Choice(["red", "blue"]), max_attempts=2)
    assert aborted(result)


def test_docstring_mentions_parameter():
    assert "max_attempts" in click.prompt.__doc__
''',
    "mutants": {
        "off-by-one-allows-extra-attempt": [
            ("src/click/termui.py",
             "            if max_attempts is not None and attempts >= max_attempts:\n                raise Abort() from None",
             "            if max_attempts is not None and attempts > max_attempts:\n                raise Abort() from None")],
        "mismatch-not-counted": [
            ("src/click/termui.py",
             "        attempts += 1\n\n        if max_attempts is not None and attempts >= max_attempts:\n            raise Abort()\n",
             "")],
        "zero-allowed": [
            ("src/click/termui.py", "max_attempts < 1", "max_attempts < 0")],
        "empty-input-counts": [
            ("src/click/termui.py",
             "            value = prompt_func(prompt)\n            if value:\n                break\n",
             "            value = prompt_func(prompt)\n            attempts += 1 if (not value and default is None) else 0\n            if max_attempts is not None and attempts >= max_attempts:\n                raise Abort()\n            if value:\n                break\n")],
        "invalid-value-not-counted": [
            ("src/click/termui.py",
             "            attempts += 1\n\n            if max_attempts is not None and attempts >= max_attempts:\n                raise Abort() from None\n\n            continue\n",
             "            continue\n")],
    },
}

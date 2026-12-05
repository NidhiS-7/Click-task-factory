import pytest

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

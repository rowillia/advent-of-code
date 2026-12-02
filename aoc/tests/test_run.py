import json
import os
import sys
from pathlib import Path
from typing import Any

import click
import pytest
import yaml
from anthropic import AnthropicError

from aoc import run
from aoc.run import example_to_yaml


@pytest.mark.parametrize(
    ("inputs", "answers", "expected"),
    [
        (["L68\nL30\n"], ["3"], {"input": "L68\nL30", "answers": [3]}),
        (
            ["1abc2\npqr3stu8vwx", "two1nine\neightwothree"],
            ["142", "281"],
            {
                "input": ["1abc2\npqr3stu8vwx", "two1nine\neightwothree"],
                "answers": [142, 281],
            },
        ),
        (
            ["  #..\n ##.\nkey: value # not a comment"],
            ["CPZ", "-12"],
            {
                "input": "  #..\n ##.\nkey: value # not a comment",
                "answers": ["CPZ", -12],
            },
        ),
    ],
)
def test_example_to_yaml_round_trips(
    inputs: list[str], answers: list[str], expected: dict[str, object]
) -> None:
    assert yaml.safe_load(example_to_yaml(inputs, answers)) == expected


def test_example_to_yaml_uses_block_scalars() -> None:
    assert example_to_yaml(["a\nb\n"], ["3"]) == "input: |-\n  a\n  b\nanswers:\n- 3\n"


class _FakeResponse:
    def __init__(self, text: str, status_code: int = 200) -> None:
        self.text = text
        self.status_code = status_code


def _grader_page(message: str) -> str:
    return f"<html><body><main>\n<article><p>{message}</p></article>\n</main></body></html>"


def test_submit_answer_correct(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[tuple[str, dict[str, Any]]] = []

    def fake_post(url: str, **kwargs: Any) -> _FakeResponse:
        calls.append((url, kwargs))
        return _FakeResponse(
            _grader_page(
                "That's the right answer!  You are "
                '<span class="day-success">one gold star</span> closer.'
            )
        )

    monkeypatch.setattr(run.requests, "post", fake_post)
    correct, message = run.submit_answer(2026, 3, 1, 42, "cookie")

    assert correct
    assert "one gold star" in message
    url, kwargs = calls[0]
    assert url == "https://adventofcode.com/2026/day/3/answer"
    assert kwargs["data"] == {"level": "1", "answer": "42"}
    assert kwargs["cookies"] == {"session": "cookie"}


@pytest.mark.parametrize(
    "grader_message",
    [
        "That's not the right answer; your answer is too low.",
        "You gave an answer too recently; you have 45s left to wait.",
        "You don't seem to be solving the right level.  Did you already complete it?",
    ],
)
def test_submit_answer_rejected(
    monkeypatch: pytest.MonkeyPatch, grader_message: str
) -> None:
    monkeypatch.setattr(
        run.requests,
        "post",
        lambda *a, **k: _FakeResponse(_grader_page(grader_message)),
    )
    correct, message = run.submit_answer(2026, 3, 2, "abc", "cookie")

    assert not correct
    assert " ".join(message.split()) == " ".join(grader_message.split())


def test_submit_answer_http_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        run.requests, "post", lambda *a, **k: _FakeResponse("Bad session", 400)
    )
    with pytest.raises(click.ClickException, match="HTTP 400"):
        run.submit_answer(2026, 3, 1, 42, "cookie")


def _write_login_profile(config_dir: Path, *, signed_in: bool = True) -> None:
    (config_dir / "configs").mkdir(parents=True)
    config = config_dir / "configs" / "default.json"
    config.write_text(json.dumps({"authentication": {"type": "user_oauth"}}))
    # The SDK rejects profile files that are group/world accessible, so set the
    # modes explicitly instead of relying on the umask.
    config.chmod(0o644)
    if signed_in:
        (config_dir / "credentials").mkdir(parents=True)
        credentials = config_dir / "credentials" / "default.json"
        credentials.write_text(json.dumps({"access_token": "oauth-token"}))
        credentials.chmod(0o600)


@pytest.fixture
def anthropic_home(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    """Isolate credential lookup; returns the `ant` config directory."""
    for name in list(os.environ):
        if name.startswith("ANTHROPIC_"):
            monkeypatch.delenv(name)
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("APPDATA", str(tmp_path))
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    if sys.platform == "win32":
        return tmp_path / "Anthropic"
    return tmp_path / ".config" / "anthropic"


def test_no_credentials_is_silent(
    anthropic_home: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert run.get_anthropic_client() is None
    assert run.get_test_yaml_from_problem("problem") is None
    assert capsys.readouterr().out == ""


def test_signed_out_profile_is_silent(
    anthropic_home: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _write_login_profile(anthropic_home, signed_in=False)
    assert run.get_anthropic_client() is None
    assert run.get_test_yaml_from_problem("problem") is None
    assert capsys.readouterr().out == ""


def test_api_key_only(anthropic_home: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", " key \n")
    client = run.get_anthropic_client()
    assert client is not None
    assert client.api_key == "key"


def test_login_profile_used_without_api_key(anthropic_home: Path) -> None:
    _write_login_profile(anthropic_home)
    client = run.get_anthropic_client()
    assert client is not None
    assert client.api_key is None
    assert client.credentials is not None
    assert client.credentials().token == "oauth-token"


def test_api_key_preferred_over_login_profile(
    anthropic_home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _write_login_profile(anthropic_home)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "key")
    client = run.get_anthropic_client()
    assert client is not None
    assert client.api_key == "key"
    assert client.credentials is None


def test_api_failure_warns_and_skips(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def failing_extract(client: Any, problem_text: str) -> str:
        raise AnthropicError("invalid x-api-key")

    monkeypatch.setattr(run, "get_anthropic_client", lambda: object())
    monkeypatch.setattr(run, "_extract_example_yaml", failing_extract)
    assert run.get_test_yaml_from_problem("problem") is None
    assert "invalid x-api-key" in capsys.readouterr().out


STUB = """def part1(text: str) -> int | None:
    return sum(int(x) for x in text.split())


# %%
def part2(text: str) -> str | None:
    return None
"""


def test_update_stub_return_type_changes_unwritten_part() -> None:
    updated = run.update_stub_return_type(STUB, 2, "int")
    assert "def part2(text: str) -> int | None:\n    return None\n" in updated
    assert updated.replace("-> int | None:\n    return None", "") == STUB.replace(
        "-> str | None:\n    return None", ""
    )


def test_update_stub_return_type_leaves_written_code_alone() -> None:
    assert run.update_stub_return_type(STUB, 1, "str") == STUB
    written = STUB.replace("    return None\n", "    return text.upper()\n")
    assert run.update_stub_return_type(written, 2, "int") == written

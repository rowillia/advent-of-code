from typing import Any

import click
import pytest
import yaml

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

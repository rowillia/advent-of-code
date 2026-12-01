import pytest
import yaml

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

import json
import os
import re
import textwrap
import traceback
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import click
import requests
import yaml
from anthropic import Anthropic, AnthropicError
from bs4 import BeautifulSoup, Tag
from bs4.element import NavigableString

from aoc.utils.finder import Day, get_days


@click.group()
def cli() -> None:
    pass


EXAMPLE_MODEL = "claude-haiku-5-5"

PARSE_QUESTION_PROMPT = """
Extract every example test case from the Advent of Code problem in the
<advent_of_code_problem> tags above.

<instructions>
An example test case is a complete puzzle input together with the final answer
that the puzzle states for it, for one part of the puzzle. Problems usually
have one main worked example (in a code block or after "For example:"), and
some also list further short ones, such as "`abc` would give a total of 11".

Return them in the `examples` field, one entry per test case, each with:
- `part`: 1 or 2, the part of the puzzle the answer is for
- `input`: the example input
- `answer`: the expected answer for that part

Rules:
- List the main worked example for a part before any other examples for it
- Include every example whose final answer for the part is stated
- If part 2 reuses a part 1 example input and states a part 2 answer for it,
  add a separate `part` 2 entry with that same input
- Only include parts that exist so far
- Leave out anything that is not a full input with a final answer, such as
  intermediate steps or partial values
- Preserve all whitespace, newlines, and formatting of each input exactly as shown
- Answers should be simple values (numbers or strings), written as strings
</instructions>
"""

EXAMPLE_SCHEMA: dict[str, object] = {
    "type": "object",
    "properties": {
        "examples": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "part": {"type": "integer"},
                    "input": {"type": "string"},
                    "answer": {"type": "string"},
                },
                "required": ["part", "input", "answer"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["examples"],
    "additionalProperties": False,
}

DEFAULT_EXAMPLE_YAML = textwrap.dedent("""\
    input: |-

    answers:
    -
""")


class _LiteralStr(str):
    """A string that is dumped to YAML as a literal block scalar (`|-`)."""


class _ExampleDumper(yaml.SafeDumper):
    pass


def _represent_literal(dumper: yaml.SafeDumper, data: _LiteralStr) -> yaml.ScalarNode:
    return dumper.represent_scalar("tag:yaml.org,2002:str", data, style="|")


_ExampleDumper.add_representer(_LiteralStr, _represent_literal)


def _parse_answer(answer: str) -> int | str:
    answer = answer.strip()
    try:
        return int(answer)
    except ValueError:
        return answer


def example_to_yaml(
    inputs: list[str],
    answers: list[str],
    extra_examples: list[tuple[int, str, str]] | None = None,
) -> str:
    """Render extracted example data in the examples/{year}/{day}.yaml format.

    `inputs` and `answers` are the main example. `extra_examples` are further
    `(part, input, answer)` cases, written under `extra_examples`.
    """
    blocks = [_LiteralStr(x.strip("\n")) for x in inputs]
    data: dict[str, object] = {
        "input": blocks[0] if len(blocks) == 1 else blocks,
        "answers": [_parse_answer(x) for x in answers],
    }
    if extra_examples:
        data["extra_examples"] = [
            {
                "part": part,
                "input": _LiteralStr(example_input.strip("\n")),
                "answer": _parse_answer(answer),
            }
            for part, example_input, answer in extra_examples
        ]
    return yaml.dump(
        data, Dumper=_ExampleDumper, sort_keys=False, allow_unicode=True, width=10**6
    )


def example_cases_to_yaml(cases: list[tuple[int, str, str]]) -> str:
    """Render `(part, input, answer)` cases as an examples YAML file.

    The first case of each part becomes the main example; the rest become
    `extra_examples`. Raises ValueError if there is no part 1 example.
    """
    seen: set[tuple[int, str, str]] = set()
    by_part: dict[int, list[tuple[int, str, str]]] = {1: [], 2: []}
    for part, example_input, answer in cases:
        case = (part, example_input.strip("\n"), answer.strip())
        if part in by_part and case not in seen:
            seen.add(case)
            by_part[part].append(case)
    if not by_part[1]:
        raise ValueError("no part 1 example")

    main = [by_part[1][0]] + by_part[2][:1]
    inputs = [example_input for _, example_input, _ in main]
    if len(set(inputs)) == 1:
        inputs = inputs[:1]
    return example_to_yaml(
        inputs,
        [answer for _, _, answer in main],
        by_part[1][1:] + by_part[2][1:],
    )


def parse_article(soup: Tag, width: int = 80) -> str:
    # Remove script and style elements
    for script in soup(["script", "style"]):
        script.decompose()

    # Add newlines around headings
    for heading in soup.find_all(["h1", "h2", "h3", "h4", "h5", "h6", "p"]):
        heading.insert_after("\n")

    # Convert lists to markdown format
    for list_tag in soup.find_all(["ul", "ol"]):
        is_ordered = list_tag.name == "ol"
        for i, item in enumerate(list_tag.find_all("li", recursive=False), 1):
            # Determine list marker
            if is_ordered:
                marker = f"  {i}. "
            else:
                marker = "  * "

            # Add marker to beginning of list item
            if item.string and isinstance(item.string, NavigableString):
                item.string.replace_with(marker + item.string)
            else:
                item.insert(0, marker)

    # Get text and wrap each line
    text = soup.get_text()
    wrapped_lines = [textwrap.fill(line, width=width) for line in text.splitlines()]

    return "\n".join(wrapped_lines)


def convert_to_plain_text(response_text: str, width: int = 80) -> str:
    # Parse HTML
    soup = BeautifulSoup(response_text, "html.parser")

    articles = soup.find_all("article")
    result = ""
    for soup in articles:
        if not isinstance(soup, Tag):
            raise Exception("Could not find article tag in HTML")
        result += parse_article(soup, width=width) + "\n"
    return result.strip() + "\n"


def infer_return_type(answer: object) -> str:
    """Infer the Python type annotation from an answer value."""
    if answer is None:
        return "str"
    if isinstance(answer, int):
        return "int"
    return "str"


def update_stub_return_type(content: str, part: int, return_type: str) -> str:
    """Set the return type of a scaffolded `partN` function that is still a stub.

    A function whose body is no longer just `return None` is left untouched, so
    this never rewrites code that has been worked on.
    """
    stub = re.compile(
        rf"^(def part{part}\(text: str\) -> )(?:int|str)( \| None:\n    return None\n)",
        re.MULTILINE,
    )
    return stub.sub(rf"\g<1>{return_type}\g<2>", content, count=1)


def get_anthropic_client() -> Anthropic | None:
    """An Anthropic client, or None if no credentials are available.

    Uses the SDK's own precedence: the ANTHROPIC_API_KEY environment variable
    first, otherwise a sign-in from `ant auth login`. Having neither is normal
    and is not reported.
    """
    api_key = os.getenv("ANTHROPIC_API_KEY", "").strip()
    if api_key:
        return Anthropic(api_key=api_key)
    try:
        client = Anthropic()
        if client.credentials is not None:
            # Asking for a token fails unless the user is actually signed in.
            client.credentials()
    except AnthropicError:
        return None
    if client.auth_token is None and client.credentials is None:
        return None
    return client


def get_test_yaml_from_problem(problem_text: str) -> str | None:
    """Ask Claude to extract the example input and answers from the problem.

    Returns None when no credentials are available or the extraction fails for
    any reason, so that scaffolding never breaks because of this optional step.
    """
    anthropic_client = get_anthropic_client()
    if anthropic_client is None:
        return None
    try:
        return _extract_example_yaml(anthropic_client, problem_text)
    except AnthropicError as e:
        print(f"Warning: Anthropic API call failed, skipping example parsing: {e}")
        return None


def _extract_example_yaml(anthropic_client: Anthropic, problem_text: str) -> str | None:
    """Make the extraction request. Raises AnthropicError if the call fails."""
    response = anthropic_client.messages.create(
        # Thinking tokens count toward max_tokens, so leave plenty of room.
        max_tokens=8192,
        messages=[
            {
                "role": "user",
                "content": (
                    f"<advent_of_code_problem>\n{problem_text}\n"
                    f"</advent_of_code_problem>\n{PARSE_QUESTION_PROMPT}"
                ),
            },
        ],
        model=EXAMPLE_MODEL,
        output_config={
            "effort": "low",
            "format": {"type": "json_schema", "schema": EXAMPLE_SCHEMA},
        },
    )

    if response.stop_reason != "end_turn":
        print(
            "Warning: AI was unable to parse the question for the sample data "
            f"(stop_reason={response.stop_reason})"
        )
        return None
    try:
        text = next(block.text for block in response.content if block.type == "text")
        result = json.loads(text)
        example_yaml = example_cases_to_yaml(
            [
                (int(example["part"]), str(example["input"]), str(example["answer"]))
                for example in result["examples"]
            ]
        )
        yaml.safe_load(example_yaml)
        return example_yaml
    except StopIteration, KeyError, TypeError, ValueError, yaml.YAMLError:
        print("Warning: AI was unable to parse the question for the sample data")
        return None


AOC_URL = "https://adventofcode.com"
# Advent of Code asks automated tools to identify themselves.
AOC_HEADERS = {"User-Agent": "github.com/rowillia/advent-of-code"}
CORRECT_ANSWER_MARKER = "That's the right answer"


def get_session_cookie() -> str:
    """The adventofcode.com session cookie, or "" if none is configured."""
    session_cookie = os.getenv("ADVENT_SESSION_COOKIE", "")
    session_file = Path.home() / ".adventofcode.session"
    if not session_cookie and session_file.exists():
        session_cookie = session_file.read_text()
    return session_cookie.strip()


def submit_answer(
    year: int, day: int, part: int, answer: object, session_cookie: str
) -> tuple[bool, str]:
    """Submit an answer to adventofcode.com.

    Returns whether the answer was accepted, and the grader's response text.
    """
    response = requests.post(
        f"{AOC_URL}/{year}/day/{day}/answer",
        data={"level": str(part), "answer": str(answer)},
        cookies={"session": session_cookie},
        headers=AOC_HEADERS,
        timeout=30,
    )
    if response.status_code != 200:
        raise click.ClickException(
            f"adventofcode.com returned HTTP {response.status_code} when "
            f"submitting:\n{response.text.strip()}"
        )
    message = convert_to_plain_text(response.text).strip()
    if not message:
        message = BeautifulSoup(response.text, "html.parser").get_text().strip()
    return CORRECT_ANSWER_MARKER in message, message


def check_examples(day: Day) -> bool:
    """Run a day's solution against its examples and report each result.

    These are the same cases the unit tests check. An example for a part that
    still returns None is reported as not implemented rather than as a failure.
    Returns False if any example gives the wrong answer or raises.
    """
    if not day.examples:
        print("🧪 No examples to check\n")
        return True

    print(f"🧪 Checking {len(day.examples)} example(s)")
    passed = True
    for example in day.examples:
        try:
            actual = getattr(day.module, f"part{example.part}")(example.input)
        except Exception:
            passed = False
            print(f"  💥 {example}: raised an exception")
            print(textwrap.indent(traceback.format_exc().rstrip(), "       "))
            continue
        if actual is None:
            print(f"  ⏭️  {example}: part{example.part} returned None (not implemented)")
        elif str(actual) == example.answer:
            print(f"  ✅ {example}: {actual}")
        else:
            passed = False
            print(f"  ❌ {example}: expected {example.answer}, got {actual}")
    print()
    return passed


@cli.command()
@click.option("--day", default=None, help="Day to run, defaults to latest", type=int)
@click.option("--year", default=None, help="Year to run, defaults to latest", type=int)
@click.option(
    "--submit",
    is_flag=True,
    help="Submit the answer to adventofcode.com. After a correct part 1, "
    "scaffold part 2.",
)
@click.option(
    "--skip-tests",
    is_flag=True,
    help="Run on the real input even if the puzzle's examples fail.",
)
def solve(
    day: int | None,
    year: int | None = None,
    submit: bool = False,
    skip_tests: bool = False,
) -> None:
    now = datetime.now(ZoneInfo("America/New_York"))
    year = year or now.year
    days = get_days([year])

    if day:
        current_day = next((x for x in days if x.day_number == day), None)
        if current_day is None:
            raise click.BadParameter(f"No solution yet for {day}")
    else:
        if not days:
            raise click.ClickException(
                f"No solutions yet for {year}. Run `aoc scaffold` first."
            )
        current_day = days[-1]

    session_cookie = get_session_cookie()
    if submit:
        if not session_cookie:
            raise click.ClickException(
                "--submit needs your Advent of Code session cookie. Set "
                "ADVENT_SESSION_COOKIE or create ~/.adventofcode.session."
            )
        if not current_day.solution_input:
            raise click.ClickException(
                "--submit needs your puzzle input, but "
                f"inputs/{year}/{current_day.day_number:02d}.txt is missing or "
                "empty. Run `aoc scaffold` to download it."
            )

    print(f"🎄 Advent of Code {year}: Day {current_day.day_number} 🎄")
    if not skip_tests and not check_examples(current_day):
        raise click.ClickException(
            "The examples don't pass yet, so the real input was not run. "
            "Use --skip-tests to run it anyway."
        )

    part1_answer = current_day.module.part1(current_day.solution_input)
    print(f"Part 1:\n{part1_answer}\n\n")
    part2_answer = None
    if part1_answer is not None:
        part2_answer = current_day.module.part2(current_day.solution_input)
        print(f"Part 2:\n{part2_answer}")

    if not submit:
        return

    # Submit the furthest part that has an answer.
    if part2_answer is not None:
        part, answer = 2, part2_answer
    elif part1_answer is not None:
        part, answer = 1, part1_answer
    else:
        raise click.ClickException("Nothing to submit: part1 returned None.")

    print(f"\n📮 Submitting part {part}: {answer}")
    correct, message = submit_answer(
        year, current_day.day_number, part, answer, session_cookie
    )
    print(f"\n{message}\n")
    if not correct:
        raise click.ClickException(f"Part {part} was not accepted.")

    print(f"⭐ Part {part} accepted!")
    if part == 1:
        print("Scaffolding part 2...")
        scaffold_day(current_day.day_number, year)


@cli.command()
@click.option("--day", default=None, help="Day to run, defaults to latest", type=int)
@click.option("--year", default=None, help="Year to run, defaults to latest", type=int)
def scaffold(day: int | None, year: int | None) -> None:
    now = datetime.now(ZoneInfo("America/New_York"))
    scaffold_day(min(25, day or now.day), year or now.year)


def scaffold_day(day: int, year: int) -> None:
    """Create or refresh the solution file, puzzle input and example for a day.

    Safe to re-run, which is how part 2 is picked up once part 1 is solved: an
    existing solution file has its title updated, and the return type of a
    still-unwritten `part2` is set from the part 2 example answer.
    """
    session_cookie = get_session_cookie()

    if session_cookie:
        cookies = {"session": session_cookie}
        day_input = requests.get(
            f"{AOC_URL}/{year}/day/{day}/input",
            cookies=cookies,
            headers=AOC_HEADERS,
        ).text
    else:
        day_input = ""
        cookies = None

    problem_html = requests.get(
        f"{AOC_URL}/{year}/day/{day}", cookies=cookies, headers=AOC_HEADERS
    ).text
    problem_text = convert_to_plain_text(problem_html)
    soup = BeautifulSoup(problem_html, "html.parser")
    title_element = soup.find("h2")
    puzzle_title = (
        title_element.get_text().strip() if title_element else f"--- Day {day} ---"
    )

    project_dir = Path(__file__).resolve().parent
    inputs_dir = project_dir.parent / "inputs" / str(year)
    examples_dir = project_dir.parent / "examples" / str(year)
    solutions_dir = project_dir / "solutions" / f"year{year}"
    for directory in [inputs_dir, examples_dir, solutions_dir]:
        if not directory.exists():
            directory.mkdir(parents=True)
    input_file = inputs_dir / f"{day:02d}.txt"
    input_file.write_text(day_input)

    # Generate example YAML and infer return types. If the example couldn't be
    # extracted, keep whatever is already there (e.g. pasted in by hand).
    example_file = examples_dir / f"{day:02d}.yaml"
    example_yaml_text = get_test_yaml_from_problem(problem_text)
    if example_yaml_text is None:
        if example_file.exists():
            example_yaml_text = example_file.read_text()
        else:
            example_yaml_text = DEFAULT_EXAMPLE_YAML
    example_data = yaml.safe_load(example_yaml_text)
    answers = example_data.get("answers", []) if example_data else []
    part1_type = infer_return_type(answers[0] if len(answers) > 0 else None)
    part2_type = infer_return_type(answers[1] if len(answers) > 1 else None)

    solution_file = solutions_dir / f"day{day:02d}.py"
    if not solution_file.exists():
        solution_file.write_text(
            textwrap.dedent(f"""\
                # %%
                \"\"\"
                \"\"\"
                from aoc.utils.helpers import example_input, example_answer

                year = {year}
                day = {day}

                # Explore with example input
                inp = example_input(year, day, part=1)
                answer = example_answer(year, day, part=1)

                def part1(text: str) -> {part1_type} | None:
                    return None


                # %%
                def part2(text: str) -> {part2_type} | None:
                    return None
                """)
        )

    content = solution_file.read_text()
    start_index = content.find('"""')
    end_index = content.find('"""', start_index + 3) + 3
    if start_index != -1 and end_index != -1:
        content = content[:start_index] + content[end_index:]
    if len(answers) > 1 and answers[1] is not None:
        content = update_stub_return_type(content, 2, part2_type)
    solution_file.write_text(f'"""\n{puzzle_title}\n"""\n' + content)

    example_file.write_text(example_yaml_text)


if __name__ == "__main__":
    cli()

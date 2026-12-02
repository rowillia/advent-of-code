from dataclasses import dataclass, field
from importlib import util
from pathlib import Path
from types import ModuleType
from typing import Any, List

from yaml import safe_load


@dataclass(frozen=True)
class Example:
    """One example from a puzzle: an input and the answer one part should give."""

    part: int
    number: int
    input: str
    answer: str

    def __str__(self) -> str:
        return f"part {self.part} example {self.number}"


def parse_examples(example_yaml: dict[str, Any] | None) -> List[Example]:
    """All checkable examples in an examples/{year}/{day}.yaml file.

    The main example comes from `input` and `answers`; any number of further
    ones come from `extra_examples`, each with a `part`, `input` and `answer`.
    Entries without an answer (such as a freshly scaffolded blank file) are
    left out.
    """
    if not example_yaml:
        return []

    cases: list[tuple[int, str, str]] = []
    main_input = example_yaml.get("input")
    for index, answer in enumerate((example_yaml.get("answers") or [])[:2]):
        if isinstance(main_input, list):
            part_input = main_input[index] if index < len(main_input) else None
        else:
            part_input = main_input
        if answer is None or part_input is None:
            continue
        cases.append((index + 1, str(part_input), str(answer)))

    for extra in example_yaml.get("extra_examples") or []:
        if extra.get("answer") is None or extra.get("input") is None:
            continue
        cases.append(
            (int(extra.get("part", 1)), str(extra["input"]), str(extra["answer"]))
        )

    examples: List[Example] = []
    for part in (1, 2):
        part_cases = [case for case in cases if case[0] == part]
        for number, (_, example_input, answer) in enumerate(part_cases, 1):
            examples.append(Example(part, number, example_input, answer))
    return examples


@dataclass
class Day:
    year: int
    day_number: int
    module: ModuleType
    solution_input: str | None
    example_input: str | list[str]
    example_answers: List[str]
    examples: List[Example] = field(default_factory=lambda: [])

    def __str__(self) -> str:
        return f"Day {self.day_number} ({self.year})"

    def example_input_for_part(self, part: int):
        if isinstance(self.example_input, list):
            return self.example_input[part]
        return self.example_input


def get_days(years: List[int] | None = None) -> List[Day]:
    days: List[Day] = []
    project_path = Path(__file__).resolve().parent.parent
    if years is None:
        years = [
            int(d.name[4:])
            for d in (project_path / "solutions").iterdir()
            if d.is_dir()
        ]

    for year in years:
        solutions_path = project_path / "solutions" / f"year{year}"
        if not solutions_path.exists():
            return []

        examples_path = project_path.parent / "examples" / str(year)
        inputs = project_path.parent / "inputs" / str(year)

        for py_file in solutions_path.glob("*.py"):
            day_number = py_file.name[-5:-3]
            if not day_number.isnumeric():
                continue
            spec = util.spec_from_file_location("", py_file)
            if not spec:
                raise Exception(f"Unable to load module {py_file}")
            module = util.module_from_spec(spec)
            if not spec.loader:
                raise Exception(f"Unable to load module {py_file}")
            spec.loader.exec_module(module)

            example_yaml = safe_load((examples_path / f"{day_number}.yaml").read_text())

            solution_input = None
            solution_path = inputs / f"{day_number}.txt"
            if solution_path.exists():
                solution_input = solution_path.read_text()

            example_input = example_yaml["input"]
            if isinstance(example_input, list):
                example_input = [str(x) for x in example_input]
            else:
                example_input = str(example_input)
            days.append(
                Day(
                    year,
                    int(day_number),
                    module,
                    solution_input,
                    example_input,
                    [str(x) for x in example_yaml["answers"]],
                    parse_examples(example_yaml),
                )
            )
    return sorted(days, key=lambda x: (x.year, x.day_number))

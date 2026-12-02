# 🎄 Advent of Code

## Usage

This works best inside of a VSCode Codespace or locally with a DevContainer.

### (Optional) Environment Variables
1. (Optional) Set the environment variable `ADVENT_SESSION_COOKIE` or add it to  to your adventofcode session cookie to automatically download your problem input.  This can be find in the "Application > Storage > Cookies" section of the Chrome Developer Tools while visiting https://adventofcode.com .

    <img width="509" alt="Screenshot 2023-11-28 at 5 35 34 PM" src="https://github.com/rowillia/advent2022/assets/808798/40d6f22e-9b55-405c-a56e-8b47b02ac7d2">

1. (Optional) Set the environment variable `ANTHROPIC_API_KEY` to your Anthropic API key, you can find one at https://console.anthropic.com , or sign in with `ant auth login` (the [Anthropic CLI](https://platform.claude.com/docs/en/api/sdks/cli), installed in the dev container; use `ant auth login --no-browser` in a Codespace).  If both are set up, the environment variable is used.  This will be used to automatically parse the problem's test data (NOT to answer the question).

These can be configured as [Codespace Secrets](https://docs.github.com/en/codespaces/managing-your-codespaces/managing-your-account-specific-secrets-for-github-codespaces) or stored in a local `.env` file (see `.env.example` for an example).

### Usage

1. Generate the scaffolding for today's question
    ```bash
    aoc scaffold
    ```
1. If you didn't sign in with `ant auth login` or specify an ANTHROPIC_API_KEY, paste the sample input and answer(s) into `examples/{year}/{day}.yaml`.  For example:

    ```yaml
    input: |-
      A Y
      B X
      C Z
    answers:
    - 15
    - 12
    ```

    Some puzzles give more than one example. Add the others under `extra_examples`, each with the part it applies to:

    ```yaml
    extra_examples:
    - part: 1
      input: |-
        A X
      answer: 4
    ```

Scaffolding will generate an empty solution file with 2 methods - `part1` and `part2`.

`aoc/solutions/{year}/day{day}.py`
```python
"""
--- Day X: Problem Title ---
"""


def part1(text: str) -> int | None:
    return None


def part2(text: str) -> int | None:
    return None
```

Unit Tests will be automatically generated based on the examples specified in the above yaml, one per example.  A part that still returns `None` is skipped rather than failed.  Simply run:

```bash
pytest .
```

By default tests only run for the current year, but we can force tests for all years to run with:

```
ADVENT_RUN_ALL_TESTS=True pytest .
```

Once you are satisfied with today's answer, generate your answer with:

```bash
aoc solve
```

To also submit the answer to adventofcode.com, add `--submit` (this needs `ADVENT_SESSION_COOKIE`):

```bash
aoc solve --submit
```

`aoc solve` first checks your solution against the day's examples, and stops before touching the real input (or submitting) if any of them fail.  Pass `--skip-tests` to run anyway.

`--submit` submits part 2 if `part2` returns an answer, otherwise part 1, and prints the response from Advent of Code. When part 1 is accepted it re-runs the scaffolding to pick up part 2.

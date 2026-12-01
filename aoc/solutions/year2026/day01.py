"""
--- Day 1: Dusty Shed ---
"""

# %%
from collections import Counter
from functools import reduce
from operator import itemgetter

from aoc.utils.helpers import example_answer, example_input

year = 2026
day = 1

# Explore with example input
inp = example_input(year, day, part=1)
answer = example_answer(year, day, part=1)


def part1(text: str) -> int | None:
    value_counts = Counter((int(x) for x in text.splitlines())).items()
    return reduce(
        lambda x, y: x * y[0],
        sorted(value_counts, key=itemgetter(1), reverse=True)[:3],
        1,
    )


def part2(text: str) -> int | None:
    value_counts = Counter((int(x) for x in text.splitlines())).items()
    return reduce(
        lambda x, y: x * y[0],
        sorted(value_counts, key=itemgetter(1))[:3],
        1,
    )

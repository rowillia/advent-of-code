"""
--- Day 2: Fulminating Farmland ---
"""

# %%
from collections import Counter

from aoc.utils.helpers import example_answer, example_input

year = 2026
day = 2

# Explore with example input
inp = example_input(year, day, part=1)
answer = example_answer(year, day, part=1)

PATTERN = "roygbv"
COLOR_LOCATIONS = {c: idx for idx, c in enumerate(PATTERN)}


def part1(text: str) -> int | None:
    result = 0
    index = 0
    for loc in text.strip():
        next_index = COLOR_LOCATIONS[loc]
        if next_index == index:
            result += len(PATTERN)
        else:
            result += (next_index - index) % len(PATTERN)
        index = next_index
    return result


# %%
def part2(text: str) -> int | None:
    move_counts = Counter("r" + text.strip())
    result = 0
    index = 0
    while move_counts:
        result += len(PATTERN) * (move_counts.pop(PATTERN[index], 1) - 1)
        if move_counts:
            dist, index = max(
                ((COLOR_LOCATIONS[x] - index) % 6, COLOR_LOCATIONS[x])
                for x in move_counts.keys()
            )
            result += dist
    return result


# %%

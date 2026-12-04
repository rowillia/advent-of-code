"""
--- Day 3: Foggy Forest ---
"""

# %%

from collections import defaultdict
from dataclasses import dataclass

from aoc.utils.helpers import example_answer, example_input

year = 2026
day = 3

# Explore with example input
inp = example_input(year, day, part=1)
answer = example_answer(year, day, part=1)


@dataclass()
class Forest:
    trees: set[tuple[int, int]]
    by_row: dict[int, list[tuple[int, int]]]

    @classmethod
    def parse(cls, input: str):
        trees: set[tuple[int, int]] = set()
        by_row = defaultdict(list)
        for y, line in enumerate(input.strip().splitlines()):
            for x, char in enumerate(line):
                if char == "#":
                    trees.add((x, y))
                    by_row[y].append((x, y))
        return cls(trees, by_row)


def part1(text: str) -> int | None:
    forest = Forest.parse(text)
    result = 0
    for _, trees in forest.by_row.items():
        while trees:
            next_tree = trees.pop()
            for remaining in trees:
                distance = remaining[0] - next_tree[0]
                if (next_tree[0], next_tree[1] + distance) in forest.trees and (
                    next_tree[0] + distance,
                    next_tree[1] + distance,
                ) in forest.trees:
                    result += 1
    return result


# %%
def part2(text: str) -> int | None:
    forest = Forest.parse(text)
    trees = sorted(forest.trees, reverse=True)
    result = 0
    found = set()
    while trees:
        ul = trees.pop()
        for ur in forest.trees:
            dx = ur[0] - ul[0]
            dy = ur[1] - ul[1]
            if ur == ul or dx < 0 or dy < 0:
                continue
            br = (ur[0] - dy, ur[1] + dx)
            bl = (ul[0] - dy, ul[1] + dx)
            key = tuple(sorted([ul, ur, bl, br]))
            if key not in found and br in forest.trees and bl in forest.trees:
                found.add(key)
                result += 1
    return result


# %%

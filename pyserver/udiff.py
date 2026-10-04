"""Unified diff utilities"""

import re
from dataclasses import dataclass
from difflib import unified_diff
from typing import List

LINE_SEPARATOR = "\n"


def create_udiff(a: str, b: str, a_path: str = "", b_path: str = "") -> str:
    """"""
    a_seq = a.split(LINE_SEPARATOR)
    b_seq = b.split(LINE_SEPARATOR)
    return LINE_SEPARATOR.join(
        unified_diff(a_seq, b_seq, a_path, b_path, lineterm=LINE_SEPARATOR)
    )


@dataclass
class Diff:
    old_name: str
    new_name: str
    hunks: List[Hunk]


@dataclass
class Hunk:
    rm_start: int
    rm_context: int
    add_start: int
    add_context: int
    removed_lines: List[str]
    added_lines: List[str]

    @property
    def rm_end(self) -> int:
        return self.rm_start + self.rm_context - 1

    @property
    def add_end(self) -> int:
        return self.add_start + self.add_context - 1

    @property
    def old_text(self):
        return LINE_SEPARATOR.join(self.removed_lines)

    @property
    def new_text(self):
        return LINE_SEPARATOR.join(self.added_lines)


HEADER_REGEXP = re.compile(r"@@ \-(\d+),?(\d*) \+(\d+),?(\d*) @@")


def parse(diff_text: str) -> Diff:
    """"""

    old_name = ""
    new_name = ""
    hunks = []

    removed_lines = []
    added_lines = []
    temp_hunk = None

    for line in diff_text.split(LINE_SEPARATOR):
        if line.startswith("---"):
            old_name = line[4:]
            continue
        if line.startswith("+++"):
            new_name = line[4:]
            continue

        if line.startswith("@@"):
            if temp_hunk:
                # append previous hunk
                hunks.append(temp_hunk)
                temp_hunk = None
                removed_lines = []
                added_lines = []

            match = HEADER_REGEXP.match(line)
            if not match:
                raise ValueError("unable parse hunk header")

            a, b, c, d = match.groups()
            b = b or "1"
            d = d or "1"
            rms, rmc, adds, addc = int(a), int(b), int(c), int(d)
            temp_hunk = Hunk(rms, rmc, adds, addc, removed_lines, added_lines)
            continue

        if line.startswith("-"):
            removed_lines.append(line[1:])
            continue
        if line.startswith("+"):
            added_lines.append(line[1:])
            continue
        if line.startswith(" "):
            removed_lines.append(line[1:])
            added_lines.append(line[1:])
            continue

    if temp_hunk:
        # append last hunk
        hunks.append(temp_hunk)

    return Diff(old_name, new_name, hunks)

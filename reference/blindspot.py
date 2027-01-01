"""Find tasks that a browser agent cannot solve from a single observation.

Run with Python 3.10+ using only the standard library.
    python blindspot.py
    python blindspot.py --seats 4
    python blindspot.py --jsonl cases.jsonl

JSONL rows require 'input' (the complete information available for this choice)
and 'correct' (one correct action ID). Optional 'case' is a label the agent
never sees. Keep every input in one consistent action space. Include any prompt,
history, screenshot, action IDs, and tool metadata available for the decision.
Only use synthetic or shareable data. Example:
    {"case":"a","input":{"task":"Select the available seat","seats":["1A","1B"]},"correct":"1A"}
    {"case":"b","input":{"task":"Select the available seat","seats":["1A","1B"]},"correct":"1B"}

The bound is exact on the observed frequency distribution for a single forced
choice without another observation. For each distinct input, the best policy
can get at most the most common correct answer's count right. Summing gives a
ceiling on this sample, not predicted model accuracy or a generalization bound.
The toy HTML serializers below are independent of AeroBrowse. They parse only
the generated fixtures and do not model the browser's accessibility tree.
"""
from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from dataclasses import dataclass
from html.parser import HTMLParser
from pathlib import Path


@dataclass(frozen=True)
class Case:
    name: str
    observation: str
    correct: str


def canonical(value: object) -> str:
    return json.dumps(value, ensure_ascii=True, sort_keys=True,
                      separators=(",", ":"), allow_nan=False)


class SeatReader(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.buttons: list[tuple[str, bool]] = []

    def handle_starttag(self, tag, attrs):
        if tag == "button":
            fields = dict(attrs)
            self.buttons.append((fields["id"], "disabled" in fields))


def fixtures(n: int, include_state: bool) -> list[Case]:
    seats = [f"{i // 6 + 1}{'ABCDEF'[i % 6]}" for i in range(n)]
    cases = []
    for i, available in enumerate(seats):
        # The task's oracle is the inventory, independent of the serializer.
        html = "".join(
            f'<button id="{seat}"{" disabled" if seat != available else ""}>{seat}</button>'
            for seat in seats
        )
        reader = SeatReader()
        reader.feed(html)
        reader.close()
        buttons = [{"id": seat, **({"disabled": disabled} if include_state else {})}
                   for seat, disabled in reader.buttons]
        obs = canonical({"task": "Select the only available seat", "buttons": buttons})
        cases.append(Case(f"page-{i+1}", obs, available))
    return cases


def read_rows(path: Path) -> list[Case]:
    rows = []
    with path.open(encoding="utf-8-sig") as f:
        for idx, line in enumerate(f, 1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
                answer = row["correct"]
                if not isinstance(answer, str) or not answer.strip():
                    raise ValueError("correct must be a nonempty action ID string")
                rows.append(Case(str(row.get("case", idx)), canonical(row["input"]), answer))
            except (ValueError, KeyError, TypeError) as exc:
                raise ValueError(f"Invalid row {idx}: {exc}") from exc
    if not rows:
        raise ValueError("No cases in input")
    return rows


def analyze(rows: list[Case]) -> tuple[int, int, list[list[Case]]]:
    groups = defaultdict(list)
    for case in rows:
        groups[case.observation].append(case)
    best = 0
    conflicts = []
    for group in groups.values():
        answers = Counter(case.correct for case in group)
        best += max(answers.values())
        if len(answers) > 1:
            conflicts.append(group)
    return best, len(groups), conflicts


def report(label: str, rows: list[Case], show: bool) -> None:
    best, groups, conflicts = analyze(rows)
    print(f"\n{label}\nDistinct inputs: {groups}/{len(rows)}. Conflicting groups: {len(conflicts)}.")
    print(f"Best possible one-choice score on this sample: {best}/{len(rows)} ({best/len(rows):.1%})")
    if show:
        for row in rows[:4]:
            print(f"  {row.name} -> correct action {row.correct} | {row.observation}")
    if conflicts:
        first = conflicts[0][0]
        second = next(r for r in conflicts[0] if r.correct != first.correct)
        print(f"Witness: {first.name} and {second.name} have identical input, but require "
              f"{first.correct} and {second.correct}. Check labels and omitted information.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--seats", type=int, default=2, metavar="N", help="2 to 60 balanced states")
    group.add_argument("--jsonl", type=Path, help="analyze your own labeled decisions")
    args = parser.parse_args()
    if args.jsonl:
        try:
            report("User-supplied cases", read_rows(args.jsonl), False)
        except (ValueError, OSError) as exc:
            parser.error(str(exc))
    else:
        if not 2 <= args.seats <= 60:
            parser.error("use 2 to 60 seats")
        print("Synthetic seat picker | one decision | equally likely pages")
        for keep, name in [(False, "Labels only"), (True, "Labels with disabled state")]:
            report(name, fixtures(args.seats, keep), args.seats <= 4)
    print("\nThese are sample ceilings. No model was run.")


if __name__ == "__main__":
    main()


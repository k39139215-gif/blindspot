"""Single-choice empirical bound. Group only on the complete visible input."""
from __future__ import annotations

import json
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable


@dataclass(frozen=True)
class _Number:
    token: str


def canonical(value: Any) -> str:
    """Object order is irrelevant. Keep array order and exact numeric spellings."""
    if isinstance(value, _Number):
        return value.token
    if isinstance(value, dict):
        if not all(isinstance(k, str) for k in value):
            raise ValueError("object keys must be strings")
        return "{" + ",".join(canonical(k) + ":" + canonical(value[k]) for k in sorted(value)) + "}"
    if isinstance(value, list):
        return "[" + ",".join(map(canonical, value)) + "]"
    return json.dumps(value, allow_nan=False, ensure_ascii=True, separators=(",", ":"))


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate key {key!r}")
        result[key] = value
    return result


def _invalid(token):
    raise ValueError(f"invalid JSON number {token}")


def _text(value: Any, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} must be a nonempty string")
    return value


def validate(row: dict) -> dict:
    if not isinstance(row, dict):
        raise ValueError("row must be an object")
    unknown = row.keys() - {"case", "correct", "input", "weight", "family", "meta"}
    if unknown:
        raise ValueError(f"unexpected row fields {sorted(unknown)}")
    _text(row.get("case"), "case")
    _text(row.get("family", "other"), "family")
    if not isinstance(row.get("meta", {}), dict):
        raise ValueError("meta must be an object")
    weight = row.get("weight", 1)
    if type(weight) is not int or not 1 <= weight <= 2**53 - 1:
        raise ValueError("weight must be a positive integer up to 2^53-1")
    visible = row.get("input")
    if not isinstance(visible, dict) or "observation" not in visible:
        raise ValueError("input object with observation is required")
    _text(visible.get("task"), "input.task")
    for field in ("actions", "history", "modalities", "tools"):
        if not isinstance(visible.get(field), list):
            raise ValueError(f"input.{field} must be an array")
    modes = [_text(x, "modality") for x in visible["modalities"]]
    if not modes or len(set(modes)) != len(modes):
        raise ValueError("provide one or more distinct modalities")
    ids = set()
    definitions = set()
    for action in visible["actions"]:
        if not isinstance(action, dict):
            raise ValueError("action must be an object")
        key = _text(action.get("id"), "action.id")
        _text(action.get("operation"), "action.operation")
        _text(action.get("target"), "action.target")
        if key in ids:
            raise ValueError(f"duplicate action id {key!r}")
        definition = canonical({k: v for k, v in action.items() if k != "id"})
        if definition in definitions:
            raise ValueError("duplicate action definition under different IDs")
        definitions.add(definition)
        ids.add(key)
    if _text(row.get("correct"), "correct") not in ids:
        raise ValueError("correct must refer to a visible action ID")
    return row


def read_rows(path: Path) -> list[dict]:
    rows, seen = [], set()
    with path.open("rb") as stream:
        for i, data in enumerate(stream, 1):
            try:
                line = data.decode("utf-8-sig" if i == 1 else "utf-8")
                if not line.strip():
                    continue
                row = json.loads(line, object_pairs_hook=_unique, parse_constant=_invalid,
                                 parse_float=_Number, parse_int=_Number)
                if isinstance(row, dict) and isinstance(row.get("weight"), _Number):
                    raw = row["weight"].token
                    if raw.isdigit() and len(raw) <= 16:
                        row["weight"] = int(raw)
                validate(row)
                if row["case"] in seen:
                    raise ValueError("duplicate case ID")
                seen.add(row["case"])
                rows.append(row)
            except (ValueError, RecursionError) as exc:
                raise ValueError(f"line {i}: {exc}") from exc
    if not rows:
        raise ValueError("no decision rows")
    return rows


def score(rows: Iterable[dict]) -> dict:
    groups = defaultdict(list)
    seen = set()
    for row in rows:
        validate(row)
        if row["case"] in seen:
            raise ValueError("duplicate case ID")
        seen.add(row["case"])
        groups[canonical(row["input"])].append(row)
    if not groups:
        raise ValueError("no decision rows")
    best = total = 0
    conflicts = []
    for key, group in groups.items():
        counts = Counter()
        for row in group:
            counts[row["correct"]] += row.get("weight", 1)
        total += sum(counts.values())
        best += max(counts.values())
        if len(counts) > 1:
            conflicts.append({
                "input_json": key, "counts": dict(sorted(counts.items())),
                "lost": sum(counts.values()) - max(counts.values()),
                "members": [{"case": r["case"], "correct": r["correct"],
                             "weight": r.get("weight", 1)} for r in group],
            })
    conflicts.sort(key=lambda c: (-c["lost"], c["input_json"]))
    return {"rows": len(seen), "distinct": len(groups), "best": best, "total": total,
            "lost": total - best, "conflict_count": len(conflicts), "conflicts": conflicts}


def summary(result: dict) -> dict:
    return {k: v for k, v in result.items() if k != "conflicts"}


def describe(label: str, result: dict) -> str:
    best, total = result["best"], result["total"]
    return (f"{label:<25} {best}/{total} ({best / total:.1%})   "
            f"{result['distinct']} distinct   {result['conflict_count']} conflicts")


def probe(rows: list[dict], field: str) -> dict:
    """Counterfactual omission of one extra input field. Never alter the primary run."""
    if field in {"task", "history", "actions", "tools", "modalities", "observation"}:
        raise ValueError("probe only an extra field at the top of input")
    if not any(field in r["input"] for r in rows):
        raise ValueError(f"no input has field {field!r}")
    return score({**r, "input": {k: v for k, v in r["input"].items() if k != field}} for r in rows)

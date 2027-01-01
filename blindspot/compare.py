"""Compare representations on exactly matched labeled decisions."""
from collections import Counter, defaultdict
import json

from .core import canonical, describe, read_rows, score, summary


def _contract(row):
    context = {k: v for k, v in row["input"].items() if k != "observation"}
    return canonical([row["correct"], row.get("weight", 1), context])


def _count(labels):
    """Unordered pairs with distinct answers. Each case is counted once."""
    n = sum(labels.values())
    return (n * n - sum(c * c for c in labels.values())) // 2


def _partition(rows, other):
    """Count contradictory pairs in this view, and in the joint partition."""
    groups = defaultdict(list)
    for case, row in rows.items():
        groups[canonical(row["input"])].append((case, row["correct"], canonical(other[case]["input"])))
    total = shared = 0
    examples = []
    for group in groups.values():
        cells = defaultdict(Counter)
        for _, answer, key in group:
            cells[key][answer] += 1
        here = _count(Counter(x[1] for x in group))
        both = sum(_count(counts) for counts in cells.values())
        total += here
        shared += both
        if here > both:
            # Two anchors with different labels suffice. If their other keys
            # agree, some third row differs in key and disagrees with one.
            first = group[0]
            second = next(x for x in group if x[1] != first[1])
            a, b = next((a, b) for a in (first, second) for b in group
                        if a[1] != b[1] and a[2] != b[2])
            examples.append({"cases": [a[0], b[0]], "changed_pairs_in_group": here - both})
    return total - shared, shared, examples


def compare(before, after):
    scores = [summary(score(rows)) for rows in (before, after)]
    left, right = ({r["case"]: r for r in rows} for rows in (before, after))
    if left.keys() != right.keys():
        raise ValueError("case IDs must match in both files")
    for case, row in left.items():
        if _contract(row) != _contract(right[case]):
            raise ValueError(f"case {case!r}: correct, weight and all inputs except observation must match")
    fixed, shared, fixed_examples = _partition(left, right)
    new, _, new_examples = _partition(right, left)
    return {"schema": 1, "before": scores[0], "after": scores[1],
            "resolved_pairs": fixed, "persistent_pairs": shared, "new_pairs": new,
            "resolved_examples": fixed_examples, "new_examples": new_examples}


def comparison(args):
    result = compare(read_rows(args.before), read_rows(args.after))
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print("Blindspot | paired observations | one-choice sample ceilings")
        print(describe("Before", result["before"]))
        print(describe("After", result["after"]))
        print(f"Contradictory case pairs: {result['resolved_pairs']} resolved, "
              f"{result['persistent_pairs']} persistent, {result['new_pairs']} new")
        for key in ("new", "resolved"):
            for item in result[key + "_examples"][:3]:
                print(f"  {key}: {item['cases'][0]!r} and {item['cases'][1]!r}")
    return int(args.fail_on_new and result["new_pairs"] > 0)

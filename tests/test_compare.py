import copy
import itertools
import random
import unittest
from pathlib import Path

from blindspot.compare import compare
from blindspot.core import read_rows

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


class ComparisonTest(unittest.TestCase):
    def setUp(self):
        self.before = read_rows(EXAMPLES / "seats.jsonl")
        self.after = read_rows(EXAMPLES / "seats-restored.jsonl")

    def test_seats_both_directions_with_permuted_rows(self):
        result = compare(self.before, self.after[::-1])
        self.assertEqual(result["resolved_pairs"], 1)
        self.assertEqual(result["new_pairs"], 0)
        self.assertEqual(compare(self.after, self.before)["new_pairs"], 1)

    def test_reject_changed_contract(self):
        for change in (lambda r: r.update(weight=3), lambda r: r.update(correct="1B"),
                       lambda r: r.update(case="unmatched"), lambda r: r["input"].update(task="new"),
                       lambda r: r["input"]["actions"][0].update(target="2C"),
                       lambda r: r["input"].update(trace_id="hidden")):
            modified = copy.deepcopy(self.after)
            change(modified[0])
            with self.assertRaises(ValueError):
                compare(self.before, modified)

    def test_improved_score_can_hide_a_regression(self):
        before, after = [], []
        for i, (a, b) in enumerate(zip("aabbcd", "abcdxx")):
            base = self.before[i % 2]
            for dest, obs in [(before, a), (after, b)]:
                dest.append({**base, "case": str(i), "input": {**base["input"], "observation": obs}})
        result = compare(before, after)
        self.assertGreater(result["after"]["best"], result["before"]["best"])
        self.assertEqual(result["new_examples"][0]["cases"], ["4", "5"])
        self.assertEqual((result["new_pairs"], result["resolved_pairs"]), (1, 2))

    def test_partition_counts_against_pairwise_enumeration(self):
        rng = random.Random(2026)
        for _ in range(50):
            rows = [{**rng.choice(self.before), "case": str(i), "weight": rng.randint(1, 5)}
                    for i in range(12)]
            x, y = [[rng.randrange(4) for _ in rows] for _ in range(2)]

            def conflicts(values):
                return {(str(i), str(j)) for i, j in itertools.combinations(range(len(rows)), 2)
                        if rows[i]["correct"] != rows[j]["correct"] and values[i] == values[j]}

            def dataset(values):
                return [{**r, "input": {**r["input"], "observation": v}} for r, v in zip(rows, values)]

            report = compare(dataset(x), dataset(y))
            a, b = conflicts(x), conflicts(y)
            self.assertEqual(report["persistent_pairs"], len(a & b))
            for label, expected in (("resolved", a - b), ("new", b - a)):
                self.assertEqual(report[label + "_pairs"], len(expected))
                examples = report[label + "_examples"]
                self.assertEqual(sum(e["changed_pairs_in_group"] for e in examples), len(expected))
                for example in examples:
                    self.assertIn(tuple(sorted(example["cases"], key=int)), expected)

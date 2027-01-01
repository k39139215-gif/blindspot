import unittest
from pathlib import Path

from blindspot.core import read_rows, score

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


class SeatTest(unittest.TestCase):
    def test_collision_and_restoration(self):
        labels = read_rows(EXAMPLES / "seats.jsonl")
        result = score(labels)
        self.assertEqual((result["best"], result["total"], result["conflict_count"]), (1, 2, 1))
        restored = score(read_rows(EXAMPLES / "seats-restored.jsonl"))
        self.assertEqual((restored["best"], restored["distinct"], restored["conflict_count"]), (2, 2, 0))

    def test_consistent_control(self):
        rows = read_rows(EXAMPLES / "seats.jsonl")
        rows[1]["correct"] = "1A"
        self.assertEqual(score(rows)["conflicts"], [])

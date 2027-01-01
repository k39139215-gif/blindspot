"""Independent checks of the forced-choice bound and observation boundary."""
from copy import deepcopy
from itertools import product
import json
import unittest

from blindspot.core import probe, score


def decision(case, correct, observation="same", weight=1):
    return {
        "case": case,
        "correct": correct,
        "weight": weight,
        "input": {
            "task": "Choose a seat",
            "observation": observation,
            "actions": [{"id": k, "target": f"seat-{k}", "operation": "choose"} for k in "ABC"],
            "history": [],
            "modalities": ["text"],
            "tools": [],
        },
    }


class BoundTests(unittest.TestCase):
    def test_matches_exhaustive_policy_search(self):
        # Each sample contains three inputs, one to three rows apiece. Search all
        # 27 maps from input to action, without grouping or counting majorities.
        observations = [0, 0, 0, 1, 1, 2]
        weights = [2, 3, 1, 1, 1, 4]
        policies = list(product("ABC", repeat=3))
        for answers in product("ABC", repeat=len(observations)):
            sample = list(zip(observations, answers, weights))
            expected = max(sum(w for x, y, w in sample if policy[x] == y) for policy in policies)
            rows = (decision(str(i), y, x, w) for i, (x, y, w) in enumerate(sample))
            result = score(rows)
            self.assertEqual(result["best"], expected, answers)
            self.assertEqual(result["lost"], sum(weights) - expected, answers)
            self.assertEqual(result["lost"], sum(c["lost"] for c in result["conflicts"]))

    def test_frequency_beats_number_of_rows_and_metadata_never_splits_inputs(self):
        rows = [decision("first", "A", weight=8), decision("next", "B"), decision("last", "B")]
        for i, row in enumerate(rows):
            row.update(family=f"family-{i}", meta={"world_id": i, "oracle": row["correct"]})
        result = score(rows)
        self.assertEqual((result["best"], result["total"], result["distinct"]), (8, 10, 1))
        self.assertEqual(result["conflicts"][0]["counts"], {"A": 8, "B": 2})
        self.assertEqual(json.loads(result["conflicts"][0]["input_json"]), rows[0]["input"])

    def test_tied_actions_and_worst_conflict_first(self):
        rows = [decision("a", "A"), decision("b", "B"),
                decision("c", "A", "other", 3), decision("d", "B", "other", 3),
                decision("e", "C", "other", 3)]
        for order in (rows, list(reversed(rows))):
            result = score(order)
            self.assertEqual((result["best"], result["total"]), (4, 11))
            self.assertEqual([g["lost"] for g in result["conflicts"]], [6, 1])

    def test_duplicate_cases_and_empty_samples_rejected_in_python_api(self):
        for rows in ([], [decision("same", "A"), decision("same", "B")]):
            with self.assertRaises(ValueError):
                score(rows)


class ObservationTests(unittest.TestCase):
    def test_only_object_key_order_is_irrelevant(self):
        left = decision("a", "A", {"heading": "Seats", "state": {"A": True, "B": False}})
        right = decision("b", "B", {"state": {"B": False, "A": True}, "heading": "Seats"})
        right["input"] = dict(reversed(list(right["input"].items())))
        self.assertEqual(score([left, right])["conflict_count"], 1)

    def test_similar_values_are_not_collisions(self):
        for first, second in (("A", "a"), ("x", "x "), ("é", "e\u0301"), ("0", 0),
                              (True, 1), (None, ""), ([1, 2], [2, 1]), ({}, {"x": None})):
            with self.subTest(first=first, second=second):
                self.assertEqual(score([decision("a", "A", first),
                                        decision("b", "B", second)])["conflict_count"], 0)

    def test_every_visible_channel_participates(self):
        left = decision("a", "A")
        for key, value in {
            "task": "Choose a seat!",
            "history": [{"message": "Avoid A"}],
            "tools": [{"availability": "B"}],
            "modalities": ["text", "image"],
            "screenshot": "page-b.png",
            "actions": list(reversed(left["input"]["actions"])),
        }.items():
            with self.subTest(key=key):
                right = decision("b", "B")
                right["input"][key] = value
                self.assertEqual(score([left, right])["distinct"], 2)

    def test_changed_action_bindings_cannot_produce_a_false_positive(self):
        for field in ("id", "operation", "target", "argument"):
            with self.subTest(field=field):
                right = decision("b", "B")
                right["input"]["actions"][0][field] = "changed"
                self.assertEqual(score([decision("a", "A"), right])["conflicts"], [])

    def test_nonce_can_hide_a_conflict_but_probe_does_not_rewrite_evidence(self):
        rows = [decision("a", "A"), decision("b", "B")]
        for row in rows:
            row["input"]["trace_id"] = row["case"]
        before = deepcopy(rows)
        self.assertEqual(score(rows)["best"], 2)
        self.assertEqual(probe(rows, "trace_id")["best"], 1)
        self.assertEqual(rows, before)

    def test_probe_cannot_drop_required_channels_or_unknown_fields(self):
        row = decision("a", "A")
        for field in [*row["input"], "missing"]:
            with self.subTest(field=field), self.assertRaises(ValueError):
                probe([row], field)

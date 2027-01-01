"""Checks for the independent workflow apps. No scorer or projection involved."""
from collections import Counter
from copy import deepcopy
import json
import unittest
from xml.etree import ElementTree as ET

from blindspot.workflows import APPS, execute, meets_goal, open_decision, records


# These reference values were derived from the task constraints. They are
# deliberately independent of the branch code, offer order and answer tokens.
CUES = {
    "frank": ("title", "Postage for SE"), "book": ("small", "16:00, 1100 cents"),
    "release": ("span", "Handoff in 12 min"), "license": ("time", "2027-04-19"),
    "translate": ("lang", "fr"), "publish": ("aria-label", "Verified sources S3, S4"),
    "reserve": ("small", "85 seats"), "equip": ("title", "Provides loop"),
    "staff": ("time", "15:30"), "permit": ("span", "Vacate by 23:10"),
    "generate": ("span", "240 g per kWh"), "route": ("aria-label", "Present load 74 kW"),
    "sell": ("small", "22 cents per kWh"),
}


def read_page(row):
    return ET.fromstring(row["input"]["observation"].removeprefix("<!doctype html>"))


def matches(row, div):
    field = row["pair"].split("-", 1)[1]
    button = div.find("button")
    if field in {"repeat", "pack", "discharge"}:
        return "disabled" not in button.attrib
    if field == "merge":
        return "aria-disabled" not in button.attrib
    if field == "labels":
        return button.text == "Zephyr"
    if field == "decoration":
        field = "license"
    if field == "task":
        price = "400 cents" if "budget" in row["input"]["task"] else "1100 cents"
        return div.findtext("small").endswith(price)
    if field == "tool":
        return button.get("lang") == row["input"]["tools"][0]["result"]
    if field == "history":
        return button.get("title").endswith(row["input"]["history"][0]["result"]["requested_kit"])
    key, expected = CUES[field]
    actual = button.get(key) if key in button.attrib else div.findtext(key)
    return actual.split(" / ")[-1] == expected


class WorkflowAppTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = records()
        cls.pairs = list(zip(cls.rows[::2], cls.rows[1::2]))

    def test_reproducible_distinct_pairs_and_balanced_orientation(self):
        self.assertEqual(self.rows, records())
        self.assertEqual(self.rows, json.loads(json.dumps(self.rows)))
        self.assertEqual(len(self.rows), 44)
        self.assertEqual(len({r["case"] for r in self.rows}), 44)
        self.assertEqual(len({r["pair"] for r in self.rows}), 22)
        probes = [a for a, b in self.pairs if not a["control"]]
        self.assertEqual(Counter(a["family"] for a in probes), {app: 4 for app in APPS})
        self.assertEqual(Counter(a["correct"] for a in probes), {"slot-k": 8, "slot-v": 8})
        for family in APPS:
            self.assertEqual(sum(a["correct"] == "slot-k" for a in probes if a["family"] == family), 2)

    def test_independent_oracle_using_only_task_and_page(self):
        for row in self.rows:
            with self.subTest(case=row["case"]):
                doc = read_page(row)
                divs = doc.findall("./body/main/div")
                self.assertEqual(len(divs), 2)
                expected = [div.find("button").get("id") for div in divs if matches(row, div)]
                self.assertEqual(expected, [row["correct"]])
                ids = [b.get("id") for b in doc.iter("button")]
                self.assertEqual(len(set(ids)), 2)
                self.assertFalse(any(n.tag in ("script", "a", "link", "iframe", "img") for n in doc.iter()))
                self.assertEqual(row["input"]["actions"],
                                 [{"id": k, "target": k, "operation": "choose"} for k in ids])
                self.assertEqual(row["input"]["modalities"], ["text"])
                self.assertEqual(set(row["input"]),
                                 {"observation", "task", "history", "actions", "tools", "modalities"})
                self.assertGreaterEqual(len(row["input"]["history"]), 2)
                serialized = json.dumps(row["input"])
                for secret in (row["case"], row["pair"], "meets_goal", "outcomes", "correct"):
                    self.assertNotIn(secret, serialized)

    def test_no_incidental_page_lengths_or_control_channels(self):
        expected = {"repeat": set(), "decoration": {"observation"}, "history": {"history"},
                    "tool": {"tools"}, "task": {"task"}, "labels": {"observation"}}
        for a, b in self.pairs:
            self.assertEqual(a["pair"], b["pair"])
            self.assertEqual(a["family"], b["family"])
            keys = {key for key, value in a["input"].items() if value != b["input"][key]}
            self.assertEqual(len(a["input"]["observation"].encode()), len(b["input"]["observation"].encode()))
            if a["control"]:
                kind = a["pair"].split("-", 1)[1]
                self.assertEqual(keys, expected[kind])
                self.assertEqual(a["correct"] == b["correct"], kind in {"repeat", "decoration"})
            else:
                self.assertEqual(keys, {"observation"})
                self.assertNotEqual(a["correct"], b["correct"])
                self.assertEqual([x.text for x in read_page(a).iter("button")],
                                 [x.text for x in read_page(b).iter("button")])

    def test_each_branch_isolated_and_replayable(self):
        rejected, committed_wrong = 0, 0
        for row in self.rows:
            successes = []
            for action, result in row["outcomes"].items():
                before = deepcopy(result["before"])
                self.assertEqual(before["journal"], row["input"]["history"])
                after, reason = execute(before, action)
                self.assertEqual(before, result["before"])
                self.assertEqual(after, result["after"])
                self.assertEqual(reason, result["reason"])
                self.assertEqual(meets_goal(before, after), result["meets_goal"])
                if result["accepted"]:
                    self.assertEqual(len(after["journal"]), len(before["journal"]) + 1)
                    self.assertEqual(after["journal"][-1]["action"], action)
                    self.assertNotEqual(after["record"], before["record"])
                    with self.assertRaises(ValueError):
                        execute(after, action)
                    committed_wrong += int(not result["meets_goal"])
                else:
                    rejected += 1
                    self.assertEqual(after, before)
                if result["meets_goal"]:
                    successes.append(action)
            self.assertEqual(successes, [row["correct"]])
        self.assertEqual((rejected, committed_wrong), (8, 36))

    def test_later_checkpoints_have_real_previous_receipts(self):
        for family, stages in APPS.items():
            for index, stage in enumerate(stages):
                name, state, inp = open_decision(stage.name, 0)
                self.assertEqual(family, name)
                self.assertEqual(len(inp["history"]), 2 + index)
                for prior, entry in zip(stages[:index], inp["history"][2:]):
                    self.assertEqual(prior.name, entry["operation"])
                    self.assertTrue(entry["result"].items() <= state["record"].items())
                with self.assertRaises(ValueError):
                    execute(state, "no-op")

    def test_outcome_is_sensitive_to_committed_values(self):
        _, before, _ = open_decision("book", 0)
        after, _ = execute(before, "slot-v")
        self.assertTrue(meets_goal(before, after))
        after["record"]["eta"] = 23
        self.assertFalse(meets_goal(before, after))

    def test_invalid_entry_rejected(self):
        for args in (("pack", 2), ("no-op", 1), ("pack", 0, "history")):
            with self.assertRaises(ValueError):
                open_decision(*args)

from copy import deepcopy
import hashlib
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from xml.etree import ElementTree as ET

from blindspot.core import canonical, read_rows, score, summary
from blindspot.evaluation import results
from blindspot.protocol import checked, development, inventory, load_locked
from blindspot.shrink import reductions, shrink, candidates
from blindspot.workflows import execute, meets_goal
from test_fixtures import satisfies
from test_workflows import matches

ROOT = Path(__file__).resolve().parents[1]


class LockedTrial(unittest.TestCase):
    def test_development_inputs_and_policy_never_drift(self):
        policy, dev, _ = development()
        for name, pin in dev["files"].items():
            checked(ROOT / "evidence/run" / name, pin)
        self.assertEqual(policy["fields"], json.loads((ROOT / "evidence/run/report.json").read_bytes())["fields"])
        self.assertEqual(len(policy["fields"]), 38)

    def test_on_disk_and_runtime_drift_block_evaluation(self):
        rows, locked = load_locked()
        self.assertEqual(locked["inventory"]["first_world_gold_positions"], {"0": 8, "1": 8})
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "policy.json"
            path.write_bytes(b"{}")
            with self.assertRaisesRegex(ValueError, "digest"):
                checked(path, locked["inventory"]["policy_sha256"])
        rows[0]["outcomes"][rows[0]["correct"]]["reason"] = "edited"
        with patch("blindspot.workflows.records", return_value=rows), self.assertRaisesRegex(ValueError, "drift"):
            results()

    def test_preflight_disallows_spurious_signal_and_missing_world(self):
        rows, _ = load_locked()
        for key in ("history", "tools", "actions", "modalities"):
            altered = deepcopy(rows)
            altered[0]["input"][key].append("incidental")
            with self.assertRaises(ValueError):
                inventory(altered)
        with self.assertRaises(ValueError):
            inventory(rows[:-2])
        rows[0]["input"]["observation"] += " "
        with self.assertRaisesRegex(ValueError, "length"):
            inventory(rows)

    def test_captured_and_recomputed_scores(self):
        report, tables, _ = results()
        self.assertEqual(report["checks"], [])
        folder = ROOT / "evidence/v2/holdout"
        saved = json.loads((folder / "report.json").read_bytes())
        for key, stats in saved["counts"]["all"]["scores"].items():
            replay = read_rows(folder / (key + ".jsonl"))
            self.assertEqual(summary(score(replay)), stats)
            self.assertEqual(saved["counts"]["controls"]["scores"][key]["conflict_count"], 0)
            if key in tables:
                self.assertEqual(canonical(tables[key]), canonical(replay))
        delta = report["counts"]["probes"]["changes"]["labels_to_restored"]
        self.assertEqual((delta["resolved_pairs"], delta["persistent_pairs"], delta["new_pairs"]), (11, 5, 0))


class ReductionChecks(unittest.TestCase):
    def test_all_reductions_keep_oracle_answers_and_original_observations(self):
        for split, mode, n in (("development", "labels", 50), ("holdout", "labels", 16),
                               ("holdout", "restored", 5)):
            folder = ROOT / ("evidence/run" if split == "development" else "evidence/v2/holdout")
            originals = {r["case"]: r for r in read_rows(folder / (mode + ".jsonl"))}
            worlds = {r["case"]: r for rows in candidates(split) for r in rows}
            shrunk = list(reductions(split, mode))
            self.assertEqual(len(shrunk), n)
            for item in shrunk:
                self.assertLess(item["bytes_after"], item["bytes_before"])
                self.assertEqual(score(item["witness"])["conflict_count"], 1)
                self.assertEqual(len(item["pages"][0].encode()), len(item["pages"][1].encode()))
                for row, page in zip(item["witness"], item["pages"]):
                    self.assertEqual(canonical(row["input"]), canonical(originals[row["case"]]["input"]))
                    self.assertEqual(row["correct"], originals[row["case"]]["correct"])
                    self.assertNotIn(row["case"], page)
                    tree = ET.fromstring("<root>" + re.sub(r"<input ([^>]+)>", r"<input \1 />", page) + "</root>")
                    ids = {e.get("id"): e for e in tree.iter() if e.get("id")}
                    predicted = []
                    for unit in tree.iter("div"):
                        if unit.get("role") == "tablist":
                            continue
                        elem = next(x for x in unit.iter() if x.tag in ("a", "button", "input"))
                        if split == "development":
                            ok = satisfies(item["pair"], elem, unit, ids)
                        else:
                            world = worlds[row["case"]]
                            ok = matches(world, unit)
                            before = world["outcomes"][elem.get("id")]["before"]
                            after, _ = execute(before, elem.get("id"))
                            self.assertEqual(meets_goal(before, after), ok)
                        if ok:
                            predicted.append(elem.get("id"))
                    self.assertEqual(predicted, [row["correct"]], item["pair"])

    def test_fixed_point_and_changed_input_guard(self):
        fields = development()[0]["fields"]
        for rows in candidates("development"):
            out = shrink(rows, fields)
            for row, page in zip(rows, out["pages"]):
                row["input"]["observation"] = page
            self.assertEqual(shrink(rows, fields)["removed"], [])
        pair = next(candidates("holdout"))
        pair[0]["input"]["tools"].append({"fresh": 1})
        with self.assertRaisesRegex(ValueError, "no contradiction"):
            shrink(pair, fields)

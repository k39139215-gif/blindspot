import copy
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from blindspot.adapters import AeroPruner
from blindspot.core import canonical, read_rows, score, summary
from blindspot.render import render_audit, render_demo
from blindspot.suite import evaluate, regressions, save_run

ROOT = Path(__file__).resolve().parents[1]
RUN = ROOT / "evidence" / "run"


class DemoTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report, cls.data = evaluate()

    def test_offline_baselines_and_controls(self):
        self.assertIsNone(self.report["aerobrowse"])
        self.assertEqual(list(self.data), ["labels", "restored", "source"])
        self.assertEqual(regressions(self.report), [])
        self.assertEqual(len(self.report["fields"]), 38)
        self.assertEqual(self.report["distinct_page_sources"], 116)
        self.assertEqual(self.report["scores"]["labels"]["best"], 72)
        self.assertEqual(self.report["scores"]["restored"]["best"], 122)
        for s in self.report["families"]["Controls"]["scores"].values():
            self.assertEqual(s["conflict_count"], 0)
        self.assertEqual(self.report["pairs"][0]["fixes"], ["disabled"])
        self.assertEqual(self.report["pairs"][-1]["fixes"], [])

    def test_seat_examples_match_the_actual_demo(self):
        for name, key in (("seats", "labels"), ("seats-restored", "restored")):
            records = read_rows(ROOT / "examples" / (name + ".jsonl"))
            for got, row in zip(self.data[key], records):
                self.assertEqual({k: got[k] for k in row}, row)

    def test_regressions_detect_pair_level_changes(self):
        report = copy.deepcopy(self.report)
        report["pairs"][0]["scores"]["restored"]["conflict_count"] = 1
        self.assertTrue(any("seats" in x for x in regressions(report)))

    def test_standalone_report_and_export_roundtrip(self):
        with TemporaryDirectory() as directory:
            folder = Path(directory)
            save_run(folder, self.report, self.data)
            for key in self.data:
                rows = read_rows(folder / (key + ".jsonl"))
                self.assertEqual(summary(score(rows)), self.report["scores"][key])
            html = (folder / "index.html").read_text(encoding="utf-8")
            self.assertIn("Restore", html)
            self.assertNotIn("__BLINDSPOT_DATA__", html)
            self.assertNotIn("<script src=", html)
            self.assertNotIn("<link ", html)
            self.assertEqual(html, render_demo(self.report, self.data))
            (folder / "aerobrowse.jsonl").touch()
            with self.assertRaisesRegex(ValueError, "clean"):
                save_run(folder, self.report, self.data)

    def test_custom_audit_does_not_execute_observation_markup(self):
        rows = copy.deepcopy(self.data["labels"][:2])
        for row in rows:
            row["input"]["observation"] = "</pre><script>alert(1)</script>"
        html = render_audit({"result": score(rows)})
        self.assertIn("&lt;script&gt;", html)
        self.assertNotIn("<script", html)
        self.assertNotIn("<iframe", html)

    def test_no_fallback_for_missing_component(self):
        with patch.dict("sys.modules", {"aerobrowse": None}):
            with self.assertRaisesRegex(RuntimeError, "AeroBrowse"):
                evaluate(True)

    def test_unmapped_targets_are_rejected(self):
        class Broken:
            def prune(self, html):
                return {"actions": [{"id": 1, "id_attr": "1B"}, {"id": 2, "id_attr": "1A"}]}

        reader = AeroPruner.__new__(AeroPruner)
        reader.pruner = Broken()
        with self.assertRaisesRegex(ValueError, "unmappable"):
            reader.observe("", ["1A", "1B"])

    def test_replay_captured_evidence_without_installed_pruner(self):
        captured = json.loads((RUN / "report.json").read_text(encoding="utf-8"))
        self.assertFalse(regressions(captured))
        for key, expected in captured["scores"].items():
            rows = read_rows(RUN / (key + ".jsonl"))
            self.assertEqual(summary(score(rows)), expected)
            if key in self.data:
                self.assertEqual(canonical(rows), canonical(self.data[key]))
        raw = read_rows(RUN / "aerobrowse.jsonl")
        plus = read_rows(RUN / "supplemented.jsonl")
        for i, (aero, augmented) in enumerate(zip(raw, plus)):
            row = self.data["source"][i]
            contents = row["input"]["observation"]
            source_hash = captured["pairs"][i // 2]["page_sha256"][i % 2]
            self.assertEqual(hashlib.sha256(contents.encode()).hexdigest(), source_hash)
            payload = aero["input"]["observation"]
            self.assertEqual([a["id_attr"] for a in payload["actions"]],
                             [x["id"] for x in self.data["labels"][i]["input"]["observation"]])
            self.assertEqual(augmented["input"]["observation"]["pruner"], payload)
            self.assertEqual(augmented["input"]["observation"]["blindspot_projection"],
                             self.data["restored"][i]["input"]["observation"])

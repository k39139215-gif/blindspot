"""Process-level checks of the public audit command and regression gate."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


ROOT = Path(__file__).resolve().parents[1]
SEATS = ROOT / "examples" / "seats.jsonl"


class AuditCommandTests(unittest.TestCase):
    def audit(self, path, *options, expected=0):
        command = [sys.executable, "-B", "-X", "utf8", "-m", "blindspot", "audit", str(path), *options]
        completed = subprocess.run(command, cwd=ROOT, capture_output=True, encoding="utf-8", timeout=20)
        self.assertEqual(completed.returncode, expected, completed.stderr or completed.stdout)
        self.assertNotIn("Traceback", completed.stderr)
        if expected != 2:
            self.assertEqual(completed.stderr, "")
        return completed

    def test_terminal_limit_changes_display_only(self):
        full = self.audit(SEATS)
        limited = self.audit(SEATS, "--limit", "0")
        self.assertIn("seats-a", full.stdout)
        self.assertNotIn("seats-a", limited.stdout)
        self.assertIn("1/2", limited.stdout)

    def test_gate_exits_one_only_above_the_threshold_and_keeps_json(self):
        failed = self.audit(SEATS, "--json", "--max-conflicts", "0", expected=1)
        passed = self.audit(SEATS, "--json", "--max-conflicts", "1")
        self.assertEqual(json.loads(failed.stdout), json.loads(passed.stdout))
        self.assertEqual(json.loads(failed.stdout)["result"]["conflict_count"], 1)
        fixed = self.audit(SEATS.with_name("seats-restored.jsonl"), "--json", "--max-conflicts", "0")
        self.assertEqual(json.loads(fixed.stdout)["result"]["conflict_count"], 0)

    def test_gate_uses_complete_input_even_when_probe_finds_leakage(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "trace IDs.jsonl"
            records = [json.loads(line) for line in SEATS.read_text(encoding="utf-8").splitlines()]
            for row in records:
                row["input"]["request_id"] = row["case"]
            path.write_text("\n".join(map(json.dumps, records)), encoding="utf-8")
            completed = self.audit(path, "--json", "--probe", "request_id", "--max-conflicts", "0")
            report = json.loads(completed.stdout)
            self.assertEqual(report["result"]["conflict_count"], 0)
            self.assertEqual(report["probe"]["result"]["conflict_count"], 1)

    def test_bad_data_exits_two_with_line_number_and_no_partial_json(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "invalid.jsonl"
            self.audit(path, "--json", expected=2)
            path.write_bytes(SEATS.read_bytes().rstrip() + b"\n{\n")
            failed = self.audit(path, "--json", expected=2)
            self.assertIn("line 3", failed.stderr)
            self.assertEqual(failed.stdout, "")

    def test_invalid_flags_are_usage_errors(self):
        for option, value in (("--limit", "-1"), ("--max-conflicts", "1.5"), ("--probe", "actions")):
            with self.subTest(option=option):
                self.audit(SEATS, option, value, expected=2)

    def test_explicit_empty_probe_cannot_silently_skip_the_diagnostic(self):
        failed = self.audit(SEATS, "--probe", "", "--json", expected=2)
        self.assertEqual(failed.stdout, "")

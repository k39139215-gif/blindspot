"""Exercise the file boundary, including failures before schema validation."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from blindspot.core import read_rows, score


def record(case="ok"):
    return {
        "case": case,
        "correct": "yes",
        "input": {
            "task": "Proceed?",
            "actions": [
                {"id": "yes", "operation": "click", "target": "confirm"},
                {"id": "no", "operation": "click", "target": "cancel"},
            ],
            "history": [], "modalities": ["text"], "tools": [], "observation": "Ready",
        },
    }


class InputTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "decisions.jsonl"
        self.prefix = json.dumps(record("first")).encode() + b"\n\n"

    def invalid(self, raw):
        self.path.write_bytes(self.prefix + raw)
        with self.assertRaisesRegex(ValueError, "line 3"):
            read_rows(self.path)

    def test_utf8_bom_crlf_and_empty_lines(self):
        row = record("東京")
        row["weight"] = 2**53 - 1
        self.path.write_bytes(("\r\n" + json.dumps(row, ensure_ascii=False) + "\r\n").encode("utf-8-sig"))
        self.assertEqual(read_rows(self.path), [row])

    def test_empty_file_and_blank_lines(self):
        for contents in (b"", b" \t\r\n\n"):
            self.path.write_bytes(contents)
            with self.assertRaises(ValueError):
                read_rows(self.path)

    def test_bad_syntax_encoding_duplicates_and_nonfinite_numbers(self):
        data = json.dumps(record()).encode()
        for raw in [b"[", b"\xff", b"null", b"[]", b'"object"', data + b" {}",
                    json.dumps(record("first")).encode(),
                    data.replace(b'"Ready"', b'{"a":1,"a":2}'),
                    data.replace(b'"Ready"', b"NaN"), data.replace(b'"Ready"', b"Infinity"),
                    data.replace(b'"Ready"', b"-Infinity")]:
            with self.subTest(raw=raw):
                self.invalid(raw)

    def test_required_keys(self):
        for scope in ("row", "input", "action"):
            row = record()
            target = {"row": row, "input": row["input"], "action": row["input"]["actions"][0]}[scope]
            for key in list(target):
                with self.subTest(scope=scope, key=key):
                    original = target.pop(key)
                    self.invalid(json.dumps(row).encode())
                    target[key] = original

    def test_invalid_values(self):
        for key, values in {
            "case": [None, 4, " "], "correct": ["missing", None, "", 0],
            "weight": [True, False, 0, -2, 1.0, 1.5, 2**53, "2", None],
            "input": [None, []], "family": ["", False], "meta": [[], 4], "typo": [1],
            "input.task": [None, " \t"], "input.history": [{}, None],
            "input.modalities": [None, [], ["text", "text"], [None], [" "]],
            "input.actions": [None, [], ["yes"], [{"id": "yes"}]], "input.tools": [{}],
            "action.id": ["no", "", None], "action.operation": [None, ""], "action.target": [0, " "],
        }.items():
            for value in values:
                with self.subTest(key=key, value=value):
                    row = record()
                    scope, _, field = key.rpartition(".")
                    target = {"": row, "input": row["input"], "action": row["input"]["actions"][0]}[scope]
                    target[field] = value
                    self.invalid(json.dumps(row).encode())

    def test_distinct_numeric_tokens_survive_jsonl(self):
        # The first pair rounds to the same IEEE 754 double in a naive reader.
        tokens = ["0.10000000000000001", "0.1", "1", "1.0", "1e0", "0", "-0"]
        lines = [json.dumps(record(str(i))).replace('"Ready"', token) for i, token in enumerate(tokens)]
        self.path.write_text("\n".join(lines), encoding="utf-8")
        self.assertEqual(score(read_rows(self.path))["distinct"], len(tokens))

    def test_aliases_with_different_ids_are_invalid_even_with_reordered_arguments(self):
        row = record()
        row["input"]["actions"] = [
            {"id": "yes", "operation": "set", "target": "cart", "args": {"units": 2, "type": "book"}},
            {"id": "no", "target": "cart", "operation": "set", "args": {"type": "book", "units": 2}},
        ]
        self.invalid(json.dumps(row).encode())
        with self.assertRaises(ValueError):
            score([row])

    def test_same_target_with_different_arguments_or_operations_remains_valid(self):
        row = record()
        row["input"]["actions"] = [
            {"id": "yes", "operation": "set", "target": "cart", "args": {"units": 2}},
            {"id": "no", "operation": "set", "target": "cart", "args": {"units": 0}},
            {"id": "extra", "operation": "add", "target": "cart", "args": {"units": 2}},
        ]
        self.path.write_text(json.dumps(row), encoding="utf-8")
        self.assertEqual(score(read_rows(self.path))["best"], 1)

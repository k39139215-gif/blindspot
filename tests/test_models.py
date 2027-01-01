"""Offline runner contracts. Doubles here are test instruments, never trial evidence."""
import argparse
from contextlib import redirect_stderr, redirect_stdout
from hashlib import sha256
import io
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import types
import unittest
from unittest.mock import patch

from blindspot import models
from blindspot.core import canonical, read_rows


class LocalTrialTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.parser = argparse.ArgumentParser()
        models.register(self.parser.add_subparsers(required=True))

    def run_command(self, *flags):
        args = self.parser.parse_args(["trials", *map(str, flags)])
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = args.run(args)
        return code, out.getvalue(), err.getvalue()

    def test_status_is_inert_and_not_a_zero_score(self):
        with patch.object(models, "_load", side_effect=AssertionError("attempted inference")) as load:
            code, text, err = self.run_command()
            load.assert_not_called()
        self.assertEqual((code, err), (0, ""))
        result = json.loads(text)
        self.assertEqual(result["status"], "NOT_RUN")
        self.assertIsNone(result["model"])
        self.assertIsNone(result["measurements"])
        self.assertEqual(result["calls"], [])
        self.assertEqual(result["cost"]["provider_calls"], 0)
        self.assertEqual(result["seeds"], [137, 138, 139, 140, 141])

    def test_exact_prompts_have_no_side_channel(self):
        examples = Path(__file__).resolve().parents[1] / "examples"
        expected = {}
        for name in ("seats", "seats-restored"):
            for row in read_rows(examples / (name + ".jsonl")):
                msg = models.PREFIX + canonical(row["input"]) + "\nID:"
                expected.setdefault(msg, []).append(row["correct"])
        self.assertEqual(len(expected), 3)
        for trial in models._plans():
            prompt = trial["prompt"]
            self.assertEqual([w["gold"] for w in trial["worlds"]], expected[prompt])
            self.assertNotIn("seats-", prompt)
            self.assertNotIn('"correct"', prompt)
            self.assertEqual(sha256(prompt.encode()).hexdigest(), trial["prompt_sha256"])

    def test_repeat_orders_are_reproducibly_shuffled(self):
        def trial():
            with patch.object(models, "_load") as engine:
                engine.return_value.create_completion.return_value = {
                    "choices": [{"text": "1A", "finish_reason": "stop"}]}
                code, output, _ = self.run_command("--model", "local.gguf")
                self.assertEqual(code, 0)
            data = json.loads(output)
            self.assertEqual(data["measurements"]["valid_calls"], 15)
            return [tuple(c["prompt_sha256"] for c in data["calls"] if c["seed"] == s)
                    for s in data["seeds"]]
        first = trial()
        self.assertEqual(first, trial())
        self.assertGreater(len(set(first)), 1)
        self.assertTrue(all(set(x) == set(first[0]) and len(x) == 3 for x in first))

    def test_pins_missing_wrong_runtime_wrong_header_or_wrong_digest(self):
        path = self.root / "example.gguf"
        path.write_bytes(b"GGUF-test-only")
        with patch.object(models, "_version", return_value="1.2.3"):
            for digest, version in (("f" * 64, "1.2.3"), ("x", "1.2.3"),
                                    ("f" * 64, "1.2.2"), ("f" * 64, ">=1.2.3"), (None, None)):
                with self.subTest(digest=digest, version=version), self.assertRaises(ValueError):
                    models._load(path, digest, version)
            path.write_bytes(b"not GGUF")
            with self.assertRaisesRegex(ValueError, "signature"):
                models._load(path, "a" * 64, "1.2.3")
            with self.assertRaisesRegex(ValueError, "local"):
                models._load(Path("//remote/model.gguf"), "a" * 64, "1.2.3")

    def test_preflight_error_preserves_null_results_and_existing_evidence(self):
        path = self.root / "trial.json"
        code, _, err = self.run_command("--model", "missing.gguf", "--out", path)
        self.assertEqual(code, 2)
        self.assertIn("sha256", err)
        original = path.read_bytes()
        self.assertIsNone(json.loads(original)["measurements"])
        with self.assertRaisesRegex(ValueError, "fresh file"):
            self.run_command("--out", path)
        self.assertEqual(path.read_bytes(), original)
        for flags in [("--repeats", 1), ("--repeats", 101), ("--sha256", "a" * 64)]:
            with self.assertRaises(ValueError):
                self.run_command(*flags)

    def test_cpu_constructor_reused_prompts_and_paired_seeds(self):
        path = self.root / "stub.gguf"
        path.write_bytes(b"GGUF-test-only")
        digest = sha256(path.read_bytes()).hexdigest()
        events = []

        class Stub:
            def __init__(self, **kwargs):
                events.append(kwargs)

            def reset(self):
                events.append("reset")

            def create_completion(self, **kwargs):
                events.append(kwargs)
                return {"choices": [{"text": " 1A ", "finish_reason": "stop"}],
                        "usage": {"completion_tokens": 2}}

            def close(self):
                events.append("closed")

        with patch.object(models, "_version", return_value="1.2.3"), patch.dict(
                sys.modules, {"llama_cpp": types.SimpleNamespace(Llama=Stub)}):
            code, out, err = self.run_command("--model", path, "--sha256", digest,
                                              "--runtime-version", "1.2.3", "--repeats", 2)
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(events[0], {"model_path": str(path.resolve()), **models.LOAD_OPTIONS})
        self.assertEqual(events[0]["n_gpu_layers"], 0)
        self.assertIs(events[0]["offload_kqv"], False)
        self.assertEqual(events[-1], "closed")
        self.assertEqual(events.count("reset"), 6)
        payload = json.loads(out)
        self.assertEqual(payload["model"]["sha256"], digest)
        calls = events[2:-1:2]
        self.assertEqual([c["seed"] for c in calls], [137] * 3 + [138] * 3)
        self.assertEqual(len({call["prompt"] for call in calls}), 3)
        for call in calls:
            self.assertEqual(set(call), {"seed", "prompt", *models.DECODE})
        self.assertEqual(payload["measurements"]["paired_delta"]["per_seed"], [0, 0])
        self.assertEqual(payload["measurements"]["decisions_per_view"], 4)
        self.assertEqual(sorted(len(c["decisions"]) for c in payload["calls"]), [1, 1, 1, 1, 2, 2])
        self.assertEqual(payload["measurements"]["paired_outcomes"],
                         {"both_correct": 2, "only_labels": 0, "only_restored": 0, "neither": 2})
        self.assertEqual(payload["calls"][0]["usage"], {"completion_tokens": 2})

    def test_failures_count_as_misses_and_do_not_inflate_accuracy(self):
        def reply(value, reason="stop"):
            return {"choices": [{"text": value, "finish_reason": reason}]}

        with patch.object(models, "_load") as load:
            expected = {p["prompt"]: p["worlds"][0]["gold"] for p in models._plans()}
            failures = iter([None, reply("1A because"), reply("1B", "length")])

            def respond(prompt, seed, **kwargs):
                if seed == 137:
                    return reply(expected[prompt])
                result = next(failures)
                if result is None:
                    raise RuntimeError("failure")
                return result
            load.return_value.create_completion.side_effect = respond
            code, out, _ = self.run_command("--model", "example.gguf", "--repeats", 2)
        self.assertEqual(code, 1)
        payload = json.loads(out)
        self.assertEqual(payload["status"], "COMPLETED_WITH_FAILURES")
        results = payload["measurements"]
        self.assertEqual(results["failed_calls"], 3)
        self.assertEqual(results["accuracy_including_failures"]["restored"]["per_seed"], [1, 0])
        self.assertEqual(results["accuracy_including_failures"]["labels"]["per_seed"], [0.5, 0])
        self.assertEqual(results["paired_delta"]["mean"], 0.25)
        self.assertGreater(results["paired_delta"]["sample_sd"], 0)
        self.assertEqual([c["error"] for c in payload["calls"][-3:]],
                         ["inference:RuntimeError", "invalid_action", "truncated"])

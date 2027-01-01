"""The replay tests use actual recordings. The locator test only checks the API contract."""
import asyncio
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from blindspot import integrations as sensors
from blindspot.aria import ingest
from blindspot.core import read_rows, score, summary


ROOT = Path(__file__).resolve().parents[1]
DIR = ROOT / 'evidence/v2/integrations'
SOURCE = ROOT / 'evidence/run/source.jsonl'


class Observers(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = sensors._development(SOURCE)

    def test_recordings_replay_against_strict_reader(self):
        for name, expected in [('rust', (76, 46, 78)), ('browser-use', (79, 43, 81)),
                               ('browser-use-declared', (79, 43, 81)), ('playwright-component', (90, 32, 92))]:
            with self.subTest(name=name):
                data = sensors.replay(name, self.rows, DIR)
                result = summary(score(read_rows(DIR / (name + '.jsonl'))))
                self.assertEqual(data['metrics']['score'], result)
                self.assertEqual(tuple(result[k] for k in ('distinct', 'conflict_count', 'best')), expected)
                self.assertEqual(data['metrics']['parity']['action_bindings_and_envelope'], 124)
                self.assertTrue(data['provenance']['repeat_identical'])
                self.assertEqual(data['provenance']['runs'], 2)
                self.assertEqual(result['rows'], 124)

    def test_two_converter_versions_same_bytes(self):
        self.assertEqual((DIR / 'browser-use-declared.jsonl').read_bytes(), (DIR / 'browser-use.jsonl').read_bytes())
        self.assertFalse(json.loads((DIR / 'browser-use.json').read_bytes())['provenance']['upstream_dependency_match'])
        self.assertTrue(json.loads((DIR / 'browser-use-declared.json').read_bytes())['provenance']['upstream_dependency_match'])

    def test_incorrect_development_source_rejected(self):
        with self.assertRaisesRegex(ValueError, 'pinned'):
            sensors._development(ROOT / 'evidence/v2/holdout/source.jsonl')

    def test_rust_numeric_id_and_lock_pins(self):
        sensors._pinned(DIR / 'Cargo.lock.txt', sensors.LOCK_HASH)
        payload = json.loads((DIR / 'rust.jsonl').read_bytes().splitlines()[0])['input']['observation']
        payload['actions'][0]['id'] = 2
        with self.assertRaisesRegex(ValueError, 'parity'):
            sensors._rust_parity(self.rows[0], payload)

    def test_replay_rejects_changed_recording_and_correct_action(self):
        with TemporaryDirectory() as d:
            p = Path(d)
            info = json.loads((DIR / 'rust.json').read_bytes())
            raw = (DIR / 'rust.jsonl').read_bytes().replace(b'"correct":"1A"', b'"correct":"1B"', 1)
            (p / 'rust.jsonl').write_bytes(raw)
            for _ in range(2):
                (p / 'rust.json').write_text(json.dumps(info), encoding='utf8')
                with self.assertRaises(ValueError):
                    sensors.replay('rust', self.rows, p)
                info['capture_lf_sha256'] = hashlib.sha256(raw).hexdigest()

    def test_original_aria_recording_reimports_and_rejects_disagreement(self):
        with TemporaryDirectory() as d:
            raw = DIR / 'aria-recording.json'
            result = ingest(self.rows, raw, Path(d))
            self.assertFalse(result['provenance']['locator_api'])
            self.assertEqual((Path(d) / 'playwright-component.jsonl').read_bytes(),
                             (DIR / 'playwright-component.jsonl').read_bytes())
            data = json.loads(raw.read_bytes())
            self.assertIn('"1B" [disabled]', data['runs'][0][0]['yaml'])
            bad = Path(d) / 'bad.json'
            for run in data['runs']:
                run[0]['targets'].reverse()
                bad.write_text(json.dumps(data), encoding='utf8')
                with self.assertRaisesRegex(ValueError, 'complete snapshots|action order'):
                    ingest(self.rows, bad, Path(d))

    def test_locator_capture_requires_complete_coverage_and_marks_gap(self):
        status = json.loads((DIR / 'playwright.json').read_bytes())
        self.assertEqual(status['pin'], sensors.PINS['playwright'])
        self.assertEqual((status['status'], status['captured'], status['score']), ('NOT_RUN', 0, None))
        with self.assertRaisesRegex(ValueError, 'cover every'):
            asyncio.run(sensors.export_playwright(SOURCE, {}, None))

    def test_locator_reads_same_document_before_and_after(self):
        class Locator:
            checks = 0
            page = SimpleNamespace(context=SimpleNamespace(browser=SimpleNamespace(
                browser_type=SimpleNamespace(name='chromium'), version=sensors.CHROMIUM)))

            async def evaluate(self, probe, html, timeout):
                self.checks += 1
                return ['1A', '1B'] if self.checks <= 2 else ['1B', '1A']

            async def aria_snapshot(self, **kwargs):
                self.options = kwargs
                return 'test-only'

        obj = Locator()
        with patch.object(sensors, '_playwright_pin', return_value=Locator):
            self.assertEqual(asyncio.run(sensors._aria(obj, self.rows[0])), 'test-only')
            self.assertEqual(obj.checks, 2)
            self.assertEqual(obj.options, {'boxes': False, 'mode': 'default', 'timeout': 5000})
            with self.assertRaisesRegex(ValueError, 'live document'):
                asyncio.run(sensors._aria(obj, self.rows[0]))


"""Public artifacts must agree, including the wheel's compact demo bundle."""
from hashlib import sha256
import json
from pathlib import Path
import re
import unittest

from blindspot.lab import benchmarks
from tools import check_external, independent_check

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'evidence/v2'


class ReleaseData(unittest.TestCase):
    def test_guide_wheel_branch_subset_and_license(self):
        bundle = json.loads((ROOT / 'blindspot/mini.json').read_bytes())
        self.assertEqual(bundle['color'].encode(), (DATA / 'external/branches.txt').read_bytes())
        self.assertEqual(bundle['license'], (DATA / 'external/LICENSE-MiniWoB.txt').read_text(encoding='utf-8'))
        self.assertEqual(bundle['extension'], json.loads((DATA / 'extension/recording.json').read_bytes())['runs'][0])
        for ds, files in zip(benchmarks(), [('external/run/labels', 'external/run/colors'),
                                           ('extension/run/click-button-before', 'extension/run/click-button-after'),
                                           ('extension/run/click-test-2-before', 'extension/run/click-test-2-after')]):
            for field, path in zip(('before', 'after'), files):
                self.assertEqual((ds[field] + '\n').encode(), (DATA / (path + '.jsonl')).read_bytes())
            self.assertFalse(ds['pages'])
            self.assertFalse(ds['repros'])

    def test_recorded_guided_pairs(self):
        for idx, seeds, answers, corrected in [(0, (1, 4), ['1', '3'], 'backgroundColor'),
                                                (2, (0, 1), ['1', '1'], 'left')]:
            dataset = benchmarks()[idx]
            inputs = []
            for side in ('before', 'after'):
                rows = [json.loads(dataset[side].splitlines()[n]) for n in seeds]
                self.assertEqual([r['correct'] for r in rows], answers)
                inputs.append([r['input'] for r in rows])
            self.assertEqual(inputs[0][0], inputs[0][1])
            self.assertNotEqual(inputs[1][0], inputs[1][1])
            self.assertNotIn(corrected, inputs[0][0]['observation'][0])
            self.assertIn(corrected, inputs[1][0]['observation'][0])

    def test_independent_replay_is_current(self):
        self.assertEqual(independent_check.verify(), json.loads((DATA / 'independent.json').read_bytes()))
        self.assertEqual(check_external.verify(), json.loads((DATA / 'external-check.json').read_bytes()))

    def test_published_legacy_audit_does_not_claim_unchanged_tree(self):
        audit = json.loads((DATA / 'baseline-integrity.json').read_bytes())
        self.assertEqual(audit['archive']['verified_source_files'], 44)
        self.assertEqual(audit['archive']['extracted_and_rehashed'], 44)
        self.assertEqual(len(audit['archive']['verified_artifacts']), 3)
        self.assertEqual(audit['working_tree']['status'], 'DRIFT')
        self.assertEqual(len(audit['working_tree']['changed']), 9)
        self.assertEqual(audit['working_tree']['unchanged'], 35)
        self.assertEqual(len(audit['working_tree']['extra']), 35)
        self.assertTrue(all(not f['identical_after_lf_normalization']
                            for f in audit['working_tree']['changed'].values()))
        self.assertFalse(audit['working_tree']['missing'])
        for member in audit['archive']['identical_development_jsonl']:
            self.assertTrue((ROOT / member).is_file())

    def test_relative_links_and_no_external_runtime_assets(self):
        for file in [ROOT / 'README.md', *(ROOT / 'docs').glob('*.md'), ROOT / 'evidence/verification.md']:
            for link in re.findall(r'\]\(([^)]+)\)', file.read_text(encoding='utf-8')):
                if not link.startswith(('https://', '#')):
                    target = file.parent / link.split('#')[0]
                    self.assertTrue(target.exists(), (file.name, link))
        lab = (ROOT / 'blindspot/lab.html').read_text(encoding='utf-8')
        self.assertNotRegex(lab, r'<(?:script|img|iframe|link)\b[^>]+(?:src|href)=')
        self.assertIn("connect-src 'none'", lab)
        self.assertNotIn('innerHTML', lab)
        self.assertIn('Reveal', lab)
        self.assertIn('Trace explorer', lab)

    def test_report_asset_pin(self):
        path = DATA / 'ui-checks.json'
        checked = json.loads(path.read_bytes())
        self.assertEqual(checked['asset_sha256'], sha256((DATA / 'explorer.html').read_bytes()).hexdigest())
        self.assertTrue(all(0 < n < 100_000 for n in checked['preview_bytes']))
        self.assertEqual(set(checked['previews']), {'desktop', 'mobile', 'external'})
        sizes = []
        for label, descriptor in checked['previews'].items():
            preview = (DATA / (label + '.jpg')).read_bytes()
            self.assertEqual(descriptor, {'bytes': len(preview), 'sha256': sha256(preview).hexdigest()})
            sizes.append(len(preview))
        self.assertCountEqual(sizes, checked['preview_bytes'])

    def test_recaptures_are_the_same_bytes_and_locator_is_unmeasured(self):
        folder = DATA / 'integrations'
        rerun = json.loads((folder / 'recapture.json').read_bytes())
        self.assertEqual((rerun['playwright']['status'], rerun['playwright']['captured']), ('NOT_RUN', 0))
        for observer in ('rust', 'browser-use', 'browser-use-declared', 'playwright-component'):
            raw = (folder / (observer + '.jsonl')).read_bytes()
            entry = rerun[observer]
            self.assertTrue(entry['same_bytes_as_original'])
            self.assertEqual(entry['captured'], 124)
            self.assertEqual(len(raw.splitlines()), entry['captured'])
            self.assertEqual(sha256(raw).hexdigest(), entry['reproduced_jsonl_sha256'])
            self.assertTrue(entry['provenance']['repeat_identical'])
            self.assertEqual(entry['provenance']['runs'], 2)
        self.assertEqual(sha256((folder / 'aria-recording.json').read_bytes()).hexdigest(),
                         rerun['playwright-component']['provenance']['recording_sha256'])

    def test_family_results_match_published_table(self):
        report = json.loads((ROOT / 'evidence/run/report.json').read_bytes())
        text = (ROOT / 'docs/method.md').read_text(encoding='utf-8')
        views = ['labels', 'aerobrowse', 'restored', 'source', 'supplemented']
        for name, family in report['families'].items():
            line, = [s for s in text.splitlines() if s.startswith('| ' + name + ' |')]
            counts = [family['scores'][key] for key in views]
            self.assertEqual([s.strip() for s in line.split('|')[2:-1]],
                             [str(family['pairs'])] + [f"{s['best']}/{s['total']}" for s in counts])

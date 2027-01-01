from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from blindspot import extension
from blindspot.core import canonical

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'evidence/v2/extension'


class TestExtension(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = extension.read_capture(BASE / 'recording.json', BASE / 'protocol.json')
        cls.report, cls.tables = extension.analyze(cls.rows)

    def test_replay_protocol_and_files(self):
        self.assertEqual(self.report, json.loads((BASE / 'run/report.json').read_bytes()))
        self.assertEqual(sha256((BASE / 'recording.json').read_bytes()).hexdigest(),
                         '239a2f9daeeb557d33d5262f71b12cf84b1cadba18cfbef6673072baaeedaba9')
        for table, rows in self.tables.items():
            self.assertEqual(''.join(canonical(r) + '\n' for r in rows).encode(),
                             (BASE / 'run' / (table + '.jsonl')).read_bytes())

    def test_all_seeds_rewards_and_exclusions(self):
        tasks = self.report['tasks']
        for t in extension.TASKS:
            self.assertEqual(tasks[t]['included'] + tasks[t]['excluded'], 128)
        target = tasks['click-button']
        self.assertEqual(target['exclusion_counts'], {'single candidate': 41, 'no unique winner': 16})
        self.assertEqual((target['positive'], target['negative']), (144, 130))
        self.assertEqual(target['comparison']['resolved_pairs'], 39)
        self.assertEqual(target['comparison']['before']['conflict_count'], 13)
        self.assertEqual(target['comparison']['before']['best'], 54)
        self.assertEqual(target['comparison']['after']['best'], 71)
        self.assertEqual(len({r['seed'] for r in target['exclusions']}), 57)
        for row in self.rows:
            target_text = 'ONE' if row['task'] == 'click-test-2' else row['query'].split('"')[1]
            self.assertEqual([r == 1 for r in row['rewards']], [b['label'] == target_text for b in row['buttons']])

    def test_control_position_information_does_not_improve_ceiling(self):
        control = self.report['tasks']['click-test-2']
        self.assertEqual((control['positive'], control['negative'], control['excluded']), (128, 128, 0))
        comparison = control['comparison']
        self.assertEqual((comparison['before']['distinct'], comparison['after']['distinct']), (1, 118))
        for key in ('before', 'after'):
            self.assertEqual(comparison[key]['best'], 128)
            self.assertEqual(comparison[key]['conflict_count'], 0)

    def test_context_no_evaluator_keys_and_no_gold_leak(self):
        for task in extension.TASKS:
            for a, b in zip(self.tables[task + '-before'], self.tables[task + '-after']):
                left, right = a['input'], b['input']
                self.assertEqual(set(left), {'actions', 'observation', 'modalities', 'task', 'tools', 'history'})
                self.assertEqual({**left, 'observation': right['observation']}, right)
                self.assertEqual(a['correct'], b['correct'])
                self.assertNotIn(a['case'], canonical(right))
                self.assertEqual(set(left['observation'][0]), {'id'} if task == 'click-button' else {'id', 'label'})
                for i, action in enumerate(left['actions'], 1):
                    self.assertEqual(action, {'id': str(i), 'operation': 'click',
                                              'target': f'#area button:nth-of-type({i})'})

    def test_reward_mismatch_capture_failure_and_ambiguous_cases_never_scored(self):
        rows = deepcopy(self.rows)
        rows[-1]['rewards'].reverse()
        rows[-2]['error'] = 'failed'
        rows[-3]['buttons'][0]['top'] = -2
        report, _ = extension.analyze(rows)
        control = report['tasks']['click-test-2']
        self.assertEqual(control['included'], 125)
        self.assertEqual(control['exclusion_counts'], {'terminal rewards disagree with DOM': 1,
                                                       'capture error': 1, 'invalid position': 1})
        for invalid in (rows[:-1], list(reversed(rows))):
            with self.assertRaises(ValueError):
                extension.analyze(invalid)

    def test_reject_bad_second_pass_hash_or_protocol(self):
        with TemporaryDirectory() as tmp:
            target = Path(tmp) / 'capture.json'
            for change in (lambda d: d['runs'][1][0].update(query='changed'),
                           lambda d: d['hashes'].reverse() or d['hashes'].pop(),
                           lambda d: d.update(protocol='changed')):
                data = json.loads((BASE / 'recording.json').read_bytes())
                change(data)
                target.write_bytes(json.dumps(data).encode())
                with self.assertRaises(ValueError):
                    extension.read_capture(target, BASE / 'protocol.json')

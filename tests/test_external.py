import json
from pathlib import Path
import unittest

from blindspot.core import canonical
from blindspot.external import load, parse, REVISION
from tools.stage_miniwob import REV


DIR = Path(__file__).resolve().parents[1] / 'evidence/v2/external'
LOG = DIR / 'branches.txt'


class MiniWobTests(unittest.TestCase):
    def test_all_seeds_and_every_action(self):
        report, tables = load(LOG)
        self.assertEqual(REV, REVISION)
        self.assertEqual(report, json.loads((DIR / 'run/report.json').read_bytes()))
        for name, rows in tables.items():
            self.assertEqual(len(rows), 32)
            self.assertEqual((DIR / 'run' / (name + '.jsonl')).read_bytes(),
                             ''.join(canonical(r) + '\n' for r in rows).encode())
            for row in rows:
                self.assertEqual(set(row['input']), {'actions', 'observation', 'modalities', 'task', 'tools', 'history'})
                self.assertNotIn(row['case'], canonical(row['input']))
        self.assertEqual(report['comparison']['resolved_pairs'], 24)
        self.assertEqual(report['comparison']['before']['best'], 22)
        self.assertEqual(report['comparison']['after']['best'], 32)
        self.assertEqual(report['comparison']['after']['distinct'], 30)

    def test_ambiguous_states_and_rewards_rejected(self):
        for old, replacement in [(b'cyan red', b'red red'), (b'0 white', b'1 white'),
                                 (b'1 -1\n', b'1 1\n'), (b'white cyan', b'invisible cyan')]:
            with self.assertRaises(ValueError):
                parse(LOG.read_bytes().replace(old, replacement, 1))
        with self.assertRaises(ValueError):
            parse(b'')


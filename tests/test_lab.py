import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from blindspot import lab
from blindspot.core import read_rows, score, canonical


ROOT = Path(__file__).resolve().parents[1]


class ExplorerTests(unittest.TestCase):
    def test_release_asset_and_all_repros_match_python(self):
        html = lab.render()
        self.assertEqual(html.encode(), (ROOT / 'evidence/v2/explorer.html').read_bytes())
        self.assertNotIn('@@DATA@@', html)
        data = json.loads(html.split('id="data">')[1].split('</script>')[0])
        self.assertEqual([len(x['repros']) for x in data], [50, 21, 0, 0, 0])
        for ds in data:
            for item in ds['repros'].values():
                self.assertEqual(score(item['witness'])['conflict_count'], 1)
                self.assertEqual(sum(len(x.encode()) for x in item['pages']), item['bytes_after'])
            self.assertEqual(ds['expected']['new_pairs'], '0')

    def test_untrusted_rows_stay_inert_and_keep_number_tokens(self):
        with TemporaryDirectory() as d:
            trace = Path(d) / 'example.jsonl'
            rows = read_rows(ROOT / 'examples/seats.jsonl')
            for i, row in enumerate(rows):
                row['input']['observation'] = {'n': i, 'literal': '</script><img src=x>'}
            trace.write_bytes(''.join(canonical(r) + '\n' for r in rows).replace('"n":0', '"n":1.0').encode())
            html = lab.render(trace)
            self.assertNotIn('<img src=x>', html)
            self.assertNotIn('innerHTML', html)
            payload = json.loads(html.split('id="data">')[1].split('</script>')[0])[0]
            self.assertEqual(payload['expected']['before_distinct'], '2')
            self.assertEqual(payload['pages'], {})
            self.assertIn('</script><img src=x>', payload['before'])
            self.assertIn('"n":1.0', payload['before'])

    def test_bad_trace_and_mismatched_cases(self):
        with self.assertRaisesRegex(ValueError, 'requires'):
            lab.render(None, ROOT / 'examples/seats.jsonl')
        rows = read_rows(ROOT / 'examples/seats.jsonl')
        with self.assertRaisesRegex(ValueError, 'case IDs'):
            lab._pack('custom', rows, rows[:1], ['a', 'b'])
        with self.assertRaisesRegex(ValueError, '500 rows'):
            lab._pack('custom', rows * 251, rows, ['a', 'b'])


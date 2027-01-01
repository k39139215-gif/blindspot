"""Independent grouping, telemetry removal and action check. No Blindspot imports."""
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1] / 'evidence'
PINS = {'rust': (76, 46, 78), 'browser-use': (79, 43, 81),
        'browser-use-declared': (79, 43, 81), 'playwright-component': (90, 32, 92)}


def check(ok, label):
    if not ok:
        raise ValueError(label)


def load(path):
    return [json.loads(line) for line in path.read_bytes().splitlines()]


def without_observation(row):
    record = {**row, 'input': dict(row['input'])}
    record['input'].pop('observation')
    return record


def count(rows):
    groups = defaultdict(Counter)
    for row in rows:
        groups[json.dumps(row['input'], sort_keys=True)][row['correct']] += 1
    return len(groups), sum(len(c) > 1 for c in groups.values()), sum(max(c.values()) for c in groups.values())


def replay():
    source = load(ROOT / 'run/source.jsonl')
    folder = ROOT / 'v2/integrations'
    results = {}
    for name, expected in PINS.items():
        path = folder / (name + '.jsonl')
        rows = load(path)
        check(len(rows) == len(source) == 124, name)
        check(count(rows) == expected, name + ' score')
        result = {'distinct': expected[0], 'conflicts': expected[1], 'ceiling_weight': expected[2],
                  'sha256': sha256(path.read_bytes()).hexdigest(), 'parity': len(rows)}
        for row, src in zip(rows, source):
            check(without_observation(row) == without_observation(src), 'changed envelope')
            html = src['input']['observation'].removeprefix('<!doctype html>')
            doc = ET.fromstring(re.sub(r'<(meta|input) ([^>]+)>', r'<\1 \2/>', html))
            elements = [n for n in doc.iter() if n.tag in {'a', 'input', 'button'}]
            check(sorted(n.get('id') for n in elements) == sorted(a['target'] for a in row['input']['actions']),
                  'target binding')
            obs = row['input']['observation']
            if name == 'rust':
                check(len(obs['actions']) == len(elements), 'action count')
                for j, (n, action) in enumerate(zip(elements, obs['actions']), 1):
                    check([action[k] for k in ('id', 'tag', 'label', 'href', 'input_type')] ==
                          [j, n.tag, n.text or n.get('aria-label'), n.get('href'), n.get('type')], 'native order')
                for k in ('original_chars', 'pruned_chars', 'reduction_pct'):
                    obs.pop(k)
            elif name.startswith('browser-use'):
                row['input']['observation'] = obs[0]
        result['without_numeric_telemetry'] = dict(zip(('distinct', 'conflicts', 'ceiling_weight'), count(rows)))
        result['control_conflicts'] = count(r for r in rows if r['family'] == 'Controls')[1]
        results[name] = result
    rows = load(ROOT / 'v2/external/run/colors.jsonl')
    raw = (ROOT / 'v2/external/branches.txt').read_text().splitlines()
    check(len(raw) == len(rows) == 32, 'external coverage')
    for i, row in enumerate(rows):
        seed, target, *rest = raw[i].split()
        check(str(i) == seed and len(rest) == 8, 'external identity')
        check(row['input']['task'] == f'Click on the {target} colored box.', 'external task')
        for j, item in enumerate(row['input']['observation']):
            check(item['backgroundColor'] == rest[j], 'external state')
            check((rest[j] == target) == (row['correct'] == str(j+1)) == (rest[4+j] == '1'), 'external outcome')
    results['external'] = {'colors': count(rows), 'labels': count(load(ROOT / 'v2/external/run/labels.jsonl')),
                           'order': ['distinct', 'conflicts', 'ceiling_weight'], 'branches': 128}
    return results


if __name__ == '__main__':
    print(json.dumps(replay(), indent=2))


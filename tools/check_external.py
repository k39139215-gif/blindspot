"""Independent MiniWoB++ verification from raw rewards. No Blindspot imports."""
from collections import Counter
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path

BASE = Path(__file__).resolve().parents[1] / 'evidence/v2'
EXT = BASE / 'extension'
COLOR = BASE / 'external'


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read(path):
    return [json.loads(line) for line in path.read_bytes().splitlines()]


def inputs(task, item):
    """Rebuild complete rows from rendered labels, without using rewards as the answer."""
    seed, query, labels, rewards, fields = item
    prefix = 'color' if task == 'click-color' else task
    if task == 'click-color':
        goal = query.split()[3]
        candidates = [d['backgroundColor'] for d in fields]
        selector = '#area .color:nth-child'
    else:
        goal = query.split('"')[1] if task == 'click-button' else 'ONE'
        candidates = labels
        selector = '#area button:nth-of-type'
    correct = [str(i + 1) for i, name in enumerate(candidates) if name == goal]
    require(len(candidates) == len(rewards) and all(type(n) is int and n in {-1, 1} for n in rewards),
            'expected a terminal reward for every button')
    require(correct == [str(i + 1) for i, r in enumerate(rewards) if r > 0], 'reward mismatch')
    if len(candidates) < 2:
        return 'single candidate'
    if len(correct) != 1:
        return 'no unique winner'
    actions, before, after = [], [], []
    for index, label in enumerate(labels, 1):
        actions.append({'operation': 'click', 'target': f'{selector}({index})', 'id': str(index)})
        obs = {'id': str(index)}
        if task != 'click-button':
            obs['label'] = label
        before.append(obs)
        after.append({**obs, **fields[index - 1]})
    context = {'task': query, 'actions': actions, 'modalities': ['text'], 'tools': [], 'history': []}
    return [{'case': f'{prefix}-{seed}', 'correct': correct[0], 'family': f'MiniWoB++ {task}',
             'input': {**context, 'observation': observation}} for observation in (before, after)]


def measure(rows):
    # Deliberately quadratic. Compare nested records directly, without a canonicalizer.
    groups = []
    for row in rows:
        for group in groups:
            if group[0]['input'] == row['input']:
                group.append(row)
                break
        else:
            groups.append([row])
    attained = 0
    conflicts = 0
    pairs = set()
    for group in groups:
        best = max(sum(row['correct'] == act['id'] for row in group) for act in group[0]['input']['actions'])
        attained += best
        conflicts += int(best < len(group))
        for a, b in combinations(group, 2):
            if a['correct'] != b['correct']:
                pairs.add((a['case'], b['case']))
    return {'rows': len(rows), 'best': attained, 'total': len(rows), 'lost': len(rows) - attained,
            'distinct': len(groups), 'conflict_count': conflicts}, pairs


def check(task, records, paths, report):
    excluded, included = [], []
    for i, record in enumerate(records):
        require(record[0] == i, 'seed order')
        pair = inputs(task, record)
        if isinstance(pair, str):
            excluded.append({'seed': i, 'reason': pair})
        else:
            included.append(pair)
    require(excluded == report.get('exclusions', []), 'exclusion list')
    require(len(records) == report['seeds'] and len(excluded) == report['excluded'], 'wrong cohort size')
    counts = Counter(value for rec in records for value in rec[3])
    require((counts[1], counts[-1]) == (report['positive'], report['negative']), 'terminal outcomes')
    require(sum(counts.values()) == report.get('all_branches_per_pass', report.get('branches')), 'branches')
    before, after = (read(path) for path in paths)
    require(list(zip(before, after)) == [tuple(p) for p in included] and len(before) == len(after),
            f'{task} trace, action or label mismatch')
    left, original = measure(before)
    right, revised = measure(after)
    stats = report['comparison']
    require(left == stats['before'] and right == stats['after'], 'score mismatch')
    changes = {'resolved_pairs': len(original - revised), 'persistent_pairs': len(original & revised),
               'new_pairs': len(revised - original)}
    require(all(stats[k] == v for k, v in changes.items()), 'contradiction mismatch')
    return {'seeds': len(records), 'included': len(included), 'excluded': len(excluded),
            'outcomes_checked_per_pass': sum(counts.values()), 'before': left, 'after': right, **changes}


def verify():
    parent = json.loads((EXT / 'recording.json').read_bytes())
    require(sha256((EXT / 'protocol.json').read_bytes()).hexdigest() == parent['protocol'] ==
            'c55d8c537a9999ed8bd0f85c4a123e09353cd33156d8fd917bf5da410de792ca', 'protocol')
    raw, repeat = parent['runs']
    require(len(raw) == 256 and raw == repeat and not any(r['error'] for r in raw), 'browser repeat')
    require(sha256(json.dumps(raw, separators=(',', ':')).encode()).hexdigest() ==
            '4f98827e0685a227914724d8ffb9a22f4a8519d4701a6a306d64433dede02aef', 'extension digest')
    colors = []
    color_log = (COLOR / 'branches.txt').read_bytes()
    require(sha256(color_log).hexdigest() ==
            '59de3c3e56b1e238520d41294de8c125c1fc11322b63d2d7edadd6a0a63a8de0', 'color digest')
    for line in color_log.decode().splitlines():
        seed, color, *values = line.split()
        colors.append((int(seed), f'Click on the {color} colored box.', [''] * 4, list(map(int, values[4:])),
                       [{'backgroundColor': v} for v in values[:4]]))
    output = {'click-color': check('click-color', colors, [COLOR / 'run/labels.jsonl', COLOR / 'run/colors.jsonl'],
                                   json.loads((COLOR / 'run/report.json').read_bytes()))}
    extension = json.loads((EXT / 'run/report.json').read_bytes())
    for task in ('click-button', 'click-test-2'):
        records = []
        for row in raw:
            if row['task'] != task:
                continue
            labels = [b['label'] for b in row['buttons']]
            fields = [{'label': label} for label in labels] if task == 'click-button' else [
                {'top': b['top'], 'left': b['left']} for b in row['buttons']]
            records.append((row['seed'], row['query'], labels, row['rewards'], fields))
        output[task] = check(task, records, [EXT / 'run' / f'{task}-{view}.jsonl' for view in ('before', 'after')],
                             extension['tasks'][task])
    return {'status': 'PASS', 'scope': 'offline reward, label, inclusion, envelope and pair checks',
            'tasks': output, 'unique_branch_slots': sum(r['outcomes_checked_per_pass'] for r in output.values())}


if __name__ == '__main__':
    print(json.dumps(verify(), indent=2))

"""Offline import of two repeated, pinned MiniWoB++ decision slices."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re

from .compare import compare
from .core import canonical
from .external import REVISION

PROTOCOL = 'c55d8c537a9999ed8bd0f85c4a123e09353cd33156d8fd917bf5da410de792ca'
PASS = '4f98827e0685a227914724d8ffb9a22f4a8519d4701a6a306d64433dede02aef'
TASKS = ('click-button', 'click-test-2')
SEEDS = 128


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def unique(pairs):
    require(len(dict(pairs)) == len(pairs), 'duplicate key in recording')
    return dict(pairs)


def read_capture(path, protocol):
    require(sha256(protocol.read_bytes()).hexdigest() == PROTOCOL, 'extension protocol drift')
    data = json.loads(path.read_bytes(), object_pairs_hook=unique)
    require(isinstance(data, dict) and data.get('protocol') == PROTOCOL, 'wrong capture protocol')
    runs = data.get('runs')
    require(isinstance(runs, list) and len(runs) == 2, 'expected both browser passes')
    require(all(isinstance(r, list) and len(r) == len(TASKS) * SEEDS for r in runs),
            'missing browser episodes')
    encodings = [json.dumps(rows, ensure_ascii=False, separators=(',', ':'), allow_nan=False).encode()
                 for rows in runs]
    require(encodings[0] == encodings[1], 'browser passes disagree')
    actual = sha256(encodings[0]).hexdigest()
    require(data.get('hashes') == [actual, actual] and actual == PASS, 'unexpected branch digest')
    return runs[0]


def verify_reward(row):
    """Check each positive and negative against task text independently of the click handler."""
    buttons, query, rewards = row['buttons'], row['query'], row['rewards']
    require(isinstance(buttons, list) and isinstance(rewards, list) and isinstance(query, str),
            'invalid browser record')
    require(all(isinstance(b, dict) and isinstance(b.get('label'), str) for b in buttons), 'bad labels')
    labels = [b['label'] for b in buttons]
    if row['task'] == 'click-button':
        match = re.fullmatch(r'Click on the "([A-Za-z]+)" button\.', query)
        require(match and all(set(b) == {'label'} for b in buttons), 'unexpected button query or shape')
        target = match.group(1)
    else:
        require(row['task'] == 'click-test-2' and query == 'Click button ONE.' and labels == ['ONE', 'TWO'],
                'control contract changed')
        require(all(set(b) == {'label', 'left', 'top'} and type(b['left']) is type(b['top']) is int
                    and 0 <= b['left'] < 118 and 50 <= b['top'] < 168 for b in buttons), 'invalid position')
        target = 'ONE'
    require(all(type(r) is int for r in rewards) and rewards == [1 if s == target else -1 for s in labels],
            'terminal rewards disagree with DOM')


def project(row):
    buttons = row['buttons']
    actions = [{'id': str(i), 'operation': 'click', 'target': f'#area button:nth-of-type({i})'}
               for i in range(1, len(buttons) + 1)]
    context = {'task': row['query'], 'actions': actions, 'modalities': ['text'], 'history': [], 'tools': []}
    header = {'family': 'MiniWoB++ ' + row['task'], 'case': f"{row['task']}-{row['seed']}",
              'correct': str(row['rewards'].index(1) + 1)}
    full = [{'id': a['id'], **b} for a, b in zip(actions, buttons)]
    keep = {'id'} if row['task'] == 'click-button' else {'id', 'label'}
    base = [{k: v for k, v in b.items() if k in keep} for b in full]
    return [{**header, 'input': {**context, 'observation': x}} for x in (base, full)]


def analyze(rows):
    require(len(rows) == SEEDS * len(TASKS), 'expected all 256 episodes')
    report = {'scope': 'exploratory external decision slices, no model', 'revision': REVISION,
              'protocol_sha256': PROTOCOL, 'pass_sha256': PASS, 'passes': 2, 'tasks': {}}
    exports = {}
    for j, task in enumerate(TASKS):
        before, after, excluded = [], [], []
        outcomes = Counter()
        for seed, row in enumerate(rows[j * SEEDS:(j + 1) * SEEDS]):
            require(isinstance(row, dict) and row.get('task') == task and type(row.get('seed')) is int and
                    row['seed'] == seed, 'unexpected task or seed order')
            outcomes.update(row['rewards'])
            reason = None
            if row['error'] is not None:
                reason = 'capture error'
            else:
                try:
                    verify_reward(row)
                except ValueError as exc:
                    reason = str(exc)
                if reason is None and len(row['buttons']) < 2:
                    reason = 'single candidate'
                if reason is None and row['rewards'].count(1) != 1:
                    reason = 'no unique winner'
            if reason:
                excluded.append({'seed': seed, 'reason': reason})
                continue
            a, b = project(row)
            before.append(a)
            after.append(b)
        report['tasks'][task] = {
            'seeds': SEEDS, 'included': len(before), 'excluded': len(excluded),
            'exclusion_counts': dict(Counter(item['reason'] for item in excluded)), 'exclusions': excluded,
            'all_branches_per_pass': sum(outcomes.values()), 'positive': outcomes[1], 'negative': outcomes[-1],
            'comparison': compare(before, after) if before else None,
        }
        exports[task + '-before'] = before
        exports[task + '-after'] = after
    return report, exports


def load(folder):
    return analyze(read_capture(folder / 'recording.json', folder / 'protocol.json'))


def run(args):
    report, traces = load(args.folder)
    output = json.dumps(report, indent=2) + '\n'
    if args.out:
        args.out.mkdir(parents=True, exist_ok=False)
        for name, rows in traces.items():
            (args.out / (name + '.jsonl')).write_bytes(''.join(canonical(r) + '\n' for r in rows).encode())
        (args.out / 'report.json').write_bytes(output.encode())
    if args.json:
        print(output, end='')
    else:
        print('MiniWoB++ | two matching recorded passes | single-choice sample ceilings')
        for name, row in report['tasks'].items():
            comp = row['comparison']
            left, right = comp['before'], comp['after']
            print(f"{name}: {row['included']}/{SEEDS} retained, {row['excluded']} excluded, "
                  f"{row['all_branches_per_pass']} branches/pass")
            print(f"  {left['best']}/{left['total']} -> {right['best']}/{right['total']} | "
                  f"{left['conflict_count']} -> {right['conflict_count']} conflicting groups | "
                  f"{comp['resolved_pairs']} resolved, {comp['persistent_pairs']} persistent, "
                  f"{comp['new_pairs']} new pairs")
    if args.check:
        reference = args.folder / 'run'
        require((reference / 'report.json').read_bytes() == output.encode(), 'extension report drift')
        for name, rows in traces.items():
            require((reference / (name + '.jsonl')).read_bytes() ==
                    ''.join(canonical(r) + '\n' for r in rows).encode(), 'extension trace drift in ' + name)
        return int(any(v['comparison']['new_pairs'] for v in report['tasks'].values()))
    return 0


def register(commands):
    cmd = commands.add_parser('extension', help='verify two exploratory MiniWoB++ tasks and exclusions')
    cmd.add_argument('folder', type=Path, nargs='?', default=Path('evidence/v2/extension'))
    cmd.add_argument('--out', type=Path, help='new directory for the four representations and summary')
    cmd.add_argument('--json', action='store_true', help='print full report and exclusions')
    cmd.add_argument('--check', action='store_true', help='check saved report, trace bytes and regressions')
    cmd.set_defaults(run=run)

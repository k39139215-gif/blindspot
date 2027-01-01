"""Import the fixed exploratory MiniWoB++ click-color capture. No downloads or browser calls."""
import hashlib
import json
from pathlib import Path

from .compare import compare
from .core import canonical

REVISION = '9817e4c9618092f2db8962e13690ed718d3f4db8'
CAPTURE = '59de3c3e56b1e238520d41294de8c125c1fc11322b63d2d7edadd6a0a63a8de0'
COLORS = set('red blue olive lime black white grey purple orange yellow cyan pink magenta'.split())


def parse(data):
    before, after = [], []
    lines = data.decode('ascii').splitlines()
    if len(lines) != 32:
        raise ValueError('expected all 32 click-color seeds')
    for seed, line in enumerate(lines):
        tokens = line.split()
        if len(tokens) != 10 or tokens[0] != str(seed):
            raise ValueError(f'invalid or missing seed {seed}')
        target, colors, rewards = tokens[1], tokens[2:6], tokens[6:]
        if len(set(colors)) != 4 or not set(colors) <= COLORS or target not in colors:
            raise ValueError(f'ambiguous or invalid colors for seed {seed}')
        # Verify all four terminal rewards independently from the captured DOM.
        if rewards != ['1' if color == target else '-1' for color in colors]:
            raise ValueError(f'reward disagrees with rendered colors at seed {seed}')
        actions = [{'id': str(j), 'operation': 'click', 'target': f'#area .color:nth-child({j})'}
                   for j in range(1, 5)]
        context = {'actions': actions, 'task': f'Click on the {target} colored box.',
                   'modalities': ['text'], 'history': [], 'tools': []}
        row = {'case': f'color-{seed}', 'family': 'MiniWoB++ click-color',
               'correct': str(1 + rewards.index('1'))}
        labels = [{'id': a['id'], 'label': ''} for a in actions]
        fields = [{**item, 'backgroundColor': color} for item, color in zip(labels, colors)]
        for records, observation in ((before, labels), (after, fields)):
            records.append({**row, 'input': {**context, 'observation': observation}})
    return before, after


def load(path):
    data = path.read_bytes().replace(b'\r\n', b'\n')
    before, after = parse(data)
    if hashlib.sha256(data).hexdigest() != CAPTURE:
        raise ValueError('unexpected capture digest for the pinned click-color slice')
    report = {'upstream': 'Farama-Foundation/miniwob-plusplus', 'revision': REVISION,
              'capture_sha256': CAPTURE, 'scope': 'exploratory click-color slice, analytical ceilings',
              'seeds': 32, 'excluded': 0, 'branches': 128, 'positive': 32, 'negative': 96,
              'comparison': compare(before, after)}
    return report, {'labels': before, 'colors': after}


def run(args):
    report, tables = load(args.capture)
    if args.out:
        args.out.mkdir(parents=True, exist_ok=False)
        for name, rows in tables.items():
            (args.out / (name + '.jsonl')).write_bytes(''.join(canonical(r) + '\n' for r in rows).encode())
        (args.out / 'report.json').write_bytes((json.dumps(report, indent=2) + '\n').encode())
    print(json.dumps(report, indent=2))
    return 0


def register(commands):
    cmd = commands.add_parser('external', help='check the MiniWoB++ click-color outcome recording')
    cmd.add_argument('capture', type=Path, nargs='?', default=Path('evidence/v2/external/branches.txt'))
    cmd.add_argument('--out', type=Path, help='fresh directory for both representations and report')
    cmd.set_defaults(run=run)


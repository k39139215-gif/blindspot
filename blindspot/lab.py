"""Create a standalone trace explorer. Only bundled fixture pages may be previewed."""
from hashlib import sha256
import json
from pathlib import Path

from . import extension, external
from .compare import compare
from .core import canonical, read_rows
from .evaluation import results
from .shrink import reductions
from .suite import evaluate


def _pack(name, before, after, titles, pairs=(), source=(), reduced=()):
    if max(len(before), len(after)) > 500:
        raise ValueError('explorer limit is 500 rows per trace. Use audit or compare for larger inputs')
    traces = ['\n'.join(map(canonical, table)) for table in (before, after)]
    if any(len(text) > 4_194_304 for text in traces):
        raise ValueError('canonical trace exceeds 4 MiB. Use audit or compare')
    stats = compare(before, after)
    refs = {k: str(stats[k]) for k in ('resolved_pairs', 'persistent_pairs', 'new_pairs')}
    for direction in ('before', 'after'):
        for key, value in stats[direction].items():
            refs[direction + '_' + key] = str(value)
    return {'name': name, 'before': traces[0], 'after': traces[1], 'titles': titles, 'expected': refs,
            'pairs': [{'name': x['id'], 'cases': x['cases'],
                       'control': x.get('control', x['family'] == 'Controls')} for x in pairs],
            'pages': {r['case']: r['input']['observation'] for r in source},
            'repros': {x['pair'] + '/' + x['mode']: x for x in reduced}}


def benchmarks():
    """Rebuild the external views from the exact recorded branches shipped with the wheel."""
    raw = json.loads(Path(__file__).with_name('mini.json').read_bytes())
    colors = raw['color'].encode('ascii')
    branch_bytes = json.dumps(raw['extension'], separators=(',', ':')).encode()
    if sha256(colors).hexdigest() != external.CAPTURE or sha256(branch_bytes).hexdigest() != extension.PASS:
        raise ValueError('bundled MiniWoB++ recordings differ from the verified passes')
    first, second = external.parse(colors)
    _, tables = extension.analyze(raw['extension'])
    controls = tables['click-test-2-before']
    pairs = [{'id': 'Control ' + str(i // 2 + 1), 'control': True, 'family': 'Controls',
              'cases': [r['case'] for r in controls[i:i + 2]]} for i in range(0, len(controls), 2)]
    return [_pack('MiniWoB++ / color', first, second, ['Labels', 'Colors']),
            _pack('MiniWoB++ / button', tables['click-button-before'], tables['click-button-after'],
                  ['IDs only', 'Button text']),
            _pack('MiniWoB++ / control', controls, tables['click-test-2-after'], ['Labels', 'Position'], pairs)]


def examples():
    dev, a = evaluate()
    held, b, _ = results()
    titles = ['Labels', 'Frozen fields']
    return [_pack('Development', a['labels'], a['restored'], titles, dev['pairs'], a['source'],
                  reductions('development')),
            _pack('Locked workflows', b['labels'], b['restored'], titles, held['pairs'], b['source'],
                  [*reductions('holdout'), *reductions('holdout', 'restored')]),
            *benchmarks()]


def render(before=None, after=None):
    if after and not before:
        raise ValueError('--after requires --before')
    datasets = examples()
    if before:
        rows = read_rows(before)
        other = read_rows(after) if after else rows
        datasets.insert(0, _pack('Local traces', rows, other,
                                 ['Before', 'After'] if after else ['Input', 'Same input']))
    payload = json.dumps(datasets, ensure_ascii=True, separators=(',', ':')).replace('<', r'\u003c')
    template = Path(__file__).with_name('lab.html').read_text(encoding='utf-8')
    return template.replace('@@DATA@@', payload)


def command(args):
    if args.out.suffix.lower() != '.html':
        raise ValueError('choose an .html output file')
    for path in (args.before, args.after):
        if path and (args.out.resolve() == path.resolve() or (args.out.exists() and args.out.samefile(path))):
            raise ValueError('the report cannot overwrite a trace')
        if path and path.stat().st_size > 4_194_304:
            raise ValueError('explorer limit is 4 MiB per file. Use audit or compare for larger inputs')
    html = render(args.before, args.after)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_bytes(html.encode())
    print(f'Open {args.out} locally. The file contains full traces. Review before sharing.')
    return 0


def register(commands):
    cmd = commands.add_parser('explore', help='create an offline trace explorer with import and pair export')
    cmd.add_argument('--before', type=Path, help='optional local JSONL to embed')
    cmd.add_argument('--after', type=Path, help='second JSONL with the same case IDs and action contract')
    cmd.add_argument('--out', type=Path, default=Path('blindspot-explorer.html'))
    cmd.set_defaults(run=command)


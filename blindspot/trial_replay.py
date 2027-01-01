"""Recompute seat-trial outcomes from raw completions without importing a model."""
from collections import Counter
import json
import math
from pathlib import Path
import random
import re
import statistics

from .core import canonical
from .models import _header


def require(ok, reason):
    if not ok:
        raise ValueError('trial replay: ' + reason)


def unique(pairs):
    require(len(dict(pairs)) == len(pairs), 'repeated object key')
    return dict(pairs)


def describe(values):
    return {'per_seed': values, 'mean': statistics.mean(values), 'sample_sd': statistics.stdev(values),
            'min': min(values), 'max': max(values)}


def classification(call):
    raw, finish, error = (call.get(k) for k in ('raw', 'finish_reason', 'error'))
    if isinstance(error, str) and re.fullmatch(r'inference:[A-Za-z_]\w*', error):
        require(raw is None and finish is None, 'inference error contains a completion')
        return None, error
    if not isinstance(raw, str):
        return None, 'malformed_completion'
    if finish == 'length':
        return None, 'truncated'
    if raw.strip() in ('1A', '1B'):
        return raw.strip(), None
    return None, 'invalid_action'


def verify(report):
    require(isinstance(report, dict), 'expected a JSON object')
    repeats = report.get('planned_repeats')
    require(type(repeats) is int and 2 <= repeats <= 100, 'invalid repeat count')
    plan = _header(repeats)
    for key in ('schema', 'split', 'task', 'backend', 'seeds', 'load', 'decode', 'prompts', 'order',
                'valid_actions', 'cost'):
        require(key in report and canonical(report[key]) == canonical(plan[key]), 'changed ' + key)
    result = {'status': report.get('status'), 'verification': 'offline consistency check only',
              'planned_calls': 3 * repeats, 'planned_decisions': 4 * repeats,
              'analytical_ceilings_per_seed': {'labels': [1, 2], 'restored': [2, 2]},
              'observed_calls': 0, 'measurements': None}
    if report.get('status') == 'NOT_RUN':
        require(report.get('calls') == [] and 'measurements' in report and report['measurements'] is None,
                'NOT_RUN must have zero calls and null measurements')
        return result
    model = report.get('model')
    require(isinstance(model, dict) and isinstance(model.get('filename'), str) and
            model['filename'].lower().endswith('.gguf') and re.fullmatch('[0-9a-fA-F]{64}', str(model.get('sha256')))
            and re.fullmatch(r'\d+\.\d+\.\d+(?:\+[A-Za-z0-9.]+)?', str(model.get('required_runtime')))
            and model['required_runtime'] == report.get('installed_version'), 'invalid model identity or runtime')
    calls = report.get('calls')
    require(isinstance(calls, list) and len(calls) == repeats * 3, 'missing or extra predictions')
    observed = iter(calls)
    outcomes = dict.fromkeys(('both_correct', 'only_labels', 'only_restored', 'neither'), 0)
    accuracy = {'labels': [], 'restored': []}
    errors = Counter()
    for seed in plan['seeds']:
        order = list(plan['prompts'])
        random.Random(9157 + seed).shuffle(order)
        hits = {}
        for prompt in order:
            call = next(observed)
            require(isinstance(call, dict) and type(call.get('seed')) is int and call['seed'] == seed
                    and call.get('prompt_sha256') == prompt['prompt_sha256'], 'wrong call order or prompt')
            require({'raw', 'id', 'error', 'finish_reason', 'usage', 'decisions', 'elapsed_s'} <= call.keys(),
                    'incomplete prediction')
            require(type(call['elapsed_s']) in (int, float) and 0 <= call['elapsed_s'] < math.inf,
                    'invalid call duration')
            action, error = classification(call)
            require((call['id'], call['error']) == (action, error), 'raw prediction disagrees with action')
            if error:
                errors[error] += 1
            decisions = []
            for entry in prompt['worlds']:
                ok = entry['gold'] == action
                hits[entry['case'], entry['view']] = ok
                decisions.append({**entry, 'hit': ok})
            require(canonical(call['decisions']) == canonical(decisions), 'changed answer or hit')
        for case in ('seats-a', 'seats-b'):
            pair = hits[case, 'labels'], hits[case, 'restored']
            outcomes[{(True, True): 'both_correct', (False, False): 'neither',
                      (True, False): 'only_labels', (False, True): 'only_restored'}[pair]] += 1
        for view, series in accuracy.items():
            series.append((int(hits['seats-a', view]) + int(hits['seats-b', view])) / 2)
    values = {'attempted_calls': len(calls), 'failed_calls': sum(errors.values()),
              'valid_calls': len(calls) - sum(errors.values()), 'paired_outcomes': outcomes,
              'decisions_per_view': 2 * repeats,
              'accuracy_including_failures': {k: describe(v) for k, v in accuracy.items()},
              'paired_delta': describe([y - x for x, y in zip(accuracy['labels'], accuracy['restored'])]),
              'uncertainty_scope': 'Descriptive spread over paired seeds on one development pair only.'}
    require(report.get('status') == ('COMPLETED_WITH_FAILURES' if errors else 'COMPLETED'), 'wrong status')
    require(canonical(report.get('measurements')) == canonical(values), 'summary disagrees with raw predictions')
    result.update(measurements=values, observed_calls=len(calls), failures=dict(errors), model=model)
    return result


def run(args):
    report = json.loads(args.report.read_bytes(), object_pairs_hook=unique)
    print(json.dumps(verify(report), allow_nan=False, indent=2))
    return 0


def register(commands):
    cmd = commands.add_parser('verify-trials', help='recompute paired statistics from a local trial JSON')
    cmd.add_argument('report', type=Path)
    cmd.set_defaults(run=run)

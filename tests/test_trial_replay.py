"""No test instrument results are included in release evidence."""
from copy import deepcopy
import json
from pathlib import Path
from unittest import TestCase

from blindspot.models import _header, _measure
from blindspot.trial_replay import verify


class TestTrialReplay(TestCase):
    def simulated(self, failures=False):
        class Instrument:
            def reset(self):
                pass

            def create_completion(self, prompt, seed, **_):
                if failures and seed == 137:
                    if 'disabled' not in prompt:
                        raise RuntimeError('test only')
                    if 'false,"id":"1A"' in prompt:
                        return {'choices': [{'text': None}]}
                    return {'choices': [{'text': '1B', 'finish_reason': 'length'}]}
                if failures and seed == 138:
                    return {'choices': [{'text': 'not a valid ID', 'finish_reason': 'stop'}]}
                answer = '1B' if 'true,"id":"1A"' in prompt else '1A'
                return {'choices': [{'text': answer, 'finish_reason': 'stop'}]}

        report = _header(5)
        report.update(installed_version='1.2.3', model={'filename': 'test.gguf', 'sha256': '0' * 64,
                                                       'required_runtime': '1.2.3'})
        _measure(report, Instrument())
        return report

    def test_real_plan_has_no_measurements(self):
        path = Path(__file__).resolve().parents[1] / 'evidence/v2/models'
        plan = json.loads((path / 'paired-plan.json').read_bytes())
        result = verify(plan)
        self.assertEqual(result, json.loads((path / 'replay.json').read_bytes()))
        self.assertIsNone(result['measurements'])
        self.assertEqual((result['observed_calls'], result['planned_calls'], result['planned_decisions']), (0, 15, 20))
        for key, value in [('measurements', {}), ('calls', [{}]), ('seeds', [137, 138])]:
            with self.assertRaises(ValueError):
                verify({**plan, key: value})

    def test_recompute_from_raw_values(self):
        result = verify(self.simulated())
        self.assertEqual(result['measurements']['paired_delta']['mean'], .5)
        self.assertEqual(result['observed_calls'], 15)
        self.assertEqual(result['measurements']['paired_outcomes']['only_restored'], 5)

    def test_recompute_exceptions_truncation_invalid_and_malformed(self):
        result = verify(self.simulated(True))
        self.assertEqual(result['failures'], {'malformed_completion': 1, 'invalid_action': 3,
                                              'inference:RuntimeError': 1, 'truncated': 1})
        self.assertEqual(result['measurements']['paired_outcomes']['neither'], 4)
        self.assertEqual(result['measurements']['failed_calls'], 6)

    def test_reject_reordered_missing_altered_or_mislabeled_calls(self):
        baseline = self.simulated()
        for damage in [lambda r: r['calls'].reverse(), lambda r: r['calls'].pop(),
                       lambda r: r['prompts'][1].update(prompt='wrong'),
                       lambda r: r['calls'][0].update(raw='wrong'),
                       lambda r: r['calls'][0]['decisions'][0].update(hit=1),
                       lambda r: r['model'].update(sha256='missing'),
                       lambda r: r['measurements'].update(failed_calls=1),
                       lambda r: r['load'].update(n_gpu_layers=-1),
                       lambda r: r['cost'].update(provider_calls=1)]:
            changed = deepcopy(baseline)
            damage(changed)
            with self.assertRaises(ValueError):
                verify(changed)

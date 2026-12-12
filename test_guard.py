"""Run with python -B -m unittest -v test_guard. Standard library only."""
from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from io import StringIO
from itertools import combinations
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import bootwave as bw
import guard

HERE = Path(__file__).resolve().parent / 'examples'
BEFORE, AFTER = HERE / 'before.json', HERE / 'after.json'


def service(config, name):
    return next(s for s in config['services'] if s['id'] == name)


def reachable(config, missing):
    """Independent boolean oracle for normally successful all-prerequisites workloads."""
    failed = set(missing)
    for _ in config['services']:
        failed.update(s['id'] for s in config['services'] if failed.intersection(s['requires']))
    return config['first_useful_application'] not in failed


class GuardTests(unittest.TestCase):
    def setUp(self):
        self.a = guard.read_config(BEFORE)
        self.b = guard.read_config(AFTER)

    def test_only_one_change_and_no_normal_delay(self):
        edit = deepcopy(self.a)
        service(edit, 'splash')['requires'].append('storage')
        self.assertEqual(edit, self.b)
        report = guard.compare(self.a, self.b)
        self.assertEqual(report['status'], 'REGRESSION')
        self.assertEqual(report['normal'], dict.fromkeys(
            ['before_s', 'after_s', 'before_total_s', 'after_total_s'], 1.14))
        self.assertEqual(report['regressions'], 3)
        self.assertEqual(report['minimal_causes'], [['storage']])
        self.assertEqual([r['missing'] for r in report['scenarios'] if r['outcome'] == 'regression'],
                         [['storage'], ['logger', 'storage'], ['serial', 'storage']])
        self.assertEqual(self.b, edit, 'the diagnostic must not mutate the candidate')

    def test_all_cases_use_emitted_files_on_both_sides(self):
        with patch.object(bw, 'replay_generated', wraps=bw.replay_generated) as replay:
            report = guard.compare(self.a, self.b)
        ids = sorted(s['id'] for s in self.a['services'])
        cases = [m for k in (0, 1, 2) for m in combinations(ids, k)]
        for config in (self.a, self.b):
            normalized = guard.validated(config)
            calls = [call.args for call in replay.call_args_list if call.args[0] == normalized]
            # The baseline and its one-edit recheck generate identical inputs.
            self.assertEqual(len(calls), len(cases) * (2 if config == self.a else 1))
            emitted = bw.generate(config)
            for i, (_, xml, fragment, helper, fault) in enumerate(calls):
                self.assertEqual(xml, emitted['bootwave.slm.xml'])
                self.assertEqual(fragment, emitted['bootwave.build'])
                self.assertEqual(helper, emitted['bootwave-ready.sh'])
                self.assertEqual(fault, {n: {'missing_path': True} for n in cases[i % len(cases)]})
        self.assertEqual(report['coverage'], dict(paths=ids, singles=5, pairs=10, total=15,
                                                  self=5, propagated=10))
        self.assertEqual([tuple(row['missing']) for row in report['scenarios']], cases[1:])
        for row in report['scenarios']:
            self.assertEqual(row['kind'] == 'self', 'splash' in row['missing'])
            self.assertEqual(row['before_s'] is not None, reachable(self.a, row['missing']))
            self.assertEqual(row['after_s'] is not None, reachable(self.b, row['missing']))

    def test_witness_matches_actual_xml_and_full_recheck(self):
        result = guard.compare(self.a, self.b)
        change, = result['changes']
        self.assertEqual((change['service'], change['requires'], change['side']), ('splash', 'storage', 'after'))
        lines = bw.slm_xml(self.b).splitlines()
        path = result['evidence'][0]['paths'][0]
        self.assertEqual(path['components'], ['bw_ready_storage', 'splash', 'bw_ready_splash'])
        for edge in path['edges']:
            self.assertEqual(lines[edge['line']-1].strip(), edge['text'])
        self.assertEqual(change['xml_line'], path['edges'][0]['line'])
        self.assertEqual(change['xml_text'], '<SLM:depend state="session">bw_ready_storage</SLM:depend>')
        self.assertEqual(change['recheck'], dict(target_restored=True, regressions=0, normal_s=1.14,
                                                 remaining=[], scenarios=15))

    def test_no_change_and_reverse_diff(self):
        self.assertEqual(guard.compare(self.a, self.a)['changes'], [])
        report = guard.compare(self.b, self.a)
        self.assertEqual(report['status'], 'PASS')
        self.assertEqual(report['changes'][0]['side'], 'before')
        self.assertEqual(report['changes'][0]['kind'], 'removed')
        self.assertEqual(sum(r['outcome'] == 'recovery' for r in report['scenarios']), 3)
        self.assertFalse(report['minimal_causes'])

    def test_indirect_path_and_other_loss_survives_one_edit(self):
        service(self.b, 'splash')['requires'] = ['screen', 'logger', 'serial']
        result = guard.compare(self.a, self.b)
        self.assertEqual(result['minimal_causes'], [['logger'], ['serial'], ['storage']])
        storage = next(e for e in result['evidence'] if e['missing'] == ['storage'])
        self.assertEqual(storage['paths'][0]['services'], ['storage', 'logger', 'splash'])
        retry, = [c['recheck'] for c in result['changes'] if c['recheck']]
        self.assertFalse(retry['target_restored'])
        self.assertGreater(retry['regressions'], 0)

    def test_latency_only_and_unrelated_edits_are_not_new_target_losses(self):
        for config in (self.a, self.b):
            service(config, 'storage')['ready_after_s'] = 1.2
        report = guard.compare(self.a, self.b)
        self.assertGreater(report['normal']['after_s'], report['normal']['before_s'])
        self.assertEqual(report['regressions'], 3)
        for config in (self.a, self.b):
            config['first_useful_application'] = 'logger'
            service(config, 'logger')['requires'].append('splash')
        report = guard.compare(self.a, self.b)
        self.assertGreater(report['normal']['after_s'], report['normal']['before_s'])
        self.assertEqual(report['regressions'], 0)
        self.a['first_useful_application'] = 'splash'
        self.b = deepcopy(self.a)
        service(self.b, 'logger')['requires'].append('screen')
        self.assertEqual(guard.compare(self.a, self.b)['regressions'], 0)
        # Same ancestor set, changed order. No dependency edge was added or removed.
        self.b = deepcopy(self.a)
        service(self.b, 'logger')['requires'].reverse()
        self.assertEqual(guard.compare(self.a, self.b)['changes'], [])

    def test_exit_gates_are_not_injected_as_paths(self):
        for config in (self.a, self.b):
            service(config, 'splash')['readiness'] = {'kind': 'exits', 'value': 0}
        result = guard.compare(self.a, self.b)
        self.assertEqual(result['coverage']['total'], 10)
        self.assertEqual(result['coverage']['self'], 0)
        self.assertIsNone(result['target_path'])
        self.assertEqual(result['evidence'][0]['paths'][0]['components'], ['bw_ready_storage', 'splash'])

    def test_invalid_inputs_and_failed_normal_runs_cannot_pass(self):
        for field, value in [('ready_after_s', 1.2), ('executable', '/other'), ('args', ['-x']),
                             ('requires', 'screen'), ('requires', ['splash']), ('requires', ['unknown'])]:
            bad = deepcopy(self.b)
            service(bad, 'splash')[field] = value
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                guard.compare(self.a, bad)
        self.b['first_useful_application'] = 'logger'
        with self.assertRaises(ValueError):
            guard.compare(self.a, self.b)
        service(self.a, 'splash')['timeout_s'] = .1
        with self.assertRaisesRegex(ValueError, 'full readiness'):
            guard.compare(self.a, self.a)
        with self.assertRaisesRegex(ValueError, 'Duplicate JSON key'):
            json.loads('{"x":1, "x":2}', object_pairs_hook=guard.unique_keys)

    def test_repaired_windows_bom_file_generates_identical_artifacts(self):
        repaired = deepcopy(self.b)
        service(repaired, 'splash')['requires'] = ['screen']
        with TemporaryDirectory() as d, redirect_stdout(StringIO()):
            fixed, out = Path(d) / 'fixed.json', Path(d) / 'fixed_output'
            fixed.write_text(json.dumps(repaired), encoding='utf-8-sig')
            self.assertTrue(fixed.read_bytes().startswith(b'\xef\xbb\xbf'))
            self.assertEqual(guard.main([str(BEFORE), str(fixed)]), 0)
            with patch('sys.argv', ['bootwave.py', str(fixed), '--output', str(out)]):
                self.assertEqual(bw.main(), 0)
            with patch('sys.argv', ['bootwave.py', str(BEFORE), '--check', str(out)]):
                self.assertEqual(bw.main(), 0)

    def test_cli_exit_codes_json_and_collision_guard(self):
        original = BEFORE.read_bytes()
        with redirect_stdout(StringIO()), redirect_stderr(StringIO()):
            with patch.object(Path, 'write_text') as write:
                self.assertEqual(guard.main([str(BEFORE), str(AFTER), '--report', 'report.json']), 1)
                self.assertEqual(json.loads(write.call_args.args[0])['regressions'], 3)
            self.assertEqual(guard.main([str(AFTER), str(BEFORE)]), 0)
            self.assertEqual(guard.main([str(BEFORE), str(HERE/'missing.json')]), 2)
            with patch.object(Path, 'write_text') as write:
                self.assertEqual(guard.main([str(BEFORE), str(AFTER), '--report', str(BEFORE)]), 2)
                self.assertEqual(guard.main([str(BEFORE), str(AFTER), '--report', 'one', '--html', 'one']), 2)
                write.assert_not_called()
        self.assertEqual(BEFORE.read_bytes(), original)


if __name__ == '__main__':
    unittest.main()

"""Cross-check impact counts against emitted-file replay. Run python -B -m unittest -v test_impact."""
from copy import deepcopy
from itertools import combinations
from pathlib import Path
import unittest

import guard
import impact
import sweep


EXAMPLES = Path(__file__).resolve().parent / 'examples'


def service(config, name):
    return next(s for s in config['services'] if s['id'] == name)


def replay_all(config):
    """Observe readiness directly, without using the dependency closure or counting formula."""
    build = guard.Build(guard.validated(config))
    gates = sorted(n for n, s in build.services.items() if s['readiness']['kind'] == 'path')
    observations = {}
    for count in range(len(gates) + 1):
        for missing in combinations(gates, count):
            readiness = build.run(missing)['service_ready_s']
            observations[missing] = {n for n, time in readiness.items() if time is not None}
    return observations


class ImpactTests(unittest.TestCase):
    def setUp(self):
        self.before = guard.read_config(EXAMPLES / 'before.json')
        self.after = guard.read_config(EXAMPLES / 'after.json')

    def check_observed(self, before, after, a, b):
        result = impact.analyze(before, after)
        self.assertEqual(a.keys(), b.keys())
        self.assertEqual(a[()], b[()])
        self.assertEqual(set(result['services']), a[()])
        self.assertEqual(result['subsets'], len(a))
        self.assertEqual(result['path_count'], sum(len(case) == 1 for case in a))
        for name, row in result['services'].items():
            with self.subTest(service=name):
                # A necessary path is one whose absence alone prevents readiness.
                left = sorted(k[0] for k in a if len(k) == 1 and name not in a[k])
                right = sorted(k[0] for k in b if len(k) == 1 and name not in b[k])
                self.assertEqual(row['before'], left)
                self.assertEqual(row['after'], right)
                self.assertEqual(row['added'], sorted(set(right) - set(left)))
                self.assertEqual(row['removed'], sorted(set(left) - set(right)))
                self.assertEqual(row['lost'], sum(name in a[k] and name not in b[k] for k in a))
                self.assertEqual(row['gained'], sum(name in b[k] and name not in a[k] for k in a))

    def test_example_and_recovery(self):
        saved = deepcopy((self.before, self.after))
        result = impact.analyze(self.before, self.after)
        self.assertEqual((result['path_count'], result['subsets']), (5, 32))
        splash = result['services']['splash']
        self.assertEqual(splash['before'], ['screen', 'splash'])
        self.assertEqual(splash['after'], ['screen', 'splash', 'storage'])
        self.assertEqual(splash['added'], ['storage'])
        self.assertEqual((splash['lost'], splash['gained']), (4, 0))
        for name, row in result['services'].items():
            if name != 'splash':
                self.assertEqual((row['lost'], row['gained']), (0, 0))
        restored = impact.analyze(self.after, self.before)['services']['splash']
        self.assertEqual((restored['lost'], restored['gained'], restored['added']), (0, 4, []))
        self.assertEqual(restored['removed'], ['storage'])
        self.assertEqual((self.before, self.after), saved)

    def test_every_service_on_52_edits_and_all_32_path_subsets(self):
        # Reuse the 32 observed outcomes for each configuration on both sides of edits.
        configs = {edges: sweep.config(self.before, edges) for edges in sweep.variants()}
        self.assertEqual(len(configs), 24)
        runs = {edges: replay_all(config) for edges, config in configs.items()}
        self.assertTrue(all(len(states) == 32 for states in runs.values()))
        comparisons = 0
        for old, baseline in configs.items():
            for edge in sweep.OPTIONAL:
                new = old | {edge}
                if new == old or new not in configs:
                    continue
                with self.subTest(existing=sorted(old), added=edge):
                    self.check_observed(baseline, configs[new], runs[old], runs[new])
                comparisons += 1
        self.assertEqual(comparisons, 52)

    def test_simultaneous_losses_and_recoveries(self):
        # Swap the prerequisite. A net count alone would hide both effects.
        service(self.after, 'splash')['requires'] = ['storage']
        self.check_observed(self.before, self.after, replay_all(self.before), replay_all(self.after))
        row = impact.analyze(self.before, self.after)['services']['splash']
        self.assertEqual((row['lost'], row['gained']), (4, 4))

    def test_exit_only_intermediate_is_not_a_missing_path(self):
        for config in (self.before, self.after):
            service(config, 'logger')['readiness'] = {'kind': 'exits', 'value': 0}
        service(self.after, 'splash')['requires'] = ['screen', 'logger']
        self.check_observed(self.before, self.after, replay_all(self.before), replay_all(self.after))
        result = impact.analyze(self.before, self.after)
        self.assertEqual(result['subsets'], 16)
        self.assertEqual(result['services']['splash']['added'], ['serial', 'storage'])

    def test_40_independent_paths_and_shared_ancestors(self):
        # The 40 distinct BSP gates give 2**40 subsets. Only four gates affect this edit.
        config = deepcopy(self.before)
        template = service(config, 'serial')
        drivers = [dict(template, id=f'p{i:02}', executable=f'/bin/d{i:02}',
                        readiness={'kind': 'path', 'value': f'/dev/p{i:02}'}) for i in range(40)]
        job = dict(service(config, 'logger'), readiness={'kind': 'exits', 'value': 0})
        tasks = [
            dict(job, id='left', executable='/bin/left', requires=['p00', 'p01']),
            dict(job, id='right', executable='/bin/right', requires=['p01', 'p02']),
            dict(job, id='display', executable='/bin/show', requires=['left', 'right']),
        ]
        config.update(services=drivers + tasks, first_useful_application='display')
        candidate = deepcopy(config)
        service(candidate, 'right')['requires'].append('p03')
        result = impact.analyze(config, candidate)
        self.assertEqual((result['path_count'], result['subsets']), (40, 1 << 40))
        self.assertEqual(len(result['services']), 43)
        display = result['services']['display']
        self.assertEqual(display['before'], ['p00', 'p01', 'p02'])
        self.assertEqual(display['after'], ['p00', 'p01', 'p02', 'p03'])
        self.assertEqual(display['added'], ['p03'])
        # p00, p01 and p02 present, p03 missing. The other 36 paths are free.
        self.assertEqual((display['lost'], display['gained']), (1 << 36, 0))
        self.assertEqual(result['services']['right']['lost'], 1 << 37)
        self.assertEqual(result['services']['left']['lost'], 0)

    def test_workload_mismatch_is_an_error(self):
        for key, value in [('ready_after_s', .9), ('timeout_s', 6), ('executable', '/bin/other'),
                           ('readiness', {'kind': 'path', 'value': '/dev/other'})]:
            candidate = deepcopy(self.after)
            service(candidate, 'splash')[key] = value
            with self.subTest(field=key), self.assertRaises(ValueError):
                impact.analyze(self.before, candidate)
        self.after['first_useful_application'] = 'logger'
        with self.assertRaises(ValueError):
            impact.analyze(self.before, self.after)

    def test_ignored_annotations_and_unchanged_config(self):
        candidate = dict(self.before, scenario='Review copy', manual_actions=['launch:screen'])
        result = impact.analyze(self.before, candidate)
        for row in result['services'].values():
            self.assertEqual((row['lost'], row['gained'], row['added']), (0, 0, []))

    def test_normal_failure_invalidates_structural_count(self):
        # The reachability formula only applies if the normal timing gates all pass.
        for config in (self.before, self.after):
            service(config, 'splash')['timeout_s'] = .1
        with self.assertRaises(ValueError):
            impact.analyze(self.before, self.after)


if __name__ == '__main__':
    unittest.main()

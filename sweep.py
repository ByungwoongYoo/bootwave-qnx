"""Exhaust the valid single-edge additions in a bounded five-service design space."""
from collections import Counter
from copy import deepcopy
from itertools import combinations, product
import json
import math
from pathlib import Path
import guard

# These mandatory edges preserve the example's intended workload.
REQUIRED = {'splash': ['screen'], 'logger': ['serial', 'storage']}
OPTIONAL = (('splash', 'serial'), ('splash', 'storage'), ('logger', 'screen'),
            ('splash', 'logger'), ('logger', 'splash'))


def variants():
    for mask in product((False, True), repeat=len(OPTIONAL)):
        if mask[-1] and mask[-2]:  # mutual dependencies would be cyclic
            continue
        yield frozenset(edge for bit, edge in zip(mask, OPTIONAL) if bit)


def config(base, edges):
    result = deepcopy(base)
    for service in result['services']:
        name = service['id']
        if name in REQUIRED:
            service['requires'] = REQUIRED[name] + sorted(y for x, y in edges if x == name)
    return result


def needs(edges):
    # Structural oracle, independent of BootWave's event queue and XML reader.
    # The workload has only two apps. Splash can reach drivers directly or via logger.
    deps = set(REQUIRED['splash']) | {'splash'}
    deps.update(y for x, y in edges if x == 'splash')
    if 'logger' in deps:
        deps.update(REQUIRED['logger'])
        deps.update(y for x, y in edges if x == 'logger')
    return deps


def measure(base):
    designs = set(variants())
    ids = sorted(s['id'] for s in base['services'])
    faults = {tuple(v) for k in (1, 2) for v in combinations(ids, k)}
    counts = Counter()
    records = []
    for old in sorted(designs, key=lambda x: sorted(x)):
        for edge in OPTIONAL:
            new = old | {edge}
            if new == old or new not in designs:
                continue
            comparison = guard.compare(config(base, old), config(base, new))
            result = comparison['scenarios']
            if len(result) != len(faults) or {tuple(sorted(row['missing'])) for row in result} != faults:
                raise AssertionError('Fault coverage mismatch')
            before, after = needs(old), needs(new)
            lost = 0
            for row in result:
                fault = set(row['missing'])
                a = before.isdisjoint(fault)
                b = after.isdisjoint(fault)
                lost += int(a and not b)
                if (a, b, a and not b) != (row['before_s'] is not None, row['after_s'] is not None,
                                          row['outcome'] == 'regression'):
                    raise AssertionError((old, edge, row))
            causes = {tuple(c) for c in comparison['minimal_causes']}
            if causes != {(item,) for item in after - before}:
                raise AssertionError((old, edge, causes))
            if (comparison['status'] == 'REGRESSION') != bool(lost) or comparison['regressions'] != lost:
                raise AssertionError('Guard verdict mismatch')
            n = comparison['normal']
            tie = all(math.isclose(n['before' + key], n['after' + key], rel_tol=0, abs_tol=1e-9)
                      for key in ['_s', '_total_s'])
            counts['edits'] += 1
            counts['regressions'] += int(lost > 0)
            counts['both_times_unchanged'] += int(tie)
            counts['regressions_with_both_times_unchanged'] += int(tie and lost > 0)
            records.append({'existing': sorted(old), 'added': edge, 'new_failures': lost, 'same_times': tie})
    if len(designs) != 24 or counts['edits'] != 52:
        raise AssertionError('Unexpected design space')
    return {'scope': 'Synthetic five-service dependency changes. No frequency or hardware estimates.',
            'configurations': len(designs), 'fault_comparisons': len(records) * len(faults),
            **counts, 'oracle_disagreements': 0, 'cases': records}


if __name__ == '__main__':
    base = json.loads(Path(__file__).with_name('examples').joinpath('before.json').read_text(encoding='utf-8'))
    print(json.dumps(measure(base), indent=2))

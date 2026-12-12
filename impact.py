"""Count loss and recovery for every service in the hard-dependency path-loss model."""
import argparse
import json
from pathlib import Path
import sys

import bootwave as bw
import guard


def required_paths(build):
    """Collect mandatory path gates from the emitted SLM graph, including helpers."""
    path_ids = {bw.ready_id(s): name for name, s in build.services.items()
                if s['readiness']['kind'] == 'path'}
    parents = {}
    for src, dest in build.edges:
        parents.setdefault(dest, set()).add(src)
    result = {}
    for name, service in build.services.items():
        seen = set()
        stack = [bw.ready_id(service)]
        while stack:
            node = stack.pop()
            if node not in seen:
                seen.add(node)
                stack.extend(parents.get(node, ()))
        result[name] = {path_ids[node] for node in seen if node in path_ids}
    return result


def analyze(before_config, after_config):
    """Count all subsets symbolically, including an empty set for normal startup.

    With all dependencies mandatory, a service succeeds iff no missing path is
    in its prerequisite closure. Timeouts and commands must pass on normal boot.
    The replay has no contention, alternatives or retries. A missing prerequisite
    never shortens the launch path of another component in this model.
    """
    left, right = guard.validated(before_config), guard.validated(after_config)
    if guard.workload(left) != guard.workload(right):
        raise ValueError("Use the same workload and change only requires")
    old, new = guard.Build(left), guard.Build(right)
    p, q = required_paths(old), required_paths(new)
    n = sum(s['readiness']['kind'] == 'path' for s in new.services.values())
    services = {}
    for name in sorted(p):
        a, b = p[name], q[name]
        # Any of the paths outside a closure can be missing independently.
        both = 1 << (n - len(a | b))
        services[name] = dict(before=sorted(a), after=sorted(b),
                              added=sorted(b - a), removed=sorted(a - b),
                              lost=(1 << (n - len(a))) - both,
                              gained=(1 << (n - len(b))) - both)
    return dict(path_count=n, subsets=1 << n, services=services, target=new.target,
                scope='All subsets of permanently missing readiness paths, including none. '
                      'Counts in a hard-dependency model, not event probabilities.')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('before', type=Path)
    parser.add_argument('after', type=Path)
    parser.add_argument('--json', action='store_true')
    args = parser.parse_args(argv)
    try:
        result = analyze(guard.read_config(args.before), guard.read_config(args.after))
        if args.json:
            print(json.dumps(result, indent=2))
        else:
            print(f"{result['path_count']} readiness paths | {result['subsets']:,} subsets including normal")
            print('Structural counts, not probabilities or individual replays.')
            for name, row in result['services'].items():
                changes = ['+' + s for s in row['added']] + ['-' + s for s in row['removed']]
                print(f"{name:14} lost {row['lost']:>6,}   gained {row['gained']:>6,}   "
                      + (' '.join(changes) if changes else 'no change'))
        return int(any(s['lost'] for s in result['services'].values()))
    except (OSError, ValueError, TypeError, KeyError, AttributeError, OverflowError) as err:
        print('Cannot analyze:', err, file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())

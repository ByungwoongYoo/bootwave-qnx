"""Compare first-useful application availability across two BootWave dependency graphs.

Run: python -B guard.py examples/before.json examples/after.json --report report.json --html report.html
Exit 0 means no newly lost cases, 1 means regression, 2 means comparison or output error.
"""
import argparse
from collections import deque
from copy import deepcopy
import hashlib
from itertools import combinations
import json
from pathlib import Path
import re
import sys

import bootwave as bw


SCOPE = (
    "Host simulation of generated BSP and SLM files. Only dependencies may change. "
    "Each fault removes one or two declared readiness paths for the whole replay. "
    "The check flags newly lost target readiness, not slower starts, command failures, "
    "stale paths, or runtime behavior on QNX. Manual blocking orders are excluded."
)
XML = 'bootwave.slm.xml'


def unique_keys(pairs):
    data = {}
    for key, value in pairs:
        if key in data:
            raise ValueError(f'Duplicate JSON key: {key}')
        data[key] = value
    return data


def read_config(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'), object_pairs_hook=unique_keys)


def validated(raw):
    # Compare only the BSP/SLM workload. A manual wait order is a separate model.
    config = {k: v for k, v in raw.items() if k not in ('scenario', 'manual_actions')}
    if set(config) != {'qnx_version', 'parallel_startup_permitted', 'services',
                       'runtime', 'first_useful_application'}:
        raise ValueError('Unsupported or missing configuration fields')
    if not isinstance(config['services'], list):
        raise ValueError('Expected a service list')
    for service in config['services']:
        if not isinstance(service['requires'], list) or not all(
                isinstance(dep, str) for dep in service['requires']):
            raise ValueError('requires must be a list of service IDs')
        ready = service['readiness']
        if ready['kind'] == 'exits' and type(ready['value']) is not int:
            raise ValueError('An exit gate requires the integer 0')
    services = bw.validate(config)
    if not any(s['readiness']['kind'] == 'path' for s in services.values()):
        raise ValueError('At least one path gate is needed for fault injection')
    return config


def workload(config):
    services = [{k: v for k, v in s.items() if k != 'requires'} for s in config['services']]
    return {**config, 'services': services}


def xml_edges(xml):
    """Index the emitter's dependency lines and cross-check against the replay parser."""
    edges = {}
    for line, raw in enumerate(xml.splitlines(), 1):
        text = raw.strip()
        component = re.fullmatch(r'<SLM:component name="([^"]+)">', text)
        if component:
            name = component[1]
        dependency = re.fullmatch(r'<SLM:depend state="session">([^<]+)</SLM:depend>', text)
        if dependency:
            source = dependency[1]
            edges[source, name] = {'from': source, 'to': name, 'line': line, 'text': text}
    expected = {(d, n) for n, c in bw.parse_slm(xml).items() for d in c['dependencies']}
    if set(edges) != expected:
        raise ValueError('Could not reconcile dependency lines with parsed SLM graph')
    return edges


class Build:
    def __init__(self, config):
        self.config = config
        self.services = bw.validate(config)
        self.target = config['first_useful_application']
        self.xml = bw.slm_xml(config)
        self.fragment = bw.buildfile_fragment(config)
        self.helper = bw.ready_helper(config)
        self.edges = xml_edges(self.xml)
        self.normal = self.run(())
        if self.normal['total_ready_s'] is None:
            raise ValueError('Both configurations must reach full readiness without injected faults')

    def run(self, missing):
        faults = {name: {'missing_path': True} for name in missing}
        return bw.replay_generated(self.config, self.xml, self.fragment, self.helper, faults)

    def hashes(self):
        return {k: hashlib.sha256(content.encode('utf-8')).hexdigest() for k, content in
                [(XML, self.xml), ('bootwave.build', self.fragment), ('bootwave-ready.sh', self.helper)]}

    def witness(self, source):
        """One shortest path in the *emitted* dependency graph, including readiness helpers."""
        start = bw.ready_id(self.services[source])
        end = bw.ready_id(self.services[self.target])
        children = {}
        for parent, child in self.edges:
            children.setdefault(parent, []).append(child)
        queue = deque([[start]])
        visited = {start}
        while queue:
            chain = queue.popleft()
            here = chain[-1]
            if here == end:
                services = []
                for component in chain:
                    name = component.removeprefix('bw_ready_')
                    if not services or services[-1] != name:
                        services.append(name)
                return {'source': source, 'services': services, 'components': chain,
                        'edges': [self.edges[a, b] for a, b in zip(chain, chain[1:])]}
            for child in children.get(here, []):
                if child not in visited:
                    queue.append(chain + [child])
                    visited.add(child)
        return None


def differences(before, after):
    result = []
    for kind, side, build, other in (('added', 'after', after, before),
                                      ('removed', 'before', before, after)):
        for source, dest in sorted(build.edges.keys() - other.edges.keys()):
            edge = build.edges[source, dest]
            result.append({'kind': kind, 'side': side, 'service': dest,
                           'requires': source.removeprefix('bw_ready_'), 'xml_file': XML,
                           'xml_line': edge['line'], 'xml_text': edge['text'], 'recheck': None})
    return result


def recheck(changes, evidence, after, rows):
    # Review one candidate edit on the most witness paths. Never rewrite user files.
    lines = [edge['line'] for item in evidence for path in item['paths']
             for edge in path['edges']]
    candidates = [c for c in changes if c['kind'] == 'added' and c['xml_line'] in lines]
    if not candidates:
        return
    selected = max(candidates, key=lambda c: (lines.count(c['xml_line']), c['service'] == after.target))
    trial = deepcopy(after.config)
    service = next(s for s in trial['services'] if s['id'] == selected['service'])
    service['requires'].remove(selected['requires'])
    build = Build(trial)
    still_lost = []
    for row in rows:
        ready = build.run(row['missing'])['first_useful_ready_s']
        if ready is None and row['before_s'] is not None:
            still_lost.append(row['missing'])
    selected['recheck'] = {'target_restored': not still_lost, 'regressions': len(still_lost),
                           'normal_s': seconds(build.normal['first_useful_ready_s']),
                           'remaining': still_lost, 'scenarios': len(rows)}


def seconds(t):
    return float(format(t, '.15g')) if t is not None else None


def compare(before_config, after_config):
    left, right = validated(before_config), validated(after_config)
    if workload(left) != workload(right):
        raise ValueError('Keep the same target, ordered services, paths, timing and runtime. Only requires may change.')
    before, after = Build(left), Build(right)
    target = after.target
    paths = {n: s['readiness']['value'] for n, s in sorted(after.services.items())
             if s['readiness']['kind'] == 'path'}
    rows, minimal, evidence = [], [], []
    outcomes = {(True, False): 'regression', (False, True): 'recovery',
                (True, True): 'both_ready', (False, False): 'both_unavailable'}
    for size in (1, 2):
        for missing in combinations(paths, size):
            a = before.run(missing)['first_useful_ready_s']
            b = after.run(missing)['first_useful_ready_s']
            outcome = outcomes[a is not None, b is not None]
            smallest = outcome == 'regression' and not any(set(prev) < set(missing) for prev in minimal)
            rows.append({'missing': list(missing), 'kind': 'self' if target in missing else 'propagated',
                         'before_s': seconds(a), 'after_s': seconds(b),
                         'outcome': outcome, 'minimal': smallest})
            if smallest:
                minimal.append(list(missing))
                witnesses = [p for n in missing if (p := after.witness(n)) is not None]
                if not witnesses:
                    raise ValueError('The emitted graph does not explain the target loss')
                evidence.append({'missing': list(missing), 'paths': witnesses})
    changes = differences(before, after)
    recheck(changes, evidence, after, rows)
    losses = sum(r['outcome'] == 'regression' for r in rows)
    own = sum(r['kind'] == 'self' for r in rows)
    normal = {k: seconds(v) for k, v in {
        'before_s': before.normal['first_useful_ready_s'], 'after_s': after.normal['first_useful_ready_s'],
        'before_total_s': before.normal['total_ready_s'], 'after_total_s': after.normal['total_ready_s']
    }.items()}
    diagnosis = f'No new loss of {target} readiness in the tested cases.'
    if losses:
        diagnosis = (f'{target} loses readiness in {losses} previously working cases. '
                     'Review whether the added prerequisite is necessary on this board. '
                     'The recheck changes only an in-memory copy.')
    return {'schema_version': 1, 'status': 'REGRESSION' if losses else 'PASS', 'target': target,
            'normal': normal, 'paths': paths, 'target_path': paths.get(target),
            'coverage': {'paths': list(paths), 'singles': len(paths), 'pairs': len(rows)-len(paths),
                         'total': len(rows), 'self': own, 'propagated': len(rows)-own},
            'regressions': losses, 'minimal_causes': minimal, 'scenarios': rows, 'changes': changes,
            'evidence': evidence, 'scope': SCOPE, 'diagnosis': diagnosis,
            'artifact_sha256': {'before': before.hashes(), 'after': after.hashes()}}


def summary(report):
    c, normal = report['coverage'], report['normal']
    print(f"{report['status']}  {report['target']}  |  host replay")
    print(f"Normal            {normal['before_s']:.2f} s -> {normal['after_s']:.2f} s")
    print(f"Missing paths     {c['singles']} singles + {c['pairs']} pairs")
    print(f"Target failures   {report['regressions']} new / {c['total']} cases")
    for evidence in report['evidence']:
        causes = ' + '.join(f"{n}  {report['paths'][n]}" for n in evidence['missing'])
        print('Minimal cause     ' + causes)
        for path in evidence['paths']:
            print('Propagation       ' + ' -> '.join(path['services']))
    for change in report['changes']:
        check = change['recheck']
        if check is not None:
            print(f"{XML}:{change['xml_line']}  {change['xml_text']}")
            print(f"Review only       without this edit: {check['regressions']} new failures")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('before', type=Path)
    parser.add_argument('after', type=Path)
    parser.add_argument('--report', type=Path, help='save a JSON comparison')
    parser.add_argument('--html', type=Path, help='save a standalone HTML comparison')
    args = parser.parse_args(argv)
    try:
        inputs = [args.before, args.after]
        for path in (args.report, args.html):
            if path is not None:
                if any(path.resolve() == p.resolve() or
                       (path.exists() and p.exists() and path.samefile(p)) for p in inputs):
                    raise ValueError('Report paths must be distinct from inputs and each other')
                inputs.append(path)
        report = compare(read_config(args.before), read_config(args.after))
        if args.html:
            import report_view
            html = report_view.render(report)
        if args.report:
            args.report.write_text(json.dumps(report, indent=2, allow_nan=False)+'\n',
                                   encoding='utf-8', newline='\n')
        if args.html:
            args.html.write_text(html, encoding='utf-8', newline='\n')
        summary(report)
    except (OSError, ValueError, TypeError, KeyError, AttributeError, OverflowError, ImportError) as error:
        print('Cannot compare:', error, file=sys.stderr)
        return 2
    return int(report['status'] == 'REGRESSION')


if __name__ == '__main__':
    sys.exit(main())

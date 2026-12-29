#!/usr/bin/env python3
"""Independently reconstruct the finite resource may-effect closure from a semantic report.

This checks agreement with published typed operations and call edges, not raw-source soundness.
"""
import argparse
import json
from collections import defaultdict
from pathlib import Path


def replay(report):
    graph = report['operation_cfg']
    assert graph['resource_effect_version'] == 1
    routines = {r['id'] for r in report['routines']}
    direct = defaultdict(set)
    for e in report['expressions']:
        if 'resource_operation' in e:
            op = e['resource_operation']
            assert e['routine'] in routines
            direct[e['routine']].add((op['nominal_type'], op['kind']))
    # Compute reachability independently by DFS from every canonical routine,
    # not by copying the compiler's propagation fixed point.
    calls = defaultdict(set)
    for site in report['sites']:
        assert site['routine'] in routines
        for key in ('callee', 'worker'):
            target = site[key]
            if target >= 0:
                assert target in routines
                calls[site['routine']].add(target)
    custom = {x['nominal'] for x in report.get('resource_contracts', [])}
    expected = {}
    for r in routines:
        reachable, pending = set(), [r]
        while pending:
            v = pending.pop()
            if v in reachable:
                continue
            reachable.add(v)
            pending.extend(calls[v] - reachable)
        for v in reachable:
            for nominal, operation in direct[v]:
                policy = ('buffer-free-if-live' if nominal == 'BufferResource' else
                          'custom-dispose-if-live' if nominal in custom else 'file-close-if-live')
                expected[r, nominal, operation] = ((nominal, operation) in direct[r], policy)
    actual = {}
    for fact in graph['resource_effects']:
        key = fact['routine'], fact['nominal_type'], fact['operation']
        assert key not in actual, ('duplicate', key)
        assert type(fact['direct']) is bool
        actual[key] = fact['direct'], fact['cleanup_policy']
    assert actual == expected, (set(expected.items()) - set(actual.items()), set(actual.items()) - set(expected.items()))
    return {'routines': len(routines), 'direct_facts': sum(x[0] for x in actual.values()),
            'transitive_only_facts': sum(not x[0] for x in actual.values()), 'facts': len(actual),
            'call_edges': sum(map(len, calls.values()))}


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('report', type=Path)
    a = p.parse_args()
    print(json.dumps(replay(json.loads(a.report.read_text())), indent=2))

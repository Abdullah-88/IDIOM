"""E6 research checker for explicit, typed ownership CFGs (not native admission).

Paths use canonical declaration IDs plus field IDs; the producer must resolve
lexical bindings and prove field inventory completeness. Exact joins reject
rather than guess about path-dependent availability and loans.
"""
from dataclasses import dataclass
from collections import deque


def require(ok, message):
    if not ok:
        raise ValueError(message)


def path(value):
    require(isinstance(value, (tuple, list)) and value and
            all(isinstance(x, str) and x for x in value), 'invalid canonical path')
    return tuple(value)


def overlaps(a, b):
    return a[:min(len(a), len(b))] == b[:min(len(a), len(b))]


@dataclass(frozen=True, order=True)
class Loan:
    name: str
    target: tuple
    mode: str
    parent: str = ''


@dataclass(frozen=True)
class State:
    live: frozenset
    loans: tuple = ()


def validate(program):
    require(set(program) == {'leaves', 'initial', 'entry', 'blocks'}, 'unsupported graph schema')
    raw = program['leaves']
    require(isinstance(raw, list) and 0 < len(raw) <= 128, 'leaf budget')
    leaves = frozenset(map(path, raw))
    require(len(leaves) == len(raw) and not any(a != b and overlaps(a, b) for a in leaves for b in leaves), 'overlapping leaf inventory')
    def fields(p):
        p = path(p)
        result = frozenset(x for x in leaves if x[:len(p)] == p)
        require(result, 'unknown path: ' + repr(p))
        return result
    initial = frozenset(map(path, program['initial']))
    require(initial <= leaves, 'invalid initial leaves')
    blocks = program['blocks']
    require(isinstance(blocks, dict) and 0 < len(blocks) <= 4096 and program['entry'] in blocks, 'block budget or entry')
    exits = {'$return': 'normal', '$raise': 'exception'}
    arities = {'read': 2, 'write': 2, 'move': 2, 'init': 2, 'borrow': 5, 'end': 2, 'loan_read': 3, 'loan_write': 3}
    for name, block in blocks.items():
        require(isinstance(name, str) and name not in exits and set(block) == {'ops','edges'}, 'invalid block')
        require(isinstance(block['ops'], list) and len(block['ops']) <= 256 and isinstance(block['edges'], list) and 0 < len(block['edges']) <= 256, 'invalid block budget')
        for op in block['ops']:
            require(isinstance(op, list) and op and isinstance(op[0], str) and arities.get(op[0]) == len(op), 'unsupported operation')
            k = op[0]
            if k in ('read','write','move','init'): fields(op[1])
            elif k == 'borrow':
                require(isinstance(op[1], str) and op[1] and op[2] in ('shared','exclusive') and isinstance(op[4], str), 'invalid borrow'); fields(op[3])
            elif k == 'end': require(isinstance(op[1], str) and op[1], 'invalid loan ID')
            else:
                require(isinstance(op[1], str) and op[1], 'invalid loan ID'); fields(op[2])
        for edge in block['edges']:
            require(set(edge) == {'to','kind'} and edge['kind'] in ('normal','exception','loop') and (edge['to'] in blocks or exits.get(edge['to']) == edge['kind']), 'unsupported edge')
    states = {program['entry']: State(initial)}; todo = deque(states); exit_count = 0
    while todo:
        name = todo.popleft(); state = states[name]; live = set(state.live); loans = {x.name:x for x in state.loans}
        def ancestry(n):
            result = set()
            while n:
                require(n in loans and n not in result, 'unknown or cyclic loan')
                result.add(n); n = loans[n].parent
            return result
        def access(p, write, through=''):
            p = path(p); f = fields(p); allowed = ancestry(through)
            if through:
                l = loans[through]
                require(p[:len(l.target)] == l.target and (not write or l.mode == 'exclusive'), 'loan authority violation')
            for l in loans.values():
                if l.name not in allowed and overlaps(l.target,p):
                    # Descendant overlapping loans freeze the corresponding parent region.
                    require(not (through and through in ancestry(l.name)) and not write and l.mode == 'shared', 'loan conflict: '+l.name)
            return f
        for op in blocks[name]['ops']:
            k = op[0]
            if k in ('read','write','move','init'):
                f = access(op[1], k != 'read')
                if k == 'init': require(not (f & live), 'initialize live path'); live.update(f)
                else:
                    require(f <= live, 'unavailable path')
                    if k == 'move': live.difference_update(f)
            elif k == 'borrow':
                _, ident, mode, p, parent = op; p = path(p)
                require(ident not in loans, 'duplicate live loan')
                require(len(loans) < 128, 'loan budget')
                f = access(p, mode == 'exclusive', parent)
                require(f <= live, 'borrow of unavailable path')
                loans[ident] = Loan(ident,p,mode,parent)
            elif k == 'end':
                ident = op[1]; require(ident in loans and not any(l.parent == ident for l in loans.values()), 'end of absent or reborrowed loan'); del loans[ident]
            else:
                require(access(op[2], k == 'loan_write', op[1]) <= live, 'unavailable loan path')
        out = State(frozenset(live), tuple(sorted(loans.values())))
        for edge in blocks[name]['edges']:
            target = edge['to']
            if target in exits:
                require(not loans, 'escaping loan'); exit_count += 1
            elif target in states: require(states[target] == out, 'inconsistent ownership join: '+target)
            else: states[target] = out; todo.append(target)
    require(exit_count > 0, 'no reachable explicit exit')
    return {'reachable_blocks':len(states),'exit_edges':exit_count,'entry_states':states}

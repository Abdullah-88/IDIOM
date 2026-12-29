"""Reference nominal linear-resource CFG and verified edge cleanup C99 backend.

Not a native IDIOM frontend/backend. No arbitrary C expressions are admitted.
All callbacks return normally; failures and exceptions are explicit CFG edges.
The host callback contract is trusted, not verified by this checker.
"""
from collections import deque
from .e6_ownership import require

EXITS = {'$return': 'normal', '$raise': 'exception'}


def plan(ir):
    require(set(ir) == {'types','slots','entry','blocks'}, 'unsupported resource schema')
    types, slots, blocks = ir['types'], ir['slots'], ir['blocks']
    require(isinstance(types, list) and types and len(types) <= 128 and all(isinstance(x,str) and x for x in types) and len(set(types)) == len(types), 'invalid nominal types')
    require(isinstance(slots, dict) and 0 < len(slots) <= 128 and isinstance(blocks,dict) and 0 < len(blocks) <= 4096 and ir['entry'] in blocks, 'resource budget or entry')
    def scope(s):
        require(isinstance(s,list) and len(s) <= 64 and all(isinstance(x,str) and x for x in s), 'invalid scope'); return tuple(s)
    scopes = {}
    for n, s in slots.items():
        require(isinstance(n,str) and n and set(s) == {'type','scope'} and s['type'] in types, 'invalid resource slot'); scopes[n] = scope(s['scope'])
    bs = {}
    for n,b in blocks.items():
        require(isinstance(n,str) and n not in EXITS and set(b) == {'scope','ops','edges','acquire'}, 'invalid block'); bs[n] = scope(b['scope'])
        require(isinstance(b['ops'],list) and len(b['ops']) <= 256 and isinstance(b['edges'],list) and 0 < len(b['edges']) <= 256, 'invalid operation/edge budget')
        for op in b['ops']:
            require(isinstance(op,list) and op and op[0] in ('use','release','transfer') and len(op) == (3 if op[0]=='transfer' else 2) and all(x in slots for x in op[1:]), 'unsupported resource op')
        ac = b['acquire']; require(ac is None or ac in slots, 'unknown acquire slot')
        for e in b['edges']:
            require(set(e) == {'to','kind'} and e['kind'] in ('normal','exception','loop') and (e['to'] in blocks or EXITS.get(e['to']) == e['kind']), 'invalid edge')
        if ac is not None: require(len(b['edges']) == 2 and [e['kind'] for e in b['edges']] == ['normal','exception'], 'acquire requires success and failure edges')
    def within(child,parent): return child[:len(parent)] == parent
    states = {ir['entry']:()}; todo = deque(states); cleanup = {}; exits = 0
    while todo:
        n = todo.popleft(); stack = list(states[n]); b = blocks[n]
        require(all(within(bs[n],scopes[s]) for s in stack), 'resource outside lexical scope')
        for op in b['ops']:
            k,s = op[:2]; require(s in stack, 'unowned resource: '+s)
            if k == 'release':
                require(stack[-1] == s,'non-LIFO release'); stack.pop()
            elif k == 'transfer':
                t = op[2]; require(t not in stack and slots[s]['type'] == slots[t]['type'] and scopes[s] == scopes[t], 'invalid nominal transfer'); stack[stack.index(s)] = t
        ac = b['acquire']
        if ac is not None: require(ac not in stack and within(bs[n],scopes[ac]), 'invalid acquisition')
        for i,e in enumerate(b['edges']):
            out = list(stack)
            if ac is not None and i == 0: out.append(ac)
            target = e['to']; drops=[]
            # Exit all lexical scopes on return/raise, including root scope.
            while out and (target in EXITS or not within(bs[target],scopes[out[-1]])):
                drops.append(out.pop())
            require(target in EXITS or all(within(bs[target],scopes[s]) for s in out), 'non-LIFO scope escape')
            cleanup[n,i] = tuple(drops); result = tuple(out)
            if target in EXITS: exits += 1
            elif target in states: require(states[target] == result, 'inconsistent resource join: '+target)
            else: states[target] = result; todo.append(target)
    require(exits > 0, 'no reachable explicit exit')
    return {'entry_stacks':states,'edge_cleanup':cleanup,'exit_edges':exits}


def emit_c99(ir):
    """Emit fixed C99 ABI; external host implements callbacks.

    acquire(type, slot) returns 0 on failure, nonzero on success. transfer
    moves the host's slot value without copying/releasing it. choose must
    return a valid successor index. Contract violation aborts the process.
    """
    p = plan(ir); slots = {n:i for i,n in enumerate(ir['slots'])}; types = {n:i for i,n in enumerate(ir['types'])}; blocks = {n:i for i,n in enumerate(ir['blocks'])}
    def args(s): return f"{types[ir['slots'][s]['type']]}, {slots[s]}"
    lines = ['#include <stdlib.h>', 'extern int e6_acquire(int type, int slot);', 'extern void e6_release(int type, int slot);', 'extern void e6_use(int type, int slot);', 'extern void e6_transfer(int type, int source, int destination);', 'extern int e6_choose(int block, int count);', 'int e6_run(void) {', f'  int block = {blocks[ir["entry"]]};', '  for (;;) {', '    switch (block) {']
    for n,b in ir['blocks'].items():
        if n not in p['entry_stacks']: continue
        lines.append(f'    case {blocks[n]}: {{')
        for op in b['ops']:
            k,s=op[:2]
            if k == 'transfer': lines.append(f'      e6_transfer({args(s)}, {slots[op[2]]});')
            else: lines.append(f'      e6_{k}({args(s)});')
        if b['acquire'] is not None: lines.append(f'      int edge = e6_acquire({args(b["acquire"])}) ? 0 : 1;')
        elif len(b['edges']) == 1: lines.append('      int edge = 0;')
        else: lines.append(f'      int edge = e6_choose({blocks[n]}, {len(b["edges"])});')
        lines.append('      switch (edge) {')
        for i,e in enumerate(b['edges']):
            lines.append(f'      case {i}:')
            for s in p['edge_cleanup'][n,i]: lines.append(f'        e6_release({args(s)});')
            t=e['to']
            if t in EXITS: lines.append(f'        return {int(t == "$raise")};')
            else: lines.extend([f'        block = {blocks[t]};','        break;'])
        lines.extend(['      default: abort();','      }','      break;','    }'])
    lines.extend(['    default: abort();','    }','  }','}'])
    return '\n'.join(lines)+'\n'

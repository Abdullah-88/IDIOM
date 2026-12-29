"""Experimental explicit linear-resource CFG validator (not compiler lowering)."""
from __future__ import annotations
import collections

def validate(program):
    """Verify exact resource stack across reachable CFG edges; all exits empty.

    Operations acquire/release are assumed atomic and nonthrowing. An acquire
    that can fail must have a separate success block. Cleanup is explicit and
    must be LIFO; joins with inconsistent stacks are rejected.
    """
    blocks=program['blocks']; entry=program['entry']; resources=program['resources']
    if not isinstance(blocks,dict) or len(blocks)>4096 or entry not in blocks or not isinstance(resources,list) or len(resources)>128 or any(not isinstance(x,str) or not x for x in resources) or len(set(resources))!=len(resources):raise ValueError('invalid inventory')
    inventory=set(resources)
    for n,b in blocks.items():
        if not isinstance(n,str) or n in ('$return','$raise') or not isinstance(b['ops'],list) or len(b['ops'])>256 or not isinstance(b['edges'],list):raise ValueError('invalid block')
        for op in b['ops']:
            if not isinstance(op,list) or len(op)!=2 or op[0] not in ('acquire','release','use') or op[1] not in inventory:raise ValueError('invalid resource operation')
        if not b['edges']:raise ValueError('implicit exit')
        for e in b['edges']:
            if e['kind'] not in ('normal','exception') or e['to'] not in blocks and e['to'] not in ('$return','$raise'):raise ValueError('bad edge')
            if e['to']=='$return' and e['kind']!='normal' or e['to']=='$raise' and e['kind']!='exception':raise ValueError('exit kind mismatch')
    states={entry:()}; todo=collections.deque([entry]); exits=0
    while todo:
        n=todo.popleft();stack=list(states[n]);b=blocks[n]
        for action,r in b['ops']:
            if action=='acquire':
                if r in stack:raise ValueError('double acquisition: '+r)
                stack.append(r)
            elif action=='release':
                if not stack or stack[-1]!=r:raise ValueError('non-LIFO or unowned release: '+r)
                stack.pop()
            elif r not in stack:raise ValueError('use of unowned resource: '+r)
        for e in b['edges']:
            target=e['to'];out=tuple(stack)
            if target in ('$return','$raise'):
                if out:raise ValueError('resource leak on '+e['kind']+' exit')
                exits+=1;continue
            if target in states:
                if states[target]!=out:raise ValueError('inconsistent join: '+target)
            else:states[target]=out;todo.append(target)
    return {'reachable_blocks':len(states),'exit_edges':exits,'entry_stacks':{n:list(v) for n,v in states.items()}}

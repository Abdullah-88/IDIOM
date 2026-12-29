"""Independent analysis of a native semantic type inventory (not admission authority)."""
import argparse
import json


def scc(nodes, edges):
    """Iterative Kosaraju; deterministic vertex/component order."""
    graph = {v: [] for v in nodes}
    reverse = {v: [] for v in nodes}
    for a,b,*_ in edges:
        graph[a].append(b)
        reverse[b].append(a)
    seen=set(); order=[]
    for root in sorted(nodes):
        if root in seen: continue
        seen.add(root); stack=[(root, iter(sorted(graph[root])))]
        while stack:
            v, children = stack[-1]
            child=next(children, None)
            if child is None:
                order.append(v); stack.pop()
            elif child not in seen:
                seen.add(child); stack.append((child,iter(sorted(graph[child]))))
    seen.clear(); groups=[]
    for root in reversed(order):
        if root in seen: continue
        seen.add(root); stack=[root]; group=[]
        while stack:
            v=stack.pop(); group.append(v)
            for child in reverse[v]:
                if child not in seen: seen.add(child); stack.append(child)
        groups.append(sorted(group))
    return sorted(groups)


def classify(nodes, edges):
    # A list header contains a pointer; a depth-zero edge embeds a complete value.
    direct=[e for e in edges if e[2]==0]
    def cyclic(groups, subset):
        loops={a for a,b,*_ in subset if a==b}
        return [g for g in groups if len(g)>1 or g[0] in loops]
    groups=scc(nodes,edges)
    infinite=cyclic(scc(nodes,direct),direct)
    return dict(components=groups,recursive_components=cyclic(groups,edges),by_value_cycles=infinite,finite_layout=not infinite)


def report(data):
    if data.get('format')!='IDIOM-E6A-SEMANTIC-1': raise ValueError('unsupported semantic inventory')
    types=data['types']; nodes={t['name'] for t in types}
    if len(nodes)!=len(types): raise ValueError('duplicate nominal identity')
    edges=[]; unresolved=[]
    for t in types:
        for p in t['properties']:
            leaf=p['type']; depth=0
            while leaf.startswith('list of '): leaf=leaf[8:]; depth+=1
            if leaf in nodes: edges.append((t['name'],leaf,depth,p['name']))
            elif leaf not in ('integer','boolean','string'): unresolved.append((t['name'],p['name'],p['type']))
    result=classify(nodes,edges)
    result.update(edges=sorted(edges),unresolved=unresolved,inventory_complete=not unresolved)
    if unresolved: result['finite_layout']=None
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('semantic_json'); p.add_argument('output'); a=p.parse_args()
    from pathlib import Path
    result=report(json.loads(Path(a.semantic_json).read_text())); Path(a.output).write_text(json.dumps(result,indent=2)+'\n')

if __name__=='__main__': main()

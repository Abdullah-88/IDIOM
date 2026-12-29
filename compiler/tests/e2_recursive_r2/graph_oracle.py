"""Exhaustive 3-vertex graph cross-check of the independent classifier."""
from itertools import product
from idiom.e2_layout_graph import classify,report
N=['A','B','C']; pairs=list(product(N,repeat=2))
def closure(edges):
    r=set((a,b) for a,b,*_ in edges)
    for k in N:
        for i in N:
            for j in N:
                if (i,k) in r and (k,j) in r:r.add((i,j))
    groups=[]; seen=set()
    for a in N:
        if a in seen:continue
        group=[b for b in N if b==a or (a,b) in r and (b,a) in r]
        seen.update(group);groups.append(group)
    return sorted(groups), [g for g in groups if (g[0],g[0]) in r]
for states in product(range(3),repeat=9):
    edges=[(a,b,s-1,'field') for (a,b),s in zip(pairs,states) if s]
    got=classify(N,edges); all_groups,cyclic=closure(edges); _,bad=closure([e for e in edges if e[2]==0])
    assert got==dict(components=all_groups,recursive_components=cyclic,by_value_cycles=bad,finite_layout=not bad)
assert report({'format':'IDIOM-E6A-SEMANTIC-1','types':[{'name':'A','properties':[{'name':'p','type':'unknown'}]}]})['finite_layout'] is None
print('PASS 19683 exhaustive graphs and one incomplete inventory control')

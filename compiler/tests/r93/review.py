"""Recompute equal-weight estimates, leaving unverified rows unchanged."""
import csv,collections
updates={
'E2-15':(1,'Runtime argument-count child selection with empty-tree recovery. Restricted recursive shape.'),
'E3-10':(1,'Binary templates now admit descending stepped inner loops. Bounded witness bodies only.'),
'E6A-05':(2,'Worker operation, name collision and task scope decisions moved to IDIOM with parity on 190 inputs.'),
'E6C-06':(1,'Reversed ranges of nested record lists retain snapshot semantics. Packing limits remain.'),
'E6C-07':(3,'Modular arithmetic parser supports argument references, literals, grouping, precedence and alias checks.'),
'E6D-03':(1,'Project-side file record origin maps survive provider removal. Native binary lifetime metadata remains open.'),
'E7-06':(1,'Live file-tree loop binding visible at each acquisition row.'),
'E8-04':(1,'WebAssembly tree tests exercise 522 success and failure cases at each of two optimization levels with simulated imports.')}
with open('IDIOM_R92_REVIEW.csv') as f:
    rows=list(csv.DictReader(f))
summary=collections.defaultdict(list)
with open('IDIOM_R93_REVIEW.csv','w',newline='') as f:
    w=csv.writer(f)
    w.writerow(['id','milestone','requirement','r92_estimate','r93_estimate','change','status','basis'])
    for row in rows:
        i=row['id']
        before=float(row['r92_estimate'])
        delta,reason=updates.get(i,(0,'R92 retained. No additional score assigned.'))
        after=before+delta
        assert after<=100
        w.writerow([i,row['milestone'],row['requirement'],before,after,delta,row['status'],reason])
        summary[row['milestone']].append(after)
assert len(rows)==114 and set(updates)<={row['id'] for row in rows}
for key,values in summary.items():print(key,round(sum(values)/len(values),3))
print('total',sum(map(sum,summary.values()))/114,'changed',len(updates))

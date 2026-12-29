"""Equal-weight review, preserving prior estimates for unchanged requirements."""
import csv,collections
updates={
'E2-15':(1,'Boolean metadata joins integer fields and multiple files in recursive nodes.'),
'E3-10':(1,'Independent generic selector predicates now include is not, greater than and at most.'),
'E6A-05':(1,'Graph family and positive balance admission moved to IDIOM. Native validators remain.'),
'E6B-11':(1,'Multiple local action bodies can be called during disposal. Bounded and nonthrowing.'),
'E6C-06':(2,'Per-worker staging and list ownership markers allocated by message count. Managed record test transfers 260 fields.'),
'E6D-03':(2,'Two-origin conditional FileResource selector contract consumed independently across both toolchains.'),
'E7-06':(1,'Debugger exposes boolean and integer metadata on the same node.'),
'E7-08':(1,'Exact version checks on relative workspace dependencies.'),
'E5-09':(0.5,'First completed binary exchange selection and cancellation of competing exchanges.')}
with open('IDIOM_R97_REVIEW.csv') as f:
    rows=list(csv.DictReader(f))
summary=collections.defaultdict(list)
with open('IDIOM_R98_REVIEW.csv','w',newline='') as f:
    w=csv.writer(f)
    w.writerow(['id','milestone','requirement','r97_estimate','r98_estimate','change','status','basis'])
    for row in rows:
        i=row['id']
        before=float(row['r97_estimate'])
        delta,reason=updates.get(i,(0,'R97 retained. No additional score assigned.'))
        after=before+delta
        assert after<=100
        w.writerow([i,row['milestone'],row['requirement'],before,after,delta,row['status'],reason])
        summary[row['milestone']].append(after)
assert len(rows)==114 and set(updates)<={row['id'] for row in rows}
for key,values in summary.items():print(key,round(sum(values)/len(values),3))
print('total',sum(map(sum,summary.values()))/114,'changed',len(updates))

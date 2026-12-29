"""Equal-weight review. Estimates measure engineering coverage, not probability."""
import csv,collections
updates={
'E6C-03':(2,'Argument-sized graph replication with dependency remapping, bounded waves and cleanup.'),
'E6C-08':(1,'Sanitized deterministic fan-out of 266 recursive-record producers.'),
'E6A-05':(0.5,'Snapshot validation composed inside IDIOM. Native code still supplies scope facts.'),
'E7-06':(0.5,'Record and indexed-group inspection and watches on mapped stops.'),
'E3-11':(1,'Version prefix checks include previously visited manifests.'),
'E3-10':(0.5,'Independent arithmetic predicate bounds specialize generic and borrowed providers using an external tool.')}
with open('IDIOM_R98_REVIEW.csv') as f:
    rows=list(csv.DictReader(f))
summary=collections.defaultdict(list)
with open('IDIOM_R99_REVIEW.csv','w',newline='') as f:
    w=csv.writer(f)
    w.writerow(['id','milestone','requirement','r98_estimate','r99_estimate','change','status','basis'])
    for row in rows:
        i=row['id']
        before=float(row['r98_estimate'])
        delta,reason=updates.get(i,(0,'R98 retained. No additional score assigned.'))
        after=before+delta
        assert after<=100
        w.writerow([i,row['milestone'],row['requirement'],before,after,delta,row['status'],reason])
        summary[row['milestone']].append(after)
assert len(rows)==114 and set(updates)<={row['id'] for row in rows}
for key,values in summary.items():print(key,round(sum(values)/len(values),3))
print('total',sum(map(sum,summary.values()))/114,'changed',len(updates))

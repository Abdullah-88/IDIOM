"""Equal-weight review, preserving prior estimates for unchanged requirements."""
import csv,collections
updates={
'E2-15':(1,'Consuming ordered list merge for recursive FileResource nodes. Fixed node layout remains.'),
'E3-10':(1,'Independent file templates select borrowed reads by runtime argument count. No general expression IR.'),
'E6A-05':(1,'Moved worker family and local statement dispatch checks into IDIOM with differential parity. C checks remain.'),
'E6B-11':(1,'Nested disposer actions within a bounded operation budget. General handler merges remain open.'),
'E6C-06':(1,'Bulk transfer from supported managed record lists. Compile-time bounds remain.'),
'E6C-07':(1,'Explicit pool sizes through 65536, 64 logical slots with alias checks.'),
'E6D-03':(1,'Checked positional composition of borrowed file record contracts without source.'),
'E7-06':(1,'Interactive inspection of both list lengths at a consuming merge.'),
'E7-08':(2,'Linux native roots command for check, lint, build and run with ambiguity rejection.')}
with open('IDIOM_R94_REVIEW.csv') as f:
    rows=list(csv.DictReader(f))
summary=collections.defaultdict(list)
with open('IDIOM_R95_REVIEW.csv','w',newline='') as f:
    w=csv.writer(f)
    w.writerow(['id','milestone','requirement','r94_estimate','r95_estimate','change','status','basis'])
    for row in rows:
        i=row['id']
        before=float(row['r94_estimate'])
        delta,reason=updates.get(i,(0,'R94 retained. No additional score assigned.'))
        after=before+delta
        assert after<=100
        w.writerow([i,row['milestone'],row['requirement'],before,after,delta,row['status'],reason])
        summary[row['milestone']].append(after)
assert len(rows)==114 and set(updates)<={row['id'] for row in rows}
for key,values in summary.items():print(key,round(sum(values)/len(values),3))
print('total',sum(map(sum,summary.values()))/114,'changed',len(updates))

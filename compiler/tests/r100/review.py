"""Engineering estimates, equal weights across inherited 114 requirements."""
import csv,collections
updates={
'E2-10':(0.5,'Validated repeated type changes with variable schedule length. No general polymorphic recursion claim.'),
'E3-10':(1,'Native IDEx predicate evaluation for independent generic and borrowed archives.'),
'E3-11':(2,'Native workspace intervals, repeated constraints, external exact content lock and interval intersection.'),
'E4-09':(1.5,'Recovery in a tree construction loop restores outer list state after a partial append.'),
'E4-10':(1,'Failed loop iterations tear down the new arena suffix and local list storage.'),
'E4-11':(1.5,'An earlier iteration remains readable after failed multi-node construction.'),
'E5-07':(1,'Nonconsuming readiness observation before grouped DNS and process drain.'),
'E6A-05':(0.5,'IDIOM combines channel family and worker admission. Lowering still retrieves quota and checks emitted counts.'),
'E6B-06':(1,'Explicit iteration savepoint and continuation for a restricted tree loop.'),
'E6C-03':(3,'Source-level runtime adjacency, arbitrary fan-in and graph preflight before dispatch.'),
'E6C-08':(1,'Sanitized 257-way fan-in, disconnected cycles and malformed input cases.'),
'E6D-03':(1,'Mixed-toolchain ABI selects multiple origins with rollback on partial loan acquisition.'),
'E7-06':(0.5,'Mapped recovery breakpoint exposes checkpoint and restored lengths.')}
with open('IDIOM_R99_REVIEW.csv') as f:
    rows=list(csv.DictReader(f))
summary=collections.defaultdict(list)
with open('IDIOM_R100_REVIEW.csv','w',newline='') as f:
    w=csv.writer(f)
    w.writerow(['id','milestone','requirement','r99_estimate','r100_estimate','change','status','basis'])
    for row in rows:
        i=row['id']
        before=float(row['r99_estimate'])
        delta,reason=updates.get(i,(0,'R99 retained. No additional score assigned.'))
        after=before+delta
        assert after<=100
        w.writerow([i,row['milestone'],row['requirement'],before,after,delta,row['status'],reason])
        summary[row['milestone']].append(after)
assert len(rows)==114 and set(updates)<={row['id'] for row in rows}
for key,values in summary.items():print(key,round(sum(values)/len(values),3))
print('total',sum(map(sum,summary.values()))/114,'changed',len(updates))

"""Equal-weight review, preserving prior estimates for unchanged requirements."""
import csv,collections
updates={
'E2-15':(2,'Recursive file nodes support one through eight named file owners, with checked moves and individual projections.'),
'E3-10':(0.5,'Runtime less-than conditions canonicalize to swapped independent witness branches. No general expression tree.'),
'E6A-05':(1,'Snapshot create, append admission and worker balance bounds moved into IDIOM. Selected parity, C checks remain.'),
'E6B-11':(0.5,'Additional length guards in nonthrowing buffer disposers.'),
'E6C-06':(1,'Whole-record reverse bulk sends and native dynamic queue API with tagged payloads and atomic group preflight.'),
'E6C-07':(1,'Runtime extension supports nonblocking mixed leases across resize, unavailable to source graphs.'),
'E6D-03':(1,'Native positional composition of multiple file constructor contracts in one invocation.'),
'E7-06':(1,'Inspection of file field liveness on a recursive base node.'),
'E7-08':(2,'Native reusable multi-root workspace manifests with relative inputs.'),
'E8-04':(1,'Injected every allocation, resize and open failure for a 33-child two-file tree. Four compiler and linkage combinations.')}
with open('IDIOM_R95_REVIEW.csv') as f:
    rows=list(csv.DictReader(f))
summary=collections.defaultdict(list)
with open('IDIOM_R96_REVIEW.csv','w',newline='') as f:
    w=csv.writer(f)
    w.writerow(['id','milestone','requirement','r95_estimate','r96_estimate','change','status','basis'])
    for row in rows:
        i=row['id']
        before=float(row['r95_estimate'])
        delta,reason=updates.get(i,(0,'R95 retained. No additional score assigned.'))
        after=before+delta
        assert after<=100
        w.writerow([i,row['milestone'],row['requirement'],before,after,delta,row['status'],reason])
        summary[row['milestone']].append(after)
assert len(rows)==114 and set(updates)<={row['id'] for row in rows}
for key,values in summary.items():print(key,round(sum(values)/len(values),3))
print('total',sum(map(sum,summary.values()))/114,'changed',len(updates))

"""Equal-weight review, preserving prior estimates for unchanged requirements."""
import csv,collections
updates={
'E2-15':(1.5,'Heterogeneous recursive nodes with integer metadata, owned files, child lists and checked projections.'),
'E3-10':(1,'Binary equality selector with arithmetic bounds specialized by consumers on opposite toolchains.'),
'E6A-05':(2,'Worker payload admission is IDIOM-authored with differential parity. General C checks remain.'),
'E6B-11':(1,'Resource-local nonthrowing action bodies used by explicit disposer calls.'),
'E6C-06':(2,'Generated graph workers publish owned result batches via dynamic queues and unwind failed publication.'),
'E6C-07':(3,'Source graphs lower to indexed shared/exclusive leases. Atomic acquisition and release on the same thread.'),
'E6C-08':(1,'16-worker opposite-order lock contention under sanitizers, staged allocation failures. Race detection remains open.'),
'E6D-03':(1,'Borrowed file constructor exports track named alias chains and reorder fields.'),
'E7-06':(1,'Mixed integer and live file fields inspected at source breakpoints.'),
'E7-08':(2,'Native transitive workspace roots with cycle rejection and shared dependency deduplication.'),
'E8-04':(1,'Instrumented emitted publication tested at every allocation on static, PIE and sanitizer builds.')}
with open('IDIOM_R96_REVIEW.csv') as f:
    rows=list(csv.DictReader(f))
summary=collections.defaultdict(list)
with open('IDIOM_R97_REVIEW.csv','w',newline='') as f:
    w=csv.writer(f)
    w.writerow(['id','milestone','requirement','r96_estimate','r97_estimate','change','status','basis'])
    for row in rows:
        i=row['id']
        before=float(row['r96_estimate'])
        delta,reason=updates.get(i,(0,'R96 retained. No additional score assigned.'))
        after=before+delta
        assert after<=100
        w.writerow([i,row['milestone'],row['requirement'],before,after,delta,row['status'],reason])
        summary[row['milestone']].append(after)
assert len(rows)==114 and set(updates)<={row['id'] for row in rows}
for key,values in summary.items():print(key,round(sum(values)/len(values),3))
print('total',sum(map(sum,summary.values()))/114,'changed',len(updates))

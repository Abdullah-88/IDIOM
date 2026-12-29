"""Equal weights across inherited requirements. Estimates are not test pass rates."""
import csv,collections
updates={
'E2-10':(0.5,'Scheduled recursive specialization tested from a managed list of generic trees through integer and Boolean stages.'),
'E2-15':(1,'Typed recursive tree transformation and persistent truncation on managed generic trees.'),
'E3-10':(0.5,'Explicit named native borrower exports plus independent typed arithmetic bodies via a companion frontend.'),
'E3-11':(1,'Local manifest closure and source content locks checked before a native build from an isolated copy.'),
'E4-09':(1,'Independent handler savepoints in successive recursive resource loops.'),
'E4-10':(0.5,'Disposal helpers can compose earlier family-local actions, with bounded expansion and recursive calls rejected.'),
'E5-07':(1,'Integrated readiness of language integer channels with processes, DNS and binary TCP exchanges.'),
'E6A-05':(1,'The IDIOM worker contract supplies family flags, receiver role and quota. Redundant C balance retrieval and role decisions retired.'),
'E6B-06':(0.5,'Verified separate saved list lengths and restoration across two protected loops.'),
'E6C-04':(1,'Typed bounded integer channels within async attempts. Local nonblocking channel behavior only.'),
'E6C-06':(1,'Growable list and nested record staging, verified snapshot of 131 records.'),
'E6C-07':(1,'Lock ownership on runtime replicated graph copies across scheduling waves.'),
'E6D-01':(0.5,'Native bound evaluation adds checked quotient, modulo and right associative power trees.'),
'E6D-03':(1,'External typed multi-family origin exporter to ILT1, verified with independently compiled clients.'),
'E7-03':(0.5,'Precise channel syntax spans in the editor on six negative mutations.'),
'E7-06':(0.5,'Debugger channel capacity, depth, received value and multiple rollback breakpoints.')}
with open('IDIOM_R100_REVIEW.csv') as f:
    rows=list(csv.DictReader(f))
summary=collections.defaultdict(list)
with open('IDIOM_R101_REVIEW.csv','w',newline='') as f:
    w=csv.writer(f)
    w.writerow(['id','milestone','requirement','r100_estimate','r101_estimate','change','status','basis'])
    for row in rows:
        i=row['id']
        before=float(row['r100_estimate'])
        delta,reason=updates.get(i,(0,'R100 retained. No additional score assigned.'))
        after=before+delta
        assert after<=100
        w.writerow([i,row['milestone'],row['requirement'],before,after,delta,row['status'],reason])
        summary[row['milestone']].append(after)
assert len(rows)==114 and set(updates)<={row['id'] for row in rows}
for key,values in summary.items():print(key,round(sum(values)/len(values),3))
print('total',sum(map(sum,summary.values()))/114,'changed',len(updates))

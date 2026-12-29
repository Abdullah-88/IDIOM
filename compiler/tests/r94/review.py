"""Equal-weight review, preserving prior estimates for unchanged requirements."""
import csv,collections
updates={
'E2-15':(2,'Recursive file trees admit user-named fields and either declaration and initializer order. Layout remains two fields.'),
'E3-10':(2,'Independent template range bounds fold bounded constant expressions. File-borrow contracts are portable across hosts tested.'),
'E4-08':(1,'Guarded disposer actions observed on aborted promotion, replacement and final cleanup. General handler joins remain open.'),
'E6A-05':(2,'Entry statement, recovery frame, and handler admission moved to IDIOM with selected parity. C validators remain.'),
'E6B-11':(1,'Conditional and sequential nonthrowing buffer cleanup. General user actions remain open.'),
'E6C-06':(1,'Joined recursive snapshot lists retain nested data through channel transfer. Existing limits remain.'),
'E6C-07':(2,'Independently sized mutex pools with dynamic length modulo, alias checks and malformed input rejection. 64-lock ceiling.'),
'E6D-03':(3,'Native relocatable file record constructor contracts without Python, two field origins and malformed record rejection.'),
'E7-06':(1,'Live node ownership and accumulating list length inspected before each move, with custom field names.'),
'E8-04':(1,'Freestanding x86-64 runtime with real descriptors and test allocator, 139 cases on each toolchain. ELF32 only linked.')}
with open('IDIOM_R93_REVIEW.csv') as f:
    rows=list(csv.DictReader(f))
summary=collections.defaultdict(list)
with open('IDIOM_R94_REVIEW.csv','w',newline='') as f:
    w=csv.writer(f)
    w.writerow(['id','milestone','requirement','r93_estimate','r94_estimate','change','status','basis'])
    for row in rows:
        i=row['id']
        before=float(row['r93_estimate'])
        delta,reason=updates.get(i,(0,'R93 retained. No additional score assigned.'))
        after=before+delta
        assert after<=100
        w.writerow([i,row['milestone'],row['requirement'],before,after,delta,row['status'],reason])
        summary[row['milestone']].append(after)
assert len(rows)==114 and set(updates)<={row['id'] for row in rows}
for key,values in summary.items():print(key,round(sum(values)/len(values),3))
print('total',sum(map(sum,summary.values()))/114,'changed',len(updates))

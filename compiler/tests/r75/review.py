"""R74 scoring convention. Testing alone is zero, limited change one, broader change three."""
from pathlib import Path
from statistics import mean
import csv
root=Path(__file__).resolve().parents[2]
r={}
def evidence(ids,points,note):
    for key in ids.split():
        assert key not in r
        r[key]=(points,note)
evidence('E0-01 E0-02 E0-03 E0-04',0,'Pinned R74 seeds, fresh GCC and Clang generations and fourth-emission comparison. Archive manifest checked.')
evidence('E1-12',0,'Source audit and syntax negatives. Full grammar and diagnostic freeze pending.')
evidence('E2-13',0,'69 typed nested choice tests at depths 4 through 6.')
evidence('E2-14',1,'StdKeyed record keys with Indexable, explicit value types and key-based uniqueness. No general multi-type constraint system.')
evidence('E3-06',0,'Three-provider typed signatures tested.')
evidence('E3-08',1,'Content-based invalidation for generic provider dependency closures. General modules remain open.')
evidence('E3-10',1,'Consumer tooling specializes generic local declarations before native resource-pack.')
evidence('E3-11',3,'Exact version resolver and local specialization cache with conflict, cycle and pin checks. No version ranges or registry.')
evidence('E4-08 E4-10',0,'Cross-object planned cleanup tests and rollback. General exception coverage open.')
evidence('E4-09',1,'Disjoint field loans now coexist during a handled failure. No general handler-state merge.')
evidence('E4-11',0,'One exceptional loan exit and preserved outer writer verified.')
evidence('E5-04',0,'Checked CSV and JSON file reads and failure recovery.')
evidence('E5-06',0,'JSON integer series tested against independent data summaries.')
evidence('E5-09',3,'Direct native async accept, send, receive, cancellation and timeout recovery for flat TCP scopes, IPv4 and IPv6. No arbitrary pending stream sets.')
evidence('E5-10',0,'Tested checked file reads, TCP owner pinning and cancellation.')
evidence('E6A-03',0,'Independent replay accepts disjoint field loans and tests corrupted paths and edges.')
evidence('E6A-04',0,'190 differential resource cases and bounded task matrices.')
evidence('E6A-05',3,'Worker direction, counts, channel balance and cancellation admission moved to IDIOM. C still enforces ABI and resource rules.')
evidence('E6A-06',1,'IDIOM computes signed message quotas and validates scope balance.')
evidence('E6B-02',0,'Shared and exclusive field paths exercised. General restoration remains open.')
evidence('E6B-04',3,'Simultaneous disjoint named field loans on one record, including mutation. Overlap rejected.')
evidence('E6B-05',1,'Suspension of intersecting aliases while preserving independent siblings. References remain lexical.')
evidence('E6B-12',0,'Mixed borrowed and consuming ABI rollback tested on both hosts.')
evidence('E6C-02 E6C-03 E6C-04',0,'Producer, receiver and mixed task-scope differential tests. No unrestricted payloads.')
evidence('E6C-05',1,'Stream requests can be cancelled and owner reused in supported native scopes.')
evidence('E6C-06',0,'Managed record snapshots under named locks tested.')
evidence('E6C-07',3,'Graph-scoped mutexes with ordered acquisition and reverse release. Explicit dependencies preserved. No free-standing mutex value.')
evidence('E6C-08',1,'Added 108 mixed queue cases and repeated graph lock tests. Thread race qualification open.')
evidence('E6D-01',1,'Dependency-ordered generic provider specialization by the consumer companion.')
evidence('E6D-02 E6D-03',0,'Borrowed witness and consuming return across three linked providers.')
evidence('E6D-04',1,'Cache key binds compiler, runtime, provider and dependencies for trusted local builds.')
evidence('E7-05',3,'Native multi-file formatting with original vs formatted C comparison, staging and rollback on ordinary errors.')
evidence('E7-06',0,'Task DWARF location tests. Full debugger integration remains open.')
evidence('E7-07',1,'Tested inventory, CSV/JSON analyzer, calculator, record-key and field loan examples.')
evidence('E7-08',3,'Native test discovery and project formatting including failure and link refusal checks.')
evidence('E8-01 E8-04 E8-05 E8-06',0,'Linux x86-64 builds, application, nested choice, regression and address/undefined-behavior checks. Leak checking excluded. Hosted matrix pending.')
rows=list(csv.DictReader((root/'IDIOM_R74_REVIEW.csv').open()))
assert len(rows)==len(set(x['id'] for x in rows))==114 and set(r)<=set(x['id'] for x in rows)
for row in rows:
    key=row['id']
    row['reviewed_r74']=row.pop('reviewed')
    points,note=r.get(key,(0,'No fresh qualification. Prior estimate retained.'))
    old=float(row['r74_estimate'])
    score=old if not points else max(old,min(99,old+points))
    row.update(r75_estimate=score,delta=score-old,r75_status=row['r74_status'],reviewed_r75=key in r,r75_evidence=note)
with (root/'IDIOM_R75_REVIEW.csv').open('w',newline='') as f:
    writer=csv.DictWriter(f,fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
for milestone in [*dict.fromkeys(x['milestone'] for x in rows),'Overall']:
    group=[x for x in rows if milestone in ('Overall',x['milestone'])]
    print(milestone,len(group),sum(x['reviewed_r75'] for x in group),sum(x['delta']>0 for x in group),round(mean(x['r75_estimate'] for x in group),3))

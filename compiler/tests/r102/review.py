"""Preserve historical estimates and track evidence separately from scoring."""
import csv
from pathlib import Path
evidence={
'E0-02':'See R101 bootstrap comparisons and R102 self-emission logs in the evidence file.',
'E1-12':'Checked four invalid selector lists and three editor ranges. Full grammar freeze open.',
'E2-10':'StdTreeEdit supports persistent generic subtree replacement at a runtime path. No general polymorphic recursion claim.',
'E3-10':'IBR1 companion archive specializes a two-arm integer routine after deleting the source.',
'E4-09':'Native mixed-family tree journal supports savepoint commit followed by outer rollback. General source-level handler merging open.',
'E5-07':'Local integer inbox selection uses a rotating cursor. Native workers can wait on multiple shared queues.',
'E6A-05':'Mutable-binding and live-prefix admission for protected buffer recovery moved into the IDIOM driver.',
'E6B-12':'Native rollback test covers nested promotion across two distinct tree roots with independent disposers.',
'E6C-04':'Explicitly typed receive from any of and discard forms in async attempts.',
'E6C-05':'Sticky cancellation and timeout tested in the native receive selector.',
'E6C-06':'8000 nested managed payloads with competing consumers and exact disposal counts per stress run. Source payloads still restricted.',
'E6C-07':'Native choose_locks102 atomically claims dynamic alternatives including shared and exclusive slots.',
'E6D-03':'Compiler export-lifetime emits mixed-family ILT1 headers for canonical borrowed records. Six branch comparisons checked against the prior exporter.',
'E7-03':'Editor marks malformed, missing and repeated channel choices.',
'E7-08':'Locked workspace status reports file-level drift. Verify runs check and lint in the same isolated snapshot.',
'E7-06':'Selected integers and channel capacities inspected in the stepping tool.'
}
with Path('IDIOM_R101_REVIEW.csv').open() as f:rows=list(csv.DictReader(f))
assert len(rows)==114 and evidence.keys()<={r['id'] for r in rows}
with Path('IDIOM_R102_REVIEW.csv').open('w',newline='') as f:
    w=csv.writer(f)
    w.writerow(['id','milestone','requirement','r101_estimate','r101_status','r102_evidence'])
    for r in rows:w.writerow([r['id'],r['milestone'],r['requirement'],r['r101_estimate'],r['status'],evidence.get(r['id'],'')])
print('R101 baseline',sum(float(r['r101_estimate']) for r in rows)/len(rows))

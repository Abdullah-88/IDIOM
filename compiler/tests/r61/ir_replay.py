"""Replay independent compiler reports and reject damaged projections."""
import copy,json,runpy,sys
from pathlib import Path
root=Path(__file__).resolve().parents[2]
verify=runpy.run_path(str(root/'tools/verify-r61-ir.py'))['verify']
inputs=Path(sys.argv[1]);out=Path(sys.argv[2]);rows=[]
for name in ['server','mutual','cleanup']:
    report=json.loads((inputs/(name+'.json')).read_text())
    rows.append(dict(case=name,passed=True,**verify(report)))
    def damage(label,alter):
        candidate=copy.deepcopy(report)
        alter(candidate)
        try:verify(candidate)
        except ValueError:rows.append(dict(case=name+' '+label,passed=True));return
        raise AssertionError(label)
    damage('foreign owner',lambda d:d['typed_decisions'][0].update(binding=999999))
    damage('omitted decision',lambda d:d['typed_decisions'].pop())
    damage('unknown type',lambda d:d['typed_decisions'][1].update(type='integer'))
    damage('overwide mask',lambda d:d['operations'][0].update(after='ffffffffffffffff'))
    damage('wrong target',lambda d:next(x for x in d['operations'] if x['op']=='consume').update(callee=998))
    damage('unreleased loan',lambda d:d.update(operations=[x for x in d['operations'] if x['op']!='loan-end']))
    damage('wrong result slot',lambda d:next(x for x in d['operations'] if x['op']=='publish').update(slot=-1))
    damage('missing call edge',lambda d:d['routines'][-1].update(reachable='0'))
    if name=='server':
        def shared(d):
            d['typed_decisions'][0]['op']='borrow';d['operations'][1]['op']='borrow'
        damage('shared mutation',shared)
    if name=='cleanup':
        damage('dropped twice',lambda d:d['operations'].append(copy.deepcopy(next(x for x in d['operations'] if x['op']=='release'))))
out.write_text(json.dumps(rows,indent=2)+'\n')
print(len(rows),'passed')

"""Native field-owner and reachable access-mask differential controls."""
from __future__ import annotations
import argparse, copy, json, tempfile
from pathlib import Path
from .__main__ import ROOT, BS, FLAGS
from .exception_cells_screen import BASE, LANES, run
from .semantic_audit import audit, AuditError
from .operation_ownership_diff import compare

CASES={'field_identity_shadow':None,'direct_mutation':None,'move_recover_reset':4,
       'move_conditional_reset':6,'move_then_throw':4,'conditional_move':6,
       'scalars':None,'multi_handler':None,'generic':None}
GATED=set(CASES)-{'scalars','multi_handler','generic'}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--compiler',type=Path,required=True);p.add_argument('--parent',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();exe=a.compiler.resolve();parent=a.parent.resolve();rows=[];reports={};old_reports={}
    def ck(case,test,actual,expected=True):
        ok=actual==expected;rows.append(dict(case=case,test=test,actual=actual,expected=expected,passed=ok));print('PASS' if ok else 'FAIL',case,test,flush=True);return ok
    with tempfile.TemporaryDirectory() as td:
        w=Path(td)
        for name,mask in CASES.items():
            src=BASE/(name+'.idiom');old=w/(name+'-old.json');new=w/(name+'-new.json');base=w/(name+'-base.json');old_base=w/(name+'-base-old.json')
            if not ck(name,'parent extended report',run(parent,'semantic','--expressions',src,old),[0,'','']):continue
            if not ck(name,'candidate extended report',run(exe,'semantic','--expressions',src,new),[0,'','']):continue
            r=json.loads(new.read_text());prior=json.loads(old.read_text());reports[name]=r;old_reports[name]=prior
            audit(r);ck(name,'expected mandatory gate',r['operation_cfg']['ordinary_gate'],name in GATED)
            ck(name,'base report parent',run(parent,'semantic',src,old_base),[0,'',''])
            ck(name,'base report candidate',run(exe,'semantic',src,base),[0,'',''])
            ck(name,'base report byte parity',base.read_bytes()==old_base.read_bytes())
            # Extended report adds only field-owner data and reachable access masks.
            stripped=copy.deepcopy(r)
            stripped['operation_cfg'].pop('ownership_access_states',None)
            for b in stripped['blocks']:
                if b['kind']=='SetField':
                    b.pop('binding_id');b.pop('field');b['binding']=''
            ck(name,'extended report projection matches predecessor',stripped==prior)
            ck(name,'C99 emission parent',run(parent,'emit',src,w/(name+'-old.c')),[0,'',''])
            ck(name,'C99 emission candidate',run(exe,'emit',src,w/(name+'.c')),[0,'',''])
            ck(name,'exact C99 parity',(w/(name+'-old.c')).read_bytes()==(w/(name+'.c')).read_bytes())
            if name in GATED:
                q=compare(r);ck(name,'complete replay and native state match',q['complete'] and q['native_states_matched'] and not q['violations'])
                if mask is not None:
                    source=next(b['id'] for b in r['bindings'] if b['name']=='source')
                    states=[s['before_mask'] for s in r['operation_cfg']['ownership_access_states'] if s['binding']==source and s['kind']=='reset']
                    ck(name,'expected reset before-mask',states,[mask])
            else:ck(name,'no gated state inventory', 'ownership_access_states' not in r['operation_cfg'])
        if 'field_identity_shadow' in reports:
            name='field_identity_shadow';r=reports[name];fields=sorted([b for b in r['blocks'] if b['kind']=='SetField'],key=lambda b:b['line'])
            ids={b['id'] for b in r['bindings'] if b['name']=='counter'}
            ck(name,'two same-name canonical owners',len(ids)==2 and {b['binding_id'] for b in fields}==ids and [b['field'] for b in fields]==['amount','amount'])
            ck(name,'inner then outer target',fields[0]['binding_id']>fields[1]['binding_id'])
            old=compare(old_reports[name]);ck(name,'legacy field report stays partial',not old['complete'] and not old['native_states_available'])
            def reject(label,change):
                bad=copy.deepcopy(r);change(bad)
                try: q=compare(bad);out=bool(q['violations'])
                except (AuditError,AssertionError,KeyError,ValueError):out=True
                ck(name,label,out)
            def first_field(x):return next(b for b in x['blocks'] if b['id']==fields[0]['id'])
            def states(x):return x['operation_cfg']['ownership_access_states']
            reject('unknown binding ID rejected',lambda x:first_field(x).__setitem__('binding_id',999999))
            reject('same-name wrong lexical binding rejected',lambda x:first_field(x).__setitem__('binding_id',fields[1]['binding_id']))
            reject('unknown field rejected',lambda x:first_field(x).__setitem__('field','unknown_field'))
            reject('wrong reachable mask rejected',lambda x:states(x)[0].__setitem__('before_mask',7))
            reject('omitted reachable access rejected',lambda x:states(x).pop())
            reject('duplicate access rejected',lambda x:states(x).append(copy.deepcopy(states(x)[0])))
            reject('boolean mask rejected',lambda x:states(x)[0].__setitem__('before_mask',True))
            bad=copy.deepcopy(r);bad['operation_cfg'].pop('ownership_access_states');ck(name,'missing native inventory explicitly reported',not compare(bad)['native_states_available'])
            bad=copy.deepcopy(r);bad['operation_cfg'].pop('ownership_access_states');first_field(bad).pop('binding_id');first_field(bad).pop('field');ck(name,'name-only owner remains partial',not compare(bad)['complete'])
            for cc,lane,extra in LANES:
                binary=w/(cc+'-'+lane);opt='-O1' if extra else '-'+lane
                if ck(name,cc+' '+lane+' compile',run(cc,*FLAGS,opt,*extra,'-I',BS/'user_runtime',w/(name+'.c'),'-o',binary),[0,'','']):ck(name,cc+' '+lane+' execute',run(binary),[0,'field identity\n',''])
    result={'compiler':str(exe),'checks':len(rows),'passed':sum(r['passed'] for r in rows),'rows':rows}
    a.output.write_text(json.dumps(result,indent=2,sort_keys=True)+'\n');print('checks',result['passed'],result['checks']);return int(result['passed']!=result['checks'])
if __name__=='__main__':raise SystemExit(main())

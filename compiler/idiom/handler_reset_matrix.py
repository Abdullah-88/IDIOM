"""Enumerate two-binding terminal recovery joins with independently derived liveness.
Every program executes both branches. The oracle is the union of moved bindings
on either protected path minus those unconditionally reset in recovery.
"""
from __future__ import annotations
import argparse,json,tempfile,itertools
from pathlib import Path
from .__main__ import BS,FLAGS
from .exception_cells_screen import run
from .operation_ownership_diff import compare

def source(left,right,resets):
    text='''module RecoveryMatrix contains
    issue Fault carries
        property message of type integer
    routine exercise of type action taking flag of type boolean implements
        create mutable a of type string set to "a"
        create mutable b of type string set to "b"
        attempt
            if flag then
'''
    for bits,prefix in ((left,'l'),(right,'r')):
        if prefix=='r':text+='            otherwise\n'
        text+=''.join(f'                create {prefix}{name} of type string set to move {name}\n' for bit,name in enumerate('ab') if bits&(1<<bit))
        if not bits:text+='                verify true\n'
    text+='''            raise Fault taking 1
        recover taking err of type Fault then
            verify message from err is 1
'''
    text+=''.join(f'            set {name} to "{name}"\n' for bit,name in enumerate('ab') if resets&(1<<bit))
    return text+'''        verify a is "a"
        verify b is "b"
    routine main of type action implements
        perform exercise taking true
        perform exercise taking false
        show "ok"
'''

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--compiler',required=True,type=Path);p.add_argument('--output',required=True,type=Path);a=p.parse_args();exe=a.compiler.resolve();rows=[]
    with tempfile.TemporaryDirectory(prefix='idiom-reset-matrix-') as td:
        w=Path(td)
        for left,right,resets in itertools.product(range(4),repeat=3):
            name=f'{left}-{right}-{resets}';src=w/(name+'.idiom');src.write_text(source(left,right,resets));c=w/(name+'.c');expected=((left|right)&~resets)==0;q=run(exe,'emit',src,c)
            row={'case':name,'left_moves':left,'right_moves':right,'resets':resets,'expected_accept':expected,'compiler':q,'passed':False}
            if expected and q==[0,'','']:
                binary=w/name;row['build']=run('gcc',*FLAGS,'-O2','-I',BS/'user_runtime',c,'-o',binary)
                if row['build']==[0,'','']:
                    row['execution']=run(binary)
                    # If no move occurs, native gate need not activate.
                    report=w/(name+'.json');row['semantic']=run(exe,'semantic','--expressions',src,report)
                    if row['semantic']==[0,'','']:
                        r=json.loads(report.read_text());g=r['operation_cfg'];row['ordinary_gate']=g['ordinary_gate'];ok=True
                        if left|right:
                            if not g['ordinary_gate']:ok=False
                            else:
                                replay=compare(r);row['replay_matches']=replay['complete'] and replay['native_states_matched'] and not replay['violations'];ok=row['replay_matches']
                                for bit,n in enumerate('ab'):
                                    if resets&(1<<bit):
                                        bid=next(b['id'] for b in r['bindings'] if b['name']==n);actual=[s['before_mask'] for s in g['ownership_access_states'] if s['binding']==bid and s['kind']=='reset'];mask=(4 if (left&right)&(1<<bit) else 6 if (left|right)&(1<<bit) else 2);ok=ok and actual==[mask]
                        row['passed']=ok and row['execution']==[0,'ok\n','']
            elif not expected:row['passed']=q[0]==2 and not q[1] and '|S0-T013|' in q[2] and not c.exists()
            rows.append(row);print('PASS' if row['passed'] else 'FAIL',name,flush=True)
    result={'compiler':str(exe),'cases':len(rows),'passed':sum(r['passed'] for r in rows),'expected_accept':sum(r['expected_accept'] for r in rows),'expected_reject':sum(not r['expected_accept'] for r in rows),'rows':rows};a.output.write_text(json.dumps(result,indent=2)+'\n');print({k:v for k,v in result.items() if k!='rows'});return int(result['passed']!=result['cases'])
if __name__=='__main__':raise SystemExit(main())

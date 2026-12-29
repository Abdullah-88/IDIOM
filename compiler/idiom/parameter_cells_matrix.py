"""Enumerate parameter move/read safety across raising and normal protected branches."""
from __future__ import annotations
import argparse, itertools, json, tempfile, re
from pathlib import Path
from .__main__ import ROOT, BS, FLAGS
from .exception_cells_screen import run
from .operation_ownership_diff import compare

def source(l,r,reads,normal):
    s='''module ParameterMatrix contains
    issue Fault carries
        property message of type integer
    routine work of type action taking a of type string and b of type string and flag of type boolean implements
        attempt
            if flag then
'''
    for mask,prefix in ((l,'left'),(r,'right')):
        if prefix=='right':s+='            otherwise\n'
        for bit,n in enumerate('ab'):
            if mask&(1<<bit):s+=f'                create {prefix}{n} of type string set to move {n}\n                verify {prefix}{n} is "{n}"\n'
        s+='                verify true\n' if prefix=='right' and normal else '                raise Fault taking 1\n'
    s+='        recover taking err of type Fault then\n            verify message from err is 1\n'
    for bit,n in enumerate('ab'):
        if reads&(1<<bit):s+=f'        verify {n} is "{n}"\n'
    return s+'''    routine main of type action implements
        perform work taking "a" and "b" and true
        perform work taking "a" and "b" and false
        show "ok"
'''

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--compiler',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();exe=a.compiler.resolve();rows=[]
    with tempfile.TemporaryDirectory(prefix='idiom-parameter-matrix-') as td:
        w=Path(td)
        for normal,l,r,reads in itertools.product((False,True),range(4),range(4),range(4)):
            name=f'{int(normal)}-{l}-{r}-{reads}';src=w/(name+'.idiom');src.write_text(source(l,r,reads,normal));c=w/(name+'.c');expected=((l|r)&reads)==0;q=run(exe,'emit',src,c);row=dict(case=name,normal_fallthrough=normal,left_moves=l,right_moves=r,reads=reads,expected_accept=expected,compiler=q,passed=False)
            if expected and q==[0,'','']:
                names=re.findall(r'idiom_gc_root\(s\d+_([A-Za-z0-9_]+)_storage, idiom_gc_trace_storage_cell\);',c.read_text());row['cells']=sorted(names);ok=sorted(names)==[n for bit,n in enumerate('ab') if (l|r)&(1<<bit)];binary=w/name;row['build']=run('gcc',*FLAGS,'-O2','-I',BS/'user_runtime',c,'-o',binary)
                if row['build']==[0,'','']:
                    row['execution']=run(binary);report=w/(name+'.json');row['semantic']=run(exe,'semantic','--expressions',src,report)
                    if row['semantic']==[0,'','']:
                        rep=json.loads(report.read_text());g=rep['operation_cfg']
                        if l|r:
                            replay=compare(rep);row['strict_replay']=g['ordinary_gate'] and replay['complete'] and replay['native_states_matched'] and not replay['violations'];ok=ok and row['strict_replay']
                        row['passed']=ok and row['execution']==[0,'ok\n','']
            elif not expected:row['passed']=q[0]==2 and not q[1] and ('|S0-T013|' in q[2] or '|E6B-OWN001|' in q[2]) and not c.exists()
            rows.append(row);print('PASS' if row['passed'] else 'FAIL',name,flush=True)
    result=dict(compiler=str(exe),cases=len(rows),passed=sum(r['passed'] for r in rows),expected_accept=sum(r['expected_accept'] for r in rows),expected_reject=sum(not r['expected_accept'] for r in rows),rows=rows);a.output.write_text(json.dumps(result,indent=2,sort_keys=True)+'\n');print({k:v for k,v in result.items() if k!='rows'},flush=True);return int(result['cases']!=result['passed'])
if __name__=='__main__':raise SystemExit(main())

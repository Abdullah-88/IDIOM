"""Generated direct aggregate ownership/recovery matrix (bounded test oracle)."""
from __future__ import annotations
import argparse, concurrent.futures, json, os, subprocess, tempfile
from pathlib import Path
from .__main__ import BS, FLAGS

HEAD='''module OwnershipMatrix contains
    blueprint Counter defines
        property amount of type integer
    issue Fault carries
        property message of type integer
    routine main of type action implements
'''
TYPES={
    'list':('create mutable value of type list of integer set to list of integer containing 1','append 2 into value','show length of value','2\n','1\n'),
    'record':('create mutable value of type Counter set to build Counter providing\n    amount as 1','set amount from value to 2','show amount from value','2\n','1\n'),
    'buffer':('create mutable value of type text buffer set to empty text buffer','append text "changed" into value','show contents of value','changed\n','\n'),
}
def indent(s,n):return ''.join(' '*n+x+'\n' for x in s.splitlines())
def cases():
    for typ,(decl,mutate,read,changed,initial) in TYPES.items():
        d=indent(decl,8);m=indent(mutate,8);r=indent(read,8)
        yield typ+'_direct',HEAD+d+m+r,changed,None
        yield typ+'_after_shared',HEAD+d+'        borrow value within\n'+indent(read,12)+m+r,initial+changed,None
        yield typ+'_inside_shared',HEAD+d+'        borrow value within\n'+indent(mutate,12),None,'S0-B002'
        yield typ+'_inside_exclusive',HEAD+d+'        exclusive value guarding\n'+indent(mutate,12)+r,changed,None
        yield typ+'_outer_protected',HEAD+d+'        attempt\n'+indent(mutate,12)+'            raise Fault taking 7\n        recover taking err of type Fault then\n            show message from err\n'+r,None,'E4B-P002'
        yield typ+'_handler_mutate',HEAD+d+'        attempt\n            raise Fault taking 7\n        recover taking err of type Fault then\n            show message from err\n'+indent(mutate,12)+r,'7\n'+changed,None
        yield typ+'_loan_exception',HEAD+d+'        attempt\n            borrow value within\n                raise Fault taking 7\n        recover taking err of type Fault then\n            show message from err\n'+indent(mutate,12)+r,'7\n'+changed,None
        yield typ+'_exclusive_protected',HEAD+d+'        attempt\n            exclusive value guarding\n                show 1\n        recover taking err of type Fault then\n            show message from err\n',None,'E4B-P002'
        if typ!='record':
            yield typ+'_local_protected',HEAD+'        attempt\n'+indent(decl,12)+indent(mutate,12)+indent(read,12)+'            raise Fault taking 7\n        recover taking err of type Fault then\n            show message from err\n',changed+'7\n',None
        if typ!='buffer':
            decltype='list of integer' if typ=='list' else 'Counter'
            yield typ+'_moved_mutate',HEAD+d+f'        create taken of type {decltype} set to move value\n'+m,None,'S0-T013'
        yield typ+'_loop_exclusive',HEAD+d+'        create mutable i of type integer set to 0\n        while i less than 1 loop\n            exclusive value guarding\n'+indent(mutate,16)+'            set i to i plus 1\n'+r,changed,None

def run(*args):
    p=subprocess.run(list(map(str,args)),capture_output=True,text=True,timeout=45,env=dict(os.environ,ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1'))
    return p.returncode,p.stdout,p.stderr

def main():
    p=argparse.ArgumentParser();p.add_argument('--gcc',type=Path,required=True);p.add_argument('--clang',type=Path,required=True);p.add_argument('--parent',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();compilers={'gcc':a.gcc.resolve(),'clang':a.clang.resolve()};parent=a.parent.resolve()
    def one(case):
        name,source,expected,diagnostic=case;r={'case':name,'diagnostic':diagnostic,'expected_stdout':expected,'lanes':{}}
        with tempfile.TemporaryDirectory() as tmp:
            w=Path(tmp);s=w/'input.idiom';s.write_text(source);old=w/'parent.c';orig=run(parent,'emit',s,old);r['parent']=orig;r['parent_expected']=orig[0]==2 and diagnostic in orig[2] if diagnostic else orig==(0,'','')
            for cc,exe in compilers.items():
                out=w/(cc+'.c');q=run(exe,'emit',s,out);lane={'emit':q,'parity':q==orig};r['lanes'][cc]=lane
                if diagnostic is None and q[0]==orig[0]==0:
                    lane['parity'] &= old.read_bytes()==out.read_bytes();rep=w/(cc+'.json');z=run(exe,'semantic','--expressions',s,rep);lane['gate']=z==(0,'','') and json.loads(rep.read_text())['operation_cfg']['ordinary_gate'];binary=w/cc
                    flags=['-O2'] if cc=='gcc' else ['-O1','-fsanitize=address,undefined','-fno-omit-frame-pointer'];lane['build']=run(cc,*FLAGS,*flags,'-I',BS/'user_runtime',out,'-o',binary);lane['runtime']=run(binary) if lane['build']==(0,'','') else None;lane['pass']=lane['parity'] and lane['gate'] and lane['runtime']==(0,expected,'')
                else:lane['pass']=lane['parity'] and q[0]==2 and not out.exists()
            r['pass']=r['parent_expected'] and all(v['pass'] for v in r['lanes'].values())
            return r
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:rows=list(pool.map(one,cases()))
    r={'cases':len(rows),'passed':sum(x['pass'] for x in rows),'rows':rows};a.output.write_text(json.dumps(r,indent=2)+'\n');print(r['passed'],r['cases']);print('failures:',[x for x in rows if not x['pass']]);return int(r['passed']!=r['cases'])
if __name__=='__main__':raise SystemExit(main())

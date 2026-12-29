"""Native conditional recovery reset screen; includes independent two-binding oracle."""
from __future__ import annotations
import argparse, itertools, json, re, tempfile
from pathlib import Path
from .__main__ import ROOT, BS, FLAGS
from .exception_cells_screen import LANES, run
from .operation_ownership_diff import compare

BASE=ROOT/'tests/e6b_conditional_reset'
POS={'conditional':('conditional restore\n',6,3),'nested_terminal':('nested restore\n',6,3),'terminal_only':('terminal only\n',6,1),'reset_only':('reset only\n',4,3)}
NEG={'before_reset':'E6B-OWN001','missing_reset':'S0-T013','normal_fallthrough':'S0-T013','shadow_reset':'S0-T013','wrong_issue':'S0-T013'}

def matrix_source(l,r,x,y):
    s='''module ConditionalMatrix contains
    issue Fault carries
        property message of type integer
    routine exercise of type action taking flag of type boolean and restore_left of type boolean implements
        create mutable a of type string set to "a"
        create mutable b of type string set to "b"
        attempt
            if flag then
'''
    for moves,prefix in ((l,'l'),(r,'r')):
        if prefix=='r':s+='            otherwise\n'
        for bit,n in enumerate('ab'):
            if moves&(1<<bit):s+=f'                create {prefix}{n} of type string set to move {n}\n'
        s+='                raise Fault taking 1\n'
    s+='''        recover taking err of type Fault then
            if restore_left then
'''
    for resets,prefix in ((x,'l'),(y,'r')):
        if prefix=='r':s+='            otherwise\n'
        if not resets:s+='                verify true\n'
        for bit,n in enumerate('ab'):
            if resets&(1<<bit):s+=f'                set {n} to "{n}"\n'
    return s+'''        verify a is "a"
        verify b is "b"
    routine main of type action implements
        perform exercise taking true and true
        perform exercise taking true and false
        perform exercise taking false and true
        perform exercise taking false and false
        show "ok"
'''

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--compiler',type=Path,required=True);p.add_argument('--parent',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--matrix-only',action='store_true');p.add_argument('--focused-only',action='store_true');a=p.parse_args();exe=a.compiler.resolve();parent=a.parent.resolve();rows=[];matrix=[]
    def ck(case,test,observed,expected=True):
        ok=observed==expected;rows.append(dict(case=case,test=test,observed=observed,expected=expected,passed=ok));print('PASS' if ok else 'FAIL',case,test,flush=True);return ok
    with tempfile.TemporaryDirectory(prefix='idiom-conditional-reset-') as td:
        w=Path(td)
        if not a.matrix_only:
            for name,(out,mask,count) in POS.items():
                src=BASE/(name+'.idiom');c=w/(name+'.c');old=w/(name+'-old.c');q=run(parent,'emit',src,old);ck(name,'parent rejection',q[0]==2 and '|S0-T013|' in q[2] and not old.exists())
                if not ck(name,'native emit',run(exe,'emit',src,c),[0,'','']):continue
                text=c.read_text();ck(name,'single source storage root',len(re.findall(r'idiom_gc_root\(s\d+_source_storage, idiom_gc_trace_storage_cell\);',text)),1)
                for cc,lane,extra in LANES:
                    binary=w/(name+'-'+cc+'-'+lane);opt='-O1' if extra else '-'+lane
                    if ck(name,cc+' '+lane+' compile',run(cc,*FLAGS,opt,*extra,'-I',BS/'user_runtime',c,'-o',binary),[0,'','']):ck(name,cc+' '+lane+' execute',run(binary),[0,out,''])
                force=w/(name+'-force.c');force.write_text('#define main idiom_original_main\n'+text.replace('idiom_gc_maybe_collect();','idiom_gc_collect();')+'\n#undef main\n#include <assert.h>\nint main(void) { for (int pass=0; pass<2; ++pass) { idiom_r_main(); assert(!idiom_gc_root_mark()); assert(!idiom_gc_temp_mark()); assert(!idiom_issue_top); idiom_gc_collect(); assert(!idiom_heap); } idiom_cleanup(); return 0; }\n');binary=w/(name+'-force')
                if ck(name,'forced GC compile',run('clang',*FLAGS,'-O1','-fsanitize=address,undefined','-fno-omit-frame-pointer','-I',BS/'user_runtime',force,'-o',binary),[0,'','']):ck(name,'forced GC reclamation',run(binary),[0,out*2,''])
                report=w/(name+'.json')
                if ck(name,'native semantic report',run(exe,'semantic','--expressions',src,report),[0,'','']):
                    r=json.loads(report.read_text());g=r['operation_cfg'];ck(name,'mandatory gate',g['ordinary_gate']);q=compare(r);ck(name,'strict independent replay',q['complete'] and q['native_states_matched'] and not q['violations']);bid=next(b['id'] for b in r['bindings'] if b['name']=='source');states=[s for s in g['ownership_access_states'] if s['binding']==bid];ck(name,'reset masks',[s['before_mask'] for s in states if s['kind']=='reset'],[mask]*count);ck(name,'read masks',[s['before_mask'] for s in states if s['kind']=='read'],[2]*sum(s['kind']=='read' for s in states))
            for name,code in NEG.items():
                src=BASE/(name+'.idiom');c=w/(name+'.c');c.write_text('KEEP\n');q=run(exe,'emit',src,c);ck(name,'exact rejection',q[0]==2 and not q[1] and f'|{code}|' in q[2]);ck(name,'destination preserved',c.read_text(),'KEEP\n')
            # Budget exclusion is a semantic prerequisite, not an inferred success.
            src=w/'over-budget.idiom';src.write_text((BASE/'conditional.idiom').read_text().replace('        attempt\n',''.join(f'        create x{i} of type integer set to {i}\n' for i in range(65))+'        attempt\n',1));c=w/'over-budget.c';q=run(exe,'emit',src,c);ck('over-budget','rejected',q[0]==2 and not c.exists())
        if not a.focused_only:
            for l,r,x,y in itertools.product(range(4),repeat=4):
                name=f'{l}-{r}-{x}-{y}';src=w/(name+'.idiom');src.write_text(matrix_source(l,r,x,y));c=w/(name+'.c');expected=((l|r)&~(x&y))==0;q=run(exe,'emit',src,c);row=dict(case=name,left_moves=l,right_moves=r,left_resets=x,right_resets=y,expected_accept=expected,compiler=q,passed=False)
                if expected and q==[0,'','']:
                    binary=w/name;row['build']=run('gcc',*FLAGS,'-O2','-I',BS/'user_runtime',c,'-o',binary)
                    if row['build']==[0,'','']:
                        row['execution']=run(binary);report=w/(name+'.json');row['semantic']=run(exe,'semantic','--expressions',src,report)
                        if row['semantic']==[0,'','']:
                            rep=json.loads(report.read_text());g=rep['operation_cfg'];ok=True
                            if l|r:
                                replay=compare(rep);ok=g['ordinary_gate'] and replay['complete'] and replay['native_states_matched'] and not replay['violations'];row['replay_matches']=ok
                                for bit,n in enumerate('ab'):
                                    bid=next(b['id'] for b in rep['bindings'] if b['name']==n);states=[s for s in g['ownership_access_states'] if s['binding']==bid];mask=4 if (l&r)&(1<<bit) else 6 if (l|r)&(1<<bit) else 2;actual=[s['before_mask'] for s in states if s['kind']=='reset'];count=int(bool(x&(1<<bit)))+int(bool(y&(1<<bit)));ok=ok and actual==[mask]*count and all(s['before_mask']==2 for s in states if s['kind']=='read');row[n+'_reset_masks']=actual
                            row['passed']=ok and row['execution']==[0,'ok\n','']
                elif not expected:row['passed']=q[0]==2 and not q[1] and ('|S0-T013|' in q[2] or '|E6B-OWN001|' in q[2]) and not c.exists()
                matrix.append(row);print('PASS' if row['passed'] else 'FAIL',name,flush=True)
    result=dict(compiler=str(exe),parent=str(parent),focused_checks=len(rows),focused_passed=sum(r['passed'] for r in rows),matrix_cases=len(matrix),matrix_passed=sum(r['passed'] for r in matrix),matrix_expected_accept=sum(r['expected_accept'] for r in matrix),matrix_expected_reject=sum(not r['expected_accept'] for r in matrix),rows=rows,matrix=matrix);a.output.write_text(json.dumps(result,indent=2,sort_keys=True)+'\n');print({k:v for k,v in result.items() if k not in ('rows','matrix')},flush=True);return int(result['focused_checks']!=result['focused_passed'] or result['matrix_cases']!=result['matrix_passed'])
if __name__=='__main__':raise SystemExit(main())

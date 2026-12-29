"""Focused production exception-cell and ownership regression screen.
Only repository-owned programs and generated controls are executed.
"""
from __future__ import annotations
import argparse, copy, json, os, re, subprocess, tempfile
from pathlib import Path
from .__main__ import ROOT, BS, FLAGS
from .operation_ownership_diff import compare
from .semantic_audit import audit

BASE=ROOT/'tests/e6b_cells'
POSITIVES={
 'scalars':('scalar cells\n',['value','flag']),
 'aggregates':('aggregate cells\n',['label','values','tree']),
 'nested':('nested cells\n',['outer','value']),
 'shadow':('shadow local\n',[]),
 'loop':('loop cells\n',['value']),
 'direct_mutation':('direct cells\n',['values','counter','buffer']),
 'move_recover_reset':('move reset\n',['source']),
 'move_conditional_reset':('conditional move reset\n',['source']),
 'move_then_throw':('move before throw\n',['source']),
 'conditional_move':('short circuit move\n',['source']),
 'control':('control cells\n',['value','n']),
 'generic':('generic cells\n',['current','current','current']),
 'multi_handler':('multi-handler cells\n',['value']),
 'modules/main':('module cells\n',['value']),
}
NEGATIVES={
 'move_bad_read':'E6B-OWN001','move_bad_after':'S0-T013',
 'move_then_throw_bad':'E6B-OWN001','borrow_move_bad':'S0-B003',
 'move_multihandler_reject':'E4B-P002','move_immutable_reject':'E4B-P002',
 'parameter_move_bad':'E4B-P002','generic_move_bad':'E4B-P002','shared_reject':'S0-B002','immutable_bad':'S0-T006',
}
LANES=[('gcc','O0',[]),('gcc','O2',[]),('gcc','san',['-fsanitize=address,undefined','-fno-omit-frame-pointer']),('clang','O0',[]),('clang','O2',[]),('clang','san',['-fsanitize=address,undefined','-fno-omit-frame-pointer'])]

def run(*args,timeout=50):
    p=subprocess.run([str(a) for a in args],capture_output=True,text=True,timeout=timeout,env=dict(os.environ,ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1:print_stacktrace=1',IDIOM_RUNTIME_DIR=str(BS/'user_runtime')))
    return [p.returncode,p.stdout,p.stderr]

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--compiler',type=Path,required=True);p.add_argument('--parent',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();exe=a.compiler.resolve();parent=a.parent.resolve();rows=[];replays=[]
    def ck(case,test,actual,expected=True):
        good=actual==expected;rows.append(dict(case=case,test=test,observed=actual,expected=expected,passed=good));print(('PASS' if good else 'FAIL'),case,test,flush=True);return good
    with tempfile.TemporaryDirectory(prefix='idiom-cells-') as td:
        w=Path(td)
        positives={k:(BASE/(k+'.idiom'),out,roots) for k,(out,roots) in POSITIVES.items()}
        positives['former_outer_mutation']=(ROOT/'tests/e6b_recovery/negative_outer_mutation.idiom','2\n2\n',['value'])
        positives['former_outer_move']=(ROOT/'tests/e6b_recovery/negative_outer_move.idiom','outside\n',['source'])
        for j,(name,(src,out,roots)) in enumerate(positives.items()):
            c=w/f'p{j}.c';old=w/f'p{j}-old.c';prior=run(parent,'emit',src,old)
            if roots: ck(name,'parent rejection',prior[0]==2 and 'E4B-P002' in prior[2])
            else: ck(name,'parent acceptance',prior,[0,'',''])
            if not ck(name,'native emission',run(exe,'emit',src,c),[0,'','']):continue
            text=c.read_text()
            found=re.findall(r'idiom_gc_root\(s\d+_([A-Za-z0-9_]+)_storage, idiom_gc_trace_storage_cell\);',text)
            ck(name,'binding-specific cell inventory',sorted(found),sorted(roots))
            if not roots:ck(name,'unboxed shadow C99 parity',c.read_bytes()==old.read_bytes())
            for cc,lane,extra in LANES:
                binary=w/f'p{j}-{cc}-{lane}';opt='-O1' if extra else '-'+lane
                if ck(name,cc+' '+lane+' compile',run(cc,*FLAGS,opt,*extra,'-I',BS/'user_runtime',c,'-o',binary),[0,'','']):
                    ck(name,cc+' '+lane+' execute',run(binary),[0,out,''])
            # Use exactly emitted functions, with explicit forced-GC instrumentation
            # in a separate harness. The ordinary lanes above use unchanged C99.
            if roots:
                force=w/f'force{j}.c';force.write_text('#define main idiom_original_main\n'+text.replace('idiom_gc_maybe_collect();','idiom_gc_collect();')+'\n#undef main\n#include <assert.h>\nint main(void) { for (int pass=0; pass<2; ++pass) { idiom_r_main(); assert(!idiom_gc_root_mark()); assert(!idiom_gc_temp_mark()); assert(!idiom_issue_top); idiom_gc_collect(); assert(!idiom_heap); } idiom_cleanup(); return 0; }\n')
                binary=w/f'force{j}'
                if ck(name,'forced GC harness compile',run('clang',*FLAGS,'-O1','-fsanitize=address,undefined','-fno-omit-frame-pointer','-I',BS/'user_runtime',force,'-o',binary),[0,'','']):
                    ck(name,'forced GC + exact root/heap reclamation',run(binary),[0,out*2,''])
            rep=w/f'p{j}.json';q=run(exe,'semantic','--expressions',src,rep)
            if not ck(name,'native semantic report',q,[0,'','']):continue
            r=json.loads(rep.read_text());audit(r)
            if r['operation_cfg']['ordinary_gate']:
                rr=compare(r);replays.append({'case':name,**rr});ck(name,'independent operation-state replay',rr['violations'],[])
                ck(name,'missing field targets explicitly accounted',rr['complete'],not any(b['kind']=='SetField' and not b['binding'] for b in r['blocks']))
            if name in ('move_recover_reset','move_conditional_reset','move_then_throw','conditional_move','former_outer_move'):ck(name,'mandatory operation gate',r['operation_cfg']['ordinary_gate'])
            if name=='move_recover_reset':
                # Change only one reported read identity to a moved binding of the
                # identical type. Structural closure remains valid; replay must fail.
                bad=copy.deepcopy(r);source=next(b['id'] for b in r['bindings'] if b['name']=='source');taken=next(b['id'] for b in r['bindings'] if b['name']=='taken')
                read=next(e for e in bad['expressions'] if e['kind']=='Name' and e['binding']==taken);read['binding']=source
                rr=compare(bad);ck(name,'synthetic moved-read detection',any(v['site']==read['id'] and v['reason']=='not-definitely-live' for v in rr['violations']))
        for j,(name,code) in enumerate(NEGATIVES.items()):
            src=BASE/(name+'.idiom');c=w/f'n{j}.c';c.write_text('KEEP\n');q=run(exe,'emit',src,c)
            ck(name,'precise rejection',q[0]==2 and not q[1] and q[2].split('|')[1]==code)
            ck(name,'destination preserved',c.read_text(),'KEEP\n')
        for n in (63,64,65):
            # 1 source + n unused locals + a taken binding and handler binding:
            # use above-budget controls only, exact gate boundary is total AST bindings.
            src=w/f'budget{n}.idiom';src.write_text('module GateBudget contains\n    issue Fault carries\n        property message of type integer\n    routine main of type action implements\n        create mutable source of type string set to "source"\n'+''.join(f'        create x{i} of type integer set to {i}\n' for i in range(n))+'        attempt\n            create taken of type string set to move source\n            raise Fault taking 1\n        recover taking err of type Fault then\n            show message from err\n');c=w/f'budget{n}.c';q=run(exe,'emit',src,c);ck(f'budget{n}','outer move rejected outside mandatory gate',q[0]==2 and 'E4B-P002' in q[2] and not c.exists())
    result={'compiler':str(exe),'parent':str(parent),'passed':sum(x['passed'] for x in rows),'checks':len(rows),'rows':rows,'operation_replays':replays}
    a.output.write_text(json.dumps(result,indent=2,sort_keys=True)+'\n');print('checks',result['passed'],result['checks']);print('replays',len(replays),'complete',sum(r['complete'] for r in replays),'states',sum(r['states'] for r in replays),'accesses',sum(r['reachable_accesses'] for r in replays));return int(result['passed']!=result['checks'])
if __name__=='__main__':raise SystemExit(main())

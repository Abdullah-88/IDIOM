"""Production parameter-cell admission and exact state/reclamation checks."""
from __future__ import annotations
import argparse, json, re, tempfile
from pathlib import Path
from .__main__ import ROOT, BS, FLAGS
from .exception_cells_screen import LANES, run
from .operation_ownership_diff import compare
from .semantic_audit import audit

BASE = ROOT / 'tests/e6b_parameter_cells'
POS = {
    'move_and_other': ('parameter cells\n', ['source']),
    'two_parameters': ('two parameters\n', ['left', 'right']),
    'recursive': ('recursive parameter\n', ['root']),
    'callee_throws': ('callee throws\n', ['source']),
    'nested': ('nested parameter\n', ['source']),
    'rendered': ('rendered parameter\n', ['source']),
    'shadow': ('parameter shadow\n', []),
    'propagate': ('parameter propagation\n', ['source', 'original']),
    'former_parameter_rejection': ('1\n', ['source']),
}
NEG = {
    'read_after': 'S0-T013', 'read_handler': 'E6B-OWN001',
    'parameter_reset': 'S0-T006', 'loan': 'S0-B003',
    'multi_handler': 'E4B-P002', 'generic_template': 'E4B-P002',
    'budget': 'E4B-P002',
}

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('compiler','parent','output'): ap.add_argument('--'+n,type=Path,required=True)
    a=ap.parse_args(); exe=a.compiler.resolve(); parent=a.parent.resolve(); rows=[]; replays=[]
    def ck(case,test,observed,expected=True):
        ok=observed==expected; rows.append(dict(case=case,test=test,observed=observed,expected=expected,passed=ok)); print('PASS' if ok else 'FAIL',case,test,flush=True); return ok
    with tempfile.TemporaryDirectory(prefix='idiom-parameter-cells-') as td:
        w=Path(td)
        for name,(out,roots) in POS.items():
            src=ROOT/'tests/e6b_cells/parameter_move_bad.idiom' if name=='former_parameter_rejection' else BASE/(name+'.idiom')
            c=w/(name+'.c'); old=w/(name+'-old.c'); q=run(parent,'emit',src,old)
            ck(name,'parent acceptance boundary',q[0]==2 and '|E4B-P002|' in q[2] and not old.exists() if roots else q==[0,'',''])
            if not ck(name,'native emit',run(exe,'emit',src,c),[0,'','']):continue
            text=c.read_text(); found=re.findall(r'idiom_gc_root\(s\d+_([A-Za-z0-9_]+)_storage, idiom_gc_trace_storage_cell\);',text)
            ck(name,'exact cell inventory',sorted(found),sorted(roots))
            if not roots:ck(name,'unboxed shadow C99 parity',c.read_bytes()==old.read_bytes())
            else:
                # Both root registrations must precede the first protected region.
                for root in roots:
                    m=re.search(r'\*const (s\d+_'+root+r'_storage) = idiom_alloc\(sizeof \*\1\);',text)
                    ck(name,root+' immutable pointer',bool(m))
                    if m:
                        cell=m[1]; next_jump=text.find('setjmp(',m.end()); prefix=text[m.end():next_jump]
                        ck(name,root+' root and payload before setjmp',next_jump>=0 and len(re.findall(r'idiom_gc_root\('+cell+r', [^;]+\);',prefix))==2)
                        ck(name,root+' move commit clears payload',bool(re.search(r'\(\*'+cell+r'\) = \([^;]+\)\{0\};',text)))
            for cc,lane,extra in LANES:
                binary=w/(name+'-'+cc+'-'+lane);opt='-O1' if extra else '-'+lane
                if ck(name,cc+' '+lane+' compile',run(cc,*FLAGS,opt,*extra,'-I',BS/'user_runtime',c,'-o',binary),[0,'','']):ck(name,cc+' '+lane+' execute',run(binary),[0,out,''])
            if roots:
                force=w/(name+'-force.c'); force.write_text('#define main idiom_original_main\n'+text.replace('idiom_gc_maybe_collect();','idiom_gc_collect();')+'\n#undef main\n#include <assert.h>\nint main(void) { for (int pass=0; pass<2; ++pass) { idiom_r_main(); assert(!idiom_gc_root_mark()); assert(!idiom_gc_temp_mark()); assert(!idiom_issue_top); idiom_gc_collect(); assert(!idiom_heap); } idiom_cleanup(); return 0; }\n');binary=w/(name+'-force')
                if ck(name,'forced GC compile',run('clang',*FLAGS,'-O1','-fsanitize=address,undefined','-fno-omit-frame-pointer','-I',BS/'user_runtime',force,'-o',binary),[0,'','']):ck(name,'forced GC reclamation',run(binary),[0,out*2,''])
            report=w/(name+'.json')
            if ck(name,'native semantic report',run(exe,'semantic','--expressions',src,report),[0,'','']):
                r=json.loads(report.read_text());audit(r);g=r['operation_cfg'];ck(name,'mandatory gate',g['ordinary_gate']);rr=compare(r);replays.append(dict(case=name,**rr));ck(name,'strict independent replay',rr['complete'] and rr['native_states_matched'] and not rr['violations'])
                for root in roots:
                    bid=next(b['id'] for b in r['bindings'] if b['name']==root and b['role']==('local' if name=='propagate' and root=='original' else 'parameter'));states=[s for s in g['ownership_access_states'] if s['binding']==bid];ck(name,root+' move starts live',[s['before_mask'] for s in states if s['kind']=='move'],[2]);ck(name,root+' no reset',not any(s['kind']=='reset' for s in states))
        for name,code in NEG.items():
            src=BASE/(name+'.idiom');c=w/(name+'.c');c.write_text('KEEP\n');q=run(exe,'emit',src,c);ck(name,'exact rejection',q[0]==2 and not q[1] and f'|{code}|' in q[2]);ck(name,'destination preserved',c.read_text(),'KEEP\n')
    result=dict(compiler=str(exe),parent=str(parent),checks=len(rows),passed=sum(r['passed'] for r in rows),rows=rows,replays=replays);a.output.write_text(json.dumps(result,indent=2,sort_keys=True)+'\n');print('checks',result['passed'],result['checks'],flush=True);return int(result['checks']!=result['passed'])
if __name__=='__main__':raise SystemExit(main())

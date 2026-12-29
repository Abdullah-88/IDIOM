"""Native handler-only reset admission, execution, and exact ownership-state controls."""
from __future__ import annotations
import argparse,json,tempfile,re
from pathlib import Path
from .__main__ import ROOT,BS,FLAGS
from .exception_cells_screen import LANES,run
from .operation_ownership_diff import compare

BASE=ROOT/'tests/e6b_handler_reset'
POSITIVES={'list_reset':('move reset\n',4),'mixed_state':('mixed state reset\n',6),'recursive_reset':('recursive reset\n',4)}
NEGATIVES={'shadow_reset_bad':'S0-T013','normal_path_bad':'S0-T013','before_reset_bad':'E6B-OWN001','other_binding_bad':'S0-T013','throwing_reset_bad':'E6B-OWN001'}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--compiler',required=True,type=Path);p.add_argument('--parent',required=True,type=Path);p.add_argument('--output',required=True,type=Path);a=p.parse_args();exe=a.compiler.resolve();parent=a.parent.resolve();rows=[];replays=[]
    def ck(case,test,actual,expected=True):
        ok=actual==expected;rows.append(dict(case=case,test=test,actual=actual,expected=expected,passed=ok));print('PASS' if ok else 'FAIL',case,test,flush=True);return ok
    with tempfile.TemporaryDirectory(prefix='idiom-handler-reset-') as td:
        w=Path(td)
        for name,(stdout,mask) in POSITIVES.items():
            src=BASE/(name+'.idiom');c=w/(name+'.c');old=w/(name+'-old.c');q=run(parent,'emit',src,old);ck(name,'parent rejects moved read after recovery',q[0]==2 and '|S0-T013|' in q[2] and not old.exists())
            if not ck(name,'native emission',run(exe,'emit',src,c),[0,'','']):continue
            text=c.read_text();ck(name,'one stable source cell',len(re.findall(r'idiom_gc_root\(s\d+_source_storage, idiom_gc_trace_storage_cell\);',text)),1)
            for cc,lane,extra in LANES:
                binary=w/(name+'-'+cc+'-'+lane);opt='-O1' if extra else '-'+lane
                if ck(name,cc+' '+lane+' compile',run(cc,*FLAGS,opt,*extra,'-I',BS/'user_runtime',c,'-o',binary),[0,'','']):ck(name,cc+' '+lane+' execute',run(binary),[0,stdout,''])
            force=w/(name+'-force.c');force.write_text('#define main idiom_original_main\n'+text.replace('idiom_gc_maybe_collect();','idiom_gc_collect();')+'\n#undef main\n#include <assert.h>\nint main(void) { for (int pass=0; pass<2; ++pass) { idiom_r_main(); assert(!idiom_gc_root_mark()); assert(!idiom_gc_temp_mark()); assert(!idiom_issue_top); idiom_gc_collect(); assert(!idiom_heap); } idiom_cleanup(); return 0; }\n');binary=w/(name+'-force')
            if ck(name,'forced GC compile',run('clang',*FLAGS,'-O1','-fsanitize=address,undefined','-fno-omit-frame-pointer','-I',BS/'user_runtime',force,'-o',binary),[0,'','']):ck(name,'forced GC and root/heap reclamation',run(binary),[0,stdout*2,''])
            report=w/(name+'.json')
            if ck(name,'semantic emission',run(exe,'semantic','--expressions',src,report),[0,'','']):
                r=json.loads(report.read_text());g=r['operation_cfg'];ck(name,'mandatory operation gate',g['ordinary_gate']);q=compare(r);replays.append({'case':name,**q});ck(name,'strict independent replay',q['complete'] and q['native_states_matched'] and not q['violations']);bid=next(b['id'] for b in r['bindings'] if b['name']=='source');states=[s for s in g['ownership_access_states'] if s['binding']==bid];ck(name,'exact reset before-mask',[s['before_mask'] for s in states if s['kind']=='reset'],[mask]);ck(name,'definitely live reads',[s['before_mask'] for s in states if s['kind']=='read'],[2]*sum(s['kind']=='read' for s in states))
        for name,code in NEGATIVES.items():
            src=BASE/(name+'.idiom');c=w/(name+'.c');c.write_text('KEEP\n');q=run(exe,'emit',src,c);ck(name,'precise rejection',q[0]==2 and not q[1] and f'|{code}|' in q[2]);ck(name,'destination preserved',c.read_text(),'KEEP\n')
        # Gate budget and excluded handlers must not use the relaxed join.
        src=w/'over_budget.idiom';t=(BASE/'list_reset.idiom').read_text();t=t.replace('        attempt\n',''.join(f'        create x{i} of type integer set to {i}\n' for i in range(65))+'        attempt\n',1);src.write_text(t);c=w/'over_budget.c';q=run(exe,'emit',src,c);ck('over_budget','still rejected',q[0]==2 and not c.exists())
    result={'compiler':str(exe),'parent':str(parent),'checks':len(rows),'passed':sum(r['passed'] for r in rows),'rows':rows,'operation_replays':replays};a.output.write_text(json.dumps(result,indent=2,sort_keys=True)+'\n');print('checks',result['passed'],result['checks']);return int(result['passed']!=result['checks'])
if __name__=='__main__':raise SystemExit(main())

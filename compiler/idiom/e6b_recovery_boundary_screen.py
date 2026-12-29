"""Gate admission exclusions with explicit ordinary ownership relevance."""
from __future__ import annotations
import argparse,json,subprocess,tempfile
from pathlib import Path
from .__main__ import ROOT

PREFIX='        create mutable gateProbeSource of type string set to "test"\n        create gateProbeTaken of type string set to move gateProbeSource\n        show gateProbeTaken\n'
def cases():
    # Existing explicit recovery/system/task semantics are held constant while
    # an unrelated ordinary move forces the relevance predicate to be true.
    for name,path in [('multiple_handlers','tests/e4c/multiple.idiom'),('propagate','tests/e4c/propagate.idiom'),('checked_io','tests/e4c/checked_io.idiom'),('checked_handles','tests/e6b/branch_handles.idiom'),('record_payload','tests/e5e/record_generic.idiom')]:
        s=(ROOT/path).read_text();marker='    routine main of type action implements\n';assert s.count(marker)==1
        yield name,s.replace(marker,marker+PREFIX),False
    base='module GateBoundary contains\n    routine main of type action implements\n'
    yield 'relevant_small',base+PREFIX,True
    yield 'declaration_limit',base+PREFIX+''.join(f'        create extra{i} of type integer set to {i}\n' for i in range(64)),False
    # Keep the number of local declarations low while exceeding the existing
    # concrete JNode cap. The graph report has separate bounds; admission is
    # tested only if the extended graph is available.
    yield 'node_limit',base+PREFIX+''.join('        show 1 plus 2 plus 3 plus 4 plus 5\n' for _ in range(125)),False

def run(*args):
    r=subprocess.run(list(map(str,args)),capture_output=True,text=True,timeout=45);return r.returncode,r.stdout,r.stderr

def main():
    p=argparse.ArgumentParser();p.add_argument('--compiler',type=Path,required=True);p.add_argument('--parent',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();exe=a.compiler.resolve();parent=a.parent.resolve();rows=[]
    with tempfile.TemporaryDirectory() as tmp:
        w=Path(tmp)
        for name,text,expected in cases():
            s=w/(name+'.idiom');s.write_text(text);old=w/(name+'-old.c');new=w/(name+'.c');report=w/(name+'.json');r={'case':name,'expected_gate':expected}
            p=run(parent,'emit',s,old);q=run(exe,'emit',s,new);r['parent']=p;r['candidate']=q;r['C99_parity']=p==q==(0,'','') and old.read_bytes()==new.read_bytes();r['report']=run(exe,'semantic','--expressions',s,report)
            r['actual_gate']=json.loads(report.read_text())['operation_cfg']['ordinary_gate'] if r['report'][0]==0 else None
            r['pass']=r['C99_parity'] and r['actual_gate'] is expected;rows.append(r);print(name,r['pass'],r['actual_gate'],flush=True)
    result={'compiler':str(exe),'parent':str(parent),'cases':len(rows),'passed':sum(x['pass'] for x in rows),'rows':rows};a.output.write_text(json.dumps(result,indent=2)+'\n');return int(result['passed']!=result['cases'])
if __name__=='__main__':raise SystemExit(main())

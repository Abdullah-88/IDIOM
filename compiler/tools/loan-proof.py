"""Check a compiler lexical-loan proof, including recovery transfers, before publishing emitted C."""
import argparse,json,os,runpy,subprocess,tempfile
from pathlib import Path
root=Path(__file__).resolve().parents[1]
replay=runpy.run_path(str(root/'tests/e6_r14_alias_composition/replay.py'))['replay']
def verify(j):
    if not __debug__:raise RuntimeError('ownership replay requires assertions')
    stats=replay(j)
    blocks={b['id']:b['routine'] for b in j['blocks']}
    bindings={b['id']:b['routine'] for b in j['bindings']}
    loans=j['lexical_loans']
    if not loans or len({l['id'] for l in loans})!=len(loans):raise ValueError('missing or duplicate loan')
    exceptional=0
    for loan in loans:
        site=loan['id']
        region=set(loan['active_blocks'])
        routine=bindings[loan['binding']]
        if not region or len(region)!=len(loan['active_blocks']) or site in region or any(blocks[n]!=routine for n in region|{site}):
            raise ValueError('invalid lexical loan region')
        path=loan.get('path_key','')
        if path and (not path.startswith('/') or any(not f for f in path[1:].split('/'))):
            raise ValueError('invalid ownership path')
        exits=[]
        entered=False
        for i,e in enumerate(j['edges']):
            if e['routine']!=routine:continue
            if e['from'] in region and e['to'] not in region:
                exits.append(i)
                exceptional+=bool(e['issue'])
            if e['from'] not in region and e['to'] in region:
                if e['from']!=site or e['kind']!='body':raise ValueError('control enters an inactive loan')
                entered=True
        if not entered or sorted(loan['exit_edges'])!=exits:raise ValueError('incorrect loan exit edges')
    return dict(stats,exceptional_loan_exits=exceptional)
def emit(exe,source,output):
    env=dict(os.environ,IDIOM_RUNTIME_DIR=str(root/'bootstrap/user_runtime'),IDIOM_STDLIB_DIR=str(root/'stdlib'))
    with tempfile.TemporaryDirectory(dir=output.parent) as td:
        snapshot=Path(td)/'input.idiom'
        snapshot.write_bytes(source.read_bytes())
        proof=Path(td)/'proof.json'
        generated=Path(td)/'unit.c'
        subprocess.run([exe,'semantic','--ownership-required',snapshot,proof],check=True,env=env)
        stats=verify(json.loads(proof.read_bytes()))
        subprocess.run([exe,'emit','--ownership-required',snapshot,generated],check=True,env=env)
        os.link(generated,output)
        return stats
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('compiler','source','output'):p.add_argument(name,type=Path)
    args=p.parse_args()
    try:print(json.dumps(emit(args.compiler.resolve(),args.source,args.output)))
    except (AssertionError,OSError,ValueError,KeyError,RuntimeError,subprocess.CalledProcessError) as e:p.error(str(e) or 'invalid ownership evidence')

"""All two-family graphs with four edge kinds and three-family rings.
Independently remove leaf types from the by-value dependency graph."""
import itertools,json,subprocess,sys,tempfile
import os
from pathlib import Path
exe=Path(sys.argv[1]).resolve()
root=Path(__file__).resolve().parents[2]
out=Path(sys.argv[2]).resolve()
rows=[]
def graphs():
    for kinds in itertools.product(range(4),repeat=4):
        yield 2,[(x,y,kinds[2*x+y]) for x in range(2) for y in range(2)],False
    for kinds in itertools.product(range(1,4),repeat=3):
        for reverse in [False,True]:
            yield 3,[(x,(x+1)%3,kinds[x]) for x in range(3)],reverse
def finite(n,edges):
    pending=set(range(n))
    while pending:
        leaves={x for x in pending if not any(a==x and b in pending and k==1 for a,b,k in edges)}
        if not leaves:return False
        pending-=leaves
    return True
def program(n,edges,reverse):
    names='ABC';params='TUV'
    parts=['module GraphCase contains']
    for x in sorted(range(n),reverse=reverse):
        parts.extend([f'    blueprint {names[x]} generic over {params[x]} defines',f'        property value of type {params[x]}'])
        for a,b,k in edges:
            if a==x and k:parts.append(f'        property edge{b} of type '+('list of '*(k-1))+f'{names[b]} of {params[x]}')
    parts.append('    routine main of type action implements')
    for x in range(n):
        t='list of '+names[x]+' of integer'
        parts.append(f'        create v{x} of type {t} set to empty {t}')
    return '\n'.join(parts+['        show 1',''])
def run(*args):return subprocess.run(args,capture_output=True,timeout=30)
with tempfile.TemporaryDirectory() as d:
    folder=Path(d);src=folder/'graph.idiom';c=folder/'graph.c';binary=folder/'graph'
    for n,edges,rev in graphs():
        src.write_text(program(n,edges,rev));c.write_text('keep')
        p=run(exe,'emit',src,c);ok=finite(n,edges)
        if ok:
            if not p.returncode:p=run(os.environ.get('IDIOM_CC','gcc'),'-std=c99','-pedantic-errors','-Wall','-Wextra','-Werror','-Wno-unused-function','-pthread','-I',root/'bootstrap/user_runtime',c,'-o',binary)
            if not p.returncode:p=run(binary)
            passed=p.returncode==0 and p.stdout==b'1\n'
        else:passed=p.returncode==2 and b'|S0-T012|' in p.stderr and c.read_text()=='keep'
        row=dict(edges=edges,reverse=rev,finite=ok,passed=passed)
        if not passed:row['error']=p.stderr[:240].decode();print(row,flush=True)
        rows.append(row)
out.write_text(json.dumps(rows,indent=2)+'\n')
print(len(rows),sum(r['passed'] for r in rows))
assert len(rows)==310 and all(r['passed'] for r in rows)

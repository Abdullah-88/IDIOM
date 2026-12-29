"""Two-vertex exhaustive and seeded three-vertex nominal graph test for the actual CLI."""
from pathlib import Path
import itertools,json,os,random,subprocess,sys,tempfile,concurrent.futures
ROOT=Path(__file__).resolve().parents[2]; EXE=Path(sys.argv[1]).resolve(); OUT=Path(sys.argv[2]);FLAGS=['-std=c99','-pedantic-errors','-Wall','-Wextra','-Werror','-Wno-unused-function','-pthread','-O0']
def finite(n,e):
    # direct edges only: independent transitive closure, not the native SCC algorithm
    reach=[[e[i*n+j]==1 for j in range(n)] for i in range(n)]
    for k in range(n):
        for i in range(n):
            for j in range(n):reach[i][j] |= reach[i][k] and reach[k][j]
    return not any(reach[i][i] for i in range(n))
def source(n,e,rev):
    parts=['module GeneratedFamily contains\n']
    for i in (range(n-1,-1,-1) if rev else range(n)):
        parts.extend([f'    blueprint Node{i} defines\n', '        property value of type integer\n'])
        for j in range(n):
            d=e[i*n+j]
            if d:parts.append(f'        property edge{j} of type '+('list of ' if d==2 else '')+f'Node{j}\n')
    parts.extend(['    routine main of type action implements\n','        show 123\n'])
    return ''.join(parts)
def run(args):
    p=subprocess.run(list(map(str,args)),capture_output=True,text=True,timeout=60);return [p.returncode,p.stdout,p.stderr]
rng=random.Random(4804)
cases=[(2,x,False) for x in itertools.product(range(3),repeat=4)]
# Explicit 3-node indirect ring, mixed direct/indirect ring, and direct-only cycle.
explicit=[(0,2,0,0,0,2,2,0,0),(0,1,0,0,0,1,2,0,0),(0,1,0,0,0,1,1,0,0)]
random_graphs=list(dict.fromkeys(explicit+[tuple(rng.randrange(3) for _ in range(9)) for _ in range(128)]))
cases += [(3,e,rev) for e in random_graphs for rev in (False,True)]
def one(item):
    n,e,rev=item;want=finite(n,e);row={'vertices':n,'edges':e,'reverse':rev,'finite':want,'pass':False}
    with tempfile.TemporaryDirectory() as td:
        d=Path(td);s=d/'test.idiom';c=d/'test.c';b=d/'test';s.write_text(source(n,e,rev));c.write_text('KEEP\n');q=run([EXE,'emit',s,c]);row['emit']=q
        if want and q==[0,'','']:
            row['family']='static void idiom_family_walk(' in c.read_text();row['build']=run(['gcc',*FLAGS,'-I',ROOT/'bootstrap/user_runtime',c,'-o',b]);
            if row['build']==[0,'','']:row['run']=run([b]);row['pass']=row['run']==[0,'123\n','']
        elif not want:row['pass']=q[0]==2 and q[1]=='' and q[2].startswith('IDIOM-S1|S0-T012|') and c.read_text()=='KEEP\n'
    return row
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:rows=list(pool.map(one,cases))
result={'cases':len(rows),'passed':sum(r['pass'] for r in rows),'finite':sum(r['finite'] for r in rows),'new_backend':sum(r.get('family',False) for r in rows),'results':rows};OUT.write_text(json.dumps(result,indent=2)+'\n');print({k:v for k,v in result.items() if k!='results'});print('FAILURES',[r for r in rows if not r['pass']]);sys.exit(result['passed']!=len(rows))

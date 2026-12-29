"""Executable range, integer arithmetic and atomic rejection checks."""
from pathlib import Path
import os,subprocess,sys,tempfile
exe=Path(sys.argv[1]).resolve()
here=Path(__file__).resolve().parent
root=here.parents[1]
os.environ.update(IDIOM_RUNTIME_DIR=str(root/'bootstrap/user_runtime'),IDIOM_STDLIB_DIR=str(root/'stdlib'))
def check(src,want):
    p=subprocess.run([exe,'run',src],capture_output=True,timeout=12)
    if p.returncode or p.stdout.decode().splitlines()!=list(map(str,want)):
        raise RuntimeError((src,p.returncode,p.stderr[:200],p.stdout[:200],want[:10]))
check(here/'ranges.idiom',[1,4,9,16,10,7,4,1,0,10,15])
check(here/'roots.idiom',[3037000499,9,-3,-2097152,2097151,4,5])
print('PASS roots, sum, absolute value, powers, break and continue')
head='module Test contains\n    routine main of type action implements\n'
with tempfile.TemporaryDirectory() as tmp:
    src=Path(tmp)/'test.idiom'
    out=src.with_suffix('.c')
    src.write_text(head+'''        create mutable bound of type integer set to 3
        for i of type integer from 0 plus 1 to bound loop
            set bound to 0
            for j of type integer from i down to 1 loop
                show i times 10 plus j
        show bound
''')
    check(src,[11,22,21,33,32,31,0])
    print('PASS nested dynamic bounds captured once')
    def literal(x):return str(x).replace('-','negative ')
    lo,hi=-2**63,2**63-1
    pairs=[(-3,5),(5,-3),(0,0),(lo,lo+2),(hi-2,hi),(lo,lo),(hi,hi)]
    text=head
    want=[]
    n=0
    for a,b in pairs:
        for down in [False,True]:
            for step in (1,2,5,hi):
                n+=1
                start,stop=(b,a) if down else (a,b)
                op='down to' if down else 'to'
                text+=f'        for i of type integer from {literal(start)} {op} {literal(stop)} stepping by {step} loop\n            show i\n'
                want.extend(range(start,stop-1,-step) if down else range(start,stop+1,step))
    src.write_text(text)
    check(src,want)
    print('PASS',n,'range cases including signed boundaries')
    for expr in ['1 to 4 stepping by 0','1 to 4 stepping by negative 2','1 to true','"abc" to 4','1 down 4','1 to 4 stepping 2','1 to 4 stepping by 9223372036854775808','1 to 4']:
        statement='set i to 3' if expr=='1 to 4' else 'show i'
        src.write_text(head+f'        for i of type integer from {expr} loop\n            {statement}\n')
        out.write_bytes(b'KEEP')
        p=subprocess.run([exe,'emit',src,out],capture_output=True,timeout=10)
        if p.returncode!=2 or out.read_bytes()!=b'KEEP':raise RuntimeError((expr,p))
    print('PASS eight invalid ranges and immutable binding checks')

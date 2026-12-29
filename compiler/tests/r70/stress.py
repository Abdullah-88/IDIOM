"""Check generated range loops with independent exact arithmetic and ASan/UBSan."""
import os,random,subprocess,sys,tempfile
from pathlib import Path
root=Path(__file__).resolve().parents[2]
rt=root/'bootstrap/user_runtime'
os.environ.update(IDIOM_RUNTIME_DIR=str(rt),UBSAN_OPTIONS='halt_on_error=1')
cc=os.environ.get('IDIOM_CC','gcc')
rng=random.Random(70)
limit=2**63-1
def lit(x):return str(x).replace('-','negative ')
cases=[(-limit-1,limit,limit),(limit,-limit-1,limit),(-limit-1,0,limit),(limit,0,limit)]
for _ in range(96):
    a,b=(rng.randint(-limit-1,limit) for _ in range(2))
    cases.append((a,b,rng.randint(limit//10,limit)))
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp)
    src=d/'ranges.idiom'
    out=d/'ranges.c'
    target=d/'ranges'
    lines=['module RangeChecks contains','    routine main of type action implements']
    expected=[]
    for a,b,k in cases:
        direction='down to' if a>b else 'to'
        lines.extend([f'        for i of type integer from {lit(a)} {direction} {lit(b)} stepping by {k} loop','            show i'])
        expected.extend(range(a,b-1,-k) if a>b else range(a,b+1,k))
    src.write_text('\n'.join(lines)+'\n')
    subprocess.run([Path(sys.argv[1]).resolve(),'emit',src,out],check=True,timeout=30)
    for flags in [['-O1','-fsanitize=address,undefined','-no-pie','-fno-omit-frame-pointer'],['-O3']]:
        subprocess.run([cc,'-std=c99','-pthread','-I',rt,*flags,out,'-o',target],check=True,timeout=90)
        got=subprocess.check_output([target],timeout=10)
        if list(map(int,got.splitlines()))!=expected:raise RuntimeError('range mismatch')
        print('PASS',cc,*flags,len(cases),'ranges',len(expected),'values')

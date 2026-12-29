"""Compare two independently compiled command-line applications against Python oracles."""
import math,os,random,subprocess,sys,tempfile
from pathlib import Path
exe=Path(sys.argv[1]).resolve()
root=Path(__file__).resolve().parents[2]
os.environ.update(IDIOM_RUNTIME_DIR=str(root/'bootstrap/user_runtime'),IDIOM_STDLIB_DIR=str(root/'stdlib'))
rng=random.Random(70)
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp)
    for name in ['statistics','primes']:
        subprocess.run([exe,'build',root/'examples/r70'/(name+'.idiom'),'-o',d/name],check=True,timeout=30)
    def expect(name,args,want):
        p=subprocess.run([d/name,*map(str,args)],capture_output=True,timeout=10)
        if p.returncode or p.stdout.decode().splitlines()!=want:raise RuntimeError((name,args,want,p))
    for bound in [2,3,4,9,17,31,50,100,1024,10000]:
        primes=[x for x in range(2,bound+1) if all(x%y for y in range(2,math.isqrt(x)+1))]
        expect('primes',[bound],[*map(str,primes),f'Prime count: {len(primes)}'])
    expect('primes',[],['Usage: primes LIMIT'])
    expect('primes',['oops'],['Expected an integer.'])
    expect('primes',[1],['Choose a limit between 2 and 100000.'])
    print('PASS 13 primes cases')
    for n in range(1,51):
        values=[rng.randint(-100,100) for _ in range(n)]
        seq=sorted(values)
        a,b=seq[(n-1)//2],seq[n//2]
        median=str(a) if a==b else f'({a} + {b})/2'
        expect('statistics',values,[f'Count: {n}',f'Minimum: {min(seq)}',f'Maximum: {max(seq)}',f'Sum: {sum(seq)}',f'Mean: {sum(seq)}/{n}',f'Median: {median}'])
    expect('statistics',[],['Usage: statistics INTEGER ...'])
    expect('statistics',[1,'oops',2**63],['Invalid integer at index 1.','Integer out of range at index 2.'])
    print('PASS 52 statistics cases')

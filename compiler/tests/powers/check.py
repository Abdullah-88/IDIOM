from pathlib import Path
import os,subprocess,sys,tempfile
exe=Path(sys.argv[1]).resolve()
here=Path(__file__).resolve().parent
os.environ['IDIOM_RUNTIME_DIR']=str(here.parents[1]/'bootstrap/user_runtime')
def run(*args):
    return subprocess.run([exe,*args],capture_output=True,timeout=25)
def check(src,expected):
    p=run('run',src)
    if p.returncode or p.stdout.decode().splitlines()!=list(map(str,expected)):
        raise RuntimeError((src,p.stdout[:180],p.stderr[:300]))
check(here/'demo.idiom',[8,8,512,64])
print('PASS variable powers, associativity and grouping')
with tempfile.TemporaryDirectory() as tmp:
    path=Path(tmp)/'case.idiom'
    def write(lines):
        path.write_text('module Test contains\n    routine main of type action implements\n'+''.join('        show '+line+'\n' for line in lines))
    examples=[('2 times 3 to the power of 2 plus 1',19),('mathematical (2 * 3 ^ 2 + 1)',19),
              ('mathematical(2 ^ 3 ^ 2)',512),('negative 2 to the power of 63',-2**63),
              ('mathematical((-2) ^ 63)',-2**63),('mathematical(9223372036854775807 ^ 1)',2**63-1),
              ('1 to the power of 9223372036854775807',1),('interpolate "{mathematical (2 ^ 4)}"',16)]
    for x in (0,1,2,3,10):
        for n in (0,1,2,3,6,11):
            examples.extend([(f'{x} to the power of {n}',x**n),(f'mathematical({x}^{n})',x**n)])
    write([s for s,_ in examples])
    check(path,[v for _,v in examples])
    print('PASS',len(examples),'integer and interpolation results')
    for s in ['2 ^ 3','2 to the power of','true to the power of 2','mathematical(2 ^ true)','mathematical(2 to the power of 3)','2 to power of 3']:
        write([s])
        output=path.with_suffix('.c')
        output.write_text('KEEP')
        p=run('emit',path,output)
        if p.returncode!=2 or output.read_text()!='KEEP':raise RuntimeError((s,p))
    print('PASS six invalid expressions with preserved output')
    for s,msg in [('2 to the power of negative 1','negative integer exponent'),('mathematical(2 ^ (-1))','negative integer exponent'),('2 to the power of 63','integer overflow'),('mathematical(10 ^ 19)','integer overflow')]:
        write([s])
        p=run('run',path)
        if not p.returncode or msg.encode() not in p.stderr:raise RuntimeError((s,p))
    print('PASS four checked runtime failures')
    fixtures=here.parent/'r65'
    body=(fixtures/'mixed.idiom').read_text()+(fixtures/'client.idiom').read_text().split('\n',1)[1]
    for expression in ('2 to the power of 5','mathematical(2 ^ 5)'):
        path.write_text(body.replace('and 42 and','and '+expression+' and'))
        p=run('run','--ownership-required',path)
        if p.returncode or p.stdout!=b'0\n32\n0\n-1\n0\n0\n0\n':raise RuntimeError(p)
    print('PASS both power expressions in resource call arguments')

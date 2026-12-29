"""Numerical oracle and diagnostics for the R70 numeric preview."""
import math, os, subprocess, sys, tempfile
from pathlib import Path
here=Path(__file__).resolve().parent
root=here.parents[1]
exe=Path(sys.argv[1]).resolve()
cc=os.environ.get('IDIOM_CC','gcc')
rt=root/'bootstrap/user_runtime'
os.environ.update(IDIOM_RUNTIME_DIR=str(rt),IDIOM_STDLIB_DIR=str(root/'stdlib'))
os.environ.pop('IDIOM_DIAGNOSTICS',None)
def call(*args,**kw):
    return subprocess.run(args,timeout=30,capture_output=True,text=True,**kw)
def run(src):
    p=call(exe,'run',src)
    if p.returncode:raise RuntimeError((src,p.stderr))
    return p.stdout.splitlines()
assert run(here/'loops.idiom')==['1','4','7','10','0','4','2','12']
assert run(here/'scalars.idiom')==['19.6349540849362','12.25','2.5','-3','2.5','Area: 19.6349540849362']
print('PASS real bindings, routine, promotion, interpolation, captured step and indices')
examples=root/'examples/numeric'
assert run(examples/'circle.idiom')==['Area: 19.6349540849362','Circumference: 15.707963267949']
assert run(examples/'temperature.idiom')==[f'{c} C = {c*9//5+32} F' for c in range(-20,41,10)]
assert run(examples/'trigonometry.idiom')[-1]=='3: sin(90 degrees) = 1'
print('PASS three example applications')
header='module Numeric contains\n    routine main of type action implements\n'
with tempfile.TemporaryDirectory() as tmp:
    src=Path(tmp)/'checks.idiom'
    c=src.with_suffix('.c')
    cases=[('pi',math.pi),('euler',math.e),('2.0 ^ (-2)',0.25),('9 ^ 0.5',3),
           ('asInteger(-7.9)',-7),('asReal(3)/2',1.5),('3/2',1),('0.125 * 4 + 2',2.5),
           ('round(-2.5)',-3),('round(2.5)',3),('ln(exp(1.5))',1.5),('cbrt(-27)',-3)]
    for name,fn in [('sin',math.sin),('cos',math.cos),('tan',math.tan),('abs',abs),('floor',math.floor),('ceil',math.ceil),('exp',math.exp),('ln',math.log),('log10',math.log10),('sqrt',math.sqrt)]:
        for x in (0.1,0.25,0.5,1.0,2.0,4.75):
            cases.append((f'{name}({x})',fn(x)))
    src.write_text(header+''.join(f'        show mathematical({s})\n' for s,v in cases))
    emit=call(exe,'emit',src,c)
    assert emit.returncode==0,emit
    for opt in ['-O0','-O3']:
        target=src.with_suffix('.bin')
        p=call(cc,'-std=c99',opt,'-pthread','-I',rt,c,'-lm','-o',target)
        assert p.returncode==0,p
        actual=call(target)
        assert actual.returncode==0 and len(actual.stdout.splitlines())==len(cases)
        for (expr,want),got in zip(cases,actual.stdout.splitlines()):
            assert math.isclose(float(got),want,abs_tol=1e-13,rel_tol=1e-13),(expr,want,got)
        print('PASS',cc,opt,len(cases),'numerical results')
    for expr,msg in [('1.0 / 0','division by zero'),('sqrt(-1)','domain'),('ln(0)','domain'),('asInteger(9223372036854775808.0)','out of range'),('exp(1000)','overflow')]:
        src.write_text(header+f'        show mathematical({expr})\n')
        p=call(exe,'run',src)
        assert p.returncode and msg in p.stderr,p
    for step in ['0','negative 1']:
        src.write_text(header+f'        create size of type integer set to {step}\n        for i of type integer from 4 down to 1 stepping by size loop\n            show i\n')
        p=call(exe,'run',src)
        assert p.returncode and 'range step must be positive' in p.stderr,p
    print('PASS seven checked runtime errors')
    for expr in ['3.5 plus true','mathematical(sin(true))','mathematical(2.0 % 1)','mathematical(2.5 + "x")']:
        src.write_text(header+f'        show {expr}\n')
        c.write_text('KEEP')
        p=call(exe,'emit',src,c,env=dict(os.environ,IDIOM_DIAGNOSTICS='human'))
        assert p.returncode==2 and 'line 3, column' in p.stderr and 'Type mismatch' in p.stderr and c.read_text()=='KEEP',p
    print('PASS readable diagnostics and atomic rejection')
    src.write_text(header+'''        create strideValue of type integer set to 2
        for i of type integer from 7 down to 0 stepping by strideValue loop
            show i
        create mutable names of type list of string set to list of string containing "A"
        append "B" into names
        for every entry of type string in names with index idx of type integer loop
            show interpolate "{idx} {entry}"
''')
    assert run(src)==['7','5','3','1','0 A','1 B']
    valid=src.read_text()
    for a,b in [('with index idx','with index entry'),('stepping by strideValue','stepping by 2.5'),('show interpolate "{idx} {entry}"','set idx to 4')]:
        src.write_text(valid.replace(a,b))
        c.write_text('KEEP')
        p=call(exe,'emit',src,c)
        assert p.returncode==2 and c.read_text()=='KEEP',p
    print('PASS descending step, indexed strings, duplicate and immutable indices, step type')

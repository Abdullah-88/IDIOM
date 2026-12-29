from pathlib import Path
import tempfile,sys,subprocess as sp,os
root=Path(__file__).resolve().parents[2]
text=(root/'examples/r93/expression.idiom').read_text()
a='integer from argument at index 0'
b='integer from argument at index 1'
formula=f'({a} minus {b}) times 3 plus 7'
assert formula in text
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp)
    unit=d/'trial.idiom'
    out=d/'program.c'
    for expression,op in [(formula,lambda x,y:(x-y)*3+7),(f'{a} minus {b} times 3 plus 7',lambda x,y:x-y*3+7),(f'{a} minus {b} minus 1',lambda x,y:x-y-1)]:
        unit.write_text(text.replace(formula,expression))
        sp.run([sys.argv[1],'emit','--ownership-required',unit,out],check=True)
        code=out.read_text()
        marker='physical86[1]=s[0];'
        assert marker in code
        out.write_text(code.replace(marker,marker+'printf("index=%u\\n",(unsigned)s[0]);'))
        exe=d/'probe'
        sp.run([os.environ.get('IDIOM_CC','cc'),'-std=c99','-pthread','-I',root/'bootstrap/user_runtime',out,'-lm','-o',exe],check=True)
        for x,y in [(0,1),(4,2),(10**18-1,17)]:
            for count in (2,3,5,11):
                args=[str(x),str(y)]+['0']*(count-2)
                p=sp.run([exe,*args],capture_output=True,timeout=5)
                assert p.stdout.splitlines()[0]==f'index={op(x,y)%count}'.encode(),p
                if op(x,y)%count==0:
                    assert p.returncode==1 and b"aliased mutex arguments" in p.stderr,p
                else:
                    assert p.returncode==0 and not p.stderr,p
        for args in [('1',),('x','3'),('1','-1')]:
            assert sp.run([exe,*args],capture_output=True,timeout=5).returncode
    for bad in [f'({a}',f'{a} plus',f'{a} times 100000000',a[:-1]+'64','1 plus 1',a+' plus unknown',f'{a} plus '*20+a]:
        unit.write_text(text.replace(formula,bad))
        out.write_text('keep')
        p=sp.run([sys.argv[1],'emit','--ownership-required',unit,out],capture_output=True)
        assert p.returncode and out.read_text()=='keep',bad
    print('PASS 36 selector values, precedence, 9 bad runtime inputs, 7 invalid expressions')

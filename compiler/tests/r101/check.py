import os,sys,tempfile,subprocess as sp
from pathlib import Path
root=Path(__file__).resolve().parents[2]
examples=root/'examples/r101'
exe,cc=sys.argv[1:]
env=dict(os.environ,IDIOM_CC=cc,ASAN_OPTIONS='detect_leaks=0:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1')
def run(*args,fail=False):
    r=sp.run(args,capture_output=True,timeout=60,env=env)
    assert (r.returncode>0 if fail else not r.returncode),(args[:4],r.returncode,r.stderr[:500])
    assert b'Sanitizer' not in r.stderr and b'runtime error:' not in r.stderr,r.stderr
    return r.stdout
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp)
    src=d/'program.idiom'
    def build(text):
        src.write_text(text)
        code=d/'unit.c'
        code.unlink(missing_ok=True)
        run(exe,'emit','--ownership-required',src,code)
        run(cc,'-I',root/'bootstrap/user_runtime','-std=c99','-O1','-no-pie','-pthread','-fsanitize=address,undefined',code,'-lm','-o',d/'app')
        return d/'app'
    graph=(examples/'graph.idiom').read_text()
    unit=build(graph)
    args=[':'+str(i) for i in range(130)]+['0,129:end']
    def packet(x):return (f'parent\n1\n{x}\n0\n'*2+f'{x}\n0\n').encode()
    assert run(unit,*args)==b''.join(packet(str(i)) for i in range(130))+packet('end')
    print('PASS locked runtime dependency graph across three scheduling waves')
    large=(root/'examples/r85/tree.idiom').read_text()
    line='        append parent into branches\n'
    large=large.replace(line,line*130)
    unit=build(large)
    assert run(unit,'A')==b'parent\n1\nA\n0\nparent\n131\nA\n0\n'+b'parent\n1\nA\n0\n'*130
    print('PASS recursive snapshot of 131 records including nested lists')
    channel=(examples/'channel.idiom').read_text()
    assert run(exe,'run',examples/'channel.idiom').splitlines() in ([b'0',b'42',b'ready'],[b'1',b'42',b'ready'],[b'2',b'42',b'ready'])
    only=channel.replace('            show await','            cancel all requests\n            show await').replace('            await all requests within 2000 milliseconds\n','')
    assert run(build(only))==b'2\n42\n'
    assert run(build(only.replace('send 42 into inbox','send 42 into inbox\n            send 13 into inbox\n            send 6 into inbox')))==b'channel full\n'
    src.write_text(only.replace('create result of type integer','create result'))
    run(exe,'check',src,fail=True)
    print('PASS DNS, process and channel readiness, channel winner, capacity rollback and explicit types')
    assert run(exe,'run',examples/'dispose.idiom')==run(exe,'run',root/'examples/r98/actions.idiom')
    src.write_text((examples/'dispose.idiom').read_text().replace('perform flushData taking ready','perform releaseData taking ready'))
    run(exe,'check',src,fail=True)
    tree=examples/'recovery.idiom'
    output=run(build(tree.read_text()),'/dev/zero','/dev/null/missing')
    assert output==b'skipped\nsecond skipped\ntrue\nfalse\n2\n0\n-1\n0\n0\n-1\n',output
    print('PASS composed disposer actions, cycle refusal and two transactional loops')
    contract=d/'choice'
    run(exe,'borrow-export',examples/'export.idiom',contract)
    run(exe,'borrow-use',contract,root/'examples/r98/client.idiom','build',d/'reader')
    assert run(d/'reader')==b'0\n' and run(d/'reader','x')==b'-1\n'
    src.write_text((examples/'export.idiom').read_text().replace('export chooseInput','export missing'))
    run(exe,'borrow-export',src,d/'wrong',fail=True)
    assert not (d/'wrong').exists()
    print('PASS explicit lifetime export, consumer binding and wrong export refusal')
    expr=[sys.executable,root/'tools/expression101.py','export']
    for i,(expression,want) in enumerate([('2 to the power of 3 modulo 5',3),('13 divided by 3',4),('2 to the power of 2 to the power of 2',16),('1 divided by 0',None),('100 to the power of 2',None)]):
        archive=d/f'bound{i}'
        run(*expr,expression,archive)
        dest=d/f'spec{i}'
        run(exe,'specialize-bound',archive,'--','borrow-export',root/'examples/r99/select.template',dest,fail=want is None)
        assert dest.exists()==(want is not None)
        if want is not None:
            run(exe,'borrow-use',dest,root/'examples/r98/client.idiom','build',d/f'app{i}')
            assert run(d/f'app{i}',*['x']*want)==b'0\n'
            assert run(d/f'app{i}',*['x']*(want+1))==b'-1\n'
    print('PASS binary quotient, remainder and right-associative powers, zero divisor and overflow')

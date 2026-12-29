from pathlib import Path
import subprocess as sp,sys,tempfile,os
root=Path(__file__).resolve().parents[2]
src=root/'examples/r98'
exe,cc=sys.argv[1:]
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp)
    unit=d/'main.idiom'
    assert sp.check_output([exe,'run',src/'actions.idiom'])==sp.check_output([exe,'run',root/'examples/r97/guard.idiom'])
    for repeats in (7,26):
        line='        send all items from reverse of combined into outgoing\n'
        unit.write_text((src/'records.idiom').read_text().replace(line,line*repeats))
        sp.run([exe,'emit','--ownership-required',unit,d/'generated.c'],check=True)
        sp.run([cc,'-std=c99','-O1','-pthread','-fsanitize=address,undefined','-no-pie','-I',root/'bootstrap/user_runtime',d/'generated.c','-lm','-o',d/'app'],check=True)
        env=dict(os.environ,ASAN_OPTIONS='detect_leaks=0:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1')
        result=sp.check_output([d/'app','leaf'],env=env,timeout=10)
        assert result==(b'parent\n1\nleaf\n0\n'*2+b'leaf\n0\n')*repeats
        print('PASS',repeats*10,'managed field transfers')
    assert sp.check_output([exe,'run',src/'tree.idiom','--','/dev/null','/dev/zero'])==b'true\nfalse\n2\n1\n-1\n0\n0\n-1\n'
    print('PASS multiple disposer actions and recursive metadata')

"""Verify typed group emission and both commit and recovery after acquisition failure."""
import os,sys,subprocess as sp,tempfile
from pathlib import Path
root=Path(__file__).resolve().parents[2]
code=(root/'examples/r84/group.idiom').read_text()
env=dict(os.environ,ASAN_OPTIONS='detect_leaks=0:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1')
exe,cc=sys.argv[1:]
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp)
    unit=d/'test.idiom'
    for i,target in enumerate(['','replacement','alternate']):
        source=code
        if target:
            start=code.index('open at "',code.index('create '+target))+len('open at "')
            source=code[:start]+'/dev/null/missing'+code[code.index('"',start):]
        unit.write_text(source)
        emitted=d/f'case{i}.c'
        sp.run([exe,'emit','--ownership-required',unit,emitted],check=True,timeout=30)
        generated=emitted.read_text()
        assert 'idiom_rabi_replace_group(pending83,targets84,families87,2)' in generated
        assert 'idiom_rabi_replace84(pending83' not in generated
        sp.run([cc,'-std=c99','-O1','-pthread','-fsanitize=address,undefined','-no-pie','-I',root/'bootstrap/user_runtime',emitted,'-lm','-o',d/'test'],check=True,timeout=90)
        for _ in range(5):
            p=sp.run([d/'test'],env=env,capture_output=True,timeout=8)
            expected=b'0\n0\n-1\n' if target else b'-1\n0\n'
            assert p.returncode==0 and not p.stderr and p.stdout==expected,(target,p)
    print('PASS',cc,'typed two-owner emission, atomic commit, failure at each acquisition and handler-visible old resources')

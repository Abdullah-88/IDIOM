import os,subprocess,sys,tempfile
from pathlib import Path
exe=Path(sys.argv[1]).resolve()
root=Path(__file__).resolve().parents[2]
os.environ.update(IDIOM_RUNTIME_DIR=str(root/'bootstrap/user_runtime'),IDIOM_STDLIB_DIR=str(root/'stdlib'))
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp)
    source=d/'src/lib'
    source.mkdir(parents=True)
    original=(root/'examples/positive/01_hello.idiom').read_bytes().rstrip()+b'   \n'
    path=source/'hello.idiom'
    path.write_bytes(original)
    cmd=[sys.executable,root/'tools/format-tree.py',exe,d/'src',d/'out']
    invalid=source/'invalid.idiom'
    invalid.write_bytes(b'not a program\n')
    assert subprocess.run(cmd,capture_output=True).returncode and not (d/'out').exists()
    invalid.unlink()
    subprocess.run(cmd,check=True)
    assert path.read_bytes()==original
    assert subprocess.run(cmd,capture_output=True).returncode
    clean=d/'out/lib/hello.idiom'
    assert clean.read_bytes()==original.rstrip()+b'\n'
    subprocess.run([exe,'debug','--build',clean,d/'debug'],check=True)
    program=d/'debug/program'
    assert b'.debug_info' in subprocess.check_output(['readelf','-S',program])
    assert subprocess.check_output([program])==subprocess.check_output([exe,'run',clean])
    print('PASS format rollback, idempotence, DWARF and debug execution')

"""R84 compiler integration."""
import json,sys,subprocess as sp,tempfile
from pathlib import Path
root=Path(__file__).resolve().parents[2]
src=root/'examples/r84'
exe=Path(sys.argv[1]).resolve()
def run(*args,fail=False):
    p=sp.run([exe,*args],text=True,timeout=45,capture_output=True)
    assert p.returncode in ((2,3) if fail else (0,)),(args,p.returncode,p.stderr[:300])
    return p.stdout
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp)
    unit=d/'bad.idiom'
    out=d/'output'
    def reject(s):
        unit.write_text(s)
        out.write_bytes(b'keep')
        for args in ([],['--ownership-required']):
            run('emit',*args,unit,out,fail=True)
            assert out.read_bytes()==b'keep'
    f=src/'pool.idiom'
    run('semantic','--resource-cfg-check',f,out)
    assert json.loads(out.read_text())['mutex_pool_minimum']==2
    pool=d/'pool'
    run('build',f,'-o',pool)
    for n in (0,1,2,3,63,64,65):
        result=sp.run([pool,*(['x']*n)],timeout=8,capture_output=True)
        if 2<=n<=64:assert result.returncode==0 and result.stdout==b'1\n2\n'*2
        else:assert result.returncode and not result.stdout and b'out of range' in result.stderr
    reject(f.read_text().replace('index 1','index 0'))
    reject(f.read_text().replace('index 1','index 64'))
    print('PASS runtime pool allocation, alias and capacity checks')
    bundle=d/'debug'
    run('debug','--build',f,bundle)
    gdb=run('debug','--breakpoints',bundle).splitlines()
    lldb=run('debug','--lldb-breakpoints',bundle).splitlines()
    assert gdb and [x.split(':')[-1] for x in gdb]==[x.split()[-1] for x in lldb]
    print('PASS matching LLDB and GDB locations')
    f=src/'group.idiom'
    assert run('run',f)=='-1\n0\n'
    unit.write_text(f.read_text().replace('alternate of type FileResource set to read resource open at "/dev/zero"','alternate of type FileResource set to read resource open at "/dev/null/missing"'))
    assert run('run',unit)=='0\n0\n-1\n'
    for a,b in [('set backup','set stable'),('move alternate','move replacement'),('mutable backup','backup'),('set backup','show "late"\n                set backup')]:
        reject(f.read_text().replace(a,b))
    print('PASS two-file publication, failure on second open and four rejected transfers')
    f=src/'fields.idiom'
    run('semantic','--resource-cfg-check',f,out)
    assert json.loads(out.read_text())['worker_issue_fields']==['message','code','retry','origin']
    assert run('run',f,'--','a','b')=='publisher\nstop\n2\ntrue\n'
    for a,b in [('retry from','missing from'),('and true','and 1'),('code of type integer','code of type string'),('retry of type','code of type'),(' and "publisher"','')]:
        reject(f.read_text().replace(a,b))
    print('PASS ordered issue projections, dynamic integer field, arity and type refusals')
    f=src/'events.idiom'
    assert run('run',f)=='127.0.0.1\nprocess timeout\n'
    unit.write_text(f.read_text().replace('taking "30"','capturing output taking "30"'))
    assert run('run',unit)=='127.0.0.1\nprocess timeout\n'
    for a,b in [('25 milliseconds','0 milliseconds'),('2000 milliseconds','-1 milliseconds'),('await process','cancel process')]:
        reject(f.read_text().replace(a,b))
    print('PASS DNS wakeup, child completion and pipe timeouts, invalid deadline refusals')

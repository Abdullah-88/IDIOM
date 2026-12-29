"""R82 compiler integration."""
import json,sys,subprocess as sp,tempfile
from pathlib import Path
root=Path(__file__).resolve().parents[2]
src=root/'examples/r82'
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
    f=src/'sections.idiom'
    assert run('run',f)=='1\n2\n0\n'*3
    run('semantic','--resource-cfg-check',f,out)
    assert [int(node['dependencies'],16) for node in json.loads(out.read_text())['graph_nodes']]==[0,1,3]
    for old,new in [('under lock writer','under lock reader under lock reader'),('under shared lock reader','under shared lock unknown'),('moved and entries','moved and indexData'),('under lock writer','under lock'),('            send 2 into outgoing\n','')]:
        reject(f.read_text().replace(old,new))
    bundle=d/'debug'
    run('debug','--build',f,bundle)
    for row in [3,5,7]:
        assert 'under ' in run('debug','--source',bundle,str(row))
    unit.write_text(f.read_text().rstrip()+'   ')
    diff=sp.run([exe,'fmt','--diff',unit],text=True,capture_output=True,timeout=30)
    assert diff.returncode==1 and '@@' in diff.stdout and unit.read_text().endswith('   '),diff
    assert run('fmt','--diff',f)==''
    print('PASS section transitions, alias conflicts, debug rows and non-writing format diff')
    f=src/'managed.idiom'
    assert run('run',f,'--','one','two')=='one\n[10]\ntwo\n[10, 20]\n'
    assert run('run',f,'--','one')=='missing channel argument\n'
    reject(f.read_text().replace('samples as values','samples as gate'))
    reject(f.read_text().replace('append 20','append "bad"'))
    reject(f.read_text().replace('type TaskFailure','type AsyncFailure'))
    print('PASS managed lists, argument payloads, disjoint snapshots, atomic typed failure')
    f=src/'selectors.idiom'
    for args,expected in [([], '0\n-1\n'),(['--','x'],'-1\n-1\n'),(['--','x','y'],'-1\n0\n')]:
        assert run('run',f,*args)==expected
    for owner in ['leftFile','rightFile']:
        reject(f.read_text().replace('create other',f'show read resource close at {owner}\n            create other'))
    reject(f.read_text().replace('is 2 then','is unknown then'))
    print('PASS independent immutable borrowed selectors and per-arm invalidation')
    f=src/'preserve.idiom'
    assert run('run',f)=='0\n0\n'
    run('semantic','--resource-cfg-check',f,out)
    joins=[op for op in json.loads(out.read_text())['operations'] if op['op']=='recovery-join']
    assert len(joins)==1 and joins[0]['before']==joins[0]['after'] and int(joins[0]['after'],16)==1
    unit.write_text(f.read_text().replace('/dev/null/missing','/dev/null'))
    assert run('run',unit)=='-1\n0\n'
    reject(f.read_text().replace('perform inspectFile taking stable','show read resource close at stable',1))
    reject(f.read_text().replace('perform inspectFile taking stable','perform inspectFile taking temporary',1))
    unit.write_text(f.read_text().replace('                perform inspectFile taking stable','                create failedAgain of type FileResource set to read resource open at "/dev/null/again"\n                perform inspectFile taking failedAgain'))
    assert run('run',unit)=='outer\n'
    print('PASS preserved live file, success and failure joins, invalid consumption, cascading unwind')
    f=src/'interactive.idiom'
    assert run('run',f,'--','hello ','world')=='hello world'
    assert run('run',f)=='missing process argument\n'
    for old,new in [('with interactive input',''),('read from process worker','read from process absent'),('await process worker','write argument at index 1 into process worker\n            await process worker'),('await process worker','await process worker\n            read from process worker')]:
        reject(f.read_text().replace(old,new))
    f=src/'address.idiom'
    assert run('run',f)=='127.0.0.1\n'
    reject(f.read_text().replace('of type string','of type integer'))
    reject(f.read_text().replace('show address','await resolution lookup'))
    print('PASS interactive process exchange, closed and stale streams, typed DNS result')
    store=d/'store';cache=d/'cache';store.mkdir();cache.mkdir()
    unit.write_bytes((root/'examples/r80/descend.idiom').read_bytes())
    run('resource-binary-template',unit,store,'descend')
    unit.unlink()
    record=store/'descend.idt';raw=record.read_bytes()
    assert b'IDIOM-BINARY-2' in raw and all(w not in raw for w in [b'Countdown',b'remaining',b'moved',b'routine',b'give back'])
    binding='descend:Count=integer,Owned=FileResource'
    plan=d/'descend.idsp'
    run('resource-contract',store,plan,'descend',binding)
    path=Path(run('resource-consume',store,cache,plan).strip())
    run('resource-specialize',store,cache,'descend',binding.replace('Count=integer','Count=FileResource'),fail=True)
    for data in [raw[:-1],raw+b'x',raw[:65]+bytes(5)]:
        record.write_bytes(data)
        run('resource-consume',store,cache,plan,fail=True)
    record.unlink()
    run('resource-link',root/'examples/r80/client.idiom',path,d/'exe','descend')
    assert sp.check_output([d/'exe'],timeout=5)==b'0\n'
    print('PASS source-free recursive binary template, archive corruption refusal and standalone object link')

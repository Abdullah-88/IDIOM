"""End-to-end checks. Run with a freshly built R76 executable."""
import os,sys,subprocess as sp,tempfile,json,shutil,re
from pathlib import Path
root=Path(__file__).resolve().parents[2]
src=root/'examples/r76'
exe=Path(sys.argv[1]).resolve()
def run(*cmd,rc=0,**kw):
    p=sp.run(cmd,timeout=90,capture_output=True,text=True,**kw)
    if rc is None:
        assert p.returncode in (2,3),(cmd,p.returncode,p.stdout,p.stderr)
    else:
        assert p.returncode==rc,(cmd,p.returncode,p.stderr[:480],p.stdout[:300])
    return p.stdout if not p.returncode else p.stderr
def test(name,expected):
    unit=src/(name+'.idiom')
    actual=run(exe,'run',unit)
    assert actual==expected,(name,actual,expected)
    return unit.read_text()
def reject(text,code=None):
    unit=d/'negative.idiom'
    unit.write_text(text)
    c=d/'kept.c'
    for flags in ([],['--ownership-required']):
        c.write_bytes(b'prior output')
        error=run(exe,'emit',*flags,unit,c,rc=2)
        assert c.read_bytes()==b'prior output'
        if code: assert code in error,error
def proof(name):
    path=d/'proof.json'
    run(exe,'semantic','--resource-cfg-check',src/(name+'.idiom'),path)
    return json.loads(path.read_text())
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp)
    v=test('views','0\n0\n0\n')
    decisions=proof('views')['typed_decisions']
    roots=[r['binding'] for r in decisions if r['op']=='view']
    assert len(roots)==3 and roots[1]==roots[2] and roots[0]!=roots[1]
    assert roots==[r['binding'] for r in decisions if r['op']=='view-end']
    bad=v.replace('perform forwardFile taking second','show read resource close at first')
    reject(bad,'E6B-REF002|13|17')
    assert 'line 13, column 17' in run(exe,'check',d/'negative.idiom',env=dict(os.environ,IDIOM_DIAGNOSTICS='human'),rc=2)
    for a,b in [('create first','create mutable first'),('borrowed FileResource set to first','borrowed TcpResource set to first'),
                ('set to first','set to missing'),('show read resource close at source','show read resource byte at second'),
                ('perform forwardFile taking second','show read resource close at source'),
                ('input of type borrowed FileResource','input of type FileResource'),
                ('of type borrowed FileResource set to first','set to first'),
                ('set to first','set to read resource open at "/dev/zero"'),
                ('create second','create first'),('set to first','set to second')]:
        assert a in v
        reject(v.replace(a,b))
    print('PASS canonical borrowing, scoped expiry, forwarded parameter, 11 negative programs and human diagnostic')
    t=(root/'examples/r70/messages.idiom').read_text()
    for a,b in [('produce taking messages','produce taking worker'),('produce taking messages','produce taking messages and messages'),
                ('create message of','create worker of'),('create status of','create message of'),('integer set to join','string set to join'),
                ('integer set to receive','string set to receive'),('create message of','create mutable message of'),
                ('create messages of','create mutable messages of'),('channel of integer set','channel of string set'),
                ('create status of type integer set to join task worker','cancel task worker')]:
        reject(t.replace(a,b))
    reject(t.replace('integer set to receive','string set to receive'),'E6C-SCOPE001|8|13')
    print('PASS task argument, channel, duplicate, mutability, cancellation and result validation')
    e=test('equality','true\nfalse\n')
    test('sets','true\n1\n2\n1\n1\nApple\nPear\n1\n-1\n-1\n')
    for a,b in [('rhs of type Self','rhs of type integer'),('rhs of type Product','rhs of type string'),
                ('value and wanted then','value and 3 then'),('value and wanted then','value then'),
                ('containsValue of type Product taking','containsValue taking'),('giving back boolean\n','giving back integer\n')]:
        assert a in e
        reject(e.replace(a,b))
    print('PASS binary Self comparison, imported constrained set algebra and six contract/type rejections')
    recovery=test('recovery','0\ncannot open file\n0\n0\n')
    ops=proof('recovery')['typed_decisions']
    before=[(x['site'],x['binding']) for x in ops if x['op']=='precommit-retain']
    after=[(x['site'],x['binding']) for x in ops if x['op']=='postcommit-unwind']
    assert before==after and len(before)==2
    reject(recovery.replace('input and localView','witness and localView'))
    reject(recovery.replace('show read resource close at witness','show read resource close at input'))
    test('processes','true\n1\nfalse\n-1\ntrue\n0\n')
    print('PASS two-frame failure, borrowed witness, retry and separate process exit and spawn failure')
    locks=test('locks','0\n0\n0\n')
    nodes=proof('locks')['graph_nodes']
    assert [int(x['dependencies'],16) for x in nodes]==[0,0,3,4]
    assert [x.get('access') for x in nodes]==['shared','shared',None,'shared']
    reject(locks.replace('entries and indexData','entries and entries'))
    reject(locks.replace('shared lock','shared'))
    record=test('records','ready\n0\n1\nready\n0\n10\nready\n0\n100\n')
    reject(record.replace('body as copied','body as view'))
    reject(record.replace('label as title','label as saved'))
    print('PASS graph readers, exclusive dependency barrier, nested immutable field snapshots and loan rejection')
    store=d/'objects'
    store.mkdir()
    providers=root/'examples/r75/providers'
    for name,dep in [('identity',[]),('relay',['identity']),('observe',['relay'])]:
        template=d/(name+'.idiom')
        folder=src if name=='observe' else providers
        template.write_text((folder/template.name).read_text())
        concrete='FileResource,FileResource' if name=='observe' else 'FileResource'
        run(exe,'resource-pack',template,store,name,'--type='+concrete,*dep)
        template.unlink()
    client=providers/'client.idiom'
    # A second specialization consumes a file and borrows a TCP stream.
    stream_store=d/'stream_store'
    shutil.copytree(store,stream_store)
    for path in stream_store.glob('observe.*'):path.unlink()
    run(exe,'resource-pack',src/'observe.idiom',stream_store,'observe','--type=FileResource,TcpResource','relay')
    run(exe,'resource-link',client,stream_store,d/'bad-family','observe',rc=None)
    assert not (d/'bad-family').exists()
    run(exe,'resource-link',client,store,d/'client','observe')
    assert run(d/'client')=='0\n-1\n0\n0\n'
    for file in ('identity.o','relay.r60'):
        obj=store/file
        data=obj.read_bytes()
        obj.write_bytes(data+b'X')
        run(exe,'resource-link',client,store,d/'bad','observe',rc=None)
        assert not (d/'bad').exists()
        obj.write_bytes(data)
    run(exe,'resource-pack',providers/'identity.idiom',store,'identity','--type=integer',rc=None)
    print('PASS native generic bodies, deleted provider sources, transitive linking and modified object/interface rejection')
    project=d/'sample'
    project.mkdir()
    (project/'idiom.toml').write_text('')
    (project/'src').mkdir()
    source=project/'src/main.idiom'
    old='module Hello contains\n    routine main of type action implements\n        show    "Hi"\n'
    source.write_text(old)
    assert '+        show "Hi"' in run(exe,'format','--diff',cwd=project)
    assert source.read_text()==old
    run(exe,'format',cwd=project)
    assert run(exe,'format','--diff',cwd=project)==''
    run(exe,'format','--check',cwd=project)
    bundle=d/'dbg'
    run(exe,'debug','--build',src/'views.idiom',bundle)
    lines=run(exe,'debug','--lines',bundle)
    m=re.search(r'source[.]idiom\s+3\s+(0x[a-f0-9]+)',lines)
    assert m and 'source.idiom:3' in run(exe,'debug','--locate',bundle,m[1]),lines[-300:]
    run(exe,'debug','--locate',bundle,'invalid',rc=3)
    print('PASS non-writing project format diff and native static DWARF source lookup')

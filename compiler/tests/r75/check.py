"""Application and admission tests for the packaged R75 compiler."""
import csv,io,json,os,random,shutil,subprocess as sp,sys,tempfile
from pathlib import Path
root=Path(__file__).resolve().parents[2]
exe=Path(sys.argv[1]).resolve()
src=root/'examples/r75'
def run(*argv,rc=0,**kw):
    p=sp.run(argv,capture_output=True,timeout=100,text=True,**kw)
    assert p.returncode==rc,(argv,p.returncode,p.stdout[:300],p.stderr[:500])
    return p.stdout
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp)
    def reject(text):
        f=d/'negative.idiom'
        out=d/'negative.c'
        f.write_text(text)
        out.write_bytes(b'old')
        for extra in ([],['--ownership-required']):
            run(exe,'emit',*extra,f,out,rc=2)
            assert out.read_bytes()==b'old'
    for name,expected in [('fields','5\n7\n'),('recovery','11\n4\n')]:
        f=src/(name+'.idiom')
        assert run(exe,'run',f)==expected
        stats=json.loads(run(sys.executable,root/'tools/loan-proof.py',exe,f,d/(name+'.c')))
        assert stats['field_states']>0 and stats['exceptional_loan_exits']==int(name=='recovery')
        base=f.read_text()
        for old,new in [('second_value from pair_value as','first_value from pair_value as'),('second_value from pair_value as','pair_value as'),('show first_value from pair_value','show first_loan')]:
            assert old in base
            reject(base.replace(old,new))
    reject(base.replace('set first_loan to 11','show second_loan'))
    reject(base.replace('verify second_loan is 4','set second_loan to 9'))
    print('PASS disjoint field mutation, recovery and 8 overlapping, escaped or shared-write rejections',flush=True)
    assert run(exe,'run',src/'keyed.idiom')=='2\n8\n1\n2\n'
    reject((src/'keyed.idiom').read_text().replace('putKey of type integer taking','putKey taking'))
    reject((src/'keyed.idiom').read_text().replace('and origin and 8','and origin and "8"'))
    print('PASS record keys and two explicit value types without pre-generation',flush=True)
    calc=d/'calculator'
    run(exe,'build',src/'calculator.idiom','-o',calc)
    rng=random.Random(75)
    cases=[('power',-2,63,-2**63),('power',0,0,1),('power',2,63,None),('divide',-2**63,-1,None),('divide',4,0,None),('power',5,-2,None),('power',1,2**63-1,1),('subtract',-2**63,1,None)]
    for _ in range(30):
        x=rng.randrange(-1000000,1000000)
        y=rng.randrange(1,45)
        q=(abs(x)//y)*(-1 if x<0 else 1)
        for op,want in [('power',x**y),('multiply',x*y),('add',x+y),('subtract',x-y),('divide',q),('remainder',x-y*q)]:
            cases.append((op,x,y,want if -2**63<=want<2**63 else None))
    for op,x,y,want in cases:
        result=run(calc,op,str(x),str(y)).strip()
        assert result==(str(want) if want!=None else 'Unknown operation, invalid domain or overflow'),(op,x,y,result,want)
    print('PASS',len(cases),'integer calculator exact comparisons',flush=True)
    stock=d/'report'
    run(exe,'build',src/'stock/report.idiom','-o',stock)
    ledger=d/'ledger.csv'
    data=io.StringIO()
    writer=csv.writer(data,lineterminator='\n')
    writer.writerow(['sku','change'])
    expected={}
    for n in range(75):
        k=rng.choice(['Orange','Blue, XL','Box "B"','بغداد','雪'])
        delta=rng.randrange(-min(expected.get(k,0),5),11)
        expected[k]=expected.get(k,0)+delta
        writer.writerow([k,delta])
    ledger.write_text(data.getvalue())
    output=list(csv.reader(io.StringIO(run(stock,ledger).rstrip())))
    assert output==[['sku','quantity']]+[[k,str(v)] for k,v in expected.items()],output
    for bad in ['A,-1','A,1\nA,-2','X,9223372036854775807\nX,1',',3','X,4,7','X,word']:
        ledger.write_text('sku,change\n'+bad+'\n')
        assert run(stock,ledger)=='Ledger rejected\n'
    assert run(stock,d/'missing')=='Cannot read ledger\n'
    print('PASS 75 inventory adjustments, malformed records, missing ledger, overdraft and overflow',flush=True)
    project=d/'project'
    project.mkdir()
    (project/'idiom.toml').touch()
    (project/'src').mkdir()
    (project/'tests').mkdir()
    main=project/'src/demo.idiom'
    main.write_text('module Demo contains\n    routine main of type action implements\n        show   "test  text"\n')
    main.chmod(0o640)
    original=main.read_bytes()
    bad=project/'tests/invalid.idiom'
    bad.write_text('module Broken contains\n    never valid\n')
    env=dict(os.environ,PATH='/nonexistent')
    run(exe,'format',cwd=project,env=env,rc=2)
    assert main.read_bytes()==original and not list(project.rglob('*.fmt-*'))
    bad.unlink()
    run(exe,'format',cwd=project,env=env)
    assert 'show "test  text"' in main.read_text() and main.stat().st_mode&0o777==0o640
    run(exe,'format','--check',cwd=project,env=env)
    bad.symlink_to(main)
    run(exe,'format',cwd=project,env=env,rc=2)
    bad.unlink()
    shutil.copy(root/'tests/e4c/suite.test.idiom',project/'tests/math.test.idiom')
    run(exe,'test',cwd=project)
    print('PASS native project formatting, failed format preserves inputs, symlinks rejected, native test discovery')
    analyzer=d/'analyze'
    run(exe,'build',src/'analyze.idiom','-o',analyzer)
    sample=d/'input'
    for i in range(25):
        values=[rng.randint(-50000,50000) for _ in range(i+1)]
        ordered=sorted(values)
        header='count,minimum,maximum,total,lower_middle,upper_middle\n'
        expected=header+','.join(map(str,[len(values),min(values),max(values),sum(values),ordered[i//2],ordered[(i+1)//2]]))+'\n'
        sample.write_text(json.dumps(values))
        assert run(analyzer,sample)==expected
        sample.write_text('note,amount\n'+''.join(f'"A,B",{v}\n' for v in values))
        assert run(analyzer,sample,'amount')==expected
    for data in ('amount,amount\n1,2\n','missing\n4\n','amount\nX\n','amount,description\n4\n'):
        sample.write_text(data)
        assert run(analyzer,sample,'amount')=='Invalid data or missing column\n'
    print('PASS 50 data summaries and 4 invalid tables')

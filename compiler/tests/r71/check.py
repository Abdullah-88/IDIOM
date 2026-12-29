"""Compile public IDIOM examples and check outputs with independent Python oracles."""
import csv,io,json,os,random,subprocess,sys,tempfile
from pathlib import Path
root=Path(__file__).resolve().parents[2]
exe=Path(sys.argv[1]).resolve()
env=dict(os.environ,IDIOM_RUNTIME_DIR=str(root/'bootstrap/user_runtime'),IDIOM_STDLIB_DIR=str(root/'stdlib'))
env.pop('IDIOM_R71_NAME',None)
rng=random.Random(71)
with tempfile.TemporaryDirectory() as scratch:
    d=Path(scratch)
    def build(name):
        subprocess.run([exe,'build',root/'examples/r71'/(name+'.idiom'),'-o',d/name],env=env,check=True,timeout=180)
    def run(name,*args,**kw):
        return subprocess.check_output([d/name,*args],env={**env,**kw},cwd=d,timeout=12).decode()
    def encode(rows,quoted=False):
        out=io.StringIO(newline='')
        writer=csv.writer(out,lineterminator='\n' if quoted else '\r\n',quoting=csv.QUOTE_ALL if quoted else csv.QUOTE_MINIMAL)
        writer.writerows(rows)
        return out.getvalue()
    build('csv')
    alphabet='ab, \n"\rλب🐦'
    for case in range(120):
        rows=[[''.join(rng.choices(alphabet,k=rng.randrange(15))) for _ in range(rng.randint(1,6))] for _ in range(rng.randint(0,6))]
        raw=encode(rows)
        if case%2 and raw:raw=raw[:-2]
        got=run('csv',raw)
        assert got==encode(rows,True)+'\n',(case,rows,got)
    for bad in ['"abc','foo"bar','"foo"x','x,"abc""']:
        assert run('csv',bad)=='Invalid CSV\n'
    assert run('csv','a,b,\r\n\r\n')=='"a","b",""\n""\n\n'
    print('PASS 120 CSV comparisons, 4 malformed inputs, trailing cells and blank rows',flush=True)
    for name,expected in [('text','بغداد, Paris, \n12\ntrue\ntrue\n'),('contacts','Ana, Ali\n789\nfalse\n'),('sets','1\n5\n3\n1\n2\n---\n5\n1\n---\n3\n---\n1\n3\n5\n---\n5\n3\n5\n---\n')]:
        build(name)
        assert run(name)==expected,name
    print('PASS text, dictionary, filtering, sorting and set operations',flush=True)
    build('host')
    folder='-a;touch UNEXPECTED'
    assert run('host',folder)=='Guest\n1\n0\ntrue\n0\n'
    assert not (d/'UNEXPECTED').exists() and not (d/folder).exists()
    assert run('host',IDIOM_R71_NAME='')=='\n1\n'
    assert run('host',IDIOM_R71_NAME='Ana')=='Ana\n1\n'
    print('PASS missing, empty and set environment values, exit status and literal directory arguments',flush=True)
    build('time')
    for a,b,want in [('2024-02-28T23:59:59Z','2024-03-01T00:00:00Z','86401\n2024-03-01T00:00:00Z'),('2024-01-01T01:00:00+01:00','2023-12-31T23:59:59Z','-1\n2023-12-31T23:59:59Z'),('2023-02-29T00:00:00Z','2024-03-01T00:00:00Z','Invalid timestamp')]:
        assert run('time',a,b)==want+'\n'
    print('PASS leap day, offset, negative duration and invalid date',flush=True)
    build('table')
    f=d/'table.csv'
    assert run('table',f)=='Cannot read file\n'
    for raw,want in [('name,name\na,b','Invalid or oversized table'),('a,b\n1','Invalid or oversized table'),('a,b\nx,"y','Invalid CSV'),('a,\n1,2','Invalid or oversized table')]:
        f.write_text(raw)
        assert run('table',f)==want+'\n',raw
    f.write_text('name,city\nAna,"Paris, France"\nAli,بغداد\n')
    assert json.loads(run('table',f))==[{'name':'Ana','city':'Paris, France'},{'name':'Ali','city':'بغداد'}]
    print('PASS checked file read, CSV to JSON and header validation',flush=True)
    build('summary')
    for n in range(1,41):
        values=[rng.randint(-500,500) for _ in range(n)]
        ordered=sorted(values)
        want=[n,min(values),max(values),ordered[(n-1)//2],ordered[n//2],sum(values)]
        assert list(map(int,run('summary',json.dumps(values)).split()))==want
    for raw in ['[]','[9223372036854775807,1]','[-9223372036854775808,-1]']:
        assert run('summary',raw)=='Empty sample or sum overflow\n'
    for raw in ['{}','[1.2]','[true]','[1,]','[9223372036854775808]','["1"]']:
        assert run('summary',raw)=='Expected a JSON integer array\n',raw
    print('PASS 40 numeric samples, empty input, overflow and invalid JSON types',flush=True)
    build('normalize')
    dest=d/'result.csv'
    assert run('normalize',f,dest)=='3\n'
    assert dest.read_bytes()==encode(list(csv.reader(io.StringIO(f.read_text()))),True).encode()
    dest.write_text('preserve')
    assert run('normalize',f,dest)=='Destination exists\n' and dest.read_text()=='preserve'
    assert run('normalize',f,d/'missing'/'out.csv')=='Cannot write file\n'
    dest.unlink()
    f.write_text('"unterminated')
    assert run('normalize',f,dest)=='Invalid CSV\n' and not dest.exists()
    assert subprocess.check_output([exe,'run',root/'tests/r71/boundaries.idiom'],env=env,timeout=90)==b'OK\n'
    print('PASS checked CSV reads and writes, malformed file, missing path, existing file and collection boundaries',flush=True)

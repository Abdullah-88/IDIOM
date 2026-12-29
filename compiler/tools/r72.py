"""R72 installed Linux project and data commands. Python 3.10+."""
import csv,json,os,sys,signal,subprocess,tempfile,unicodedata,math,re
from pathlib import Path
exe,command,*args=sys.argv[1:]
def fail(message):
    print(message,file=sys.stderr)
    raise SystemExit(2)
def diagnose(p):
    z=subprocess.run([exe,'check',p],stderr=subprocess.PIPE,text=True)
    if not z.returncode:return 0
    print(z.stderr,end='',file=sys.stderr)
    m=re.search(r'IDIOM-S1\|([^|]+)\|(\d+)\|(\d+)',z.stderr)
    if m and p.is_file():
        code,line,col=m.groups()
        lines=p.read_text().splitlines()
        if 0<int(line)<=len(lines):
            text=lines[int(line)-1]
            print(f'{p}:{line}:{col}  {code}\n{text}\n'+' '*max(0,min(int(col)-1,len(text)))+'^',file=sys.stderr)
            hint='Check the statement and surrounding indentation.'
            if re.search(r'^\s*create (mutable )?\w+ set to ',text):hint='Declare the type explicitly using create NAME of type TYPE set to VALUE.'
            elif re.search(r'\b(join|cancel) task taking\b',text):hint='Use join task NAME or cancel task NAME without taking.'
            elif 'receive channel ' in text:hint='Use receive from NAME.'
            elif re.search(r'^\s*invoke\b',text):hint='Use perform for an action.'
            elif 'otherwise then' in text:hint='Use otherwise alone.'
            elif code=='S0-G002':hint='Specify an explicit matching generic argument using of type TYPE taking.'
            elif 'show join task' in text or 'show receive from' in text:hint='Remove show or store the result in an explicitly typed variable.'
            print(hint,file=sys.stderr)
    return z.returncode
def project():
    if not Path('idiom.toml').is_file():fail('Run this command from the project root.')
    if args not in ([],['--check']):fail('Use format [--check].')
    paths=[]
    for base in ('src','tests','test'):
        root=Path(base)
        if root.is_symlink():fail(f'Refusing linked directory {base}')
        for p in sorted(root.rglob('*.idiom')):
            if p.is_symlink() or not p.is_file():fail(f'Invalid source {p}')
            paths.append(p)
    if command=='test':
        paths=[p for p in paths if p.name.endswith('.test.idiom')]
        if not paths:fail('No *.test.idiom files in src, tests or test.')
        return subprocess.call([exe,'test',*paths])
    if not paths:fail('No IDIOM source files found.')
    if command=='lint':
        results=[subprocess.call([exe,'lint',p]) for p in paths]
        return int(any(results))
    changes={}
    for p in paths:
        before=p.read_bytes()
        z=subprocess.run([exe,'fmt',p],stdout=subprocess.PIPE)
        if z.returncode or not z.stdout:fail(f'Formatting failed for {p}. No files changed.')
        if z.stdout!=before:changes[p]=(before,z.stdout)
    for p,(old,new) in changes.items():
        print(p)
        if args:continue
        if p.is_symlink() or p.read_bytes()!=old:fail(f'Changed during formatting: {p}')
        with tempfile.NamedTemporaryFile(dir=p.parent,delete=False) as f:
            f.write(new)
        try:
            os.chmod(f.name,p.stat().st_mode & 0o777)
            os.replace(f.name,p)
        finally:Path(f.name).unlink(missing_ok=True)
    return int(bool(args and changes))
async def capture_many():
    import asyncio
    if len(args)!=2:fail('Use capture --parallel SECONDS < commands.json')
    timeout=float(args[1])
    if not math.isfinite(timeout) or not 0<timeout<=86400:fail('Invalid timeout')
    jobs=json.load(sys.stdin)
    if not isinstance(jobs,list) or not 1<=len(jobs)<=32 or not all(
        isinstance(job,list) and job and all(isinstance(s,str) and '\0' not in s for s in job) and job[0] for job in jobs):
        fail('Expected 1 to 32 argument arrays')
    async def execute(job):
        try:
            p=await asyncio.create_subprocess_exec(*job,start_new_session=True,stdin=asyncio.subprocess.DEVNULL,
                stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.PIPE)
        except OSError as e:
            return dict(status=127,stdout='',stderr=str(e),cancelled=False)
        done=asyncio.create_task(p.communicate())
        cancelled=False
        try:
            out,err=await asyncio.wait_for(asyncio.shield(done),timeout)
        except (asyncio.TimeoutError,asyncio.CancelledError) as e:
            try:os.killpg(p.pid,signal.SIGKILL)
            except ProcessLookupError:pass
            out,err=await asyncio.wait_for(done,2)
            if isinstance(e,asyncio.CancelledError):raise
            cancelled=True
        return dict(status=p.returncode,stdout=out.decode(errors='replace'),stderr=err.decode(errors='replace'),cancelled=cancelled)
    results=await asyncio.gather(*(execute(job) for job in jobs))
    print(json.dumps(results))
    return 124 if any(r['cancelled'] for r in results) else int(any(r['status'] for r in results))
def capture():
    if args[:1]==['--parallel']:
        import asyncio
        return asyncio.run(capture_many())
    if len(args)<2:fail('Use capture SECONDS PROGRAM [ARG ...]')
    timeout=float(args[0])
    if not math.isfinite(timeout) or not 0<timeout<=86400:fail('Invalid timeout')
    p=subprocess.Popen(args[1:],start_new_session=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    code=0
    try:out,err=p.communicate(timeout=timeout)
    except (subprocess.TimeoutExpired,KeyboardInterrupt) as e:
        code=124 if isinstance(e,subprocess.TimeoutExpired) else 130
        try:os.killpg(p.pid,signal.SIGKILL)
        except ProcessLookupError:pass
        out,err=p.communicate(timeout=2)
    print(json.dumps(dict(status=p.returncode,stdout=out.decode(errors='replace'),stderr=err.decode(errors='replace'),cancelled=bool(code))))
    return code or (p.returncode if p.returncode>=0 else 128-p.returncode)
def data():
    if args==['fold']:
        for line in sys.stdin:sys.stdout.write(unicodedata.normalize('NFC',line.casefold()))
        return 0
    if len(args)!=2 or args[0]!='csv-jsonl':fail('Use data csv-jsonl FILE or data fold')
    with open(args[1],encoding='utf-8-sig',newline='') as f:
        rows=csv.reader(f,strict=True)
        keys=next(rows,[])
        if not keys or not all(keys) or len(set(keys))!=len(keys):fail('Expected unique nonempty headers')
        for row in rows:
            if len(row)!=len(keys):fail(f'Wrong field count at line {rows.line_num}')
            print(json.dumps(dict(zip(keys,row)),ensure_ascii=False))
    return 0
try:
    if command=='diagnose':
        if len(args)!=1:fail('Use diagnose SOURCE')
        sys.exit(diagnose(Path(args[0])))
    if command=='capture':sys.exit(capture())
    if command=='data':sys.exit(data())
    sys.exit(project())
except (ValueError,OSError,csv.Error,subprocess.TimeoutExpired) as e:fail(str(e))

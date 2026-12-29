#!/usr/bin/env python3
"""R60 executable and rejection checks. No compilers other than IDIOM and GCC."""
import socket,json,os,subprocess,sys,tempfile,shutil
from pathlib import Path
here=Path(__file__).resolve().parent
root=here.parents[1];rt=root/'bootstrap/user_runtime'
exe=Path(sys.argv[1]).resolve();out=Path(sys.argv[2]).resolve();out.mkdir(parents=True,exist_ok=True)
env=dict(os.environ,IDIOM_RUNTIME_DIR=str(rt),IDIOM_STDLIB_DIR=str(root/'stdlib'),ASAN_OPTIONS='detect_leaks=0:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1')
rows=[]
def run(*args,want=0,**extra):
    z=subprocess.run([str(x) for x in args],env={**env,**extra},capture_output=True,timeout=40)
    assert z.returncode==want,(args,z.returncode,z.stderr[:900],z.stdout[:900])
    return z.stdout
def check(name,fn):
    try:
        result=fn()
        assert result is not False
        row=dict(case=name,passed=True)
    except Exception as e:row=dict(case=name,passed=False,error=repr(e))
    rows.append(row);print(row,flush=True)
    (out/'summary.json').write_text(json.dumps(rows,indent=2)+'\n')
def save(name,s):
    src=out/(name+'.idiom');src.write_text(s);return src
def get(name):return (here/(name+'.idiom')).read_text()
def reject(name,s):
    def test():
        src=save(name,s);dest=out/(name+'.c')
        for flags in ([],['--ownership-required']):
            dest.write_text('KEEP');run(exe,'emit',*flags,src,dest,want=2);assert dest.read_text()=='KEEP'
    check(name,test)
flags=[os.environ.get('IDIOM_CC','gcc'),'-std=c99','-pedantic-errors','-Wall','-Wextra','-Werror','-Wno-unused-function','-pthread','-I',rt,'-O1','-no-pie','-fsanitize=address,undefined','-fno-omit-frame-pointer']
def good(name,s,want,args=(),times=1,proof=None):
    def test():
        src=save(name,s);dest=out/(name+'.c');binary=out/name
        run(exe,'emit',src,dest);normal=dest.read_bytes()
        run(exe,'emit','--ownership-required',src,dest);assert dest.read_bytes()==normal
        if proof:
            j=out/(name+'.json');run(exe,'semantic','--ownership-required',src,j)
            report=json.loads(j.read_text());assert report['executable_admission']
            assert proof<={x['op'] for x in report['operations']}
            for op in report['operations']:
                a,b=[int(op[k],16) for k in ('before','after')]
                if op['op']=='consume':assert (b&a)==b
                if op['op']=='publish':assert b==a|(1<<op['slot'])
                if op['op']=='read':assert a==b and (a>>op['slot'])&1
        run(*flags,dest,'-o',binary)
        for _ in range(times):
            got=run(binary,*args);assert got==want.encode(),got
    check(name,test)
old=here.parent/'r59'
def compile_unit(name,s):
    f=save(name,s);c=out/(name+'.c');binary=out/name
    run(exe,'emit',f,c);normal=c.read_bytes()
    run(exe,'emit','--ownership-required',f,c);assert normal==c.read_bytes()
    run(*flags,c,'-o',binary)
    return binary
r=get('recur');t=get('text');q=get('select');sock=get('socket');p=get('named')
good('recursive-transfer',r,'0\n'*4,proof={'borrow','consume','publish'})
good('recursive-limit',r.replace('source and 3','source and 129'),'0\ncaught\n')
good('zero-depth',r.replace('source and 3','source and 0'),'0\n')
def proof():
    path=out/'flow.json';run(exe,'semantic','--ownership-required',here/'recur.idiom',path)
    report=json.loads(path.read_text())
    assert report['idiom_ownership_checked'] and {'borrow','consume','publish'}<={o['op'] for o in report['operations']}
check('ownership',proof)
reject('nondecreasing',r.replace('remaining minus 1','remaining plus 1'))
reject('loan-close',r.replace('byte at owner','close at owner'))
reject('loan-publish',r.replace('show read resource byte at owner','give back owner'))
reject('loan-consume',r.replace('            create moved','                create moved'))
reject('moved-use',r.replace('give back moved','give back owner'))
good('overlap',t,'مرحبا\n6\n'*2,times=25)
good('conditional',t.replace('while n less than 6 loop','if n less than 6 then'),'مرحبا\n1\n'*2)
check('nested-failure',lambda:run(compile_unit('child-fail',t.replace('child of type channel of string set to 1','child of type channel of string set to 0')),want=1)==b'')
def race():
    b=compile_unit('select',q)
    for _ in range(80):assert sorted(run(b).splitlines())==[]
check('selective-cancel',race)
reject('cancel-shortage',q+'            cancel task y\n')
reject('wrong-message',t.replace('send "مرحبا"','send 7'))
reject('wrong-channel',t.replace('child of type channel of string','child of type channel of integer'))
reject('scope-escape',t+'            join task inner\n')
good('payload-binding',p,'42\n')
good('payload-Missing',p.replace('SomeNumber taking 42','Missing'),'0\n')
reject('matrix-hole',p.replace('                when Missing then\n                    show 0\n',''))
reject('effectful-string','module Pure contains\n    routine main of type action implements\n        show interpolate "{file exists at argument at index 0}"\n')
def net(data,mixed=False):
    with socket.socket() as server:
        server.bind(('127.0.0.1',0));server.listen();server.settimeout(6)
        binary=compile_unit('net'+str(len(data))+str(mixed),(get('mixed') if mixed else sock).replace('12345',str(server.getsockname()[1])))
        with subprocess.Popen([binary],env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE) as proc:
            with server.accept()[0] as conn:
                conn.settimeout(4);assert conn.recv(1)==b'A'
                conn.sendall(data);conn.shutdown(socket.SHUT_WR);assert conn.recv(1)==b''
            output,err=proc.communicate(timeout=5)
            assert proc.returncode==0 and output==(b'0\n' if mixed else b'')+(b'90\n0\n' if data else b'-1\n0\n'),(output,err)
check('mixed-transfer',lambda:net(b'Z',True))
reject('mixed-swap',get('mixed').replace('taking client and inputFile','taking inputFile and client'))
reject('mixed-send',get('mixed').replace('into stream','into fileInput'))
reject('write-shared',sock.replace('send 65 into client','borrow client within\n                send 65 into client'))
def allocation():
    binary=out/'channel-fault'
    run(*flags,here/'channel_fault.c','-o',binary)
    run(binary)
check('queue-cleanup',allocation)
check('loopback',lambda:net(b'Z'))
check('tcp-eof',lambda:net(b''))
good('invalid-port',sock.replace('12345','65536'),'caught\n')
reject('tcp-after-close',sock.replace('byte at client','close at client'))
reject('tcp-file-mismatch',sock.replace('TcpResource','FileResource'))
store=out/'store';store.mkdir()
def pack():
    run(exe,'resource-pack',old/'leaf.idiom',store,'leaf')
    run(exe,'resource-pack',old/'middle.idiom',store,'middle','leaf')
    assert b'r59_leaf' in run('nm','-u',store/'middle.o')
    run(exe,'resource-link',old/'client.idiom',store,out/'client','middle')
    assert run(out/'client')==b'0\n0\n'
check('native-link',pack)
def damage(file,transform):
    f=store/file;b=f.read_bytes()
    try:
        if transform is None:f.unlink()
        else:f.write_bytes(transform(b))
        run(exe,'resource-link',old/'client.idiom',store,out/'invalid','middle',want=3)
        assert not (out/'invalid').exists()
    finally:f.write_bytes(b)
check('missing-leaf',lambda:damage('leaf.o',None))
check('stale-object',lambda:damage('leaf.o',lambda b:b+b'x'))
check('stale-interface',lambda:damage('leaf.r60',lambda b:b+b'\n'))
check('cycle',lambda:damage('middle.r60',lambda b:b+b'middle '+b'0'*64+b'\n'))
def debug():
    run(exe,'debug','--build',here/'recur.idiom',out/'debug')
    assert (out/'debug/source.idiom').read_text()==r
    assert b'source.idiom' in run('readelf','--debug-dump=decodedline',out/'debug/program')
check('dwarf',debug)
check('fmt-newline',lambda:run(exe,'fmt',save('trim',r.rstrip()))==r.encode())
for opt in ['-O0','-Og','-O2','-O3','-Os']:
    check(opt,lambda:run(exe,'run',here/'recur.idiom',IDIOM_OPT=opt)==b'0\n'*4)
check('bad-opt',lambda:run(exe,'run',here/'recur.idiom',IDIOM_OPT='-bad',want=3)==b'')
raise SystemExit(not all(x['passed'] for x in rows))

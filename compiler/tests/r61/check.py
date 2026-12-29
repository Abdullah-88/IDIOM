#!/usr/bin/env python3
"""R61 executable and rejection checks. No compilers other than IDIOM and GCC."""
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
s=get('server');m=get('mutual');a=get('matrix');t=get('list');issue=get('issue');dynamic=get('dynamic')
good('mutual',m,'0\n'*4,proof={'borrow','consume','return','publish'})
good('even-depth',m.replace('source and 3','source and 8'),'0\n'*9)
good('guard-budget',m.replace('source and 3','source and 129'),'0\ncaught\n')
reject('one-flat-edge',m.replace('remaining minus 1','remaining',1))
reject('one-increase',m.replace('remaining minus 1','remaining plus 1',1))
reject('unreachable-use',m.replace('give back moved','give back moved\n            show read resource byte at moved',1))
reject('exclusive-close',s.replace('send 90 into stream','show read resource close at stream'))
reject('exclusive-transfer',s.replace('send 90 into stream','give back stream'))
reject('nested-exclusive',s.replace('send 90 into stream','exclusive stream guarding\n                send 90 into stream'))
reject('shared-write',s.replace('exclusive stream guarding','borrow stream within'))
reject('port-on-stream',s.replace('byte at response','port at response'))
reject('listener-closed',s.replace('port at server','close at server'))
def ir():
    for name,source in [('server',s),('cleanup',m.replace('            show read resource close at resultFile\n',''))]:
        js=out/(name+'.json')
        run(exe,'semantic','--ownership-required',save(name,source),js)
        rep=json.loads(js.read_text());steps=rep['typed_decisions']
        assert rep['idiom_ownership_checked'] and all(step['binding']>0 and step['type'] for step in steps)
        if name=='server':
            loan=[x for x in steps if x['routine']==0]
            assert [x['op'] for x in loan]==['exclusive','send-byte','return']
            assert len({x['binding'] for x in loan})==1
        else:
            drops=[x['binding'] for x in steps if x['op']=='drop']
            assert drops and drops==[x['node'] for x in rep['operations'] if x['op']=='release']
check('typed-ir',ir)
def server():
    binary=compile_unit('server',s)
    for _ in range(12):
        with subprocess.Popen([binary],env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE) as proc:
            port=int(proc.stdout.readline())
            with socket.create_connection(('127.0.0.1',port),timeout=5) as peer:
                peer.sendall(b'A');assert peer.recv(1)==b'Z';assert peer.recv(1)==b''
            outdata,err=proc.communicate(timeout=5)
            assert proc.returncode==0 and outdata==b'65\n0\n0\n',(outdata,err)
check('listener-runtime',server)
def resolution():
    with socket.socket() as listener:
        listener.bind(('127.0.0.1',0));listener.listen();listener.settimeout(5)
        src=(here.parent/'r60/socket.idiom').read_text().replace('12345','"localhost:'+str(listener.getsockname()[1])+'"')
        b=compile_unit('resolution',src)
        with subprocess.Popen([b],env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE) as proc:
            with listener.accept()[0] as peer:
                peer.settimeout(4);assert peer.recv(1)==b'A';peer.sendall(b'B')
            data,err=proc.communicate(timeout=5)
            assert proc.returncode==0 and data==b'66\n0\n',(data,err)
check('address-resolution',resolution)
good('bad-endpoint',(here.parent/'r60/socket.idiom').read_text().replace('12345','"localhost:65536"'),'caught\n')
good('bad-listen',s.replace('listen at 0','listen at 65536'),'caught\n')
good('managed-lists',t,'[6]\n[6, 7]\n'*2,times=30)
reject('list-scalar',t.replace('send xs','send 5',1))
reject('wrong-list-type',t.replace('list of integer','list of string'))
reject('wrong-queue',t.replace('child of type channel of list of integer','child of type channel of integer'))
good('dynamic-graph',dynamic,'42\n'*3,args=['x','y','z'],times=10)
good('empty-graph',dynamic,'')
good('task-issue',issue,'worker stopped\n',args=['x'],times=20)
good('task-success',issue,'41\n',times=10)
reject('bad-payload',issue.replace('"worker stopped"','7'))
reject('bad-issue-field',issue.replace('message from err','bad from err'))
good('pattern-default',a,'42\n')
good('nested-default',a.replace('SomeNumber taking 42','Missing'),'0\n')
good('outer-default',a.replace('choice Wrapped taking inner','choice EmptyCase'),'1\n')
reject('redundant-default',a.replace('                otherwise','                when Missing then\n                    show 0\n                otherwise'))
reject('nonfinal-default',a+'            when EmptyCase then\n                show 3\n')
good('recursive-generic-purity',get('generic'),'42\n')
reject('impure-generic',get('generic').replace('give back value','show 1\n        give back value'))
def objects():
    store=out/'store';store.mkdir()
    for name in ('pick','consume'):
        run(exe,'resource-pack',here/(name+'.idiom'),store,name)
    assert (store/'pick.r60').read_text().split()[-1]=='FFIF'
    assert (store/'consume.r60').read_text().split()[-1]=='AIF'
    for n,value in [(1,0),(0,-1)]:
        path=out/('client'+str(n))
        src=save('client'+str(n),get('client').replace('and 1 and','and '+str(n)+' and'))
        run(exe,'resource-link',src,store,path,'pick','consume')
        assert run(path)==f'42\n{value}\n'.encode()
check('multi-file-objects',objects)
def bad_client():
    for j,case in enumerate(['original and 1 and original','1 and original and nextFile','original and 1']):
        src=save('bad-call'+str(j),get('client').replace('original and 1 and nextFile',case))
        run(exe,'resource-link',src,out/'store',out/'bad-client','pick','consume',want=3)
        assert not (out/'bad-client').exists()
check('object-type-and-alias',bad_client)
def formatting():
    base=root/'tests/e3d/dag/src'
    folder=out/'project';shutil.copytree(base,folder)
    entry=folder/'main.idiom';original=entry.read_text()
    entry.write_text(original.replace('show leftValue','show   leftValue').rstrip())
    before=entry.read_bytes()
    run(exe,'fmt','--check',entry,want=1)
    assert run(exe,'fmt',entry)==original.encode() and entry.read_bytes()==before
    entry.write_text(original);run(exe,'fmt','--check',entry)
check('project-formatter',formatting)
def dwarf():
    run(exe,'debug','--build',here/'list.idiom',out/'debug')
    assert (out/'debug/source.idiom').read_text()==t
    assert b'source.idiom' in run('readelf','--debug-dump=decodedline',out/'debug/program')
check('worker-dwarf',dwarf)
def cleanup():
    run(*flags,here/'cleanup.c','-o',out/'cleanup')
    run(out/'cleanup')
check('aggregate-cleanup',cleanup)
nested=issue.replace('        send 41 into outgoing','        send 41 into outgoing\n        send 42 into outgoing').replace('                create collected1 of type integer set to receive from queue\n                show collected1','                tasks\n                    create inner of type channel of integer set to 0\n                    create child of type task handle set to start task produce taking inner\n                    receive from inner\n                    receive from inner\n                receive from queue\n                receive from queue')
good('parent-cancel-on-child-error',nested,'task failed\n',times=20)
good('branch-graph',dynamic.replace('while remaining greater than 0 loop','if remaining greater than 0 then'),'42\n',args=['a','b'])
good('absent-graph',dynamic.replace('while remaining greater than 0 loop','if remaining greater than 0 then'),'')
good('recursive-negative',m.replace('source and 3','source and negative 1'),'0\n')
reject('wrong-handler-type',issue.replace('err of type TaskFailure','err of type FileResourceFailure'))
reject('wrong-rank',m.replace('remaining minus 1','remaining minus 2',1))
good('recursive-negative-expression',m.replace('source and 3','source and negative number of arguments'),'0\n',args=['a'])
raise SystemExit(not all(x['passed'] for x in rows))

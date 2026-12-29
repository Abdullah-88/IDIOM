#!/usr/bin/env python3
"""R59 executable and rejection checks. No compilers other than IDIOM and GCC."""
import json,os,subprocess,sys,tempfile,shutil
from pathlib import Path
here=Path(__file__).resolve().parent
root=here.parents[1];rt=root/'bootstrap/user_runtime'
exe=Path(sys.argv[1]).resolve();out=Path(sys.argv[2]).resolve();out.mkdir(parents=True,exist_ok=True)
env=dict(os.environ,IDIOM_RUNTIME_DIR=str(rt),IDIOM_STDLIB_DIR=str(root/'stdlib'),ASAN_OPTIONS='detect_leaks=0:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1')
rows=[]
def run(*args,want=0):
    z=subprocess.run([str(x) for x in args],env=env,capture_output=True,timeout=40)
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
flags=['gcc','-std=c99','-pedantic-errors','-Wall','-Wextra','-Werror','-Wno-unused-function','-pthread','-I',rt,'-O1','-no-pie','-fsanitize=address,undefined','-fno-omit-frame-pointer']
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
relay=get('relay');tasks=get('tasks');pattern=get('pattern')
good('relay',relay,'0\n0\n',proof={'parameter','acquire','backedge','join','precommit','consume','publish','return','read','close'})
good('replacement',relay,'0\n0\n-1\n0\n',['x','y'])
good('unwind',relay.replace('/dev/null','/missing/r59'),'0\ncaught\n',['x'])
good('postcommit',relay.replace('"/dev/zero"','"/"'),'caught\n',['x'])
good('multiple',relay.replace('source of type FileResource and count','source of type FileResource and spare of type FileResource and count').replace('create nextFile','create spareA of type FileResource set to read resource open at "/dev/null"\n            create spareB of type FileResource set to read resource open at "/dev/null"\n            create nextFile').replace('original and number','original and spareA and number').replace('nextFile and 0','nextFile and spareB and 0'),'0\n0\n')
reject('loop-consume',relay.replace('byte at source','close at source'))
reject('lost-return',relay.replace('give back source','show 7'))
reject('used-after-transfer',relay.replace('byte at lastFile','byte at nextFile'))
reject('divergent-join',relay.replace('        while i less','        if count is 1 then\n            show read resource close at source\n        while i less'))
reject('double-close',relay.replace('byte at lastFile','close at lastFile'))
reject('handler-escape',relay.replace('show "caught"','show read resource byte at original'))
reject('cycle',relay.replace('            give back source','            create again of type FileResource set to relay taking source and count\n            give back again'))
good('workers',tasks,'42\n42\n',['arg'],50,{'spawn','cancel','join','scope-exit'})
group=tasks.split('        tasks')[0]
simple=group+'''        tasks
            create queue of type channel of integer set to 1
            create a of type task handle set to start task producer taking queue
            create b of type task handle set to start task sink taking queue
'''
good('rendezvous',simple,'',times=30)
good('dynamic',simple.replace('set to 1\n','set to number of arguments plus 1\n'),'',['a','b'])
good('auto-cancel-join',tasks.replace('            join task waiter\n',''),'41\n41\n')
good('nested',simple+'            join task b\n            join task a\n'+'\n'.join('    '+line for line in simple[simple.index('        tasks'):].splitlines())+'\n','')
reject('bad-send',tasks.replace('base plus 41','outgoing'))
reject('missing-send',tasks.replace('            create collected2 of type integer set to receive from queue\n            show collected2\n','',1))
reject('stale-handle',tasks.replace('join task waiter','join task a'))
reject('no-cancel',tasks.replace('            cancel task waiter\n',''))
reject('double-join',tasks+'            join task waiter\n')
reject('shadow-handle',tasks.replace('create b of','create a of'))
reject('mixed-cancel',simple+'            cancel task b\n')
good('nested-pattern',pattern,'42\n')
good('inner-missing',pattern.replace('SomeNumber taking 42','Missing'),'0\n')
good('outer-absent',pattern.replace('choice Wrapped taking inner','choice EmptyCase'),'1\n')
reject('incomplete-inner',pattern.replace('                when Missing then\n                    show 0\n',''))
reject('incomplete-outer',pattern.split('            when EmptyCase')[0])
reject('duplicate-inner',pattern.replace('when Missing then','when SomeNumber then'))
reject('wrong-family',pattern.replace('when Missing then','when EmptyCase then'))
reject('growing-cycle',get('growth'))
good('recursive-generic',(here.parent/'e2_recursive_r4e/mutual.idiom').read_text(),'17\n23\n')
deep='module Deep contains\n'+''.join(f'    routine fn{i} of type calculation taking x of type integer giving back integer implements\n        give back '+(f'fn{i+1} taking x' if i<131 else 'x')+'\n' for i in range(132))+'    routine main of type action implements\n        show interpolate "{fn0 taking 42}"\n'
good('deep',deep,'42\n')
reject('deep-effect',deep.replace('give back x\n','show x\n        give back x\n'))
data=out/'input';data.write_bytes(b'xx\x00\xff\x80z')
good('window',get('window'),'3\n0\n255\n128\n',[data])
good('window-short',get('window').replace('and 2 and 3','and 5 and 3'),'1\n122\n',[data])
good('window-missing',get('window'),'failed\n',[out/'missing'])
good('window-negative',get('window').replace('and 2 and 3','and negative 1 and 3'),'failed\n',[data])
def tcp():
    run(*flags,here/'tcp.c','-o',out/'tcp');return b'passed' in run(out/'tcp')
check('loopback',tcp)
def link():
    with tempfile.TemporaryDirectory() as t:
        store=Path(t)
        def tool(*args,**kw):return run(sys.executable,root/'tools/resource-link.py',*args,'--compiler',exe,'--store',store,**kw)
        tool('pack',here/'leaf.idiom')
        tool('pack',here/'middle.idiom','--require','leaf')
        assert b'r59_leaf' in run('nm','-u',store/'middle/provider.o')
        args=['link',here/'client.idiom','--require','middle','-o',store/'demo']
        receipt=json.loads(tool(*args));assert receipt['dependencies']==['leaf','middle']
        assert run(store/'demo')==b'0\n0\n'
        (store/'demo').unlink()
        dep=store/'leaf/interface.json';raw=dep.read_bytes()
        dep.write_bytes(raw+b' ');tool(*args,want=1);dep.write_bytes(raw)
        obj=store/'leaf/provider.o';orig=obj.read_bytes();obj.write_bytes(orig+b'x')
        tool(*args,want=1);obj.write_bytes(orig);dep.unlink();tool(*args,want=1)
        middle=store/'middle/interface.json';info=json.loads(middle.read_text())
        info['dependencies']={'middle':'0'*64};middle.write_text(json.dumps(info))
        tool(*args,want=1);assert not (store/'demo').exists()
check('link-and-invalid-graphs',link)
def inject(driver,program):
    binfile=out/driver
    run(*flags,'-DR59_PROGRAM="'+str(out/(program+'.c'))+'"',here/(driver+'.c'),'-o',binfile)
    text=run(binfile,'x').decode()
    if driver=='file_fault':
        assert text.startswith('0\n-1\n0\n'*40)
        assert text.count('caught\n')==400
    else:
        assert text==('42\n42\n0\n'*40)
check('file-allocation-and-io-faults',lambda:inject('file_fault','relay'))
check('partial-worker-launch',lambda:inject('task_fault','workers'))
raise SystemExit(not all(x['passed'] for x in rows))

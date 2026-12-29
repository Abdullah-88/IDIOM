"""Stress new lowered paths with both successful and exceptional exits."""
from pathlib import Path
import os,sys,subprocess as sp,tempfile
base=Path(__file__).resolve().parents[2]
exe,cc=sys.argv[1:]
env=dict(os.environ,ASAN_OPTIONS='detect_leaks=0:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1')
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp)
    for name in ('critical','failure','multiple','restore','duplex','dns'):
        raw=(base/'examples/r81'/(name+'.idiom')).read_text()
        if name=='critical':
            raw=raw.split('            start')[0]
            for i in range(32):
                keys=['moved and entries','indexData and totals','entries and moved','totals and indexData'][i%4]
                raw+=f'            start calculate as job{i} taking {keys}\n'
        if name=='failure':
            raw=raw.replace('of type channel of Message implements\n','of type channel of Message and gate of type borrowed mutex implements\n        under lock gate\n')
            head,body=raw.split('        under lock gate\n')
            worker,main=body.split('    routine main')
            raw=head+'        under lock gate\n'+''.join('    '+x for x in worker.splitlines(True))+'    routine main'+main
            raw=raw.replace('start produce as alpha under shared lock registry under lock messages','create barrier of type mutex set to new mutex\n            start produce as alpha taking barrier\n            start produce as beta taking barrier')
        unit=d/(name+'.idiom');unit.write_text(raw)
        c=unit.with_suffix('.c');binary=d/name
        sp.run([exe,'emit','--ownership-required',unit,c],check=True,timeout=45)
        sp.run([cc,'-std=c99','-O1','-g','-pthread','-I',base/'bootstrap/user_runtime','-fsanitize=address,undefined','-fno-omit-frame-pointer','-no-pie',c,'-lm','-o',binary],check=True)
        for i in range(12):
            args=['z'*90000] if i%2 else []
            p=sp.run([binary,*args],timeout=15,capture_output=True,env=env)
            assert not p.returncode and not p.stderr,(name,i,p.stderr)
            if name=='critical':expect=(str(len(args))+'\n')*32
            if name=='failure':expect='stop\n' if args else 'before\ntrue\n1\nbefore\nfalse\n1\nbefore\ntrue\n1\n'*2
            if name=='multiple':expect='-1\n0\n' if args else '0\n-1\n'
            if name=='restore':expect='-1\ndone\n'
            if name=='duplex':expect='started\n'+args[0] if args else 'missing process argument\n'
            if name=='dns':
                assert set(p.stdout.splitlines())=={b'127.0.0.1'}
                continue
            assert p.stdout==expect.encode(),(name,i,p.stdout[:200])
        print('PASS',cc,name,'12 ASan/UBSan executions')

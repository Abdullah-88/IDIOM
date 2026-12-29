import os,subprocess as sp,sys,tempfile,itertools
from pathlib import Path
root=Path(__file__).resolve().parents[2]
exe=Path(sys.argv[1]).resolve()
prior=Path(sys.argv[2]).resolve()
with tempfile.TemporaryDirectory() as td:
    d=Path(td)
    unit=d/'input.idiom'
    c=d/'out.c'
    base='''module MixedQueues contains
    routine sender of type action taking pipe of type channel of integer implements
        send 9 into pipe
    routine reader of type action taking pipe of type channel of integer implements
        receive from pipe
    routine main of type action implements
        tasks
            create messages of type channel of integer set to 1
'''
    def check(compiler):
        c.write_bytes(b'original')
        p=sp.run([compiler,'emit',unit,c],capture_output=True,timeout=15)
        assert p.returncode in (0,2)
        assert (p.returncode==2)==(c.read_bytes()==b'original')
        return p.returncode==0
    count=valid=0
    for writers,readers,reads,stop in itertools.product(range(1,4),range(1,4),range(3),range(4)):
        lines=[f'create w{i} of type task handle set to start task sender taking messages' for i in range(writers)]
        lines+=[f'create r{i} of type task handle set to start task reader taking messages' for i in range(readers)]
        lines+=['receive from messages']*reads
        lines+=[[],['cancel task r0'],['cancel task w0'],['join task r0']][stop]
        unit.write_text(base+''.join('            '+s+'\n' for s in lines))
        old=check(prior)
        new=check(exe)
        assert old==new,(writers,readers,reads,stop)
        want=(writers==readers+reads if stop in [0,3] else (stop==1 and not reads and readers-1>=writers))
        assert new==want,(writers,readers,reads,stop)
        count+=1
        valid+=new
    print('PASS',count,'mixed channel balances,',valid,'accepted',flush=True)
    for srcname in ['examples/r73/locks.idiom','tests/r68/records.idiom']:
        src=root/srcname
        sp.run([exe,'emit',src,c],check=True)
        assert 'pthread_mutex_lock(' in c.read_text() and 'pthread_mutex_unlock(' in c.read_text()
        binary=d/src.stem
        sp.run([exe,'build',src,'-o',binary],check=True)
        for i in range(30):
            x=i%2
            expected=(('0\n0\n' if x==0 else '1\n1\n1\n') if src.stem=='locks' else f'ready\n{x}\n{x+1}\nready\n{x}\n{x+10}\n'*(1+x))
            assert sp.check_output([binary,*(['argument']*x)],timeout=5,text=True)==expected
    print('PASS 60 graph mutex and managed record executions')

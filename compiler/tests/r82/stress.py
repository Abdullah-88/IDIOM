"""Run both normal and exceptional programs under ASan and UBSan."""
from pathlib import Path
import tempfile,subprocess as sp,sys,os
base=Path(__file__).resolve().parents[2]
exe,cc=sys.argv[1:]
env=dict(os.environ,ASAN_OPTIONS='detect_leaks=0:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1')
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp)
    for name in ['managed','preserve','sections','selectors','address','interactive','cancel','pressure','failure']:
        f='interactive' if name in ['cancel','pressure'] else 'managed' if name=='failure' else name
        source=(base/'examples/r82'/(f+'.idiom')).read_text()
        if name=='sections':
            source=source.split('            start')[0]
            for i in range(32):
                pair=['moved and entries','indexData and totals','entries and moved','totals and indexData'][i%4]
                source+=f'            start calculate as task{i} taking {pair}\n'
        if name=='cancel':
            source=source.split('            write')[0]+'            cancel process worker\n        recover'+source.split('        recover')[1]
        if name=='pressure':
            source=source.replace('            read from process worker\n','')
        if name=='failure':
            source=source.replace('            send second into outgoing','''            send second into outgoing
            if number of arguments greater than 0 then
                raise TaskFailure taking "rollback"''')
        unit=d/(name+'.idiom');unit.write_text(source)
        c=unit.with_suffix('.c');binary=d/name
        sp.run([exe,'emit','--ownership-required',unit,c],check=True,timeout=45)
        sp.run([cc,'-std=c99','-O1','-g','-pthread','-I',base/'bootstrap/user_runtime','-fsanitize=address,undefined','-fno-omit-frame-pointer','-no-pie',c,'-lm','-o',binary],check=True)
        for i in range(10):
            args=['first','second'] if i%2 else []
            if name=='pressure':args=['X'*120000,'Y'*120000]
            if name=='failure':args=['a','b']
            p=sp.run([binary,*args],timeout=20,capture_output=True,env=env)
            assert not p.returncode and not p.stderr,(name,i,p.stderr)
            expected={'managed':'first\n[10]\nsecond\n[10, 20]\n' if args else 'missing channel argument\n',
                      'preserve':'0\n0\n','sections':('1\n2\n'+str(len(args))+'\n')*32,
                      'selectors':'-1\n0\n' if args else '0\n-1\n','address':'127.0.0.1\n',
                      'interactive':'firstsecond' if args else 'missing process argument\n',
                      'pressure':''.join(args),'cancel':'','failure':'rollback\n'}[name]
            assert p.stdout==expected.encode(),(name,i,p.stdout[:180])
        print('PASS',cc,name,'10 ASan/UBSan runs')

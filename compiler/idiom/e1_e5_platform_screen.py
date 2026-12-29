"""Installed resolution, lock/cache behavior and native test selection."""
import argparse,json,os,shutil,subprocess,tempfile
from pathlib import Path
from .__main__ import ROOT,BS

def main():
    p=argparse.ArgumentParser();p.add_argument('--compiler',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();exe=a.compiler.resolve();rows=[]
    env={k:v for k,v in os.environ.items() if k not in ('IDIOM_RUNTIME_DIR','IDIOM_STDLIB_DIR','IDIOM_CC')}
    def call(args,cwd,more=None):
        q=subprocess.run(list(map(str,args)),cwd=cwd,env=dict(env,**(more or {})),capture_output=True,text=True,timeout=90);return q.returncode,q.stdout,q.stderr
    def test(name,observed,expected=True):
        ok=observed==expected;rows.append(dict(case=name,observed=observed,expected=expected,passed=ok));print(('PASS ' if ok else 'FAIL ')+name,flush=True)
    with tempfile.TemporaryDirectory(prefix='idiom-installed-') as td:
        w=Path(td);prefix=w/'prefix with spaces';(prefix/'bin').mkdir(parents=True);installed=prefix/'bin/idiom';shutil.copy2(exe,installed);share=prefix/'share/idiom';shutil.copytree(BS/'user_runtime',share/'runtime');shutil.copytree(ROOT/'stdlib',share/'stdlib')
        test('installed new project',call([installed,'new','Demo'],w),(0,'',''));proj=w/'Demo';src=proj/'src/main.idiom';src.write_text('module App contains\n    import minInt from StdMath\n    routine main of type action implements\n        show minInt taking 8 and 3\n')
        def invoke(*args,more=None):return call([installed,*args],proj,more)
        test('no environment installed runtime/library',invoke('run'),(0,'3\n',''))
        test('empty override disables',invoke('check',more={'IDIOM_STDLIB_DIR':''})[0],2)
        test('invalid explicit override fails closed',invoke('check',more={'IDIOM_STDLIB_DIR':str(w/'missing')})[0],2)
        test('lock create',invoke('lock')[0],0);lock=(proj/'idiom.lock').read_text();test('installed origin in lock','stdlib/StdMath.idiom' in lock)
        q=invoke('run','--cached','--locked');test('first locked cached run',(q[0],q[1],'cache miss' in q[2]),(0,'3\n',True))
        q=invoke('run','--cached','--locked');test('second locked cached run',(q[0],q[1],'cache hit' in q[2]),(0,'3\n',True))
        lib=share/'stdlib/StdMath.idiom';original=lib.read_text();lib.write_text(original+'\n-- content change\n');test('installed library change invalidates lock',invoke('lock-check')[0],2)
        q=invoke('run','--cached');test('installed library edit invalidates cache',(q[0],q[1],'cache miss' in q[2]),(0,'3\n',True));lib.write_text(original)
        replacement='module StdMath contains\n    export minInt\n    routine minInt of type calculation taking a of type integer and b of type integer giving back integer implements\n        give back 77\n';override=w/'override';override.mkdir();(override/'StdMath.idiom').write_text(replacement)
        test('explicit override wins',invoke('run',more={'IDIOM_STDLIB_DIR':str(override)}),(0,'77\n',''))
        local=proj/'src/StdMath.idiom';local.write_text(replacement.replace('77','88'));test('local source wins',invoke('run',more={'IDIOM_STDLIB_DIR':str(override)}),(0,'88\n',''));test('local origin invalidates lock',invoke('lock-check')[0],2);local.unlink()
        vendored=proj/'deps';vendored.mkdir(exist_ok=True);dep=vendored/'StdMath.idiom';dep.write_text(replacement.replace('77','99'))
        test('vendored source wins',invoke('run',more={'IDIOM_STDLIB_DIR':str(override)}),(0,'99\n',''))
        local.write_text(replacement);test('local and vendored ambiguity rejected',invoke('check')[0],2);local.unlink();dep.unlink()
        # Exact suite labels and no test execution during inventory, even with a failing test.
        suite=ROOT/'tests/e4d/isolated.test.idiom';hello=ROOT/'examples/positive/01_hello.idiom';labels=['Alpha.First','Alpha.Failure','Alpha.Third','Beta.Third']
        test('inventory only',call([installed,'test','--list',suite],w),(0,''.join(f'{suite}::{x}\n' for x in labels),''))
        test('plain test inventory',call([installed,'test','--list',hello],w),(0,f'{hello}\n',''))
        test('inventory does not invoke C compiler',call([installed,'test','--list',suite],w,{'IDIOM_CC':'/nonexistent/cc'}),(0,''.join(f'{suite}::{x}\n' for x in labels),''))
        discovered=w/'discovery';discovered.mkdir();shutil.copyfile(hello,discovered/'z.test.idiom');shutil.copyfile(suite,discovered/'a.test.idiom');shutil.copyfile(suite,discovered/'ignored.idiom')
        test('sorted test inventory discovery',call([installed,'test','--list','--discover',discovered],w),(0,''.join(f'{discovered/"a.test.idiom"}::{x}\n' for x in labels)+f'{discovered/"z.test.idiom"}\n',''))
        q=call([installed,'test','--select','Alpha.Third',suite],w);test('exact suite selection',(q[0],q[1],'1/1 passed' in q[2],'Alpha.First' in q[2]),(0,'third\n',True,False))
        q=call([installed,'test','--timeout','30','--select','Beta.Third',suite],w);test('option ordering and exact selection',(q[0],q[1]),(0,'beta\n'))
        q=call([installed,'test','--select','Alpha.Failure',suite],w);test('selected failure propagates',(q[0],q[1],'0/1 passed' in q[2]),(1,'',True))
        q=call([installed,'test','--select','Unknown.Test',suite],w);test('unknown selection rejects without running',(q[0],q[1],'no such suite test' in q[2]),(1,'',True))
        for options in [['--list','--select','Alpha.Third'],['--timeout','1','--timeout','2'],['--unknown'],['--select','Alpha.Third','--discover']]:test('invalid option combination '+str(options),call([installed,'test',*options,suite],w)[0],2)
    a.output.write_text(json.dumps(rows,indent=2)+'\n');print(len(rows),sum(r['passed'] for r in rows));return int(not all(r['passed'] for r in rows))
if __name__=='__main__':raise SystemExit(main())

#!/usr/bin/env python3
"""Native independent-object CLI tests. Python only instruments tests, not the driver."""
import argparse,json,os,shutil,subprocess,sys,tempfile
from pathlib import Path
p=argparse.ArgumentParser(description=__doc__);p.add_argument('compiler',type=Path);p.add_argument('output',type=Path);a=p.parse_args()
root=Path(__file__).resolve().parents[2];c=a.compiler.resolve();out=a.output.resolve();out.mkdir(parents=True,exist_ok=True)
runtime=root/'bootstrap/user_runtime';env=dict(os.environ,IDIOM_RUNTIME_DIR=str(runtime),ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1')
rows=[]
def run(args,extra=None):
    r=subprocess.run(list(map(str,args)),env=dict(env,**(extra or {})),capture_output=True,text=True,timeout=180);return r.returncode,r.stdout,r.stderr
def test(name,ok,observed):
    rows.append(dict(name=name,passed=bool(ok),observed=observed));print(('PASS ' if ok else 'FAIL ')+name,flush=True)
fixtures=[('collisions','tests/e3d/separate/src/main.idiom','2\n101\nalpha-42\ntrue\n2\n',['x','y'],3),('diamond','tests/e3d/dag/src/main.idiom','2\n102\nbase-42\n',[],4),('nested','tests/e3d/nested_objects/main.idiom','42\nhello\n',[],2),('recursive','tests/e3_mutual_abi/main.idiom','11\n99\n11\nbranch\n',[],2)]
with tempfile.TemporaryDirectory(prefix='idiom-e3n-test-') as td:
    w=Path(td)
    # An ordinary direct run, then separate build with GCC LTO and Clang sanitizers.
    for name,src,expected,args,nmod in fixtures:
        source=root/src;q=run([c,'run','--separate',source,'--',*args]);test(name+' direct native run',q==(0,expected,''),q)
        for lane,cc,flags in [('lto','gcc',['-flto','-Werror=lto-type-mismatch']),('san','clang',['-fsanitize=address,undefined','-fno-omit-frame-pointer'])]:
            capture=out/(name+'-'+lane);capture.mkdir(exist_ok=True);wrapper=w/'cc';wrapper.write_text('#!'+sys.executable+'\nimport json,sys,subprocess,shutil,pathlib\na=sys.argv[1:]; r=subprocess.run('+repr([shutil.which(cc),*flags])+'+a); d=pathlib.Path('+repr(str(capture))+');\nwith (d/"argv.jsonl").open("a") as f: f.write(json.dumps(a)+"\\n")\nif r.returncode==0 and "-c" in a:\n for x in (a[a.index("-c")+1],a[a.index("-o")+1]): shutil.copyfile(x,d/pathlib.Path(x).name)\nsys.exit(r.returncode)\n');wrapper.chmod(0o755)
            dest=w/(name+'-'+lane);q=run([c,'build','--separate',source,'-o',dest],{'IDIOM_CC':str(wrapper)});test(name+' '+lane+' build',q==(0,'','') and dest.exists(),q)
            if dest.exists():
                q=run([dest,*args]);test(name+' '+lane+' execution',q==(0,expected,''),q)
            objs=sorted(capture.glob('*.o'));headers=[run(['readelf','-h',x]) for x in objs];test(name+' '+lane+' distinct ELF objects',len(objs)==nmod+1 and all(z[0]==0 and 'REL (Relocatable file)' in z[1] for z in headers),[x.name for x in objs])
            if lane=='san':
                symbols={x.name:run(['nm','-g',x])[1] for x in objs};(capture/'symbols.json').write_text(json.dumps(symbols,indent=2));test(name+' single entry and runtime object',sum(any(line.endswith(' T main') for line in z.splitlines()) for z in symbols.values())==1 and 'runtime.o' in symbols,list(symbols))
    src=root/fixtures[0][1];keep=w/'keep';keep.write_text('KEEP');q=run([c,'build','--separate',src,'-o',keep]);test('existing output preserved',q[0]!=0 and keep.read_text()=='KEEP',q)
    link=w/'link';link.symlink_to(keep);q=run([c,'build','--separate',src,'-o',link]);test('symlink output preserved',q[0]!=0 and link.is_symlink() and keep.read_text()=='KEEP',q)
    dest=w/'failed';q=run([c,'build','--separate',src,'-o',dest],{'IDIOM_CC':'/bin/false'});test('failed C compiler publishes nothing',q[0]!=0 and not dest.exists() and not list(w.glob('.idiom-separate-*')),q)
    fake=w/'runtime';shutil.copytree(runtime,fake);f=fake/'idiom_shared_runtime.h';f.write_bytes(f.read_bytes()+b'\n/* corrupt */\n');q=run([c,'build','--separate',src,'-o',dest],{'IDIOM_RUNTIME_DIR':str(fake)});test('runtime pin corruption rejected',q[0]!=0 and 'pin mismatch' in q[2] and not dest.exists(),q)
    mod=w/'modules';mod.mkdir();lib=mod/'Lib.idiom';main=mod/'main.idiom'
    lib.write_text('module Lib contains\n    export identity\n    routine identity of type calculation generic over T taking value of type T giving back T implements\n        give back value\n');main.write_text('module App contains\n    import identity from Lib\n    routine main of type action implements\n        show identity taking 7\n');q=run([c,'build','--separate',main,'-o',dest]);test('unsupported generic interface fails closed',q[0]!=0 and 'unsupported signature' in q[2] and not dest.exists(),q)
    lib.write_text('module Lib contains\n    export identity\n    routine identity of type calculation taking value of type integer giving back integer implements\n        give back value\n');main.write_text('module App contains\n    import identity from Lib\n    issue Fault carries\n        property message of type string\n    routine main of type action implements\n        attempt\n            raise Fault taking "bad"\n        recover taking err of type Fault then\n            show message from err\n');q=run([c,'build','--separate',main,'-o',dest]);test('unsupported exception ABI fails closed',q[0]!=0 and not dest.exists(),q)
    main.write_text('module App contains\n    routine main of type action implements\n        show 1\n');q=run([c,'build','--separate',main,'-o',dest]);test('single module not silently whole-program linked',q[0]!=0 and not dest.exists(),q)
    test('private staging removed',not list(w.glob('.idiom-separate-*')),list(map(str,w.glob('.idiom-separate-*'))))
(out/'summary.json').write_text(json.dumps(dict(passed=sum(x['passed'] for x in rows),total=len(rows),rows=rows),indent=2)+'\n');print(sum(x['passed'] for x in rows),len(rows));raise SystemExit(not all(x['passed'] for x in rows))

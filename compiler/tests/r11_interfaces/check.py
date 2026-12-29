#!/usr/bin/env python3
"""Source-free trusted leaf interfaces and concrete aggregate optional ABI.
The Python harness instruments GCC/Clang; the native CLI does all compiling.
"""
import argparse, hashlib, json, os, shutil, subprocess, sys, tempfile
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('compiler',type=Path);p.add_argument('output',type=Path);a=p.parse_args()
R=Path(__file__).resolve().parents[2];C=a.compiler.resolve();O=a.output.resolve();O.mkdir(parents=True,exist_ok=True)
env=dict(os.environ,IDIOM_RUNTIME_DIR=str(R/'bootstrap/user_runtime'),IDIOM_STDLIB_DIR=str(R/'stdlib'),ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1')
# Explicit test toolchain; never inherit a user's wrapper.
env.pop('IDIOM_CC',None)
rows=[]
def run(*args,extra=None,cwd=None):
    r=subprocess.run(list(map(str,args)),env=dict(env,**(extra or {})),cwd=cwd,capture_output=True,text=True,timeout=180)
    return r.returncode,r.stdout,r.stderr
def ck(name,yes,observed=None):
    rows.append(dict(name=name,passed=bool(yes),observed=observed));print(('PASS ' if yes else 'FAIL ')+name,flush=True)
def expect(name,q,stdout=None,contains=None):
    ck(name,q[0]==0 and (stdout is None or q[1]==stdout) and (contains is None or contains in q[2]),q)
def reject(name,q,dest=None):
    ck(name,q[0]!=0 and not q[1] and (dest is None or not dest.exists()),q)
fixtures=[('scalar','e3_optional_abi','Maybe','42\nmanaged\nfalse\nabsent\n'),('aggregate','e3_aggregate_optional_abi','MaybeRecord','42\nmanaged\n'),('recursive','e3_recursive_optional_abi','Families','42\n7\nbranch\n')]
with tempfile.TemporaryDirectory(prefix='idiom-r11-') as td:
    w=Path(td)
    for label,folder,name,want in fixtures:
        src=R/'tests'/folder/'main.idiom'
        for lane,cc,flags in [('gcc','gcc',['-flto','-Werror=lto-type-mismatch']),('clang','clang',['-fsanitize=address,undefined','-fno-omit-frame-pointer'])]:
            case=w/(label+'-'+lane);case.mkdir();capture=O/(label+'-'+lane);capture.mkdir();wrapper=case/'cc';log=case/'argv.jsonl'
            wrapper.write_text('#!'+sys.executable+'\nimport sys,json,subprocess,os,shutil,pathlib\na=sys.argv[1:]; p=subprocess.run('+repr([shutil.which(cc),*flags])+'+a); log=pathlib.Path(os.environ["R11_TEST_LOG"]); cap=pathlib.Path(os.environ["R11_TEST_CAPTURE"]);\nwith log.open("a") as f: f.write(json.dumps(a)+"\\n")\nif p.returncode==0 and "-c" in a:\n for x in (a[a.index("-c")+1],a[a.index("-o")+1]): shutil.copyfile(x,cap/pathlib.Path(x).name)\nsys.exit(p.returncode)\n');wrapper.chmod(0o755)
            extra={'IDIOM_CC':str(wrapper),'R11_TEST_LOG':str(log),'R11_TEST_CAPTURE':str(capture)}
            bundle=case/'bundle';q=run(C,'interface-pack',src,bundle,extra=extra);expect(label+' '+lane+' interface pack',q,'','packed '+name)
            if not bundle.exists():continue
            iface=bundle/(name+'.idiom-interface');obj=bundle/(name+'.o');rec=bundle/(name+'.receipt');root=bundle/'main.idiom';shutil.copyfile(src,root)
            ck(label+' '+lane+' no provider implementation',not (bundle/(name+'.idiom')).exists() and sorted(x.name for x in bundle.iterdir())==sorted([iface.name,obj.name,rec.name,root.name]))
            it=iface.read_text();rt=rec.read_text();ck(label+' '+lane+' public interface only','generic over' not in it and 'give back present' not in it and hashlib.sha256(iface.read_bytes()).hexdigest() in rt and hashlib.sha256(obj.read_bytes()).hexdigest() in rt and hashlib.sha256(C.read_bytes()).hexdigest() in rt)
            hdr=run('readelf','-h',obj);ck(label+' '+lane+' genuine ELF',hdr[0]==0 and 'REL (Relocatable file)' in hdr[1],hdr)
            # Private generic specializations must not appear in global symbol list.
            # LTO may omit static symbols entirely; check emitted C declarations too.
            source=(capture/'unit1.c').read_text();symbols=run('nm','-g',obj)
            ck(label+' '+lane+' local generic specialization', '__mono__' in source and any(line.startswith('static ') and 'idiom_r_' in line and '__mono__' in line and 'optional_' not in line for line in source.splitlines()) and not any('__mono__' in line and 'idiom_r_' in line for line in symbols[1].splitlines()),symbols)
            # Ordinary source resolution must not treat interface stubs as implementations.
            reject(label+' '+lane+' ordinary build refuses absent source',run(C,'run','--separate',root,extra=extra))
            log.write_text('');dest=bundle/'application';q=run(C,'build','--interface-only',root,'-o',dest,extra=extra);expect(label+' '+lane+' consumer link',q,'','reused verified '+name+' object')
            argv=[json.loads(s) for s in log.read_text().splitlines()];compiled=[Path(v[v.index('-c')+1]).name for v in argv if '-c' in v]
            ck(label+' '+lane+' no provider recompilation', sorted(compiled)==['idiom_shared_runtime.c','unit0.c'],compiled)
            if dest.exists():expect(label+' '+lane+' independent executable',run(dest),want)
            # Retain checked artifact and public ABI evidence.
            for f in (iface,obj,rec):shutil.copyfile(f,capture/f.name)
            if lane=='gcc':
                # Fresh consumer with body changed, same interface/object.
                old=root.read_text();root.write_text(old+'        show "consumer changed"\n');expect(label+' consumer body change',run(C,'run','--interface-only',root,extra=extra),want+'consumer changed\n','reused verified');root.write_text(old)
                # Interface-only should not consult even an invalid provider source next to it.
                fake=bundle/(name+'.idiom');fake.write_text('invalid provider source\n');expect(label+' no source fallback',run(C,'run','--interface-only',root,extra=extra),want,'reused verified');fake.unlink()
                dest2=bundle/'failed'
                for tag,f,mutate in [('object',obj,lambda b:b[:-1]+bytes([b[-1]^1])),('receipt',rec,lambda b:b.replace(b'compiler ',b'compiler 0')),('interface',iface,lambda b:b+b'-- modified\n')]:
                    before=f.read_bytes();f.write_bytes(mutate(before));reject(label+' tampered '+tag,run(C,'build','--interface-only',root,'-o',dest2,extra=extra),dest2);f.write_bytes(before)
                before=obj.read_bytes();obj.unlink();external=case/'external.o';external.write_bytes(before);obj.symlink_to(external);reject(label+' symlink object rejected',run(C,'build','--interface-only',root,'-o',dest2,extra=extra),dest2);obj.unlink();obj.write_bytes(before)
                reject(label+' different C driver rejected',run(C,'build','--interface-only',root,'-o',dest2,extra={**extra,'IDIOM_CC':'clang'}),dest2)
                reject(label+' pack refuses existing directory',run(C,'interface-pack',src,bundle,extra=extra))
                ck(label+' original bundle intact',obj.read_bytes()==before and dest.exists())
    # General aggregate ABI: direct non-generic concrete sources, native driver.
    for label,folder,name,want in fixtures[1:]:
        expect(label+' direct aggregate optional',run(C,'run','--separate',R/'tests/r11_interfaces'/label/'main.idiom'),want)
    # Native documentation renders aggregate optional identities in source grammar.
    q=run(C,'doc','--markdown',R/'tests/e3_aggregate_optional_abi/main.idiom');ck('record optional Markdown',q[0]==0 and 'giving back optional Detail' in q[1] and 'taking value of type optional Detail' in q[1],q)
    # Namespace match payload binding can share name with a private routine.
    d=w/'namespace';d.mkdir();lib=d/'Lib.idiom';lib.write_text('module Lib contains\n    export answer\n    routine answer of type calculation taking n of type integer giving back integer implements\n        give back n plus 1\n    routine hidden of type calculation taking n of type integer giving back integer implements\n        give back n\n');main=d/'main.idiom'
    head='module App contains\n    import answer from Lib\n    routine main of type action implements\n        create x of type optional integer set to present of integer taking 9\n        match x with\n            when present of integer as hidden then\n                show hidden\n            when absent of integer then\n                show "absent"\n'
    main.write_text(head+'        show answer taking 1\n');expect('match arm routine-name collision',run(C,'run',main),'9\n2\n')
    main.write_text(head+'        show hidden\n');reject('match binding out of scope',run(C,'run',main))
    main.write_text(head.replace('show hidden\n','show hidden taking 1\n'));reject('match binding not private invocation',run(C,'run',main))
    # Explicit exported generic ABI remains rejected; no stub fallback.
    lib.write_text('module Lib contains\n    export identity\n    routine identity of type calculation generic over T taking value of type T giving back T implements\n        give back value\n');main.write_text('module App contains\n    import identity from Lib\n    routine main of type action implements\n        show identity taking 7\n');dest=w/'generic-pack';reject('exported generic pack fails closed',run(C,'interface-pack',main,dest),dest)
    # Provider graph with transitive dependency is outside sealed leaf v1.
    dest=w/'dag-pack';reject('transitive provider pack fails closed',run(C,'interface-pack',R/'tests/e3d/dag/src/main.idiom',dest),dest)
    # Private record closure cannot escape via an optional signature.
    lib.write_text('module Lib contains\n    export make\n    blueprint Hidden defines\n        property n of type integer\n    routine make of type calculation giving back optional Hidden implements\n        give back absent of Hidden\n');main.write_text('module App contains\n    import make from Lib\n    routine main of type action implements\n        show 7\n');dest=w/'private-pack';reject('private payload closure fails closed',run(C,'interface-pack',main,dest),dest)
summary=dict(passed=sum(x['passed'] for x in rows),total=len(rows),rows=rows)
(O/'summary.json').write_text(json.dumps(summary,indent=2)+'\n');print(summary['passed'],summary['total'],flush=True);raise SystemExit(summary['passed']!=summary['total'])

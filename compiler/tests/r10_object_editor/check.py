"""R10 native object cache, scalar optionals, Markdown docs, formatting and debugger checks."""
from pathlib import Path
import argparse, hashlib, json, os, shutil, subprocess, tempfile, sys
p=argparse.ArgumentParser();p.add_argument('compiler',type=Path);p.add_argument('output',type=Path);a=p.parse_args();C=a.compiler.resolve();R=Path(__file__).resolve().parents[2];F=Path(__file__).resolve().parent
rows=[];blocked=[];env={**os.environ,'IDIOM_RUNTIME_DIR':str(R/'bootstrap/user_runtime'),'IDIOM_STDLIB_DIR':str(R/'stdlib'),'IDIOM_CC':'gcc','ASAN_OPTIONS':'detect_leaks=1:halt_on_error=1','UBSAN_OPTIONS':'halt_on_error=1'}
# The cache is intentionally unavailable for these environmental overrides.
for k in list(env):
    if k.startswith(('LD_','GCC_')) or k in ('COMPILER_PATH','LIBRARY_PATH','CPATH','C_INCLUDE_PATH','GCONV_PATH','DEPENDENCIES_OUTPUT','SUNPRO_DEPENDENCIES'):env.pop(k)
def run(w,*args,extra=None):
    q=subprocess.run([str(x) for x in args],cwd=w,env={**env,**(extra or {})},capture_output=True,text=True,timeout=180);return q.returncode,q.stdout,q.stderr
def ck(name,ok,detail=None):
    rows.append(dict(case=name,passed=bool(ok),detail=detail));print(name,'PASS' if ok else 'FAIL',flush=True)
def expect(name,q,fn):ck(name,fn(*q),q)
with tempfile.TemporaryDirectory(prefix='idiom-r10-') as td:
    w=Path(td);(w/'src').mkdir();(w/'idiom.toml').write_text('name = "Cache"\nentry = "src/main.idiom"\n')
    for f in (R/'tests/e3_native_cli/lists').glob('*.idiom'):shutil.copyfile(f,w/'src'/f.name)
    args=(C,'run','--separate','--project','--cached');expected='42\nmanaged\n1\n';cache=w/'.idiom-separate-cache'
    expect('cold object cache',run(w,*args),lambda r,o,e:r==0 and o==expected and all('idiom ELF cache: miss '+x in e for x in ('runtime','Lists','App')))
    entries=sorted(cache.glob('*.elf'));magic=b'IDIOM-R10-ELF64-1\n';valid=True;symbols=[]
    for i,f in enumerate(entries):
        raw=f.read_bytes();parts=raw.split(b'\n',3);payload=parts[3] if len(parts)==4 else b'';obj=w/f'object{i}.o';obj.write_bytes(payload)
        valid &= raw.startswith(magic) and parts[1].decode()==f.stem and parts[2].decode()==hashlib.sha256(payload).hexdigest() and not (f.stat().st_mode&0o077) and 'REL (Relocatable file)' in run(w,'readelf','-h',obj)[1]
        symbols.append(run(w,'nm','-g',obj)[1])
    ck('three checksummed real ELF objects',len(entries)==3 and valid and sum(' T main\n' in x for x in symbols)==1,[x.name for x in entries]);ck('owner and consumer symbol link',any(' U idiom_e3n_5_Lists_numbers' in x for x in symbols) and any(' T idiom_e3n_5_Lists_numbers' in x for x in symbols),symbols)
    before={f.name:(f.stat().st_ino,hashlib.sha256(f.read_bytes()).hexdigest()) for f in entries}
    expect('warm object cache',run(w,*args),lambda r,o,e:r==0 and o==expected and all('idiom ELF cache: hit '+x in e for x in ('runtime','Lists','App')))
    ck('warm objects not republished',before=={f.name:(f.stat().st_ino,hashlib.sha256(f.read_bytes()).hexdigest()) for f in cache.glob('*.elf')})
    provider=w/'src/Lists.idiom';consumer=w/'src/main.idiom';provider.write_text(provider.read_text().replace('containing n','containing 99'))
    expect('provider-only object invalidation',run(w,*args),lambda r,o,e:r==0 and o=='99\nmanaged\n1\n' and 'idiom ELF cache: miss Lists' in e and 'idiom ELF cache: hit App' in e and 'idiom ELF cache: hit runtime' in e)
    provider.write_text(provider.read_text().replace('taking n of type integer','taking n of type string'));consumer.write_text(consumer.read_text().replace('numbers taking 42','numbers taking "changed"'))
    expect('interface object invalidation',run(w,*args),lambda r,o,e:r==0 and o=='99\nmanaged\n1\n' and 'idiom ELF cache: miss Lists' in e and 'idiom ELF cache: miss App' in e and 'idiom ELF cache: hit runtime' in e)
    expect('environment fingerprint invalidation',run(w,*args,extra={'SOURCE_DATE_EPOCH':'1797123456'}),lambda r,o,e:r==0 and all('idiom ELF cache: miss '+x in e for x in ('runtime','Lists','App')))
    expect('same new environment warm',run(w,*args,extra={'SOURCE_DATE_EPOCH':'1797123456'}),lambda r,o,e:r==0 and all('idiom ELF cache: hit '+x in e for x in ('runtime','Lists','App')))
    expect('clang bypass remains correct',run(w,*args,extra={'IDIOM_CC':'clang'}),lambda r,o,e:r==0 and o=='99\nmanaged\n1\n' and 'ELF cache: bypass' in e and 'ELF cache: hit' not in e)
    # No caching if compiler search path is overridden, even if GCC behaves identically.
    expect('override bypass',run(w,*args,extra={'CPATH':str(w)}),lambda r,o,e:r==0 and o=='99\nmanaged\n1\n' and 'ELF cache: bypass' in e)
    entries=list(cache.glob('*.elf'))
    for f in entries:f.write_bytes(b'corrupt')
    expect('corruption recompiles safely',run(w,*args),lambda r,o,e:r==0 and o=='99\nmanaged\n1\n' and all('idiom ELF cache: miss '+x in e for x in ('runtime','Lists','App')))
    ck('invalid ELF cache not overwritten',all(f.read_bytes()==b'corrupt' for f in entries))
    victim=entries[0];victim.unlink();sentinel=w/'sentinel';sentinel.write_text('keep');victim.symlink_to(sentinel)
    expect('symlink cache ignored',run(w,*args),lambda r,o,e:r==0 and sentinel.read_text()=='keep' and victim.is_symlink())
    expect('clean refuses symlink',run(w,C,'cache-clean','--separate'),lambda r,o,e:r!=0 and victim.is_symlink());victim.unlink()
    expect('clean removes object and source cache',run(w,C,'cache-clean','--separate'),lambda r,o,e:r==0 and not cache.exists())
    # Native scalar optional ABI; explicit generic interfaces remain unsupported.
    opt=F/'main.idiom';want='42\nmanaged\nfalse\nabsent\n'
    expect('scalar optional normal native GCC',run(w,C,'run','--separate',opt),lambda r,o,e:r==0 and o==want and not e)
    expect('scalar optional native Clang',run(w,C,'run','--separate',opt,extra={'IDIOM_CC':'clang'}),lambda r,o,e:r==0 and o==want and not e)
    for name,cc,flags in [('lto','gcc',['-flto','-Werror=lto-type-mismatch']),('san','clang',['-fsanitize=address,undefined','-fno-omit-frame-pointer'])]:
        wrapper=w/f'cc-{name}';capture=w/f'capture-{name}';capture.mkdir();wrapper.write_text('#!'+sys.executable+'\nimport sys,subprocess,shutil,pathlib\na=sys.argv[1:];r=subprocess.run('+repr([shutil.which(cc),*flags])+'+a);d=pathlib.Path('+repr(str(capture))+');\nif r.returncode==0 and "-c" in a:\n for x in (a[a.index("-c")+1],a[a.index("-o")+1]):shutil.copyfile(x,d/pathlib.Path(x).name)\nsys.exit(r.returncode)\n');wrapper.chmod(0o755);dest=w/f'optional-{name}'
        expect('optional '+name+' build',run(w,C,'build','--separate',opt,'-o',dest,extra={'IDIOM_CC':str(wrapper)}),lambda r,o,e:r==0 and dest.exists() and not e)
        if dest.exists():expect('optional '+name+' execution',run(w,dest),lambda r,o,e:r==0 and o==want and not e)
        objs=list(capture.glob('*.o'));text='\n'.join(f.read_text() for f in capture.glob('unit*.c'));ck('optional '+name+' tagged layouts and three objects',len(objs)==3 and all('idiom_e3n_abi1_optional_'+x in text for x in ('integer','boolean','string')) and 'static idiom_record_e2internal_Optional__mono__integer idiom_r_e2internal_optional_present' in text)
        if name=='san' and a.output:
            # Evidence of actual generated ABI and exported symbol layout.
            for f in capture.glob('unit*.c'):shutil.copyfile(f,a.output.parent/(a.output.stem+'-'+f.name))
    expect('private generic scalar wrappers',run(w,C,'run','--separate',R/'tests/e3_optional_abi/main.idiom'),lambda r,o,e:r==0 and o==want and not e)
    expect('Markdown native optional documentation',run(w,C,'doc','--markdown',opt),lambda r,o,e:r==0 and '## Module `Maybe`' in o and 'giving back optional integer' in o and 'taking value of type optional boolean giving back optional boolean' in o and 'generic over null' not in o and not e)
    expect('Markdown native library documentation',run(w,C,'doc','--markdown','--library',F/'Maybe.idiom'),lambda r,o,e:r==0 and '### routine `message`' in o and 'giving back optional string' in o)
    expect('JSON interface retained',run(w,C,'doc',opt),lambda r,o,e:r==0 and json.loads(o)['format']=='IDIOM-E3D-TYPED-SOURCE-1')
    dirty='module  Demo contains\n    routine  main of type action implements\n        show  "Hello  spaces"  \n';src=w/'format.idiom';src.write_text(dirty);out=w/'formatted.idiom';canonical='module Demo contains\n    routine main of type action implements\n        show "Hello  spaces"\n'
    expect('token-aware formatter string preservation',run(w,C,'fmt',src,'-o',out),lambda r,o,e:r==0 and out.read_text()==canonical and src.read_text()==dirty)
    expect('formatter idempotent',run(w,C,'fmt','--check',out),lambda r,o,e:r==0 and not e)
    expect('strict lint uses native gate',run(w,C,'lint','--ownership-required',out),lambda r,o,e:r==0 and '0 warning(s)' in o)
    # Native debugger bundle retains generated source and DWARF information.
    bundle=w/'debug';expect('debug build',run(w,C,'debug','--build',out,bundle),lambda r,o,e:r==0 and (bundle/'program.c').exists() and (bundle/'program').exists() and 'DWARF' in o)
    if (bundle/'program').exists():
        expect('debug executable',run(w,bundle/'program'),lambda r,o,e:r==0 and o=='Hello  spaces\n')
        expect('debug DWARF sections',run(w,'readelf','-S',bundle/'program'),lambda r,o,e:r==0 and '.debug_info' in o and '.debug_line' in o)
        expect('debug source line table',run(w,'readelf','--debug-dump=decodedline',bundle/'program'),lambda r,o,e:r==0 and 'program.c' in o)
        expect('debug no overwrite',run(w,C,'debug','--build',out,bundle),lambda r,o,e:r!=0 and (bundle/'program.c').exists())
        # External debugger availability is independent of DWARF generation.
        probe=run(w,'lldb','--version') if shutil.which('lldb') else (127,'','lldb not installed')
        if probe[0]==0:
            expect('LLDB resolves native routine',run(w,'lldb','-b','-o','image lookup -n idiom_r_main',str(bundle/'program')),lambda r,o,e:r==0 and 'idiom_r_main' in o and 'program.c' in o)
        else:blocked.append({'case':'LLDB real symbol lookup','reason':probe});print('LLDB real symbol lookup BLOCKED',probe,flush=True)
        mocks=w/'debuggers';mocks.mkdir()
        for name in ('gdb','lldb'):
            tool=mocks/name;tool.write_text('#!'+sys.executable+'\nimport sys,json\nprint(json.dumps(sys.argv[1:]))\n');tool.chmod(0o755)
            expect(name+' launcher argv',run(w,C,'debug','--'+name,bundle,'--','argument with spaces',extra={'PATH':str(mocks)+':'+env['PATH']}),lambda r,o,e:r==0 and json.loads(o)==(['--args' if name=='gdb' else '--',str(bundle/'program'),'argument with spaces']) and not e)
    bad=w/'bad.idiom';bad.write_text('not IDIOM\n');badbundle=w/'bad-debug';expect('failed debug build cleans staging',run(w,C,'debug','--build',bad,badbundle),lambda r,o,e:r!=0 and not badbundle.exists())
    expect('debug refuses unmarked directory',run(w,C,'debug','--gdb',w),lambda r,o,e:r!=0 and 'invalid debug bundle' in e)
summary=dict(checks=len(rows),passed=sum(x['passed'] for x in rows),rows=rows);a.output.write_text(json.dumps(summary,indent=2)+'\n');print(summary['passed'],summary['checks'],flush=True);raise SystemExit(summary['passed']!=summary['checks'])

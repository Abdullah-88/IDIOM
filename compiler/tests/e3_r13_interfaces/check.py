#!/usr/bin/env python3
"""Native multiple-leaf interface consumption, without provider sources."""
import hashlib,json,os,shutil,subprocess,sys,tempfile
from pathlib import Path
R=Path(__file__).resolve().parents[2]; C=Path(sys.argv[1]).resolve(); O=Path(sys.argv[2]).resolve(); O.mkdir(parents=True)
env={**os.environ,'IDIOM_RUNTIME_DIR':str(R/'bootstrap/user_runtime'),'IDIOM_STDLIB_DIR':str(R/'stdlib'),'ASAN_OPTIONS':'detect_leaks=1:halt_on_error=1','UBSAN_OPTIONS':'halt_on_error=1'};rows=[]
def run(*args,extra=None):
 p=subprocess.run(list(map(str,args)),env={**env,**(extra or {})},capture_output=True,text=True,timeout=180);return p

def ck(name,ok,observed=None):
 rows.append(dict(name=name,passed=bool(ok),observed=observed));print(('PASS ' if ok else 'FAIL ')+name,flush=True)
def good(name,p,stdout=None,contains=None):
 ck(name,p.returncode==0 and (stdout is None or p.stdout==stdout) and (contains is None or contains in p.stderr),[p.returncode,p.stdout,p.stderr])
 return p.returncode==0
def reject(name,p,dest):ck(name,p.returncode!=0 and not dest.exists(),[p.returncode,p.stdout,p.stderr])
with tempfile.TemporaryDirectory(prefix='idiom-r13-') as td:
 w=Path(td)
 for lane,cc,flags in [('gcc','gcc',['-flto','-Werror=lto-type-mismatch']),('clang','clang',['-fsanitize=address,undefined','-fno-omit-frame-pointer'])]:
  case=w/lane;case.mkdir(); capture=O/lane;capture.mkdir();wrapper=case/'cc';log=case/'argv.jsonl'
  wrapper.write_text('#!'+sys.executable+'\nimport sys,json,subprocess,os,pathlib\na=sys.argv[1:];p=subprocess.run('+repr([shutil.which(cc),*flags])+'+a)\nwith pathlib.Path(os.environ["R13_TEST_LOG"]).open("a") as f:f.write(json.dumps(a)+"\\n")\nsys.exit(p.returncode)\n');wrapper.chmod(0o755)
  extra={'IDIOM_CC':str(wrapper),'R13_TEST_LOG':str(log)};consumer=case/'consumer';consumer.mkdir(); ok=True
  for name,n in [('Alpha',1),('Beta',100),('MaybeRecord',0)]:
   src=case/(name+'-source');src.mkdir();bundle=case/(name+'-bundle')
   if n:
    (src/(name+'.idiom')).write_text(f'module {name} contains\n    export answer\n    routine answer of type calculation taking n of type integer giving back integer implements\n        give back n plus {n}\n')
    (src/'main.idiom').write_text(f'module App contains\n    import answer from {name}\n    routine main of type action implements\n        show answer taking 1\n')
   else:
    for f in (R/'tests/e3_aggregate_optional_abi').glob('*.idiom'):shutil.copyfile(f,src/f.name)
   q=run(C,'interface-pack',src/'main.idiom',bundle,extra=extra);ok=good(lane+' pack '+name,q,'','packed '+name) and ok
   if not bundle.exists():continue
   for f in bundle.iterdir():shutil.copyfile(f,consumer/f.name);shutil.copyfile(f,capture/f.name)
   shutil.rmtree(src);shutil.rmtree(bundle)
   ck(lane+' ELF '+name, 'REL (Relocatable file)' in run('readelf','-h',consumer/(name+'.o')).stdout)
  if not ok:continue
  main=consumer/'main.idiom';original=(R/'tests/e3_aggregate_optional_abi/main.idiom').read_text().replace('    import Detail','    import answer from Alpha as A\n    import answer from Beta as B\n    import Detail').replace('        create data','        show answer from A taking 1\n        show answer from B taking 1\n        create data');main.write_text(original);shutil.copyfile(main,capture/'main.idiom')
  dest=consumer/'app';log.write_text('');p=run(C,'build','--interface-only',main,'-o',dest,extra=extra);good(lane+' link three providers',p,'','reused verified MaybeRecord object');ck(lane+' all three receipts used',all('reused verified '+n+' object' in p.stderr for n in ('Alpha','Beta','MaybeRecord')),p.stderr)
  argv=[json.loads(s) for s in log.read_text().splitlines()]; compiled=[Path(v[v.index('-c')+1]).name for v in argv if '-c' in v];ck(lane+' no provider recompile',sorted(compiled)==['idiom_shared_runtime.c','unit0.c'],compiled);shutil.copyfile(log,capture/'argv.jsonl')
  if dest.exists():good(lane+' execute',run(dest,extra=extra),'2\n101\n42\nmanaged\n')
  fail=consumer/'failed';reject(lane+' ordinary separate refuses no source',run(C,'build','--separate',main,'-o',fail,extra=extra),fail)
  for n in ('Alpha','Beta','MaybeRecord'):
   f=consumer/(n+'.o');b=f.read_bytes();f.write_bytes(b[:-1]+bytes([b[-1]^1]));reject(lane+' corrupt '+n,run(C,'build','--interface-only',main,'-o',fail,extra=extra),fail);f.write_bytes(b)
  for ext in ('.receipt','.idiom-interface'):
   f=consumer/('Beta'+ext);b=f.read_bytes();f.write_bytes(b+b'\nmodified\n');reject(lane+' corrupt '+ext,run(C,'build','--interface-only',main,'-o',fail,extra=extra),fail);f.write_bytes(b)
  f=consumer/'Beta.o';b=f.read_bytes();f.write_bytes((consumer/'Alpha.o').read_bytes());reject(lane+' swapped provider object',run(C,'build','--interface-only',main,'-o',fail,extra=extra),fail);f.write_bytes(b)
  f.unlink();f.symlink_to(consumer/'Alpha.o');reject(lane+' symbolic link',run(C,'build','--interface-only',main,'-o',fail,extra=extra),fail);f.unlink();reject(lane+' missing provider object',run(C,'build','--interface-only',main,'-o',fail,extra=extra),fail);f.write_bytes(b)
  # Refuse packing a provider which itself requires another binary provider.
  reject(lane+' pack multiple providers remains excluded',run(C,'interface-pack',R/'tests/e3d/dag/src/main.idiom',fail,extra=extra),fail)
  main.write_text(original+'        show "fresh consumer"\n');good(lane+' fresh consumer',run(C,'run','--interface-only',main,extra=extra),'2\n101\n42\nmanaged\nfresh consumer\n');ck(lane+' original executable retained',dest.exists())
(O/'summary.json').write_text(json.dumps({'passed':sum(x['passed'] for x in rows),'total':len(rows),'rows':rows},indent=2)+'\n');sys.exit(not all(x['passed'] for x in rows))

"""Additional negative and concurrent controls for R9 project cache and doctor."""
import argparse,concurrent.futures,json,os,shutil,subprocess,tempfile
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('compiler',type=Path);p.add_argument('output',type=Path);a=p.parse_args();C=a.compiler.resolve();R=Path(__file__).resolve().parents[2];env={**os.environ,'IDIOM_RUNTIME_DIR':str(R/'bootstrap/user_runtime'),'IDIOM_STDLIB_DIR':str(R/'stdlib')};rows=[]
def ck(name,ok,detail=None):rows.append({'case':name,'passed':bool(ok),'detail':detail});print(name,'PASS' if ok else 'FAIL',flush=True)
def run(w,*args,extra=None):
    q=subprocess.run([str(C),*map(str,args)],cwd=w,env={**env,**(extra or {})},capture_output=True,text=True,timeout=90);return q.returncode,q.stdout,q.stderr
with tempfile.TemporaryDirectory(prefix='idiom-r9-controls-') as d:
    w=Path(d);(w/'src').mkdir();(w/'idiom.toml').write_text('name = "Controls"\nentry = "src/main.idiom"\n')
    for f in (R/'tests/e3_native_cli/lists').glob('*.idiom'):shutil.copyfile(f,w/'src'/f.name)
    args=('run','--separate','--project','--cached');expected='42\nmanaged\n1\n';cache=w/'.idiom-separate-cache';other=w/'keep';other.mkdir();(other/'sentinel').write_text('keep');cache.symlink_to(other,target_is_directory=True)
    q=run(w,*args);ck('cache directory symlink rejected',q[0]!=0 and (other/'sentinel').read_text()=='keep',q);q=run(w,'cache-clean','--separate');ck('cache cleanup refuses symlink',q[0]!=0 and (other/'sentinel').exists(),q);cache.unlink()
    cache.mkdir(mode=0o700);(cache/'other').write_text('keep');q=run(w,*args);ck('unmarked cache refused',q[0]!=0 and (cache/'other').read_text()=='keep',q);shutil.rmtree(cache)
    q=run(w,*args);ck('initial cache',q[0]==0 and q[1]==expected,q)
    provider=w/'src/Lists.idiom';provider.write_text(provider.read_text().replace('containing n','containing 88'))
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        outcomes=list(pool.map(lambda _:run(w,*args),range(2)))
    ck('concurrent same-key publication',all(q[0]==0 and q[1]=='88\nmanaged\n1\n' for q in outcomes),outcomes)
    q=run(w,*args);ck('concurrent cache subsequent warm hit',q[0]==0 and q[1]=='88\nmanaged\n1\n' and 'hit Lists' in q[2] and 'hit App' in q[2],q)
    # Symlinked cache payload must not be followed or overwritten.
    item=next(cache.glob('*.c99'));item.unlink();sentinel=other/'sentinel';item.symlink_to(sentinel);q=run(w,*args);ck('cache payload symlink ignored',q[0]==0 and q[1]=='88\nmanaged\n1\n' and sentinel.read_text()=='keep' and item.is_symlink(),q)
    q=run(w,'cache-clean','--separate');ck('cleanup refuses linked cache entry',q[0]!=0 and item.is_symlink() and sentinel.read_text()=='keep',q);item.unlink();q=run(w,'cache-clean','--separate');ck('cleanup after removing invalid entry',q[0]==0 and not cache.exists(),q)
    runtime=w/'runtime';shutil.copytree(R/'bootstrap/user_runtime',runtime);target=runtime/'idiom_shared_runtime.c';target.write_bytes(target.read_bytes()+b'\n/* drift */\n');q=run(w,'doctor',extra={'IDIOM_RUNTIME_DIR':str(runtime)});ck('doctor rejects runtime digest drift',q[0]!=0 and 'runtime idiom_shared_runtime.c: FAIL' in q[1] and 'doctor: FAIL' in q[1],q)
summary={'checks':len(rows),'passed':sum(x['passed'] for x in rows),'rows':rows};a.output.write_text(json.dumps(summary,indent=2)+'\n');print(summary['passed'],summary['checks']);raise SystemExit(summary['passed']!=summary['checks'])

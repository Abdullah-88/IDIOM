"""Extract both Linux package formats; validate manifest and run installed CLI.
No host installation or root privileges required."""
import argparse, hashlib, io, json, os, re, shutil, subprocess, sys, tarfile, tempfile
from pathlib import Path
from idiom.editor_server import send,read_message
p=argparse.ArgumentParser();p.add_argument('package_dir',type=Path);p.add_argument('output',type=Path);a=p.parse_args();R=Path(__file__).resolve().parents[2];package=a.package_dir.resolve();rows=[]
env={k:v for k,v in os.environ.items() if not k.startswith('IDIOM_') and k not in ('PYTHONPATH','PYTHONHOME')}
def ck(name,ok,detail=None):rows.append(dict(case=name,passed=bool(ok),detail=detail));print(name,'PASS' if ok else 'FAIL',flush=True)
def run(cmd,cwd):
    p=subprocess.run(list(map(str,cmd)),cwd=cwd,env=env,capture_output=True,timeout=90);return p.returncode,p.stdout.decode('utf8','replace'),p.stderr.decode('utf8','replace')
with tempfile.TemporaryDirectory(prefix='idiom-r9-packages-') as d:
    w=Path(d); tar=next(package.glob('*.tar.gz'));deb=next(package.glob('*.deb'))
    outer={line.split()[1]:line.split()[0] for line in (package/'SHA256SUMS').read_text().splitlines()};ck('outer hashes',all(hashlib.sha256((package/name).read_bytes()).hexdigest()==h for name,h in outer.items()))
    with tarfile.open(tar) as f:
        members=f.getmembers();ck('tar safe names and regular entries',all(not x.name.startswith('/') and '..' not in Path(x.name).parts and (x.isfile() or x.isdir()) and not x.mode&0o6000 for x in members))
        (w/'tar').mkdir();f.extractall(w/'tar',filter='data')
    q=run(['dpkg-deb','-f',deb,'Architecture'],w);ck('deb architecture',q[0]==0 and q[1].strip()=='amd64',q)
    q=run(['dpkg-deb','-x',deb,w/'deb'],w);ck('deb extraction',q[0]==0,q)
    for tag,prefix in [('tar',w/'tar'),('deb',w/'deb/usr')]:
        C=prefix/'bin/idiom';L=prefix/'bin/idiom-lsp';manifest=prefix/'share/doc/idiom-native/SHA256SUMS';q=run(['sha256sum','-c',manifest],prefix);ck(tag+' payload manifest',q[0]==0,q[2])
        q=run([C,'version','--verbose'],w);ck(tag+' installed version and hash',q[0]==0 and 'R36-cross-milestone-preview' in q[1] and hashlib.sha256(C.read_bytes()).hexdigest() in q[1],q)
        q=run([C,'doctor'],w);ck(tag+' doctor auto discovery',q[0]==0 and 'doctor: OK' in q[1] and str(prefix) in q[1],q)
        src=w/(tag+'-math.idiom');src.write_text('module App contains\n    import minInt from StdMath\n    routine main of type action implements\n        show minInt taking 6 and 3\n');q=run([C,'run',src],w);ck(tag+' installed stdlib',q[0]==0 and q[1]=='3\n',q)
        for fixture,strict in [('json_arrays',True),('task_reuse',False)]:
            src=w/(tag+'-'+fixture+'.idiom');shutil.copyfile(R/'tests/r36_cross'/f'{fixture}.idiom',src)
            q=run([C,'run',*(['--ownership-required'] if strict else []),src],w);ck(tag+' installed '+fixture,q==(0,(R/'tests/r36_cross'/f'{fixture}.expected').read_text(),''),q)
        ck(tag+' provenance manifests',all((prefix/'share/doc/idiom-native'/f).is_file() for f in ['SOURCE-PINS.json','INPUT-SHA256SUMS','BUILD-METADATA.txt']))
        proj=w/(tag+'-project');(proj/'src').mkdir(parents=True);(proj/'idiom.toml').write_text('name = "App"\nentry = "src/main.idiom"\n')
        for f in (R/'tests/e3_native_cli/lists').glob('*.idiom'):shutil.copyfile(f,proj/'src'/f.name)
        q=run([C,'run','--separate','--project','--cached'],proj);ck(tag+' installed native separate project',q[0]==0 and q[1]=='42\nmanaged\n1\n',q)
        b=io.BytesIO()
        for m in [{'id':1,'method':'initialize','params':{}},{'id':2,'method':'shutdown'},{'method':'exit'}]:send(b,{'jsonrpc':'2.0',**m})
        q=subprocess.run([str(L)],cwd=w,env=env,input=b.getvalue(),capture_output=True,timeout=15);buf=io.BytesIO(q.stdout);first=read_message(buf) if q.stdout else None;ck(tag+' installed LSP launcher',q.returncode==0 and first and first['result']['capabilities']['definitionProvider'],q.stderr.decode())
    ck('identical installed compiler', (w/'tar/bin/idiom').read_bytes()==(w/'deb/usr/bin/idiom').read_bytes())
summary=dict(checks=len(rows),passed=sum(x['passed'] for x in rows),rows=rows);a.output.write_text(json.dumps(summary,indent=2)+'\n');print(summary['passed'],summary['checks']);raise SystemExit(summary['passed']!=summary['checks'])

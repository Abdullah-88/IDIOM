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
with tempfile.TemporaryDirectory(prefix='idiom-r42-packages-') as d:
    w=Path(d); tar=next(package.glob('*.tar.gz'));deb=next(package.glob('*.deb'))
    outer={line.split()[1]:line.split()[0] for line in (package/'SHA256SUMS').read_text().splitlines()};ck('outer hashes',all(hashlib.sha256((package/name).read_bytes()).hexdigest()==h for name,h in outer.items()))
    with tarfile.open(tar) as f:
        members=f.getmembers();ck('tar safe names and regular entries',all(not x.name.startswith('/') and '..' not in Path(x.name).parts and (x.isfile() or x.isdir()) and not x.mode&0o6000 for x in members))
        (w/'tar').mkdir();f.extractall(w/'tar',filter='data')
    q=run(['dpkg-deb','-f',deb,'Architecture'],w);ck('deb architecture',q[0]==0 and q[1].strip()=='amd64',q)
    q=run(['dpkg-deb','-x',deb,w/'deb'],w);ck('deb extraction',q[0]==0,q)
    for tag,prefix in [('tar',w/'tar'),('deb',w/'deb/usr')]:
        C=prefix/'bin/idiom';L=prefix/'bin/idiom-lsp';manifest=prefix/'share/doc/idiom-native/SHA256SUMS';q=run(['sha256sum','-c',manifest],prefix);ck(tag+' payload manifest',q[0]==0,q[2])
        q=run([C,'version','--verbose'],w);ck(tag+' installed version and hash',q[0]==0 and 'R42-resource-preflight-preview' in q[1] and hashlib.sha256(C.read_bytes()).hexdigest() in q[1],q)
        q=run([C,'doctor'],w);ck(tag+' doctor auto discovery',q[0]==0 and 'doctor: OK' in q[1] and str(prefix) in q[1],q)
        src=w/(tag+'-math.idiom');src.write_text('module App contains\n    import minInt from StdMath\n    routine main of type action implements\n        show minInt taking 6 and 3\n');q=run([C,'run',src],w);ck(tag+' installed stdlib',q[0]==0 and q[1]=='3\n',q)
        for fixture,strict in [('json_arrays',True),('task_reuse',False)]:
            src=w/(tag+'-'+fixture+'.idiom');shutil.copyfile(R/'tests/r36_cross'/f'{fixture}.idiom',src)
            q=run([C,'run',*(['--ownership-required'] if strict else []),src],w);ck(tag+' installed '+fixture,q==(0,(R/'tests/r36_cross'/f'{fixture}.expected').read_text(),''),q)
        ck(tag+' provenance manifests',all((prefix/'share/doc/idiom-native'/f).is_file() for f in ['SOURCE-PINS.json','INPUT-SHA256SUMS','BUILD-METADATA.txt']))
        proj=w/(tag+'-project');(proj/'src').mkdir(parents=True);(proj/'idiom.toml').write_text('name = "App"\nentry = "src/main.idiom"\n')
        for f in (R/'tests/e3_native_cli/lists').glob('*.idiom'):shutil.copyfile(f,proj/'src'/f.name)
        q=run([C,'run','--separate','--project','--cached'],proj);ck(tag+' installed native separate project',q[0]==0 and q[1]=='42\nmanaged\n1\n',q)
        # Native strict checked task and scoped file interface in installed environment.
        src=w/(tag+'-checked.idiom');shutil.copyfile(R/'tests/e5e/loop_handle.idiom',src)
        q=run([C,'run','--ownership-required',src],w);ck(tag+' installed strict checked tasks',q==(0,'5\n',''),q)
        src=w/(tag+'-prefix.idiom');shutil.copyfile(R/'tests/r37_files/prefix.idiom',src)
        data=w/(tag+'-data');data.write_bytes(bytes([0,128,255,10,65]));empty=w/(tag+'-empty');empty.write_bytes(b'')
        q=run([C,'run','--ownership-required',src,'--',data,empty,w/(tag+'-missing'),w],w)
        ck(tag+' installed resource prefix library',q==(0,'0\n3\n0\n128\n255\n5\n0\n128\n255\n10\n65\n0\nabsent\nabsent\nabsent\nabsent\n400\n',''),q)
        binary=w/(tag+'-binary.idiom');shutil.copyfile(R/'tests/r38_files/binary.idiom',binary)
        output=w/(tag+'-binary-output');q=run([C,'run','--ownership-required',binary,'--',output,w,w/'no-parent'/'file'],w)
        ck(tag+' installed checked binary write',q==(0,'400\n','') and output.read_bytes()==bytes([0,128,255,10]),q)
        resource_plan=w/(tag+'-plan.idiom');shutil.copyfile(R/'tests/r39_resource_plan/plan.idiom',resource_plan)
        report=w/(tag+'-plan.json');q=run([C,'semantic','--resource-signatures',resource_plan,report],w)
        ck(tag+' installed staged planner',q[0]==0 and json.loads(report.read_text())['call_plan_version']==1 and len(json.loads(report.read_text())['calls'])==6,q)
        body=w/(tag+'-body.idiom');body.write_text('module Entry contains\n    routine consume of type action taking owned_file of type FileResource implements\n        show read resource byte at owned_file\n        show read resource close at owned_file\n    routine main of type action implements\n        show 0\n')
        report=w/(tag+'-body.json');q=run([C,'semantic','--resource-signatures',body,report],w)
        row=json.loads(report.read_text())['parameter_bodies'][0] if q[0]==0 else {}
        ck(tag+' installed resource parameter body',q[0]==0 and row.get('profile_verified') and row.get('entry')=='live' and row.get('normal_exit')=='disposed' and not row.get('normal_cleanup'),q)
        cfg=json.loads(report.read_text()).get('resource_cfg_probe',{}) if q[0]==0 else {}
        rows_cfg=cfg.get('parameters',[]);ck(tag+' installed shared parameter CFG',len(rows_cfg)==1 and rows_cfg[0]['verified'] and [x['before_mask'] for x in rows_cfg[0]['states']]==[2,2] and any(e['exit_mask']==4 and e['issue']=='FileResourceFailure' for e in rows_cfg[0]['exit_edges']),cfg)
        dest=w/(tag+'-resource.c');dest.write_text('sentinel');q=run([C,'emit','--ownership-required',body,dest],w)
        ck(tag+' installed resource admission fence',q[0]==2 and 'E6R-T002' in q[1]+q[2] and dest.read_text()=='sentinel',q)
        for opts in [[],['--workspace-overlays']]:
            b=io.BytesIO()
            for m in [{'id':1,'method':'initialize','params':{}},{'id':2,'method':'shutdown'},{'method':'exit'}]:send(b,{'jsonrpc':'2.0',**m})
            q=subprocess.run([str(L),*opts],cwd=w,env=env,input=b.getvalue(),capture_output=True,timeout=15);buf=io.BytesIO(q.stdout);first=read_message(buf) if q.stdout else None;ck(tag+' installed LSP launcher '+str(opts),q.returncode==0 and first and first['result']['capabilities']['definitionProvider'],q.stderr.decode())
        # Test real installed overlay navigation, not just option parsing.
        local=w/(tag+'-editor');local.mkdir()
        for f in (R/'tests/e3c/collisions/src').glob('*.idiom'):shutil.copyfile(f,local/f.name)
        entry=local/'main.idiom';alpha=local/'Alpha.idiom';saved=alpha.read_text();dirty=saved.replace('    routine answer','    -- new unsaved line\n    routine answer')
        req=[{'id':1,'method':'initialize','params':{}},{'method':'textDocument/didOpen','params':{'textDocument':{'uri':entry.as_uri(),'version':1,'text':entry.read_text()}}},{'method':'textDocument/didOpen','params':{'textDocument':{'uri':alpha.as_uri(),'version':1,'text':dirty}}},{'id':2,'method':'textDocument/definition','params':{'textDocument':{'uri':entry.as_uri()},'position':{'line':4,'character':14}}},{'id':3,'method':'shutdown'},{'method':'exit'}];b=io.BytesIO()
        for m in req:send(b,{'jsonrpc':'2.0',**m})
        q=subprocess.run([str(L),'--workspace-overlays'],cwd=w,env=env,input=b.getvalue(),capture_output=True,timeout=90);buf=io.BytesIO(q.stdout);answers={}
        while (m:=read_message(buf)) is not None:
            if 'id' in m:answers[m['id']]=m
        ans=answers.get(2,{}).get('result');ck(tag+' installed unsaved provider navigation',q.returncode==0 and not q.stderr and ans and ans['uri']==alpha.as_uri() and ans['range']['start']['line']==3 and alpha.read_text()==saved,ans)
    ck('identical installed compiler', (w/'tar/bin/idiom').read_bytes()==(w/'deb/usr/bin/idiom').read_bytes())
summary=dict(checks=len(rows),passed=sum(x['passed'] for x in rows),rows=rows);a.output.write_text(json.dumps(summary,indent=2)+'\n');print(summary['passed'],summary['checks']);raise SystemExit(summary['passed']!=summary['checks'])

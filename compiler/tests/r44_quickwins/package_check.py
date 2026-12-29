#!/usr/bin/env python3
"""Validate new functionality from both extracted package formats, not the source environment."""
import io,json,os,subprocess,sys,tarfile,tempfile
from pathlib import Path
R=Path(__file__).resolve().parents[2];sys.path.insert(0,str(R))
from idiom.editor_server import send,read_message
P=Path(sys.argv[1]).resolve();O=Path(sys.argv[2]).resolve();E={k:v for k,v in os.environ.items() if not k.startswith('IDIOM_') and k not in ('PYTHONPATH','PYTHONHOME')};rows=[]
def ck(name,ok,detail=None):
 rows.append(dict(name=name,passed=bool(ok),detail=detail if not ok else None));print('PASS' if ok else 'FAIL',name,repr(detail)[:300] if not ok else '',flush=True)
def run(*args,cwd):return subprocess.run(list(map(str,args)),cwd=cwd,env=E,capture_output=True,text=True,timeout=90)
with tempfile.TemporaryDirectory() as td:
 w=Path(td);(w/'tar').mkdir();
 with tarfile.open(next(P.glob('*.tar.gz'))) as f:f.extractall(w/'tar',filter='data')
 q=run('dpkg-deb','-x',next(P.glob('*.deb')),w/'deb',cwd=w);assert q.returncode==0,q.stderr
 for tag,prefix in [('tar',w/'tar'),('deb',w/'deb/usr')]:
  C=prefix/'bin/idiom';D=prefix/'bin/idiom-interface-diff';L=prefix/'bin/idiom-lsp';examples=prefix/'share/doc/idiom-native/examples';q=run('sha256sum','-c',prefix/'share/doc/idiom-native/SHA256SUMS',cwd=prefix);ck(tag+' payload hashes',q.returncode==0,q.stderr);q=run(C,'doctor',cwd=w);ck(tag+' doctor automatic discovery',q.returncode==0 and 'doctor: OK' in q.stdout,q.stderr)
  for name,args,want in [('json_array',['1.2300',' {"x":true} ','"a b"'],'[1.2300,{"x":true},"a b"]\n[]\n'),('json_object',['name','name','"first"','2'],'{"name":"first","name":2}\n{}\nabsent\n'),('calendar',['2024-02-29T00:00:00Z'],'60\n4\n2024-060\n'),('protected_mutation',[],'6\n2\ntrue\nchanged\n2\n4\n5\n7\n3\n5\n')]:
   q=run(C,'run','--ownership-required',examples/(name+'.idiom'),*(['--',*args] if args else []),cwd=w);ck(tag+' documented '+name,(q.returncode,q.stdout,q.stderr)==(0,want,''),(q.returncode,q.stdout,q.stderr))
  case=w/(tag+'-modules');case.mkdir();provider=case/'Provider.idiom';root=case/'main.idiom';at='module Provider contains\n    export Data\n    blueprint Data defines\n        property amount of type integer\n    export answer\n    routine answer of type calculation taking n of type integer giving back integer implements\n        give back n plus 1\n';rt='module App contains\n    import Data from Provider\n    import answer from Provider\n    routine main of type action implements\n        show 0\n';provider.write_text(at);root.write_text(rt);a=case/'a.json';b=case/'b.json';q=run(C,'typed-interfaces',root,cwd=case);assert q.returncode==0,q.stderr;a.write_text(q.stdout);provider.write_text(at.replace('property amount of type integer','property amount of type string'));q=run(C,'typed-interfaces',root,cwd=case);assert q.returncode==0,q.stderr;b.write_text(q.stdout)
  q=run(D,a,a,cwd=w);ck(tag+' diff unchanged exit 0',q.returncode==0 and json.loads(q.stdout)['changes']==[],(q.returncode,q.stdout,q.stderr));q=run(D,a,b,cwd=w);ck(tag+' diff field path and exit 1',q.returncode==1 and json.loads(q.stdout)['changes'][0]['fields'][0]['path']==['signature','properties',0,'type','name'],(q.returncode,q.stdout,q.stderr));q=run(D,a,w/'missing.json',cwd=w);ck(tag+' diff invalid input exit 2',q.returncode==2,q.stderr)
  provider.write_text(at);dirty=at.replace('    blueprint Data','    -- moved\n    blueprint Data');bad=dirty.replace('give back n plus 1','give back unknownName');u=root.as_uri();v=provider.as_uri();requests=[{'id':1,'method':'initialize','params':{}},{'method':'textDocument/didOpen','params':{'textDocument':{'uri':u,'text':rt,'version':1}}},{'method':'textDocument/didOpen','params':{'textDocument':{'uri':v,'text':dirty,'version':1}}},{'id':2,'method':'textDocument/definition','params':{'textDocument':{'uri':u},'position':{'line':1,'character':11}}},{'method':'textDocument/didChange','params':{'textDocument':{'uri':v,'version':2},'contentChanges':[{'text':bad}]}},{'id':3,'method':'shutdown'},{'method':'exit'}];buf=io.BytesIO()
  for m in requests:send(buf,{'jsonrpc':'2.0',**m})
  q=subprocess.run([str(L),'--workspace-overlays'],input=buf.getvalue(),capture_output=True,env=E,cwd=w,timeout=90);r=io.BytesIO(q.stdout);answer=None;related=[]
  while (m:=read_message(r)) is not None:
   if m.get('id')==2:answer=m.get('result')
   if m.get('method')=='textDocument/publishDiagnostics' and m['params']['uri']==u:
    for d in m['params']['diagnostics']:related.extend(d.get('relatedInformation',[]))
  ck(tag+' installed nominal definition',q.returncode==0 and not q.stderr and answer and answer['uri']==v and answer['range']['start']=={'line':3,'character':14},(q.returncode,q.stderr.decode(),answer));line=next(i for i,s in enumerate(bad.splitlines()) if 'unknownName' in s);col=bad.splitlines()[line].index('unknownName');ck(tag+' installed exact provider related information',any(x['location']['uri']==v and x['location']['range']['start']=={'line':line,'character':col} for x in related),related);ck(tag+' sources unchanged',provider.read_text()==at and root.read_text()==rt)
 ck('identical compiler bytes in both packages',(w/'tar/bin/idiom').read_bytes()==(w/'deb/usr/bin/idiom').read_bytes())
summary=dict(total=len(rows),passed=sum(r['passed'] for r in rows),rows=rows);O.write_text(json.dumps(summary,indent=2)+'\n');print(summary['passed'],'/',summary['total']);raise SystemExit(summary['passed']!=summary['total'])

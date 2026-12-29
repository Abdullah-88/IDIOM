#!/usr/bin/env python3
"""R37 private local module overlays; native compiler is authoritative."""
import io,json,os,subprocess,sys,tempfile,shutil
from pathlib import Path
from idiom.editor_server import send,read_message,overlay_diagnose,overlay_navigation
from idiom.editor_overlay import workspace_snapshot,OverlayUnavailable
C=Path(sys.argv[1]).resolve();O=Path(sys.argv[2]);R=Path(__file__).resolve().parents[2];rows=[]
def ck(name,ok,detail=None):
 rows.append(dict(name=name,passed=bool(ok),detail=detail));print('PASS' if ok else 'FAIL',name,flush=True)
with tempfile.TemporaryDirectory() as d:
 w=Path(d)
 for f in (R/'tests/e3c/collisions/src').glob('*.idiom'):shutil.copyfile(f,w/f.name)
 main=w/'main.idiom';alpha=w/'Alpha.idiom';beta=w/'Beta.idiom';text=main.read_text();at=alpha.read_text();bt=beta.read_text();uri=main.as_uri();au=alpha.as_uri();alias=au.replace('file:///','file://localhost/',1)
 dirty=at.replace('    routine answer','    -- unsaved declaration shift\n    routine answer').replace('taking n of type integer','taking value of type integer').replace('taking n\n','taking value\n').replace('give back n plus','give back value plus')
 bad=dirty.replace('give back value plus 1','give back missing')
 req=[{'id':1,'method':'initialize','params':{}}]
 def op(u,t,v):req.append({'method':'textDocument/didOpen','params':{'textDocument':{'uri':u,'text':t,'version':v}}})
 def change(u,t,v):req.append({'method':'textDocument/didChange','params':{'textDocument':{'uri':u,'version':v},'contentChanges':[{'text':t}]}})
 def ask(i,method,row,col):req.append({'id':i,'method':'textDocument/'+method,'params':{'textDocument':{'uri':uri},'position':{'line':row,'character':col}}})
 def close(u):req.append({'method':'textDocument/didClose','params':{'textDocument':{'uri':u}}})
 op(uri,text,1);ask(2,'definition',4,14);op(alias,dirty,1);ask(3,'definition',4,14);ask(4,'hover',4,14);ask(5,'completion',4,14)
 change(alias,bad,2);ask(6,'definition',4,14);change(alias,dirty,3);ask(7,'definition',4,14);change(alias,bad,2);ask(8,'definition',4,14)
 change(uri,text.replace('        show answer from A','        -- unsaved caller\n        show answer from A'),2);ask(9,'definition',5,14)
 op(au,at,1);ask(10,'definition',5,14);close(au);ask(11,'definition',5,14);close(alias);ask(12,'definition',5,14)
 req.extend([{'id':13,'method':'shutdown'},{'method':'exit'}]);b=io.BytesIO()
 for m in req:send(b,{'jsonrpc':'2.0',**m})
 q=subprocess.run([sys.executable,'-m','idiom.editor_server','--native-executable',str(C),'--workspace-overlays'],cwd=R,input=b.getvalue(),capture_output=True,timeout=150,env={**os.environ,'IDIOM_RUNTIME_DIR':str(R/'bootstrap/user_runtime'),'IDIOM_STDLIB_DIR':str(R/'stdlib')});ck('transport',q.returncode==0 and not q.stderr,q.stderr.decode());buf=io.BytesIO(q.stdout);out={};diag=[]
 while (m:=read_message(buf)) is not None:
  if 'id' in m:out[m['id']]=m
  elif m.get('method')=='textDocument/publishDiagnostics':diag.append(m['params'])
 def r(i):return out.get(i,{}).get('result')
 def target(i,line):return r(i) and r(i)['uri']==au and r(i)['range']['start']=={'line':line,'character':12}
 ck('saved provider',target(2,2),r(2));ck('dirty provider original URI and shifted range',target(3,3),r(3));ck('dirty typed hover','value of type integer' in (r(4) or {}).get('contents',{}).get('value',''),r(4));ck('dirty qualified completion',any(x['label']=='answer from A' and 'value of type integer' in x['detail'] for x in (r(5) or [])),r(5));ck('invalid provider declines navigation',r(6) is None,r(6));ck('dependent diagnostic refreshed',any(x['uri']==uri and any(y.get('severity')==1 and 'Alpha.idiom' in y['message'] for y in x['diagnostics']) for x in diag),diag);ck('provider repair',target(7,3),r(7));ck('stale provider change ignored',target(8,3),r(8));ck('simultaneous dirty caller and provider',target(9,3),r(9));ck('conflicting URI aliases decline',r(10) is None,r(10));ck('closing conflicting alias recovers',target(11,3),r(11));ck('closing provider reverts disk',target(12,2),r(12));ck('files untouched',main.read_text()==text and alpha.read_text()==at and beta.read_text()==bt)
 # Direct strict native checks, local transitive import, unsaved new module.
 docs={uri:(text,1),au:(dirty,1)}
 ck('strict snapshot check',overlay_diagnose(C,main,text,docs,True)==[])
 gamma=w/'Gamma.idiom';gt='module Gamma contains\n    export offset\n    routine offset of type calculation taking n of type integer giving back integer implements\n        give back n plus 2\n';atr=at.replace('    export answer','    import offset from Gamma\n    export answer').replace('give back n plus 1','give back offset from Gamma taking n'); docs[au]=(atr,2);docs[gamma.as_uri()]=(gt,1)
 ck('transitive unsaved provider',overlay_diagnose(C,main,text,docs)==[]);ck('unsaved module not written',not gamma.exists());docs.pop(gamma.as_uri());d1=overlay_diagnose(C,main,text,docs);ck('missing external provider fails closed',d1 and d1[0].get('code')=='IDIOM-LSP-OVERLAY',d1)
 sy=w/'Link.idiom';sy.symlink_to(alpha);d2=overlay_diagnose(C,main,text,{});ck('symlink inventory rejected',d2 and d2[0].get('code')=='IDIOM-LSP-OVERLAY',d2);sy.unlink()
 try:
  with workspace_snapshot(main,text,{}) as snap:beta.write_text(bt+'-- concurrent change\n')
 except OverlayUnavailable:ck('concurrent disk modification rejected',True)
 else:ck('concurrent disk modification rejected',False)
 beta.write_text(bt)
 ck('private snapshot removed',not snap.shadow.exists())
O.write_text(json.dumps(rows,indent=2)+'\n');raise SystemExit(not all(r['passed'] for r in rows))

#!/usr/bin/env python3
"""LSP version ordering and physical dependency identity regression."""
import io,json,os,subprocess,sys,tempfile,shutil
from pathlib import Path
from idiom.editor_server import send,read_message
C=Path(sys.argv[1]).resolve(); O=Path(sys.argv[2]); R=Path(__file__).resolve().parents[2];rows=[]
def ck(name,ok,detail=None):
 rows.append(dict(name=name,passed=bool(ok),detail=detail));print('PASS' if ok else 'FAIL',name,flush=True)
with tempfile.TemporaryDirectory() as d:
 w=Path(d)
 for f in (R/'tests/e3c/collisions/src').glob('*.idiom'):shutil.copyfile(f,w/f.name)
 main=w/'main.idiom'; alpha=w/'Alpha.idiom'; text=main.read_text(); at=alpha.read_text(); uri=main.as_uri(); au=alpha.as_uri().replace('file:///','file://localhost/',1)
 req=[{'id':1,'method':'initialize','params':{}}]
 def op(u,t,v):req.append({'method':'textDocument/didOpen','params':{'textDocument':{'uri':u,'text':t,'version':v}}})
 def change(u,t,v):req.append({'method':'textDocument/didChange','params':{'textDocument':{'uri':u,'version':v},'contentChanges':[{'text':t}]}})
 def ask(i,method,row,col,u=uri):req.append({'id':i,'method':'textDocument/'+method,'params':{'textDocument':{'uri':u},'position':{'line':row,'character':col}}})
 def close(u):req.append({'method':'textDocument/didClose','params':{'textDocument':{'uri':u}}})
 op(uri,text,1);ask(2,'definition',4,14);op(au,at+'-- dirty\n',1);ask(3,'definition',4,14);ask(4,'completion',4,14);close(au);ask(5,'definition',4,14)
 change(uri,text+'-- dirty\n',2);ask(6,'definition',4,14);change(uri,text,3);change(uri,text+'-- stale\n',2);ask(7,'definition',4,14);change(uri,text+'-- duplicate\n',3);ask(8,'definition',4,14)
 req.extend([{'id':9,'method':'shutdown'},{'method':'exit'}]);b=io.BytesIO()
 for m in req:send(b,{'jsonrpc':'2.0',**m})
 q=subprocess.run([sys.executable,'-m','idiom.editor_server','--native-executable',str(C)],cwd=R,input=b.getvalue(),capture_output=True,timeout=120,env={**os.environ,'IDIOM_RUNTIME_DIR':str(R/'bootstrap/user_runtime'),'IDIOM_STDLIB_DIR':str(R/'stdlib')});ck('transport',q.returncode==0 and not q.stderr,q.stderr.decode());buf=io.BytesIO(q.stdout);out={};diag=[]
 while (m:=read_message(buf)) is not None:
  if 'id' in m:out[m['id']]=m
  elif m.get('method')=='textDocument/publishDiagnostics':diag.append(m['params'])
 def r(i):return out.get(i,{}).get('result')
 ck('saved definition',r(2) and r(2)['uri']==alpha.as_uri(),r(2));ck('dirty provider alias declined',r(3) is None,r(3));ck('dirty provider completion declined',r(4)==[],r(4));ck('saved provider restored',r(5) and r(5)['uri']==alpha.as_uri(),r(5));ck('dirty consumer navigation declined',r(6) is None,r(6));ck('dirty consumer diagnostics explicitly unavailable',any(x['uri']==uri and x.get('version')==2 and any(d.get('code')=='IDIOM-LSP-SNAPSHOT' for d in x['diagnostics']) for x in diag),diag);ck('older change ignored',r(7) and r(7)['uri']==alpha.as_uri(),r(7));ck('duplicate version ignored',r(8) and r(8)['uri']==alpha.as_uri(),r(8));ck('only monotonic diagnostics published',[x.get('version') for x in diag if x['uri']==uri]==[1,2,3],diag);ck('sources unchanged',main.read_text()==text and alpha.read_text()==at)
O.write_text(json.dumps(rows,indent=2)+'\n');raise SystemExit(not all(r['passed'] for r in rows))

"""LSP snapshots: validate unsaved source and resolve conservative references."""
from pathlib import Path
import argparse,io,json,os,subprocess,sys,tempfile
from idiom.editor_server import send,read_message
p=argparse.ArgumentParser();p.add_argument('compiler',type=Path);p.add_argument('output',type=Path);a=p.parse_args();C=a.compiler.resolve();R=Path(__file__).resolve().parents[2]
rows=[]
def ck(name,ok,detail=None):rows.append(dict(case=name,passed=bool(ok),detail=detail));print(name,'PASS' if ok else 'FAIL',flush=True)
with tempfile.TemporaryDirectory() as d:
 w=Path(d);src=w/'nav.idiom';saved='module Demo contains\n    routine square of type calculation taking n of type integer giving back integer implements\n        give back n times n\n    routine main of type action implements\n        create result of type integer set to square taking 6\n        show result\n        show "result"\n';src.write_text(saved);uri=src.as_uri();dirty=saved.replace('show result\n','show result\n        show result\n');new=w/'new.idiom';new_uri=new.as_uri();import_uri=(w/'imported.idiom').as_uri();req=[{'id':1,'method':'initialize','params':{}},{'method':'textDocument/didOpen','params':{'textDocument':{'uri':uri,'text':dirty,'version':1}}}]
 def ask(i,method,row,col,u=uri,context=None):
  params={'textDocument':{'uri':u},'position':{'line':row,'character':col}}
  if context is not None:params['context']=context
  req.append({'id':i,'method':'textDocument/'+method,'params':params})
 def change(text,version):req.append({'method':'textDocument/didChange','params':{'textDocument':{'uri':uri,'version':version},'contentChanges':[{'text':text}]}})
 ask(2,'hover',5,15);ask(3,'definition',6,15);ask(4,'references',5,15,context={'includeDeclaration':True});ask(5,'references',5,15,context={'includeDeclaration':False});ask(6,'references',2,18,context={'includeDeclaration':True});ask(7,'hover',7,15)
 change(dirty.replace('show result\n','show unknown\n',1),2);ask(8,'hover',5,15);change(dirty,3);ask(9,'hover',5,15)
 req.append({'method':'textDocument/didOpen','params':{'textDocument':{'uri':new_uri,'text':dirty,'version':1}}});ask(10,'definition',5,15,new_uri)
 req.append({'method':'textDocument/didOpen','params':{'textDocument':{'uri':import_uri,'text':dirty.replace('module Demo contains\n','module Demo contains\n    import square from Other\n'),'version':1}}});ask(11,'hover',6,15,import_uri)
 ask(12,'rename',5,15);req.extend([{'id':13,'method':'shutdown'},{'method':'exit'}]);b=io.BytesIO()
 for m in req:send(b,{'jsonrpc':'2.0',**m})
 q=subprocess.run([sys.executable,'-m','idiom.editor_server','--native-executable',str(C)],cwd=R,input=b.getvalue(),capture_output=True,timeout=90,env={**os.environ,'IDIOM_RUNTIME_DIR':str(R/'bootstrap/user_runtime'),'IDIOM_STDLIB_DIR':str(R/'stdlib')});ck('stdio transport',q.returncode==0 and not q.stderr,q.stderr.decode());buf=io.BytesIO(q.stdout);out={};diagnostics=[]
 while (m:=read_message(buf)) is not None:
  if 'id' in m:out[m['id']]=m
  elif m.get('method')=='textDocument/publishDiagnostics':diagnostics.append(m['params'])
 def result(i):return out.get(i,{}).get('result')
 ck('references advertised',result(1)['capabilities']['referencesProvider'])
 ck('dirty hover',result(2) and 'integer (local)' in result(2)['contents']['value'],result(2));ck('dirty definition',result(3) and result(3)['range']['start']['line']==4,result(3))
 ck('references include declaration',result(4) and [x['range']['start']['line'] for x in result(4)]==[4,5,6],result(4));ck('references exclude declaration',result(5) and [x['range']['start']['line'] for x in result(5)]==[5,6],result(5));ck('parameter repeated uses',result(6) and len(result(6))==3,result(6));ck('quoted word excluded',result(7) is None,result(7))
 ck('invalid dirty diagnostic',any(x.get('version')==2 and x['uri']==uri and x['diagnostics'] and x['diagnostics'][0]['severity']==1 for x in diagnostics),diagnostics);ck('invalid dirty navigation declined',result(8) is None);ck('repaired dirty navigation',result(9) and 'integer' in result(9)['contents']['value']);ck('new unsaved file navigation',result(10) and result(10)['uri']==new_uri);ck('dirty imports declined',result(11) is None);ck('rename not advertised or accepted',out[12].get('error',{}).get('code')==-32601);ck('project sources untouched',src.read_text()==saved and not new.exists() and not (w/'imported.idiom').exists())
summary=dict(checks=len(rows),passed=sum(r['passed'] for r in rows),rows=rows);a.output.write_text(json.dumps(summary,indent=2)+'\n');print(summary['passed'],summary['checks']);raise SystemExit(summary['passed']!=summary['checks'])

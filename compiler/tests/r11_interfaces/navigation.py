"""R11 saved explicit qualified module navigation; no source modifications."""
from pathlib import Path
import argparse,io,json,os,shutil,subprocess,sys,tempfile
from idiom.editor_server import send,read_message
p=argparse.ArgumentParser();p.add_argument('compiler',type=Path);p.add_argument('output',type=Path);a=p.parse_args();C=a.compiler.resolve();R=Path(__file__).resolve().parents[2];rows=[]
def ck(name,ok,detail=None):rows.append(dict(case=name,passed=bool(ok),detail=detail));print(name,'PASS' if ok else 'FAIL',flush=True)
with tempfile.TemporaryDirectory() as td:
    w=Path(td)
    for f in (R/'tests/e3c/collisions/src').glob('*.idiom'):shutil.copyfile(f,w/f.name)
    root=w/'main.idiom';alpha=w/'Alpha.idiom';beta=w/'Beta.idiom';rt=root.read_text();at=alpha.read_text();bt=beta.read_text();uri=root.as_uri();au=alpha.as_uri();bu=beta.as_uri();req=[{'id':1,'method':'initialize','params':{}},{'method':'textDocument/didOpen','params':{'textDocument':{'uri':uri,'text':rt,'version':1}}}]
    def ask(i,method,row,col,context=None):
        params={'textDocument':{'uri':uri},'position':{'line':row,'character':col}}
        if context is not None:params['context']=context
        req.append({'id':i,'method':'textDocument/'+method,'params':params})
    ask(2,'definition',4,14);ask(3,'definition',5,14);ask(4,'hover',5,14);ask(5,'definition',1,12);ask(6,'completion',4,14);ask(7,'references',4,14,{'includeDeclaration':True});ask(8,'definition',4,22)
    req.append({'method':'textDocument/didOpen','params':{'textDocument':{'uri':au,'text':at+'-- dirty\n','version':1}}});ask(9,'definition',4,14)
    req.append({'method':'textDocument/didClose','params':{'textDocument':{'uri':au}}});ask(10,'definition',4,14)
    req.append({'method':'textDocument/didChange','params':{'textDocument':{'uri':uri,'version':2},'contentChanges':[{'text':rt+'-- dirty\n'}]}});ask(11,'definition',4,14)
    req.append({'method':'textDocument/didChange','params':{'textDocument':{'uri':uri,'version':3},'contentChanges':[{'text':rt}]}});ask(12,'definition',5,14);ask(13,'rename',4,14)
    req.extend([{'id':14,'method':'shutdown'},{'method':'exit'}]);b=io.BytesIO()
    for m in req:send(b,{'jsonrpc':'2.0',**m})
    q=subprocess.run([sys.executable,'-m','idiom.editor_server','--native-executable',str(C)],cwd=R,input=b.getvalue(),capture_output=True,timeout=150,env={**os.environ,'IDIOM_RUNTIME_DIR':str(R/'bootstrap/user_runtime'),'IDIOM_STDLIB_DIR':str(R/'stdlib')});ck('transport',q.returncode==0 and not q.stderr,q.stderr.decode());buf=io.BytesIO(q.stdout);out={}
    while (m:=read_message(buf)) is not None:
        if 'id' in m:out[m['id']]=m
    def r(i):return out.get(i,{}).get('result')
    ck('Alpha definition',r(2) and r(2)['uri']==au and r(2)['range']['start']=={'line':2,'character':12},r(2));ck('Beta definition',r(3) and r(3)['uri']==bu,r(3));ck('typed Beta hover',r(4) and 'Beta.answer (n of type integer) → integer' in r(4)['contents']['value'],r(4));ck('import declaration navigation',r(5) and r(5)['uri']==au,r(5));ck('qualified completion',r(6) and {x['label'] for x in r(6)}=={'answer from A','answer from B'},r(6));ck('global references declined',r(7) is None,r(7));ck('non-symbol anchor declined',r(8) is None,r(8));ck('dirty provider declined',r(9) is None,r(9));ck('saved provider recovered',r(10) and r(10)['uri']==au,r(10));ck('dirty consumer declined',r(11) is None,r(11));ck('saved consumer recovered',r(12) and r(12)['uri']==bu,r(12));ck('rename remains unsupported',out[13].get('error',{}).get('code')==-32601);ck('source files untouched',root.read_text()==rt and alpha.read_text()==at and beta.read_text()==bt)
summary=dict(passed=sum(x['passed'] for x in rows),total=len(rows),rows=rows);a.output.write_text(json.dumps(summary,indent=2)+'\n');print(summary['passed'],summary['total']);raise SystemExit(summary['passed']!=summary['total'])

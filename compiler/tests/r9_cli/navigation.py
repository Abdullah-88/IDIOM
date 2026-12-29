"""Actual LSP transport tests with native semantic report, including dirty/ambiguous refusal."""
from pathlib import Path
import argparse,io,json,os,subprocess,sys,tempfile
from idiom.editor_server import send,read_message
p=argparse.ArgumentParser();p.add_argument('compiler',type=Path);p.add_argument('output',type=Path);a=p.parse_args();C=a.compiler.resolve();R=Path(__file__).resolve().parents[2]
rows=[]
def ck(name,ok,detail=None):rows.append(dict(case=name,passed=bool(ok),detail=detail));print(name,'PASS' if ok else 'FAIL')
with tempfile.TemporaryDirectory() as d:
    w=Path(d);src=w/'nav.idiom';text='module Demo contains\n    routine square of type calculation taking n of type integer giving back integer implements\n        give back n times n\n    routine main of type action implements\n        create result of type integer set to square taking 6\n        show result\n        show "result"\n';src.write_text(text);uri=src.as_uri();req=[{'id':1,'method':'initialize','params':{}},{'method':'textDocument/didOpen','params':{'textDocument':{'uri':uri,'text':text,'version':1}}}]
    def ask(i,method,line,character):req.append({'id':i,'method':'textDocument/'+method,'params':{'textDocument':{'uri':uri},'position':{'line':line,'character':character}}})
    ask(2,'hover',5,15);ask(3,'definition',5,15);ask(4,'hover',4,text.splitlines()[4].index('square'));ask(5,'definition',4,text.splitlines()[4].index('square'));ask(6,'completion',5,13);ask(7,'hover',6,15);ask(8,'definition',2,18)
    req.append({'method':'textDocument/didChange','params':{'textDocument':{'uri':uri,'version':2},'contentChanges':[{'text':text+'\n'}]}});ask(9,'hover',5,15);ask(10,'completion',5,15)
    req.extend([{'id':11,'method':'textDocument/hover','params':{}},{'id':12,'method':'shutdown'},{'method':'exit'}]);b=io.BytesIO()
    for m in req:send(b,{'jsonrpc':'2.0',**m})
    q=subprocess.run([sys.executable,'-m','idiom.editor_server','--native-executable',str(C)],cwd=R,input=b.getvalue(),capture_output=True,timeout=90,env={**os.environ,'IDIOM_RUNTIME_DIR':str(R/'bootstrap/user_runtime'),'IDIOM_STDLIB_DIR':str(R/'stdlib')});ck('stdio protocol',q.returncode==0 and not q.stderr,q.stderr.decode());buf=io.BytesIO(q.stdout);out={}
    while (m:=read_message(buf)) is not None:
        if 'id' in m:out[m['id']]=m
    def result(i):return out.get(i,{}).get('result')
    caps=result(1)['capabilities'];ck('capabilities',caps['hoverProvider'] and caps['definitionProvider'] and 'completionProvider' in caps)
    ck('native binding hover',result(2) and 'integer (local)' in result(2)['contents']['value'],result(2))
    ck('native binding definition',result(3) and result(3)['range']['start']['line']==4,result(3))
    ck('native routine hover',result(4) and 'square' in result(4)['contents']['value'],result(4))
    ck('native routine definition',result(5) and result(5)['range']['start']['line']==1,result(5))
    ck('completion scope',result(6) and {'square','result','attempt'}<={x['label'] for x in result(6)} and 'n' not in {x['label'] for x in result(6)},result(6))
    ck('quoted word no navigation',result(7) is None,result(7))
    ck('parameter definition',result(8) and result(8)['range']['start']['line']==1,result(8))
    ck('dirty hover supported',result(9) and 'integer (local)' in result(9)['contents']['value']);ck('dirty completion supported',result(10) and 'result' in {x['label'] for x in result(10)});ck('malformed request',out[11]['error']['code']==-32602);ck('no source writes',src.read_text()==text)
summary=dict(checks=len(rows),passed=sum(r['passed'] for r in rows),rows=rows);a.output.write_text(json.dumps(summary,indent=2)+'\n');print(summary['passed'],summary['checks']);raise SystemExit(summary['passed']!=summary['checks'])

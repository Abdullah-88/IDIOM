"""Exercise actual LSP stdio with an explicit trusted native candidate."""
import argparse,io,json,os,subprocess,sys,tempfile
from pathlib import Path
from idiom.editor_server import send,read_message
ROOT=Path(__file__).resolve().parents[2]
p=argparse.ArgumentParser();p.add_argument('--compiler',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();rows=[]
with tempfile.TemporaryDirectory() as td:
    w=Path(td);src=w/'iterator.idiom';original=(ROOT/'tests/e6_native_closure/iterator.idiom').read_text();src.write_text(original);uri=src.as_uri();marker=w/'must-not-exist';noexec=w/'noexec.idiom';noexec.write_text(f'module NoExec contains\n    routine main of type action implements\n        write file at "{marker}" containing "wrong"\n')
    def roundtrip(strict):
        reqs=[{'id':1,'method':'initialize','params':{}},{'method':'initialized'},{'method':'textDocument/didOpen','params':{'textDocument':{'uri':uri,'text':original,'version':1}}},{'method':'textDocument/didChange','params':{'textDocument':{'uri':uri,'version':2},'contentChanges':[{'text':'module Dirty contains\n'}]}},{'method':'textDocument/didSave','params':{'textDocument':{'uri':uri},'text':'module Dirty contains\n'}},{'method':'textDocument/didClose','params':{'textDocument':{'uri':uri}}},{'method':'textDocument/didOpen','params':{'textDocument':{'uri':noexec.as_uri(),'text':noexec.read_text(),'version':1}}},{'id':2,'method':'shutdown'},{'method':'exit'}]
        buf=io.BytesIO()
        for req in reqs:send(buf,{'jsonrpc':'2.0',**req})
        r=subprocess.run([sys.executable,'-m','idiom.editor_server','--native-executable',str(a.compiler.resolve()),*(['--ownership-required'] if strict else [])],cwd=ROOT,input=buf.getvalue(),capture_output=True,env={**os.environ,'IDIOM_TIMINGS':'1','IDIOM_STDLIB_DIR':str(ROOT/'stdlib')},timeout=45);assert r.returncode==0,(r.returncode,r.stderr);assert not r.stderr,r.stderr
        buf=io.BytesIO(r.stdout);responses=[]
        while (msg:=read_message(buf)) is not None:responses.append(msg)
        pubs=[x['params'] for x in responses if x.get('method')=='textDocument/publishDiagnostics'];assert len(pubs)==5
        # Snapshot iteration is admitted in both modes as of R25.
        assert pubs[0]['diagnostics']==[],pubs[0]
        assert all(not p['diagnostics'] for p in pubs[1:4]);assert not marker.exists();assert src.read_text()==original
        return {'case':'strict' if strict else 'ordinary','passed':True,'diagnostics':pubs[0]['diagnostics']}
    for strict in (False,True):
        try:rows.append(roundtrip(strict))
        except Exception as e:rows.append({'case':'strict' if strict else 'ordinary','passed':False,'error':repr(e)})
result={'cases':len(rows),'passed':sum(x['passed'] for x in rows),'rows':rows};a.output.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2));raise SystemExit(result['passed']!=len(rows))

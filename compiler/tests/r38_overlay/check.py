#!/usr/bin/env python3
"""Project src/deps overlay checks: transitive unsaved sources and native URI mapping."""
import io,json,os,subprocess,sys,tempfile
from pathlib import Path
from idiom.editor_server import send,read_message,overlay_diagnose,overlay_navigation
from idiom.editor_overlay import workspace_snapshot,OverlayUnavailable
R=Path(__file__).resolve().parents[2];C=Path(sys.argv[1]).resolve();O=Path(sys.argv[2]);rows=[]
def ck(name,ok,detail=None):rows.append(dict(name=name,passed=bool(ok),detail=detail));print('PASS' if ok else 'FAIL',name,flush=True)
with tempfile.TemporaryDirectory() as d:
 w=Path(d);(w/'src').mkdir();(w/'deps').mkdir();manifest=w/'idiom.toml';manifest.write_text('name = "OverlayDemo"\nentry = "src/main.idiom"\n')
 main=w/'src/main.idiom';alpha=w/'deps/Alpha.idiom';gamma=w/'deps/Gamma.idiom'
 text='module App contains\n    import answer from Alpha as A\n    routine main of type action implements\n        show answer from A taking 1\n'
 at='module Alpha contains\n    import offset from Gamma\n    export answer\n    routine answer of type calculation taking n of type integer giving back integer implements\n        give back offset from Gamma taking n\n'
 gt='module Gamma contains\n    export offset\n    routine offset of type calculation taking n of type integer giving back integer implements\n        give back n plus 1\n'
 for p,t in ((main,text),(alpha,at),(gamma,gt)):p.write_text(t)
 u,a,g=(p.as_uri() for p in (main,alpha,gamma));dirty=at.replace('    routine answer','    -- moved\n    routine answer');bad=gt.replace('n plus 1','missing');docs={u:(text,1),a:(dirty,1),g:(gt,1)}
 def nav():return overlay_navigation(C,main,text,docs,3,14,'textDocument/definition')
 ck('saved transitive vendored import',overlay_diagnose(C,main,text,{})==[])
 ck('dirty src/deps strict check',overlay_diagnose(C,main,text,docs,True)==[])
 r=nav();ck('provider original URI and dirty declaration range',r and r['uri']==a and r['range']['start']=={'line':4,'character':12},r)
 docs[g]=(bad,2);r=overlay_diagnose(C,main,text,docs);ck('transitive invalid provider diagnostic mapped',r and r[0]['severity']==1 and str(gamma) in r[0]['message'],r)
 ck('invalid transitive provider suppresses definition',nav() is None)
 docs[g]=(gt,3);ck('repair restores definition',bool(nav()))
 # Native checks from project src use local source precedence and fail on ambiguous identities.
 clone=w/'src/Alpha.idiom';clone.write_text(at);r=overlay_diagnose(C,main,text,docs);ck('duplicate local/vendor identity native rejection',bool(r),r);clone.unlink()
 # Unsaved newly created transitive dependency.
 gamma.unlink();ck('unsaved new dependency',overlay_diagnose(C,main,text,docs)==[] and not gamma.exists());gamma.write_text(gt)
 # Ensure the LSP refreshes src consumers on deps edits, including close.
 req=[{'id':1,'method':'initialize','params':{}}]
 for p,t in ((main,text),(alpha,dirty),(gamma,gt)):req.append({'method':'textDocument/didOpen','params':{'textDocument':{'uri':p.as_uri(),'text':t,'version':1}}})
 req.append({'method':'textDocument/didChange','params':{'textDocument':{'uri':g,'version':2},'contentChanges':[{'text':bad}]}})
 req.append({'method':'textDocument/didClose','params':{'textDocument':{'uri':g}}})
 req.extend([{'id':2,'method':'shutdown'},{'method':'exit'}]);buf=io.BytesIO()
 for m in req:send(buf,{'jsonrpc':'2.0',**m})
 p=subprocess.run([sys.executable,'-m','idiom.editor_server','--native-executable',str(C),'--workspace-overlays'],cwd=R,env=dict(os.environ,IDIOM_RUNTIME_DIR=str(R/'bootstrap/user_runtime'),IDIOM_STDLIB_DIR=str(R/'stdlib')),input=buf.getvalue(),capture_output=True,timeout=150)
 ck('LSP transport',p.returncode==0 and not p.stderr,p.stderr.decode());buf=io.BytesIO(p.stdout);diags=[]
 while (m:=read_message(buf)) is not None:
  if m.get('method')=='textDocument/publishDiagnostics' and m['params']['uri']==u:diags.append(m['params']['diagnostics'])
 ck('dependency change refreshes open src consumer',any(d and d[0].get('severity')==1 and str(gamma) in d[0]['message'] for d in diags),diags)
 ck('dependency close restores disk semantics',bool(diags) and diags[-1]==[],diags)
 ck('project buffers untouched',main.read_text()==text and alpha.read_text()==at and gamma.read_text()==gt)
 # No binary interfaces, aliased sources or project directory mutations.
 interface=w/'deps/X.idiom-interface';interface.write_text('x');r=overlay_diagnose(C,main,text,{});ck('binary interface fails closed',r and r[0].get('code')=='IDIOM-LSP-OVERLAY',r);interface.unlink()
 try:
  with workspace_snapshot(main,text,{}) as snap:manifest.write_text('name = "Changed"\n')
 except OverlayUnavailable:ck('manifest mutation invalidates snapshot',True)
 else:ck('manifest mutation invalidates snapshot',False)
 ck('snapshot deleted',not snap.shadow.exists())
 link=w/'deps/Link.idiom';link.symlink_to(alpha);r=overlay_diagnose(C,main,text,{});ck('vendor symlink rejected',r and r[0].get('code')=='IDIOM-LSP-OVERLAY',r);link.unlink()
O.write_text(json.dumps(rows,indent=2)+'\n');raise SystemExit(not all(r['passed'] for r in rows))

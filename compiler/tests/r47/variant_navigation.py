#!/usr/bin/env python3
import os,sys,json,tempfile,re
from pathlib import Path
R=Path(__file__).resolve().parents[2];sys.path.insert(0,str(R));from idiom.editor_navigation import module_navigation;from idiom.editor_server import overlay_navigation
C=Path(sys.argv[1]).resolve();os.environ.update(IDIOM_STDLIB_DIR=str(R/'stdlib'),IDIOM_RUNTIME_DIR=str(R/'bootstrap/user_runtime'));rows=[]
def ck(n,x):rows.append({'case':n,'passed':bool(x)});print(n,bool(x),flush=True)
with tempfile.TemporaryDirectory() as td:
 t=Path(td);p=t/'SignalTypes.idiom';r=t/'main.idiom';p.write_bytes((R/'tests/r44_quickwins/variants/SignalTypes.idiom').read_bytes());s=(R/'tests/r44_quickwins/variants/main.idiom').read_text();s=s.replace('        match dev with','        -- choice Ready from Traffic from S taking 1\n        show "choice Ready from Traffic from S"\n        match dev with');r.write_text(s);provider=p.read_text();docs={r.as_uri():(s,1),p.as_uri():(provider,1)}
 for name in ('Traffic','Device'):
  hits=[(i,m.start(1)) for i,l in enumerate(s.splitlines()) if not l.strip().startswith('--') and 'show "' not in l for m in [re.search(r'(Ready) from '+name+r' from S',l)] if m]
  row,col=hits[0];z=module_navigation(C,r,s,docs,row,col,'textDocument/references',True);ck(name+' disambiguated references',z is not None and {v['range']['start']['line'] for v in z}=={i for i,_ in hits} and all(v['uri']==r.as_uri() for v in z))
  z=module_navigation(C,r,s,docs,row,col,'textDocument/references',True,include_declaration=True);ck(name+' declaration included',z is not None and len(z)==len(hits)+1 and z[0]['uri']==p.as_uri())
  z=overlay_navigation(C,r,s,{**docs,p.as_uri():(provider.replace('    choices Traffic','    -- shifted\n    choices Traffic'),2)},row,col,'textDocument/references',True,include_declaration=True);ck(name+' overlay reference URIs',z is not None and len(z)==len(hits)+1 and z[0]['uri']==p.as_uri() and all(v['uri']==r.as_uri() for v in z[1:]))
  z=module_navigation(C,r,s,docs,row,col,'textDocument/completion',True);ck(name+' choice-context completion',z is not None and {v['label'] for v in z}=={'Ready from Traffic from S','Stop from Traffic from S','Ready from Device from S','Stop from Device from S'})
 ck('provider unchanged',p.read_text()==provider)
Path(sys.argv[2]).write_text(json.dumps(rows,indent=2)+'\n');assert all(x['passed'] for x in rows)

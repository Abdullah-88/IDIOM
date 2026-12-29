#!/usr/bin/env python3
import os,sys,json,tempfile,re
from pathlib import Path
R=Path(__file__).resolve().parents[2];sys.path.insert(0,str(R));from idiom.editor_navigation import module_navigation;from idiom.editor_server import overlay_navigation
C=Path(sys.argv[1]).resolve();os.environ.update(IDIOM_STDLIB_DIR=str(R/'stdlib'),IDIOM_RUNTIME_DIR=str(R/'bootstrap/user_runtime'));rows=[]
def ck(n,x):rows.append({'case':n,'passed':bool(x)});print(n,bool(x),flush=True)
with tempfile.TemporaryDirectory() as td:
 t=Path(td);p=t/'SignalTypes.idiom';b=t/'Relay.idiom';r=t/'main.idiom';p.write_bytes((R/'tests/r44_quickwins/variants/SignalTypes.idiom').read_bytes());btext='''module Relay contains
    import Traffic from SignalTypes as P
    import Device from SignalTypes as P
    export relay
    routine relay of type calculation taking value of type integer giving back Traffic implements
        -- choice Ready from Traffic from P taking 0
        give back choice Ready from Traffic from P taking value
''';b.write_text(btext)
 s=(R/'tests/r44_quickwins/variants/main.idiom').read_text().replace('    choices Envelope','    import relay from Relay\n    choices Envelope').replace('show value','show value\n                        create other of type Traffic set to relay taking 9');r.write_text(s);docs={r.as_uri():(s,1),p.as_uri():(p.read_text(),1),b.as_uri():(btext,1)}
 def get(name,over=False,decl=False):
  i,l=next((i,l) for i,l in enumerate(s.splitlines()) if 'choice Ready from '+name in l);col=l.index('Ready');return (overlay_navigation if over else module_navigation)(C,r,s,docs,i,col,'textDocument/references',True,include_declaration=decl)
 refs=get('Traffic');ck('reachable reference',refs is not None and len(refs)==3 and sum(x['uri']==b.as_uri() for x in refs)==1)
 refs=get('Device');ck('unrelated variant not conflated',refs is not None and len(refs)==2 and all(x['uri']==r.as_uri() for x in refs))
 refs=get('Traffic',decl=True);ck('declaration included once',refs is not None and len(refs)==4 and refs[0]['uri']==p.as_uri())
 docs[b.as_uri()]=(btext.replace('        give back','        -- unsaved shift\n        give back'),2)
 refs=get('Traffic',over=True);ck('unsaved relay maps to original URI and shifted line',refs is not None and len(refs)==3 and any(x['uri']==b.as_uri() and x['range']['start']['line']==7 for x in refs))
 ck('saved files unchanged',b.read_text()==btext and r.read_text()==s)
Path(sys.argv[2]).write_text(json.dumps(rows,indent=2)+'\n');assert all(r['passed'] for r in rows)

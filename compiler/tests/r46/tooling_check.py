#!/usr/bin/env python3
"""R46 targeted native-backed editor and conservative invalidation evidence."""
import copy,json,os,re,subprocess,sys,tempfile
from pathlib import Path
R=Path(__file__).resolve().parents[2];sys.path.insert(0,str(R))
from idiom.editor_navigation import module_navigation
from idiom.editor_server import overlay_navigation,saved_diagnose
from idiom.interface_invalidation import plan
C=Path(sys.argv[1]).resolve();O=Path(sys.argv[2]).resolve();O.mkdir(parents=True,exist_ok=True);os.environ.update(IDIOM_RUNTIME_DIR=str(R/'bootstrap/user_runtime'),IDIOM_STDLIB_DIR=str(R/'stdlib'));rows=[]
def ck(name,ok):
 rows.append({'name':name,'passed':bool(ok)});print('PASS' if ok else 'FAIL',name,flush=True)
with tempfile.TemporaryDirectory() as td:
 w=Path(td);p=w/'SignalTypes.idiom';r=w/'main.idiom';p.write_bytes((R/'tests/r44_quickwins/variants/SignalTypes.idiom').read_bytes());r.write_bytes((R/'tests/r44_quickwins/variants/main.idiom').read_bytes());s=r.read_text();provider=p.read_text();docs={r.as_uri():(s,1),p.as_uri():(provider,1)}
 for i,line in enumerate(s.splitlines()):
  for m in re.finditer(r'\b(?:choice|when) (Ready|Stop) from (Traffic|Device) from S\b',line):
   col=m.start(1);name,nominal=m.groups();want=next(k for k,l in enumerate(provider.splitlines()) if l.strip()==f'choice {name}'+(' taking '+('integer' if nominal=='Traffic' else 'string') if name=='Ready' else '') and k in (range(4,6) if nominal=='Traffic' else range(7,9)))
   d=module_navigation(C,r,s,docs,i,col,'textDocument/definition',True);h=module_navigation(C,r,s,docs,i,col,'textDocument/hover',True)
   ck(f'variant definition {i}',d and d['uri']==p.as_uri() and d['range']['start']['line']==want);ck(f'variant hover {i}',h and f'SignalTypes.{nominal}.{name}' in h['contents']['value'])
   dirty=provider.replace('    choices Traffic','    -- shifted\n    choices Traffic');d=overlay_navigation(C,r,s,{**docs,p.as_uri():(dirty,2)},i,col,'textDocument/definition',True);ck(f'overlay variant {i}',d and d['uri']==p.as_uri() and d['range']['start']['line']==want+1)
 ck('provider unchanged',p.read_text()==provider)
 # Native emits only one diagnostic, so verify independent provider failures on successive snapshots.
 a=w/'Alpha.idiom';b=w/'Beta.idiom';r.write_text('module App contains\n    import valueA from Alpha\n    import valueB from Beta\n    routine main of type action implements\n        show valueA taking 1\n        show valueB taking 2\n');root=r.read_text()
 for n,f in [('Alpha',a),('Beta',b)]:f.write_text(f'module {n} contains\n    export value{n[0]}\n    routine value{n[0]} of type calculation taking x of type integer giving back integer implements\n        give back x\n')
 for f in (a,b):
  orig=f.read_text();f.write_text(orig.replace('give back x','give back missing'));d=saved_diagnose(C,r,root,True);links=d[0].get('relatedInformation',[]) if d else [];ck('provider error '+f.stem, bool(links) and links[0]['location']['uri']==f.as_uri() and links[0]['location']['range']['start']['line']==3);f.write_text(orig)
 ck('valid providers',not saved_diagnose(C,r,root,True))
# Reverse closure, including old edges, cycles, and malformed inventories.
def report(hashes):return {'format':'IDIOM-E3D-TYPED-SOURCE-1','modules':[{'module':n,'source_sha256':h*64,'exports':[]} for n,h in hashes.items()]}
def graph(hashes,edges):return {'format':'IDIOM-DEPENDENCIES-1','modules':{n:{'source_sha256':h*64,'imports':edges[n]} for n,h in hashes.items()}}
a={'A':'a','B':'b','C':'c','D':'d'};b={**a,'A':'e'};edges={'A':[],'B':['A'],'C':['B'],'D':[]};old=report(a);new=report(b);g=graph(a,edges);h=graph(b,edges)
ck('transitive source-only rebuild',plan(old,new,g,h)['rebuild']==['A','B','C']);ck('unrelated unchanged',plan(old,new,g,h)['unchanged']==['D']);ck('unchanged graph',not plan(old,old,g,g)['rebuild'])
new_edges={**edges,'B':[]};ck('old dependency edge retained for invalidation',plan(old,new,g,graph(b,new_edges))['rebuild']==['A','B','C']);cyclic={**edges,'A':['C']};ck('cycle terminates conservatively',plan(old,new,graph(a,cyclic),graph(b,cyclic))['rebuild']==['A','B','C'])
for label,mutate in [('stale hash',lambda t:t['modules']['A'].update(source_sha256='f'*64)),('duplicate edge',lambda t:t['modules']['B'].update(imports=['A','A'])),('missing provider',lambda t:t['modules']['B'].update(imports=['Z'])),('missing module',lambda t:t['modules'].pop('C'))]:
 bad=copy.deepcopy(g);mutate(bad)
 try:plan(old,new,bad,h)
 except ValueError:ck(label,True)
 else:ck(label,False)
grammar=json.loads((R/'editor/idiom.tmLanguage.json').read_text());rules=grammar['patterns'][1]['patterns'];simple=next(x for x in rules if x['name']=='variable.other.interpolation.idiom');expression=next(x for x in rules if x['name']=='meta.interpolation.expression.idiom');brace=next(x for x in rules if x['name']=='constant.character.escape.brace.idiom');ck('escaped braces precede expressions',rules.index(brace)<rules.index(simple)<rules.index(expression));ck('simple placeholder preserved',bool(re.fullmatch(simple['match'],'{value}')));ck('expression recognized',bool(re.match(expression['begin'],'{value plus 1}')));ck('quoted expression excluded',not re.match(expression['begin'],'{\\"x\\"}'));ck('plain strings unchanged',not any('interpolation' in x['name'] for x in grammar['patterns'][2]['patterns']))
(O/'tooling-summary.json').write_text(json.dumps({'total':len(rows),'passed':sum(r['passed'] for r in rows),'rows':rows},indent=2)+'\n');print(sum(r['passed'] for r in rows),'/',len(rows));raise SystemExit(not all(r['passed'] for r in rows))

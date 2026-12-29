#!/usr/bin/env python3
"""R45 native-backed navigation, diagnostics and strict interface validation."""
import copy,json,os,re,subprocess,sys,tempfile
from pathlib import Path
R=Path(__file__).resolve().parents[2];sys.path.insert(0,str(R))
from idiom.interface_diff import compare,read_report
from idiom.editor_navigation import module_navigation
from idiom.editor_server import saved_diagnose,overlay_navigation
C=Path(sys.argv[1]).resolve();O=Path(sys.argv[2]).resolve();O.mkdir(parents=True,exist_ok=True);E=dict(os.environ,IDIOM_STDLIB_DIR=str(R/'stdlib'),IDIOM_RUNTIME_DIR=str(R/'bootstrap/user_runtime'),IDIOM_MODULE_DIAGNOSTICS='1');os.environ.update(E);rows=[]
def run(*a):return subprocess.run(list(map(str,a)),env=E,capture_output=True,text=True,timeout=90)
def ck(name,ok,detail=None):
 rows.append(dict(name=name,passed=bool(ok),detail=None if ok else detail));print('PASS' if ok else 'FAIL',name,repr(detail)[:300] if not ok else '',flush=True)
with tempfile.TemporaryDirectory() as td:
 w=Path(td);p=w/'Provider.idiom';r=w/'main.idiom';provider='''module Provider contains
    export Data
    export Signal
    export calculate
    blueprint Data defines
        property amount of type integer
    choices Signal enumerate
        choice Stop
        choice Ready taking integer
    routine calculate of type calculation taking n of type integer giving back integer implements
        give back n plus 1
''';root='''module App contains
    import Data from Provider as P
    import Signal from Provider as P
    routine main of type action implements
        create recordValue of type Data from P set to build Data from P providing
            amount as 2
        create signal of type Signal from P set to choice Ready from Signal from P taking 3
        show amount from recordValue
        show "Data from P"
''';p.write_text(provider);r.write_text(root);docs={r.as_uri():(root,1),p.as_uri():(provider,1)}
 q=run(C,'typed-interfaces',r);assert q.returncode==0,q.stderr;old=json.loads(q.stdout);ck('native report validated',not compare(old,old)['interface_changed']);m=next(x for x in old['modules'] if x['module']=='Provider');routine=next(x for x in m['exports'] if x['category']=='routine');blueprint=next(x for x in m['exports'] if x['category']=='blueprint');choice=next(x for x in m['exports'] if x['category']=='choices')
 for label,mutate in [('invalid modules',lambda a:a.update(modules={})),('invalid hash',lambda a:a['modules'][0].update(source_sha256=5)),('missing parameter type',lambda a:next(e for e in a['modules'][0]['exports'] if e['category']=='routine')['signature']['parameters'][0].pop('type')),('duplicate property',lambda a:next(e for e in a['modules'][0]['exports'] if e['category']=='blueprint')['signature']['properties'].append(copy.deepcopy(blueprint['signature']['properties'][0]))),('duplicate variant',lambda a:next(e for e in a['modules'][0]['exports'] if e['category']=='choices')['signature']['variants'].append(copy.deepcopy(choice['signature']['variants'][0]))),('bad type element',lambda a:next(e for e in a['modules'][0]['exports'] if e['category']=='routine')['signature']['result'].update(element=[]))]:
  changed=copy.deepcopy(old);mutate(changed)
  try:compare(old,changed)
  except ValueError:ck(label,True)
  else:ck(label,False)
 dup=w/'duplicate.json';dup.write_text('{"format":"a","format":"b"}')
 try:read_report(dup)
 except ValueError:ck('duplicate JSON keys',True)
 else:ck('duplicate JSON keys',False)
 p.write_text(provider.replace('n plus 1','n plus 2'));q=run(C,'typed-interfaces',r);assert q.returncode==0,q.stderr;diff=compare(old,json.loads(q.stdout));ck('source-only invalidation',diff['source_invalidated_modules']==['Provider'] and not diff['interface_invalidated_modules'],diff)
 p.write_text(provider.replace('property amount of type integer','property amount of type boolean'));# typed report may reject consumer use; mutate actual signature instead
 changed=copy.deepcopy(old);next(e for e in changed['modules'][0]['exports'] if e['category']=='blueprint')['signature']['properties'][0]['type']['name']='boolean';diff=compare(old,changed);ck('signature invalidation',diff['interface_invalidated_modules']==['Provider'] and diff['source_invalidated_modules']==['Provider'],diff)
 p.write_text(provider)
 for row,needle,last,target in [(4,'Data',False,4),(4,'Data',True,4),(6,'Signal',False,6)]:
  line=root.splitlines()[row];col=line.rindex(needle) if last else line.index(needle);d=module_navigation(C,r,root,docs,row,col,'textDocument/definition',True);h=module_navigation(C,r,root,docs,row,col,'textDocument/hover',True);ck('nominal use definition '+str((row,last)),d and d['uri']==p.as_uri() and d['range']['start']['line']==target,d);ck('nominal use hover '+str((row,last)),h and ('Provider.'+needle) in h['contents']['value'],h)
 line=root.splitlines()[8];ck('quoted nominal ignored',module_navigation(C,r,root,docs,8,line.index('Data'),'textDocument/definition',True) is None)
 dirty=provider.replace('    blueprint Data','    -- dirty\n    blueprint Data');dirty_docs={**docs,p.as_uri():(dirty,2)};d=overlay_navigation(C,r,root,dirty_docs,4,root.splitlines()[4].index('Data'),'textDocument/definition',True);ck('dirty qualified nominal original URI',d and d['uri']==p.as_uri() and d['range']['start']['line']==5,d)
 bad=provider.replace('n plus 1','missing');p.write_text(bad);d=saved_diagnose(C,r,root,True);line=next(i for i,l in enumerate(bad.splitlines()) if 'missing' in l);col=bad.splitlines()[line].index('missing');related=d[0].get('relatedInformation',[]) if d else [];ck('saved exact provider link',bool(related) and related[0]['location']['uri']==p.as_uri() and related[0]['location']['range']['start']=={'line':line,'character':col},d);ck('saved sources unchanged',r.read_text()==root and p.read_text()==bad)
 # Feasibility: a true nominal generic choice declaration; check rejection and no output corruption.
 p.write_text('module Provider contains\n    export Box\n    choices Box generic over T enumerate\n        choice Empty\n        choice Filled taking T\n');r.write_text('module App contains\n    import Box from Provider as P\n    routine main of type action implements\n        create x of type Box from P of integer set to choice Filled from Box from P of integer taking 1\n        show 0\n');out=w/'sentinel.c';out.write_text('sentinel');q=run(C,'emit','--ownership-required',r,out);ck('generic nominal choice feasibility fence',q.returncode==2 and out.read_text()=='sentinel',(q.returncode,q.stderr));(O/'generic-variant-diagnostic.txt').write_text(q.stderr)
# Verify the grammar's interpolation-specific rule, while plain strings retain no placeholders.
g=json.loads((R/'editor/idiom.tmLanguage.json').read_text());rule=g['patterns'][1];plain=g['patterns'][2];ck('interpolation context begin',bool(re.search(rule['begin'],'interpolate "{v}"')) and not re.search(rule['begin'],'"{v}"'));ck('simple placeholder scope',bool(re.fullmatch(next(x['match'] for x in rule['patterns'] if x['name']=='variable.other.interpolation.idiom'),'{value}')) and not re.fullmatch(next(x['match'] for x in rule['patterns'] if x['name']=='variable.other.interpolation.idiom'),'{x + 1}'));ck('plain string no interpolation scope',not any(p.get('name')=='variable.other.interpolation.idiom' for p in plain['patterns']));ck('comment precedence',g['patterns'][0]['name']=='comment.line.double-dash.idiom')
(O/'tooling-summary.json').write_text(json.dumps(dict(total=len(rows),passed=sum(r['passed'] for r in rows),rows=rows),indent=2)+'\n');print(sum(r['passed'] for r in rows),'/',len(rows));raise SystemExit(not all(r['passed'] for r in rows))

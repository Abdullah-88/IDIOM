#!/usr/bin/env python3
"""R44 typed interface differences, editor source mapping, grammar and native conformance."""
import copy,json,os,re,shutil,subprocess,sys,tempfile
from pathlib import Path
R=Path(__file__).resolve().parents[2];sys.path.insert(0,str(R))
from idiom.interface_diff import compare
from idiom.editor_navigation import module_navigation
from idiom.editor_server import overlay_diagnose,overlay_navigation
C=Path(sys.argv[1]).resolve();O=Path(sys.argv[2]).resolve();O.mkdir(parents=True,exist_ok=True)
E=dict(os.environ,IDIOM_RUNTIME_DIR=str(R/'bootstrap/user_runtime'),IDIOM_STDLIB_DIR=str(R/'stdlib'),IDIOM_MODULE_DIAGNOSTICS='1',ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1');os.environ.update(E)
rows=[]
def ck(name,ok,detail=None):
 rows.append(dict(name=name,passed=bool(ok),detail=detail if not ok else None));print('PASS' if ok else 'FAIL',name,repr(detail)[:300] if not ok else '',flush=True)
def run(*args):return subprocess.run(list(map(str,args)),env=E,capture_output=True,text=True,timeout=120)
def native_report(p):
 z=run(C,'typed-interfaces',p);assert z.returncode==0,(z.stdout,z.stderr);return json.loads(z.stdout)
F=R/'tests/r44_quickwins'
# Real compiler-generated interface reports, and controlled signature mutations.
with tempfile.TemporaryDirectory() as td:
 w=Path(td);provider=w/'Provider.idiom';root=w/'main.idiom';original='''module Provider contains
    export Data
    export Signal
    export transform
    blueprint Data defines
        property amount of type integer
        property nameText of type string
    choices Signal enumerate
        choice Stop
        choice Ready taking integer
    routine transform of type calculation taking value of type integer giving back integer implements
        give back value plus 1
''';rt='''module Consumer contains
    import Data from Provider
    import Signal from Provider
    import transform from Provider as P
    routine main of type action implements
        show 0
''';provider.write_text(original);root.write_text(rt);base=native_report(root)
 (O/'typed-before.json').write_text(json.dumps(base,indent=2)+'\n')
 ck('interface unchanged',compare(base,base)['changes']==[])
 provider.write_text(original.replace('value plus 1','value plus 2'));v=compare(base,native_report(root));ck('source-only change remains distinguished',not v['interface_changed'] and v['changes']==[{'module':'Provider','kind':'source-only'}],v)
 changed=original.replace('property amount of type integer','property amount of type string').replace('choice Ready taking integer','choice Ready taking boolean').replace('taking value of type integer giving back integer','taking value of type string giving back string').replace('give back value plus 1','give back value');provider.write_text(changed);new=native_report(root);v=compare(base,new);(O/'typed-after.json').write_text(json.dumps(new,indent=2)+'\n');(O/'typed-diff.json').write_text(json.dumps(v,indent=2)+'\n')
 fields={c.get('export'):c.get('fields',[]) for c in v['changes']};paths=lambda key:{tuple(f['path']) for f in fields.get(key,[])}
 ck('blueprint property drift path',('signature','properties',0,'type','name') in paths('blueprint:Data'),v)
 ck('variant payload drift path',('signature','variants',1,'payload',0,'type','name') in paths('choices:Signal'),v)
 ck('routine parameter and result paths',{('signature','parameters',0,'type','name'),('signature','result','name')}<=paths('routine:transform'),v)
 ck('diff deterministic',compare(base,new)==v)
 mutated=copy.deepcopy(base);m=next(m for m in mutated['modules'] if m['module']=='Provider');b=next(e for e in m['exports'] if e['category']=='blueprint');b['signature']['properties'].reverse();diff=compare(base,mutated);ck('field order preserved in comparison',diff['interface_changed'] and bool(diff['changes'][0].get('fields')),diff)
 duplicate=copy.deepcopy(base);m=next(m for m in duplicate['modules'] if m['module']=='Provider');m['exports'].append(copy.deepcopy(m['exports'][0]));
 try:compare(base,duplicate)
 except ValueError:ck('duplicate export rejected',True)
 else:ck('duplicate export rejected',False)
 provider.write_text(original);u=root.as_uri();p=provider.as_uri();docs={u:(rt,1),p:(original,1)}
 for row,token,line,kind in [(1,'Data',4,'blueprint'),(2,'Signal',7,'choices')]:
  col=rt.splitlines()[row].index(token);d=module_navigation(C,root,rt,docs,row,col,'textDocument/definition',True);h=module_navigation(C,root,rt,docs,row,col,'textDocument/hover',True)
  ck(token+' nominal import definition',d and d['uri']==p and d['range']['start']=={'line':line,'character':len(kind)+5},d)
  ck(token+' typed hover',h and kind+' Provider.'+token in h['contents']['value'] and ('amount of type integer' in h['contents']['value'] if kind=='blueprint' else 'Ready taking integer' in h['contents']['value']),h)
 dirty=original.replace('    choices Signal','    -- moved\n    choices Signal');docs[p]=(dirty,2);r=overlay_navigation(C,root,rt,docs,2,rt.splitlines()[2].index('Signal'),'textDocument/definition',True);ck('dirty nominal import original URI',r and r['uri']==p and r['range']['start']['line']==8 and provider.read_text()==original,r)
 bad=dirty.replace('give back value plus 1','give back missing');docs[p]=(bad,3);d=overlay_diagnose(C,root,rt,docs,True);(O/'imported-diagnostic.json').write_text(json.dumps(d,indent=2)+'\n');line=next(i for i,l in enumerate(bad.splitlines()) if 'missing' in l);col=bad.splitlines()[line].index('missing');rel=d[0].get('relatedInformation',[]) if d else [];ck('exact provider related diagnostic',bool(rel) and rel[0]['location']['uri']==p and rel[0]['location']['range']['start']=={'line':line,'character':col},d)
 ck('no private snapshot paths or writes',bool(d) and 'idiom-workspace-' not in json.dumps(d) and provider.read_text()==original and root.read_text()==rt,d)
 ck('invalid provider suppresses navigation',overlay_navigation(C,root,rt,docs,2,rt.splitlines()[2].index('Signal'),'textDocument/definition',True) is None)
# Highlighting only: textmate scopes and lexical priority, not parser changes.
grammar=json.loads((R/'editor/idiom.tmLanguage.json').read_text());rules={p['name']:p for p in grammar['patterns']}
for scope,word in [('keyword.control.idiom','borrow'),('keyword.control.idiom','exclusive'),('keyword.control.idiom','perform'),('keyword.control.idiom','verify'),('keyword.declaration.idiom','resource family'),('keyword.declaration.idiom','acquire'),('keyword.declaration.idiom','dispose'),('storage.type.idiom','FileResource'),('keyword.operator.word.idiom','at least'),('keyword.operator.word.idiom','is not')]:ck('grammar '+word,re.fullmatch(rules[scope]['match'],word) is not None)
ck('no substring highlight',not re.search(rules['keyword.control.idiom']['match'],'borrowed') and not re.search(rules['storage.type.idiom']['match'],'MyFileResource'))
ck('string and comment precedence',[p['name'] for p in grammar['patterns'][:2]]==['comment.line.double-dash.idiom','string.quoted.double.idiom'])
# Qualified source constructors and protected ordinary mutation under mandatory gate.
for f,want in [(F/'variants/main.idiom','42\nready\n'),(F/'protected.idiom','6\n2\ntrue\nchanged\n2\n4\n5\n7\n3\n5\n')]:
 name=f.parent.name if f.name=='main.idiom' else f.stem;c=O/(name+'.c');q=run(C,'emit','--ownership-required',f,c);ck(name+' strict emit',q.returncode==0,(q.returncode,q.stderr))
 if q.returncode:continue
 ordinary=O/(name+'-ordinary.c');q=run(C,'emit',f,ordinary);ck(name+' ordinary and strict parity',q.returncode==0 and ordinary.read_bytes()==c.read_bytes(),q.stderr)
 for cc,flags in [('gcc',['-O2']),('clang',['-O1','-fsanitize=address,undefined','-fno-omit-frame-pointer'])]:
  out=O/(name+'-'+cc);q=run(cc,'-std=c99','-pedantic-errors','-pthread',*flags,'-I',R/'bootstrap/user_runtime',c,'-o',out);z=run(out) if q.returncode==0 else q;ck(name+' '+cc+' execute',q.returncode==0 and (z.returncode,z.stdout,z.stderr)==(0,want,''),(z.returncode,z.stdout,z.stderr))
with tempfile.TemporaryDirectory() as td:
 w=Path(td);src=w/'main.idiom';shutil.copyfile(F/'variants/SignalTypes.idiom',w/'SignalTypes.idiom');original=(F/'variants/main.idiom').read_text()
 for name,source in [('variant-wrong-payload',original.replace('choice Ready from Device from S taking "ready"','choice Ready from Device from S taking 2')),('variant-wrong-family',original.replace('choice Ready from Traffic from S taking value','choice Ready from Device from S taking "x"')),('variant-wrong-alias',original.replace('choice Ready from Traffic from S taking value','choice Ready from Traffic from Bad taking value'))]:
  src.write_text(source);out=w/'out.c';out.write_text('sentinel');z=run(C,'emit','--ownership-required',src,out);ck(name,z.returncode==2 and out.read_text()=='sentinel',(z.returncode,z.stderr))
 src.write_text(original);bundle=w/'bundle';z=run(C,'interface-pack',src,bundle);ck('independent variant interface stays fenced',z.returncode!=0 and not bundle.exists(),(z.returncode,z.stderr))
 # Mutation is not newly enabled; regression on an immutable local remains fail-closed.
 src.write_text((F/'protected.idiom').read_text().replace('create mutable number','create number'));out=w/'protected.c';out.write_text('sentinel');z=run(C,'emit','--ownership-required',src,out);ck('protected immutable mutation rejected',z.returncode==2 and out.read_text()=='sentinel',(z.returncode,z.stderr))
summary=dict(total=len(rows),passed=sum(r['passed'] for r in rows),rows=rows);(O/'tooling-summary.json').write_text(json.dumps(summary,indent=2)+'\n');print(summary['passed'],'/',summary['total']);raise SystemExit(summary['passed']!=summary['total'])

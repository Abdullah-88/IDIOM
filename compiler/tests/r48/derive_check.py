#!/usr/bin/env python3
import copy,json,os,sys,tempfile,subprocess,shutil
from pathlib import Path
R=Path(__file__).resolve().parents[2];sys.path.insert(0,str(R));from idiom.json_derive import derive
C=Path(sys.argv[1]).resolve();O=Path(sys.argv[2]).resolve();O.mkdir(parents=True,exist_ok=True)
E=dict(os.environ,IDIOM_RUNTIME_DIR=str(R/'bootstrap/user_runtime'),IDIOM_STDLIB_DIR=str(R/'stdlib'))
rows=[]
def ck(n,ok):rows.append({'case':n,'passed':bool(ok)});print(n,bool(ok),flush=True)
with tempfile.TemporaryDirectory() as d:
 t=Path(d)
 for name in ('Model','SchemaMain','derive_demo'):shutil.copy(Path(__file__).parent/(name+'.idiom'),t/(name+'.idiom'))
 def native(*a):return subprocess.run([str(C),*map(str,a)],env=E,capture_output=True,timeout=60)
 p=native('typed-interfaces',t/'SchemaMain.idiom');assert p.returncode==0,p.stderr
 report=json.loads(p.stdout);src=derive(report,'Model','Data','Derived');(t/'Derived.idiom').write_text(src);(O/'Derived.idiom').write_text(src);(O/'interface.json').write_bytes(p.stdout)
 ck('deterministic generation',src==derive(report,'Model','Data','Derived'))
 main=t/'derive_demo.idiom';c99=t/'demo.c';q=native('emit','--ownership-required',main,c99);assert q.returncode==0,q.stderr
 ck('native strict check',native('check','--ownership-required',main).returncode==0)
 for cc,flags in [('gcc',['-O2']),('clang',['-O1','-fsanitize=address,undefined','-fno-omit-frame-pointer'])]:
  exe=t/cc;subprocess.run([cc,'-std=c99','-pedantic-errors','-pthread',*flags,'-I',E['IDIOM_RUNTIME_DIR'],str(c99),'-o',str(exe)],check=True,capture_output=True,timeout=60)
  for label in ('','hello','a"b\\c','line\nbreak','é世界','\x01','x'*3000):
   q=subprocess.run([str(exe),label],capture_output=True,timeout=10)
   try:ok=q.returncode==0 and json.loads(q.stdout)=={'label':label,'active':True,'inner':{'count':42},'numbers':[7],'maybe':'ok'} and not q.stderr
   except ValueError:ok=False
   ck(cc+' scalar nesting '+repr(label[:20]),ok)
 original=main.read_text();main.write_text(original.replace('present of string taking "ok"','absent of string').replace('list of integer containing 7','empty list of integer'))
 q=native('run','--ownership-required',main,'--','absent');ck('absent and empty list',q.returncode==0 and json.loads(q.stdout)=={'label':'absent','active':True,'inner':{'count':42},'numbers':[],'maybe':None})
 for typ in ('FileResource','Data','Missing','list'):
  r=copy.deepcopy(report);m=next(m for m in r['modules'] if m['module']=='Model');e=next(e for e in m['exports'] if e['name']=='Data');e['signature']['properties'][0]['type']={'name':typ,'element':None}
  try:derive(r,'Model','Data','Derived')
  except ValueError:ck('reject '+typ,True)
  else:ck('reject '+typ,False)
 r=copy.deepcopy(report);m=next(m for m in r['modules'] if m['module']=='Model');m['exports'][1]['signature']['type_parameter']='T'
 try:derive(r,'Model','Data','Derived')
 except ValueError:ck('generic rejected',True)
 else:ck('generic rejected',False)
(O/'summary.json').write_text(json.dumps(rows,indent=2)+'\n');assert all(r['passed'] for r in rows)

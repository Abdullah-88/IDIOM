#!/usr/bin/env python3
"""Mixed direct/indirect mutually recursive nominal ABI qualification."""
import argparse, copy, json, os, subprocess, sys
from pathlib import Path
root=Path(__file__).resolve().parents[2];sys.path.insert(0,str(root))
from idiom.e3d_separate import build, nominal_abi_contract, verify_record_layouts, sha, canonical
p=argparse.ArgumentParser();p.add_argument('compiler',type=Path);p.add_argument('output',type=Path);a=p.parse_args();C=a.compiler.resolve();O=a.output.resolve();O.mkdir(parents=True)
F=Path(__file__).resolve().parent;rows=[];env={**os.environ,'ASAN_OPTIONS':'detect_leaks=1:halt_on_error=1','UBSAN_OPTIONS':'halt_on_error=1','IDIOM_RUNTIME_DIR':str(root/'bootstrap/user_runtime'),'IDIOM_STDLIB_DIR':str(root/'stdlib')};expected='11\n99\n11\nbranch\n'
def ok(args,want=None):
 q=subprocess.run(list(map(str,args)),env=env,capture_output=True,text=True,timeout=180);assert q.returncode==0,(q.returncode,q.stdout,q.stderr)
 if want is not None:assert q.stdout==want and not q.stderr,(q.stdout,q.stderr,want)
 return q.stdout
def record(name,f):
 row={'case':name,'passed':False}
 try:row.update(f() or {});row['passed']=True
 except Exception as e:row['error']=repr(e)
 rows.append(row);print(row,flush=True);(O/'summary.json').write_text(json.dumps(rows,indent=2)+'\n')
def reject(fn):
 try:fn()
 except (ValueError,RuntimeError):return
 raise AssertionError('bad ABI admitted')
receipts={}
def execute(name,cc,san):
 dest=O/name;r=build(C,F/'main.idiom',dest,None,cc,san,'1' if san else '2');ok([dest/'program'],expected);d=r['nominal_abi_contracts']['Families'];assert d['sha256']==sha(canonical(d['contract']));entries={e['name']:e for e in d['contract']['entries'] if e['kind']=='recursive-record'};assert set(entries)=={'Branch','Tree'};assert all(e['family']==['Branch','Tree'] for e in entries.values()),entries
 assert entries['Tree']['fields'][-1]['type']['indirect_list_of']=={'module':'Families','name':'Branch'};assert entries['Branch']['fields'][0]['type']['value_record']=={'module':'Families','name':'Tree'};assert 'U idiom_e3d_export_8_Families_extend' in ok(['nm','-u',dest/'application/module.o']);receipts[name]=r
 return {'digest':d['sha256']}
for name,cc,san in [('gcc','gcc',False),('clang','clang',False),('san','clang',True)]:record(name,lambda n=name,c=cc,s=san:execute(n,c,s))
def mutations():
 stage=O/'gcc/leaf-Families';mods=json.loads((stage/'interface.json').read_text())['modules'];text=(stage/'emitted.c').read_text();verify_record_layouts(text,mods)
 bad=text.replace('idiom_list_rec_Branch f_branches;','idiom_list_rec_Tree f_branches;');assert bad!=text;reject(lambda:verify_record_layouts(bad,mods))
 altered=copy.deepcopy(mods[0]);tree=next(e for e in altered['exports'] if e['name']=='Tree');prop=tree['signature']['properties'][-1];prop['type']={'element':None,'name':'Branch'};reject(lambda:nominal_abi_contract(altered));return {'mutations_rejected':2}
record('layout-and-direct-cycle-rejection',mutations)
def lto():
 dest=O/'gcc';flags=['-std=c99','-pedantic-errors','-Wall','-Wextra','-Werror','-Wno-unused-function','-pthread','-O2','-flto','-Werror=lto-type-mismatch'];binary=O/'lto';ok(['gcc',*flags,'-I',dest/'runtime',dest/'runtime/runtime.c',dest/'leaf-Families/native.c',dest/'application/native.c','-o',binary]);ok([binary],expected);return {'lto_type_check':True}
record('gcc-lto-cross-tu',lto)
raise SystemExit(not all(r['passed'] for r in rows))

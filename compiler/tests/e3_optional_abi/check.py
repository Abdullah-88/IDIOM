#!/usr/bin/env python3
"""Versioned optional/recursive nominal ABI and cross-object compatibility probes."""
import argparse,copy,json,os,re,shutil,subprocess,sys
from pathlib import Path
root=Path(__file__).resolve().parents[2];sys.path.insert(0,str(root))
from idiom.e3d_separate import build,nominal_abi_contract,verify_record_layouts,sha,canonical
p=argparse.ArgumentParser();p.add_argument('compiler',type=Path);p.add_argument('output',type=Path);p.add_argument('--unified',action='store_true');a=p.parse_args();C=a.compiler.resolve();O=a.output.resolve();O.mkdir(parents=True)
F=Path(__file__).resolve().parent;rows=[];env={**os.environ,'ASAN_OPTIONS':'detect_leaks=1:halt_on_error=1','UBSAN_OPTIONS':'halt_on_error=1','IDIOM_RUNTIME_DIR':str(root/'bootstrap/user_runtime'),'IDIOM_STDLIB_DIR':str(root/'stdlib')}
expected='42\nmanaged\nfalse\nabsent\n'
def run(args):return subprocess.run(list(map(str,args)),env=env,capture_output=True,text=True,timeout=180)
def ok(args,want=None):
 q=run(args);assert q.returncode==0 and not q.stderr,(q.returncode,q.stdout,q.stderr)
 if want is not None:assert q.stdout==want,(q.stdout,want)
 return q.stdout
def record(name,f):
 row={'case':name,'passed':False}
 try:row.update(f() or {});row['passed']=True
 except Exception as e:row['error']=repr(e)
 rows.append(row);print(row,flush=True);(O/'summary.json').write_text(json.dumps(rows,indent=2)+'\n')
def rejection(fn):
 try:fn()
 except (ValueError,RuntimeError):return
 raise AssertionError('bad ABI admitted')
receipts={}
def execute(name,entry,cc,san):
 dest=O/name;r=build(C,entry,dest,None,cc,san,'1' if san else '2');ok([dest/'program'],expected)
 c=(dest/'leaf-Maybe/emitted.c').read_text();app=(dest/'application/emitted.c').read_text()
 structural='idiom_record_e2internal_Optional__mono__integer';concrete='idiom_record_e2internal_OptionalInteger'
 assert structural+' idiom_r_number(' in c
 assert (structural if a.unified else concrete)+' idiom_r_number(' in app
 assert 'U idiom_e3d_export_5_Maybe_number' in ok(['nm','-u',dest/'application/module.o'])
 d=r['nominal_abi_contracts']['Maybe'];assert d['sha256']==sha(canonical(d['contract']));receipts[name]=r
 return {'sha256':d['sha256'],'producer_structural':True,'consumer_structural':a.unified}
for name,cc,san in [('gcc','gcc',False),('clang','clang',False),('san','clang',True)]:record(name,lambda n=name,c=cc,s=san:execute(n,F/'main.idiom',c,s))
# Recompile a producer with no generic routine. Its versioned source-level ABI
# fingerprint must remain identical even though the emitted C names can change.
def body_only():
 dest=O/'concrete-src';dest.mkdir();shutil.copyfile(F/'main.idiom',dest/'main.idiom');s=(F/'Maybe.idiom').read_text();s=re.sub(r'^    routine wrap[^\n]*\n        give back[^\n]*\n','',s,flags=re.M).replace('wrap taking n','present of integer taking n').replace('wrap taking value','present of string taking value');(dest/'Maybe.idiom').write_text(s)
 r=build(C,dest/'main.idiom',O/'concrete',None,'gcc',False,'2');ok([O/'concrete/program'],expected)
 assert r['nominal_abi_contracts']==receipts['gcc']['nominal_abi_contracts']
 text=(O/'concrete/leaf-Maybe/emitted.c').read_text();assert ('idiom_record_e2internal_Optional__mono__integer' if a.unified else 'idiom_record_e2internal_OptionalInteger')+' idiom_r_number(' in text
 return {'digest':r['nominal_abi_contracts']['Maybe']['sha256']}
record('body-independent-identity',body_only)
def mutations():
 stage=O/'gcc/leaf-Maybe';doc=json.loads((stage/'interface.json').read_text());text=(stage/'emitted.c').read_text();mods=doc['modules'];verify_record_layouts(text,mods)
 # Both the actual record shape and actual exported routine signature matter.
 bad=text.replace('idiom_list_int f_e2internal_slot_1;','idiom_list_bool f_e2internal_slot_1;',1);assert bad!=text;rejection(lambda:verify_record_layouts(bad,mods))
 bad=text.replace('idiom_record_e2internal_Optional__mono__integer idiom_r_number(','idiom_record_e2internal_Optional__mono__boolean idiom_r_number(');assert bad!=text;rejection(lambda:verify_record_layouts(bad,mods))
 altered=copy.deepcopy(mods[0]);entry=next(e for e in altered['exports'] if e['name']=='number');entry['signature']['result']['name']='e2internal_OptionalString';assert nominal_abi_contract(altered)!=nominal_abi_contract(mods[0]);rejection(lambda:verify_record_layouts(text,[altered]))
 return {'rejected_mutations':3}
record('layout-and-signature-mutations',mutations)
def recursion():
 entry=root/'tests/e1_e5_blockers/recursive_abi/main.idiom';r=build(C,entry,O/'recursive',None,'gcc',False,'2');ok([O/'recursive/program'],'78\n167\n78\n11\n');d=r['nominal_abi_contracts']['Trees'];assert d['sha256']==sha(canonical(d['contract']));tree=d['contract']['entries'][0];assert tree['kind']=='recursive-record' and tree['version']==1 and tree['fields'][-1]['type']['indirect_list_of']=={'module':'Trees','name':'Tree'}
 stage=O/'recursive/leaf-Trees';doc=json.loads((stage/'interface.json').read_text());mods=doc['modules'];text=(stage/'emitted.c').read_text();verify_record_layouts(text,mods);bad=text.replace('idiom_list_rec_Tree f_children;','idiom_list_int f_children;');assert bad!=text;rejection(lambda:verify_record_layouts(bad,mods))
 altered=copy.deepcopy(mods[0]);rec=next(e for e in altered['exports'] if e['category']=='blueprint');rec['signature']['properties'][0]['type']['name']='boolean';assert nominal_abi_contract(altered)!=nominal_abi_contract(mods[0]);return {'digest':d['sha256'],'rejected_mutations':1}
record('recursive-nominal-contract',recursion)
def lto():
 dest=O/'gcc';flags=['-std=c99','-pedantic-errors','-Wall','-Wextra','-Werror','-Wno-unused-function','-pthread','-O2','-flto','-Werror=lto-type-mismatch'];binary=O/'lto';q=run(['gcc',*flags,'-I',dest/'runtime',dest/'runtime/runtime.c',dest/'leaf-Maybe/native.c',dest/'application/native.c','-o',binary]);assert q.returncode==0,(q.stdout,q.stderr);ok([binary],expected);return {'lto_type_check':True}
record('gcc-lto-cross-tu',lto)
raise SystemExit(not all(r['passed'] for r in rows))

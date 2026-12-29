#!/usr/bin/env python3
"""Finite list-mediated recursive optional boundary, including dual C tags."""
import argparse,copy,json,os,subprocess,sys
from pathlib import Path
root=Path(__file__).resolve().parents[2];sys.path.insert(0,str(root))
from idiom.e3d_separate import build,nominal_abi_contract,verify_record_layouts,sha,canonical
p=argparse.ArgumentParser();p.add_argument('compiler',type=Path);p.add_argument('output',type=Path);p.add_argument('--dual',action='store_true');a=p.parse_args();C=a.compiler.resolve();O=a.output.resolve();O.mkdir(parents=True)
F=Path(__file__).resolve().parent;rows=[];expected='42\n7\nbranch\n';env={**os.environ,'ASAN_OPTIONS':'detect_leaks=1:halt_on_error=1','UBSAN_OPTIONS':'halt_on_error=1','IDIOM_RUNTIME_DIR':str(root/'bootstrap/user_runtime'),'IDIOM_STDLIB_DIR':str(root/'stdlib')}
def ok(args,want=None):
 q=subprocess.run(list(map(str,args)),env=env,capture_output=True,text=True,timeout=180);assert q.returncode==0 and not q.stderr,(q.returncode,q.stdout,q.stderr)
 if want is not None:assert q.stdout==want,(q.stdout,want)
 return q.stdout
def record(name,f):
 row={'case':name,'passed':False}
 try:row.update(f() or {});row['passed']=True
 except Exception as e:row['error']=repr(e)
 rows.append(row);print(row,flush=True);(O/'summary.json').write_text(json.dumps(rows,indent=2)+'\n')
def reject(f):
 try:f()
 except (ValueError,RuntimeError):return
 raise AssertionError('bad ABI admitted')
def run(name,cc,san):
 d=O/name;r=build(C,F/'main.idiom',d,None,cc,san,'1' if san else '2');ok([d/'program'],expected)
 prod=d/'leaf-Families';cons=d/'application';structural='idiom_record_e2internal_Optional__mono__Tree';concrete='idiom_record_e2internal_OptionalType_4_Tree';tag='idiom_abi_optional_8_Families_Tree'
 assert structural+' idiom_r_wrap(' in (prod/'emitted.c').read_text();assert (concrete if a.dual else structural)+' idiom_r_wrap(' in (cons/'emitted.c').read_text()
 for stage in (prod,cons):assert ('struct '+tag+' {') in (stage/'native.c').read_text()
 contract=r['nominal_abi_contracts']['Families'];assert contract['sha256']==sha(canonical(contract['contract']));payload=next(x for x in contract['contract']['entries'] if x['name']=='wrap')['result']['payload'];assert payload['module']=='Families' and payload['name']=='Tree' and [r['name'] for r in payload['recursive_family']]==['Branch','Tree']
 return {'digest':contract['sha256'],'dual':a.dual,'canonical_tag':tag}
for name,cc,san in [('gcc','gcc',False),('clang','clang',False),('san','clang',True)]:record(name,lambda n=name,c=cc,s=san:run(n,c,s))
def mutations():
 stage=O/'gcc/leaf-Families';mods=json.loads((stage/'interface.json').read_text())['modules'];text=(stage/'emitted.c').read_text();verify_record_layouts(text,mods)
 for old,new in [('idiom_list_rec_Tree f_e2internal_slot_1;','idiom_list_rec_Branch f_e2internal_slot_1;'),('idiom_list_rec_Branch f_branches;','idiom_list_rec_Tree f_branches;'),('typedef struct idiom_record_e2internal_Optional__mono__Tree idiom_record_e2internal_Optional__mono__Tree;','typedef struct BadTag idiom_record_e2internal_Optional__mono__Tree;'),('idiom_record_e2internal_Optional__mono__Tree idiom_r_wrap(','idiom_record_Tree idiom_r_wrap(')]:
  bad=text.replace(old,new,1);assert bad!=text;reject(lambda:verify_record_layouts(bad,mods))
 altered=copy.deepcopy(mods[0]);rec=next(e for e in altered['exports'] if e['name']=='Branch');rec['signature']['properties'][1]['type']={'name':'list','element':{'name':'integer','element':None}};assert nominal_abi_contract(altered)!=nominal_abi_contract(mods[0]);reject(lambda:verify_record_layouts(text,[altered]));return {'rejected_mutations':5}
record('recursive-layout-tag-and-prototype-mutations',mutations)
def lto():
 d=O/'gcc';binary=O/'lto';ok(['gcc','-std=c99','-pedantic-errors','-Wall','-Wextra','-Werror','-Wno-unused-function','-pthread','-O2','-flto','-Werror=lto-type-mismatch','-I',d/'runtime',d/'runtime/runtime.c',d/'leaf-Families/native.c',d/'application/native.c','-o',binary]);ok([binary],expected);return {'lto_type_check':True}
record('gcc-lto-cross-tu',lto)
raise SystemExit(not all(r['passed'] for r in rows))

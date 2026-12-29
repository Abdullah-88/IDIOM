#!/usr/bin/env python3
"""Own unrenamed, acyclic aggregate optional ABI; canonical and dual lowering."""
import argparse, copy, json, os, subprocess, sys
from pathlib import Path
root=Path(__file__).resolve().parents[2];sys.path.insert(0,str(root))
from idiom.e3d_separate import build,nominal_abi_contract,verify_record_layouts,sha,canonical
p=argparse.ArgumentParser();p.add_argument('compiler',type=Path);p.add_argument('output',type=Path);p.add_argument('--dual',action='store_true');a=p.parse_args();C=a.compiler.resolve();O=a.output.resolve();O.mkdir(parents=True)
F=Path(__file__).resolve().parent;rows=[];expected='42\nmanaged\n';env={**os.environ,'ASAN_OPTIONS':'detect_leaks=1:halt_on_error=1','UBSAN_OPTIONS':'halt_on_error=1','IDIOM_RUNTIME_DIR':str(root/'bootstrap/user_runtime'),'IDIOM_STDLIB_DIR':str(root/'stdlib')}
def ok(args,want=None):
    q=subprocess.run(list(map(str,args)),env=env,capture_output=True,text=True,timeout=180)
    assert q.returncode==0 and not q.stderr,(q.returncode,q.stdout,q.stderr)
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
    raise AssertionError('incompatible ABI admitted')
def execution(name,cc,san):
    d=O/name;r=build(C,F/'main.idiom',d,None,cc,san,'1' if san else '2');ok([d/'program'],expected)
    c=(d/'leaf-MaybeRecord/emitted.c').read_text();app=(d/'application/emitted.c').read_text()
    structural='idiom_record_e2internal_Optional__mono__Detail';concrete='idiom_record_e2internal_OptionalType_6_Detail'
    assert structural+' idiom_r_wrap(' in c
    assert (concrete if a.dual else structural)+' idiom_r_wrap(' in app
    contract=r['nominal_abi_contracts']['MaybeRecord'];assert contract['sha256']==sha(canonical(contract['contract']))
    wrap=next(x for x in contract['contract']['entries'] if x['name']=='wrap');assert wrap['result']['payload']=={'module':'MaybeRecord','name':'Detail','fields':[{'name':'code','type':{'type':'integer'}},{'name':'notes','type':{'type':'list of string'}}]}
    return {'digest':contract['sha256'],'cross_representation':a.dual}
for name,cc,san in [('gcc','gcc',False),('clang','clang',False),('san','clang',True)]:record(name,lambda n=name,c=cc,s=san:execution(n,c,s))
def mutations():
    d=O/'gcc/leaf-MaybeRecord';mods=json.loads((d/'interface.json').read_text())['modules'];text=(d/'emitted.c').read_text();verify_record_layouts(text,mods)
    for old,new in [('idiom_list_rec_Detail f_e2internal_slot_1;','idiom_list_int f_e2internal_slot_1;'),('idiom_record_Detail *data; size_t len; size_t cap; } idiom_list_rec_Detail;','int64_t *data; size_t len; size_t cap; } idiom_list_rec_Detail;'),('int64_t f_code;','bool f_code;'),('idiom_record_e2internal_Optional__mono__Detail idiom_r_wrap(','idiom_record_Detail idiom_r_wrap(')]:
        bad=text.replace(old,new,1);assert bad!=text;reject(lambda:verify_record_layouts(bad,mods))
    altered=copy.deepcopy(mods[0]);rec=next(e for e in altered['exports'] if e['name']=='Detail');rec['signature']['properties'][0]['type']['name']='boolean';assert nominal_abi_contract(altered)!=nominal_abi_contract(mods[0]);reject(lambda:verify_record_layouts(text,[altered]));return {'rejected_mutations':5}
record('layout-signature-and-contract-mutations',mutations)
def lto():
    d=O/'gcc';binary=O/'lto';ok(['gcc','-std=c99','-pedantic-errors','-Wall','-Wextra','-Werror','-Wno-unused-function','-pthread','-O2','-flto','-Werror=lto-type-mismatch','-I',d/'runtime',d/'runtime/runtime.c',d/'leaf-MaybeRecord/native.c',d/'application/native.c','-o',binary]);ok([binary],expected);return {'lto_type_check':True}
record('gcc-lto-cross-tu',lto)
raise SystemExit(not all(r['passed'] for r in rows))

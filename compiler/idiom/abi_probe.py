"""Independent C99 layout and mixed-C-toolchain checks for the bounded E3 prototype.
Uses actual emitted provider/consumer C, not a recursive/general ABI certification.
"""
from __future__ import annotations
import json, subprocess, tempfile
from pathlib import Path
from .__main__ import ROOT, FLAGS
from .e3d_separate import build, IDENT

def run(args):
    p=subprocess.run(list(map(str,args)),capture_output=True,text=True,timeout=90)
    if p.returncode or p.stderr:raise RuntimeError(f'{args[0]}: {p.returncode}: {p.stderr}')
    return p.stdout

def module_info(path,module):
    return next(m for m in json.loads(path.read_text())['modules'] if m['module']==module)

def probe_source(src,mod,fn):
    records=[e for e in mod['exports'] if e['category']=='blueprint']; text=src.read_text();ops=[]
    for record in records:
        ident=record['identity'];fields=[p['name'] for p in record['signature']['properties']]
        if not IDENT.fullmatch(ident) or any(not IDENT.fullmatch(f) for f in fields):raise ValueError('bad nominal identity')
        typ='idiom_record_'+ident;align='probe_align_'+ident
        text+=f'\nstruct {align} {{ char pad; {typ} value; }};\n'
        ops.extend([f'sizeof({typ})',f'offsetof(struct {align}, value)'])
        for field in fields:ops.extend([f'offsetof({typ}, f_{field})',f'sizeof((({typ}*)0)->f_{field})'])
    if not ops:raise ValueError('empty record layout')
    text+='\n#include <stddef.h>\nvoid '+fn+'(size_t *out) {\n'+''.join(f'    out[{i}] = {x};\n' for i,x in enumerate(ops))+'}\n'
    return text,len(ops)

def screen(compiler):
    rows=[]
    with tempfile.TemporaryDirectory(prefix='abi-probe-') as d:
        w=Path(d);dest=w/'separate';entry=ROOT/'tests/e5b/recordabi/main.idiom';build(compiler,entry,dest,None,'gcc',False)
        runtime=dest/'runtime';app=dest/'application';leaves=[dest/'leaf-Alpha',dest/'leaf-Beta'];flags=[*FLAGS,'-O2','-I',runtime]
        # Actual independent object units, same runtime object, different C compilers.
        for provider,consumer in [('gcc','clang'),('clang','gcc')]:
            objs=[]
            for i,path in enumerate(leaves):
                obj=w/f'{provider}-leaf-{i}.o';run([provider,*flags,'-c',path/'native.c','-o',obj]);objs.append(obj)
            obj=w/f'{consumer}-app.o';run([consumer,*flags,'-c',app/'native.c','-o',obj]);binary=w/f'{provider}-{consumer}';run([consumer,'-pthread',runtime/'module.o',*objs,obj,'-o',binary]);output=run([binary]);rows.append({'case':f'{provider} provider / {consumer} consumer execution','passed':output=='saved\nupdated\n7\ntrue\n','output':output})
            for i,module in enumerate(('Alpha','Beta')):
                leaf=leaves[i];left=module_info(leaf/'interface.json',module);right=module_info(app/'interface.json',module)
                ptxt,n=probe_source(leaf/'native.c',left,'probe_provider');ctxt,m=probe_source(app/'native.c',right,'probe_consumer');assert n==m
                p=w/'provider.c';c=w/'consumer.c';p.write_text(ptxt);c.write_text(ctxt)
                po=w/'provider.o';co=w/'consumer.o';run([provider,*flags,'-c',p,'-o',po]);run([consumer,*flags,'-Dmain=idiom_original_application_main','-c',c,'-o',co]);driver=w/'probe.c';driver.write_text(f'#include <stddef.h>\n#include <stdio.h>\nvoid probe_provider(size_t*);void probe_consumer(size_t*);int main(void){{size_t a[{n}],b[{n}];probe_provider(a);probe_consumer(b);for(size_t i=0;i<{n};i++){{printf("%zu %zu\\n",a[i],b[i]);if(a[i]!=b[i])return 1;}}return 0;}}\n');probe=w/'probe';run([consumer,'-std=c99','-pedantic-errors','-Wall','-Wextra','-Werror','-pthread',driver,runtime/'module.o',po,co,objs[1-i],'-o',probe]);output=run([probe]);pairs=[list(map(int,line.split())) for line in output.splitlines()];rows.append({'case':f'{provider}/{consumer} {module} size/alignment/field offsets and sizes','passed':len(pairs)==n and all(a==b for a,b in pairs),'pairs':pairs})
    return rows

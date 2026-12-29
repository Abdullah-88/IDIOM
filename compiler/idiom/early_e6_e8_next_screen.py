"""Differential verification of the second early E6–E8 infrastructure increment."""
from __future__ import annotations
import argparse,copy,hashlib,json,os,shutil,subprocess,tempfile,zipfile
from pathlib import Path
from .__main__ import ROOT,select,sha
from .ownership_diff import compare as ownership
from .resource_ir import validate
from .interface_invalidation import plan
from .distribution import create,gate
from .compile_benchmark import measure,compare as bench_compare
from .format_source import format_source

def main():
    p=argparse.ArgumentParser();p.add_argument('--output',required=True,type=Path);a=p.parse_args();rows=[]
    def ck(name,ok,detail=None):
        rows.append(dict(case=name,passed=bool(ok),detail=detail));print(('PASS ' if ok else 'FAIL ')+name,flush=True)
    def reject(name,fn):
        try:fn()
        except (ValueError,KeyError,TypeError,RuntimeError,OSError):ck(name,True)
        else:ck(name,False)
    def run(*cmd,**kw):return subprocess.run(list(map(str,cmd)),capture_output=True,timeout=60,**kw)
    with tempfile.TemporaryDirectory(prefix='idiom-next-') as d:
        w=Path(d)
        for cc in ('gcc','clang'):
            exe,_=select(ROOT/'build/native',cc)
            fixtures=sorted((ROOT/'tests/e6a').glob('*.idiom'))+sorted((ROOT/'tests/e6b').glob('*.idiom'))+sorted(x for x in (ROOT/'tests/e6b_recovery').glob('*.idiom') if not x.name.startswith('negative_'))+[ROOT/'tests/e6b_completion/exception_order.idiom',ROOT/'tests/e5e/separate/main.idiom',ROOT/'tests/e5e/task_modules/main.idiom',ROOT/'tests/e2_recursive_r4e/mixed.idiom',ROOT/'tests/e2_recursive_r4e/mutual.idiom',ROOT/'tests/e2_recursive_r4e/modules/main.idiom']
            for i,src in enumerate(fixtures):
                out=w/f'{cc}-{i}.json';r=run(exe,'semantic','--expressions',src,out)
                if r.returncode:ck(cc+' native report '+str(src.relative_to(ROOT)),False,r.stderr.decode());continue
                report=json.loads(out.read_text());result=ownership(report);ck(cc+' ownership '+str(src.relative_to(ROOT)),result['matched'],result)
                if src.stem=='merge_move':
                    bad=copy.deepcopy(report);state=bad['value_flows'][0]['states'][0];state['before_mask']=state['before_mask']^2;ck(cc+' legal-mask corruption detected',not ownership(bad)['matched']);bad=copy.deepcopy(report);bad['value_flows'].pop();reject(cc+' omitted binding report',lambda:ownership(bad))
            proj=w/(cc+'-dag');shutil.copytree(ROOT/'tests/e3d/dag/src',proj)
            deps={'Base':[],'Left':['Base'],'Right':['Base'],'App':['Left','Right']}
            def get():
                r=run(exe,'typed-interfaces',proj/'main.idiom');assert r.returncode==0,r.stderr
                report=json.loads(r.stdout);graph={'format':'IDIOM-DEPENDENCIES-1','modules':{m['module']:{'source_sha256':m['source_sha256'],'imports':deps[m['module']]} for m in report['modules']}}
                return report,graph
            old,g=get();ck(cc+' unchanged transitive graph',plan(old,old,g,g)['rebuild']==[])
            base=proj/'Base.idiom';base.write_text(base.read_text().replace('n plus 1','n plus 2'));new,ng=get();v=plan(old,new,g,ng);ck(cc+' diamond body-only transitive invalidation',v['rebuild']==['App','Base','Left','Right'] and v['changed']==['Base'],v)
            reject(cc+' stale graph hash',lambda:plan(old,new,g,g));bad=copy.deepcopy(ng);bad['modules']['Left']['imports']=['Unknown'];reject(cc+' unknown import',lambda:plan(old,new,g,bad))
            # Formatter verifies exact native C bytes, preserves indentation and refuses imports.
            src=w/(cc+'-format.idiom');original=(ROOT/'tests/e6b/merge_move.idiom').read_bytes();src.write_bytes(original.replace(b'\n',b'  \n'));ck(cc+' whitespace formatter',format_source(exe,src)==original);reject(cc+' imported formatter refuses',lambda:format_source(exe,proj/'main.idiom'))
            # Real receipt-bound benchmark, repeated emissions, comparison rejection.
            result=measure(ROOT/'build/native',cc,[ROOT/'tests/e6b/merge_move.idiom',ROOT/'tests/e2_recursive_r4e/mixed.idiom'],3);ck(cc+' benchmark samples and self comparison',bench_compare(result,result,1)['passed'],result)
            changed=copy.deepcopy(result);changed['rows'][0]['median_seconds']*=2;ck(cc+' benchmark regression threshold',not bench_compare(result,changed,1.5)['passed']);changed['rows'][0]['emission_sha256']='0'*64;reject(cc+' benchmark output drift',lambda:bench_compare(result,changed,1.5))
        def edge(to,kind='normal'):return {'to':to,'kind':kind}
        def block(ops,edges):return {'ops':ops,'edges':edges}
        ir={'entry':'entry','resources':['file','lock'],'blocks':{'entry':block([['acquire','file']],[edge('body')]),'body':block([['acquire','lock'],['use','file']],[edge('normal'),edge('exception','exception')]),'normal':block([['release','lock'],['release','file']],[edge('$return')]),'exception':block([['release','lock'],['release','file']],[edge('$raise','exception')])}}
        ck('resource IR normal and exceptional LIFO',validate(ir)['exit_edges']==2)
        for label,mut in [('leak exceptional',lambda x:x['blocks']['exception']['ops'].pop()),('wrong release order',lambda x:x['blocks']['normal']['ops'].reverse()),('double acquire',lambda x:x['blocks']['body']['ops'].append(['acquire','file'])),('use before acquire',lambda x:x['blocks']['entry']['ops'].insert(0,['use','file'])),('unowned release',lambda x:x['blocks']['entry']['ops'].insert(0,['release','lock'])),('inconsistent loop join',lambda x:x['blocks']['body']['edges'].append(edge('entry'))),('implicit exit',lambda x:x['blocks']['normal'].update(edges=[])),('wrong exit kind',lambda x:x['blocks']['exception']['edges'][0].update(kind='normal'))]:
            x=copy.deepcopy(ir);mut(x);reject('resource IR '+label,lambda:validate(x))
        x=copy.deepcopy(ir);x['blocks']['normal']['edges']=[edge('entry'),edge('$return')];ck('resource IR balanced loop',validate(x)['exit_edges']==2)
        # Distribution tests use the trusted local package only, not arbitrary ZIP execution.
        a1=w/'one.zip';a2=w/'two.zip';b=ROOT/'build/native';r=create(a1,b);create(a2,b);ck('deterministic distribution bytes',sha(a1)==sha(a2),r);reject('distribution refuses overwrite',lambda:create(a1,b));ck('development gate never authorizes production',gate(a1,b)['production_ready'] is False)
        tam=w/'tampered.zip'
        with zipfile.ZipFile(a1) as z,zipfile.ZipFile(tam,'w') as t:
            files={i.filename:(i,z.read(i)) for i in z.infolist()};i,data=files['README.txt'];files['README.txt']=(i,data+b'changed\n');i,_=files['SHA256SUMS'];files['SHA256SUMS']=(i,b''.join(f'{hashlib.sha256(data).hexdigest()}  {name}\n'.encode() for name,(_,data) in sorted(files.items()) if name!='SHA256SUMS'))
            for i,data in files.values():t.writestr(i,data)
        reject('self-consistent modified distribution rejected by trusted gate',lambda:gate(tam,b))
        dest=w/'prefix with spaces';dest.mkdir()
        with zipfile.ZipFile(a1) as z:
            for info in z.infolist():
                target=dest/info.filename;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(z.read(info));target.chmod((info.external_attr>>16)&0o777)
        env={k:v for k,v in os.environ.items() if k not in ('IDIOM_RUNTIME_DIR','IDIOM_STDLIB_DIR')};src=ROOT/'tests/e2_recursive_r4c/stdlib_json.idiom'
        # Use actual JSON fixture if present, otherwise verify installed recursive module directly.
        src=w/'installed.idiom';src.write_text('module Installed contains\n    import treeLeaf from StdIntTree\n    import IntTree from StdIntTree\n    routine main of type action implements\n        create x of type IntTree set to treeLeaf taking 7\n        show value from x\n');q=run(dest/'bin/idiom','run',src,env=env);ck('installed package executes recursive stdlib with no overrides',q.returncode==0 and q.stdout==b'7\n' and not q.stderr,q.stderr.decode())
    result={'checks':len(rows),'passed':sum(r['passed'] for r in rows),'rows':rows};a.output.write_text(json.dumps(result,indent=2)+'\n');print(result['passed'],result['checks']);return int(result['passed']!=result['checks'])
if __name__=='__main__':raise SystemExit(main())

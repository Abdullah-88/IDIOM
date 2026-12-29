#!/usr/bin/env python3
"""Independent custom-contract source, IR and runtime conformance. Python is test-only."""
import argparse,json,os,re,resource,subprocess
from pathlib import Path
HERE=Path(__file__).resolve().parent; ROOT=HERE.parents[1]
POS={
 'custom':'41\n41\n0\n51\ndone\n',
 'mixed_contract':'101\n202\n0\n0\nsecond\n202\nfirst\n101\ndone\n',
 'exception_contract':'202\n101\nrecovered\n',
 'return_contract':'101\n0\n202\n11\n202\n0\n101\n22\n',
 'loop_contract':'199\n200\n',
 'join_contract':'101\n0\njoined\n202\n202\n0\njoined\n101\n',
}
FLAGS=['-std=c99','-pedantic-errors','-Wall','-Wextra','-Werror','-Wno-unused-function','-pthread','-I',str(ROOT/'bootstrap/user_runtime')]
SAN=['-fsanitize=address,undefined','-fno-omit-frame-pointer','-g','-no-pie']
NEG_RUNTIME={'missing':'missing custom resource contract','duplicate':'invalid custom resource contract site','class':'invalid acquisition site','corrupt':'custom resource disposer mismatch','bad-drop':'checked issue escaped resource callback','bad-build':'checked issue escaped resource callback','wrong-site':'unexpected custom resource acquisition site'}

def run(args,expected=0,limited=False):
    def lim():resource.setrlimit(resource.RLIMIT_NOFILE,(32,32))
    p=subprocess.run(list(map(str,args)),capture_output=True,timeout=120,preexec_fn=lim if limited else None,env={**os.environ,'ASAN_OPTIONS':'detect_leaks=1:halt_on_error=1','UBSAN_OPTIONS':'halt_on_error=1'})
    assert p.returncode==expected,(args,p.returncode,p.stdout[-600:],p.stderr[-1000:])
    return p

def inspect_ir(path,report,code):
    source=path.read_text();contracts={f'e6r__{name}':{'nominal':f'e6r__{name}','payload':'integer','acquire':acq,'dispose':drop} for name,acq,drop in re.findall(r'^    resource family (\w+) payload integer acquire (\w+) dispose (\w+)$',source,re.M)}
    assert {c['nominal']:c for c in report['resource_contracts']}==contracts
    g=report['operation_cfg'];sites={};slots=0
    for edge in g['resource_cleanup_edges']:
        for slot in edge['typed_acquisitions']:
            c=contracts.get(slot['nominal_type'])
            if not c:continue
            assert slot['dispose']=='custom-dispose-if-live' and slot['payload_type']=='integer' and slot['acquire']==c['acquire'] and slot['destructor']==c['dispose'],slot
            sites[slot['site']]=(c['acquire'],c['dispose']);slots+=1
    emitted={int(site):(acq,drop) for site,acq,drop in re.findall(r'idiom_issue_custom_plan\((\d+), idiom_r_(\w+), idiom_r_(\w+)\);',code)}
    assert emitted==sites,(emitted,sites)
    for site in sites:assert re.search(r'idiom_custom_acquire_planned\([^,]+, '+str(site)+r'\)',code)
    for row in g['resource_cleanup_binding_states']:
        if row['nominal_type'] in contracts:assert row['dispose']=='custom-dispose-if-live' and row['acquisition_site'] in sites
    if path.stem=='join_contract':
        vectors={v['vector'] for v in g['resource_cleanup_vectors'] if v['issue']==''}
        assert vectors=={'24','42'},vectors
    return len(contracts),slots,len(sites)

def main():
    p=argparse.ArgumentParser();p.add_argument('compiler',type=Path);p.add_argument('out',type=Path);a=p.parse_args();a.out.mkdir(parents=True,exist_ok=False);compiler=a.compiler.resolve();rows=[];emissions={}
    def test(name,fn):
        row={'case':name,'passed':False}
        try:row.update(fn() or {});row['passed']=True
        except Exception as e:row['error']=repr(e)
        rows.append(row)
    for name,expected in POS.items():
        def positive():
            src=HERE/(name+'.idiom');out=a.out/(name+'.c');default=a.out/(name+'-default.c');report=a.out/(name+'.json')
            run([compiler,'emit','--ownership-required',src,out]);run([compiler,'emit',src,default]);assert out.read_bytes()==default.read_bytes()
            run([compiler,'semantic','--ownership-required',src,report]);emissions[name]=out.read_text();counts=inspect_ir(src,json.loads(report.read_text()),emissions[name]);normal=0;san=0
            for cc in ('gcc','clang'):
                for sanitized in (False,True):
                    exe=a.out/(f'{name}-{cc}-{sanitized}.bin');run([cc,*FLAGS,*(SAN if sanitized else []),out,'-o',exe]);got=run([exe],limited=True);assert got.stdout.decode()==expected,(got.stdout,expected);assert not got.stderr;exe.unlink();normal+=not sanitized;san+=sanitized
            return dict(descriptors=counts[0],cleanup_slots=counts[1],planned_sites=counts[2],normal_lanes=normal,sanitizer_lanes=san)
        test(name,positive)
    for name,diag in json.loads((HERE/'negative.json').read_text()).items():
        def negative():
            src=HERE/(name+'.idiom');dst=a.out/(name+'.c')
            for mode in ([],['--ownership-required']):
                got=run([compiler,'emit',*mode,src,dst],expected=2);assert ('|'+diag+'|').encode() in got.stderr,got.stderr;assert not dst.exists()
            return dict(negative_admissions=2)
        test(name,negative)
    if 'custom' in emissions:
        code=emissions['custom'];first=re.search(r'idiom_issue_custom_plan\([^;]+\);',code);assert first
        no_contract=code[:first.start()]+code[first.end():];dup=code[:first.end()]+first[0]+code[first.end():]
        for name,mutated,diag in [('missing-contract',no_contract,'missing custom resource contract'),('duplicate-contract',dup,'invalid custom resource contract site')]:
            for cc in ('gcc','clang'):
                def tamper():
                    out=a.out/(name+'-'+cc+'.c');out.write_text(mutated);exe=out.with_suffix('.bin');run([cc,*FLAGS,out,'-o',exe]);got=run([exe],expected=70,limited=True);assert diag.encode() in got.stderr,got.stderr;exe.unlink();return dict(tamper=1)
                test(name+'-'+cc,tamper)
    for cc in ('gcc','clang'):
        for sanitized in (False,True):
            def runtime():
                exe=a.out/(f'runtime-{cc}-{sanitized}.bin');run([cc,*FLAGS,*(SAN if sanitized else []),HERE/'runtime.c','-o',exe]);run([exe],limited=True);exe.unlink();return dict(runtime_cycles=200)
            test(f'runtime-{cc}-{sanitized}',runtime)
        def reject_runtime():
            exe=a.out/('reject-'+cc+'.bin');run([cc,*FLAGS,HERE/'runtime.c','-o',exe]);count=0
            for name,diag in NEG_RUNTIME.items():
                got=run([exe,name],expected=70);assert diag.encode() in got.stderr,(name,got.stderr);count+=1
            exe.unlink();return dict(runtime_rejections=count)
        test('runtime-negative-'+cc,reject_runtime)
    keys=('descriptors','cleanup_slots','planned_sites','normal_lanes','sanitizer_lanes','negative_admissions','tamper','runtime_cycles','runtime_rejections')
    result=dict(cases=len(rows),passed=sum(r['passed'] for r in rows),**{k:sum(r.get(k,0) for r in rows if r['passed']) for k in keys},rows=rows)
    (a.out/'summary.json').write_text(json.dumps(result,indent=2)+'\n');print({k:v for k,v in result.items() if k!='rows'});print('failures:',[r for r in rows if not r['passed']]);return int(result['passed']!=result['cases'])
if __name__=='__main__':raise SystemExit(main())

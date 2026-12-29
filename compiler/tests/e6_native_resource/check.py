#!/usr/bin/env python3
"""Native resource conformance; Python is test tooling only."""
import argparse, json, os, resource, subprocess, tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
HERE=Path(__file__).resolve().parent
ENV={**os.environ,'IDIOM_RUNTIME_DIR':str(ROOT/'bootstrap/user_runtime'),'IDIOM_STDLIB_DIR':str(ROOT/'stdlib'),'ASAN_OPTIONS':'detect_leaks=1:halt_on_error=1','UBSAN_OPTIONS':'halt_on_error=1'}
ENV.pop('IDIOM_TIMINGS',None)
POS={'positive':'native resources passed','loop_cleanup':'loop cleanup passed','exception_cleanup':'exception cleanup passed','read_failure':'read failure recovered','early_return':'return cleanup passed','loop_transfer':'loop transfer cleanup passed','nested_cleanup':'inner failure recovered\nouter resource preserved','transfer_cleanup':'transfer cleanup passed','break_cleanup':'break cleanup passed','exception_after_move':'exception after move passed'}
NEG={'bad_destination':'E6R-T002','copy':'E6R-T002','double_close':'E6R-OWN002','escape':'E6R-OWN001','mutable':'E6R-T002','nested_use':'E6R-SCOPE001','outside':'E6R-T002','read_after_close':'E6R-OWN002','read_after_move':'E6R-OWN002','record':'E6R-T002','wrong_operand':'E6R-T001','foreign_scope':'E6R-OWN002','optional_resource':'E6R-T002','argument_escape':'E6R-T002','wrong_open_type':'S0-T004','unbound_operation':'E6R-T002','nested_operand':'E6R-SCOPE001','shadow':'E6R-OWN001','escape_handler':'E6R-SCOPE001'}
FLAGS=['-std=c99','-pedantic-errors','-Wall','-Wextra','-Werror','-Wno-unused-function','-pthread','-O1','-I',str(ROOT/'bootstrap/user_runtime')]
SAN=['-g','-fno-omit-frame-pointer','-fsanitize=address,undefined','-fno-sanitize-recover=all','-no-pie']
def cap_fds():resource.setrlimit(resource.RLIMIT_NOFILE,(32,32))
def run(args,limit=False):return subprocess.run([str(x) for x in args],env=ENV,capture_output=True,timeout=90,preexec_fn=cap_fds if limit else None)
def ok(z):assert z.returncode==0,(z.returncode,z.stdout,z.stderr)
def validate_report(j):
    bindings={b['id']:b for b in j['bindings']}; blocks={b['id']:b for b in j['blocks']}; expressions={e['id']:e for e in j['expressions']}; sites={s['id']:s for s in j['sites']}; edges=j['operation_cfg']['edges']; ops=[e for e in expressions.values() if 'resource_operation' in e]
    assert ops, 'missing native resource metadata'
    states={}
    for e in sorted(ops,key=lambda e:e['id']):
        r=e['resource_operation']; kind=r['kind']; s=r['source_binding']; d=r['destination_binding']; scope=r['scope']; owner=r['cleanup_owner']
        assert r['nominal_type']=='FileResource' and r['cleanup_policy']=='protected-frame-lifo'
        assert blocks[owner]['kind']=='Attempt'
        assert sites[e['id']]['issue']=='FileResourceFailure'
        assert any(x['from']==e['id'] and x['issue']=='FileResourceFailure' for x in edges), (e,edges)
        if kind=='open': assert s==-1
        else:
            assert bindings[s]['type']=='FileResource' and bindings[s]['scope']==scope and states[s]=='live'
            assert expressions[e['children'][0]]['binding']==s
            if kind in ('move','close'):states[s]='consumed'
        if kind in ('open','move'):
            assert d==e['block'] and bindings[d]['scope']==scope and bindings[d]['type']=='FileResource' and d not in states
            states[d]='live'
        else: assert d==-1
    return len(ops)
def main():
    p=argparse.ArgumentParser();p.add_argument('compiler',type=Path);p.add_argument('output',type=Path);a=p.parse_args();compiler=a.compiler.resolve();rows=[]; a.output.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        w=Path(td)
        for name in sorted(POS.keys()|NEG.keys()):
            row={'case':name,'passed':False};src=HERE/(name+'.idiom');dest=w/(name+'.c');rep=w/(name+'.json')
            try:
                if name in POS:
                    expected=(POS[name]+'\n').encode();ok(run([compiler,'emit',src,dest]));ok(run([compiler,'check','--semantic-check',src]));ok(run([compiler,'semantic','--expressions',src,rep]));j=json.loads(rep.read_text()); row['resource_operations']=validate_report(j)
                    # Strict ordinary-ownership mode is deliberately not widened in this checkpoint.
                    strict=w/(name+'-strict.c');z=run([compiler,'emit','--ownership-required',src,strict]);assert z.returncode!=0 and b'E6B-ADM001' in z.stdout+z.stderr and not strict.exists(),z
                    for cc in ('gcc','clang'):
                        for san in (False,True):
                            exe=w/(name+cc+str(san));ok(run([cc,*FLAGS,*(SAN if san else []),dest,'-o',exe]));z=run([exe],limit=True);ok(z);assert z.stdout==expected and not z.stderr,z
                    row.update(native_lanes=2,sanitizer_lanes=2,strict_rejected=True)
                    # Persist exact generated C and native semantic report in the evidence directory.
                    (a.output.parent/(name+'.c')).write_bytes(dest.read_bytes());(a.output.parent/(name+'.semantic.json')).write_bytes(rep.read_bytes())
                else:
                    for mode in ([],['--ownership-required']):
                        z=run([compiler,'check',*mode,src]);assert z.returncode!=0 and NEG[name].encode() in z.stdout+z.stderr,z
                        z=run([compiler,'emit',*mode,src,dest]);assert z.returncode!=0 and not dest.exists() and NEG[name].encode() in z.stdout+z.stderr,z
                    row['diagnostic']=NEG[name]
                row['passed']=True
            except Exception as e:row['error']=repr(e)
            rows.append(row)
    result={'cases':len(rows),'passed':sum(r['passed'] for r in rows),'native_lanes':sum(r.get('native_lanes',0) for r in rows),'sanitizer_lanes':sum(r.get('sanitizer_lanes',0) for r in rows),'resource_operations':sum(r.get('resource_operations',0) for r in rows),'strict_rejections':sum(r.get('strict_rejected',False) for r in rows),'rows':rows};a.output.write_text(json.dumps(result,indent=2)+'\n');print({k:v for k,v in result.items() if k!='rows'});print('failures:',[r for r in rows if not r['passed']]);return int(result['passed']!=len(rows))
if __name__=='__main__':raise SystemExit(main())

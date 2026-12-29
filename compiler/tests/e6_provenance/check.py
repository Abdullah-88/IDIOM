#!/usr/bin/env python3
"""Independent replay against native provenance; no production Python dependency."""
import argparse, collections, json, subprocess, os, resource
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]; HERE=Path(__file__).resolve().parent

def run(argv, expect=0, limit=False):
    def limits(): resource.setrlimit(resource.RLIMIT_NOFILE,(32,32))
    p=subprocess.run([str(x) for x in argv],capture_output=True,timeout=90,preexec_fn=limits if limit else None)
    assert p.returncode==expect, (argv,p.returncode,p.stdout.decode(errors='replace'),p.stderr.decode(errors='replace'))
    return p.stdout

def replay(j):
    g=j['operation_cfg']; bd={b['id']:b for b in j['bindings']}; by_binding={}; by_site={}
    for e in sorted(j['expressions'],key=lambda x:x['id']):
        r=e.get('resource_operation')
        if not r: continue
        s,d,kind,scope,nom=(r[k] for k in ('source_binding','destination_binding','kind','scope','nominal_type'))
        if s>=0: assert s in by_binding and by_binding[s]['nominal_type']==nom and by_binding[s]['scope']==scope
        if d>=0:
            assert d not in by_binding and bd[d]['type']==nom
            site=e['id'] if kind=='open' else by_binding[s]['acquisition_site']
            by_binding[d]=dict(binding=d,acquisition_site=site,scope=scope,nominal_type=nom)
            if kind=='open': by_site[site]=(scope,nom)
    actual=g['resource_binding_provenance']; assert len(actual)==len(by_binding)
    assert {x['binding']:x for x in actual}==by_binding,(actual,by_binding)
    edge_masks=collections.Counter(); ownership=collections.defaultdict(list)
    for e in g['resource_cleanup_binding_states']:
        b=by_binding[e['binding']]; assert e['acquisition_site']==b['acquisition_site'] and e['nominal_type']==b['nominal_type'] and e['scope']==b['scope']
        assert e['dispose']==('buffer-free-if-live' if e['nominal_type']=='BufferResource' else 'file-close-if-live')
        edge_masks[e['disposal']]+=1
        key=tuple(e[k] for k in ('scope','from','to','kind','issue','acquisition_site')); ownership[key].append(e)
    obligations={(e['scope'],e['from'],e['to'],e['kind'],e['issue'],x['site']):x for e in g['resource_cleanup_edges'] for x in e['typed_acquisitions']}
    for key,states in ownership.items():
        assert key in obligations,key
        assert all(x['nominal_type']==obligations[key]['nominal_type'] and x['dispose']==obligations[key]['dispose'] for x in states)
        assert sum(x['exit_mask']==2 for x in states)<=1,key
    return dict(bindings=len(actual),exit_states=sum(edge_masks.values()),disposal_counts=dict(edge_masks),site_edge_groups=len(ownership))

def main():
    p=argparse.ArgumentParser();p.add_argument('compiler',type=Path);p.add_argument('parent',type=Path);p.add_argument('out',type=Path);a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
    os.environ['IDIOM_RUNTIME_DIR']=str(ROOT/'bootstrap/user_runtime');os.environ['IDIOM_STDLIB_DIR']=str(ROOT/'stdlib');os.environ['ASAN_OPTIONS']='detect_leaks=1:halt_on_error=1';os.environ['UBSAN_OPTIONS']='halt_on_error=1'
    positives={'chain':'0\n0\n0\nchain passed\n','conditional':'0\nscope exit\n0\nscope exit\nconditional passed\n','failure':'failure passed\n','limit_64':'0\n'}
    fixtures=[HERE/(n+'.idiom') for n in positives]
    for directory,names in [('e6_buffer',['mixed','failure','stress','branch','modules/main']),('e6_family',['families','mixed','branch','stress']),('e6_composable',['modules/qualified','modules/reordered','modules/internal'])]: fixtures.extend(ROOT/'tests'/directory/(x+'.idiom') for x in names)
    rows=[]
    for f in fixtures:
        name=str(f.relative_to(ROOT/'tests')).replace('/','_').removesuffix('.idiom');row=dict(case=name,passed=False)
        try:
            rep=a.out/(name+'.json');oldrep=a.out/(name+'.parent.json');c=a.out/(name+'.c');oldc=a.out/(name+'.parent.c')
            run([a.compiler.resolve(),'semantic','--ownership-required',f,rep]);run([a.parent.resolve(),'semantic','--ownership-required',f,oldrep])
            report=json.loads(rep.read_text());row.update(replay(report));
            if f==HERE/'conditional.idiom': assert row['disposal_counts'].get('conditional',0)>0
            old=json.loads(oldrep.read_text())['operation_cfg']['resource_cleanup_binding_states'];new=report['operation_cfg']['resource_cleanup_binding_states'];assert [{k:v for k,v in e.items() if k not in ('acquisition_site','dispose')} for e in new]==old
            run([a.compiler.resolve(),'emit','--ownership-required',f,c]);run([a.parent.resolve(),'emit','--ownership-required',f,oldc]);assert c.read_bytes()==oldc.read_bytes();row['c99_parity']=True
            if f.parent==HERE:
                for cc in ['gcc','clang']:
                    for san in [False,True]:
                        exe=a.out/(name+'-'+cc+'-'+str(san));flags=['-fsanitize=address,undefined','-fno-omit-frame-pointer','-fno-pie','-no-pie'] if san else []
                        run([cc,'-std=c99','-pedantic-errors','-pthread','-O0','-I',ROOT/'bootstrap/user_runtime',*flags,c,'-o',exe]);assert run([exe],limit=True)==positives[f.stem].encode();exe.unlink();row['native_lanes']=row.get('native_lanes',0)+1
            row['passed']=True
        except Exception as e:row['error']=repr(e)
        rows.append(row)
    row=dict(case='limit_65',passed=False)
    try:
        for flags in ([],['--ownership-required']):
            dest=a.out/('limit_65-'+str(len(flags))+'.c')
            result=subprocess.run([str(a.compiler.resolve()),'emit',*flags,str(HERE/'limit_65.idiom'),str(dest)],capture_output=True,timeout=90)
            assert result.returncode!=0 and not dest.exists() and b'E6B-ADM002' in result.stderr+result.stdout,result
        row['passed']=True
    except Exception as e:row['error']=repr(e)
    rows.append(row)
    summary=dict(cases=len(rows),passed=sum(r['passed'] for r in rows),rows=rows,**{k:sum(r.get(k,0) for r in rows) for k in ('bindings','exit_states','site_edge_groups','native_lanes')});(a.out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n');print(json.dumps(summary,indent=2));return int(summary['passed']!=summary['cases'])
if __name__=='__main__':raise SystemExit(main())

#!/usr/bin/env python3
"""Replay typed acquisition contracts against independent operation metadata and emitted C."""
import argparse, collections, importlib.util, json, re, tempfile
from pathlib import Path
HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('lexical',HERE.parent/'e6_lexical'/'check.py')
lex=importlib.util.module_from_spec(spec);spec.loader.exec_module(lex)
old=lex.old
PLAN=re.compile(r'idiom_issue_resource_plan\((?:\(const uint64_t\[\]\)\{([\d, ]+)\}|NULL), (\d+)\);')
OPEN=re.compile(r'idiom_file_open_planned\([^;\n]*, (\d+)\)')
def replay(report, c):
    g=report['operation_cfg']; bindings={b['id']:b for b in report['bindings']}
    expected=collections.defaultdict(list)
    for e in report['expressions']:
        r=e.get('resource_operation')
        if r and r['kind']=='open':
            b=bindings[r['destination_binding']];assert b['type']=='FileResource' and b['scope']==r['scope']
            expected[r['cleanup_owner']].append(dict(site=e['id'],binding=b['id'],nominal_type='FileResource',dispose='file-close-if-live'))
    plans={};slots=0
    for e in g['resource_cleanup_edges']:
        owner=e['cleanup_owner']; want=sorted(expected[owner],key=lambda x:x['site'],reverse=True)
        assert e['typed_acquisitions']==want,(e,want)
        slots+=len(want);plans[owner]=tuple(x['site'] for x in want)
    assert set(expected)<=set(plans)
    actual=[]
    for m in PLAN.finditer(c):
        ids=tuple(int(x) for x in m[1].split(',')) if m[1] else ()
        assert int(m[2])==len(ids);actual.append(ids)
    assert collections.Counter(actual)==collections.Counter(plans.values()),(actual,plans)
    assert collections.Counter(map(int,OPEN.findall(c)))==collections.Counter(x for ids in plans.values() for x in ids)
    return dict(scopes=len(plans),edge_slots=slots,acquisition_sites=sum(map(len,plans.values())),edges=len(g['resource_cleanup_edges']))
def main():
    p=argparse.ArgumentParser();p.add_argument('compiler',type=Path);p.add_argument('out',type=Path);p.add_argument('--reports',nargs='*',type=Path,default=[]);a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True);c=a.compiler.resolve();rows=[]
    for directory in a.reports:
        for rep in sorted(directory.glob('*.semantic.json')):
            code=rep.with_name(rep.name.replace('.semantic.json','.c'))
            row=dict(case=str(rep),passed=False)
            try:row.update(replay(json.loads(rep.read_text()),code.read_text()),passed=True)
            except Exception as e:row['error']=repr(e)
            rows.append(row)
    for name,expected in [('ordered','0\n0\n0\nordered contract passed\n'),('prefix','0\nprefix contract passed\n')]:
        row=dict(case=name,passed=False);src=HERE/(name+'.idiom');code=a.out/(name+'.c');rep=a.out/(name+'.semantic.json')
        try:
            old.ok(old.run([c,'emit','--ownership-required',src,code]));old.ok(old.run([c,'semantic','--ownership-required',src,rep]));row.update(replay(json.loads(rep.read_text()),code.read_text()))
            for cc in ('gcc','clang'):
                for san in (False,True):
                    exe=a.out/(name+'-'+cc+'-'+str(san));old.ok(old.run([cc,*old.FLAGS,*(old.SAN if san else []),code,'-o',exe]));z=old.run([exe],limit=True);old.ok(z);assert z.stdout==expected.encode() and not z.stderr,z;exe.unlink()
            row.update(passed=True,native_lanes=2,sanitizer_lanes=2)
        except Exception as e:row['error']=repr(e)
        rows.append(row)
    # Mutate actual compiler-produced C, not just a manually constructed runtime fixture.
    code=a.out/'ordered.c'
    if code.exists():
        original=code.read_text();m=PLAN.search(original)
        if m and m[1]:
            ids=[int(x) for x in m[1].split(',')];assert len(ids)==3
            variants={'wrong-order':(original[:m.start()]+f'idiom_issue_resource_plan((const uint64_t[]){{{", ".join(map(str,reversed(ids)))}}}, 3);'+original[m.end():],b'unexpected resource acquisition site'), 'missing-plan':(original[:m.start()]+original[m.end():],b'missing resource cleanup plan'), 'duplicate-site':(original[:m.start()]+f'idiom_issue_resource_plan((const uint64_t[]){{{ids[0]}, {ids[0]}, {ids[2]}}}, 3);'+original[m.end():],b'duplicate acquisition site')}
            for name,(text,err) in variants.items():
                for cc in ('gcc','clang'):
                    row=dict(case=name+'-'+cc,passed=False)
                    try:
                        dest=a.out/(name+'.c');dest.write_text(text);exe=a.out/(name+'-'+cc);old.ok(old.run([cc,*old.FLAGS,dest,'-o',exe]));z=old.run([exe]);assert z.returncode==70 and err in z.stderr,z;exe.unlink();row.update(passed=True,diagnostic=z.stderr.decode().strip())
                    except Exception as e:row['error']=repr(e)
                    rows.append(row)
    for cc in ('gcc','clang'):
        for san in (False,True):
            row=dict(case='runtime-'+cc+'-'+str(san),passed=False)
            try:
                exe=a.out/('runtime-'+cc+'-'+str(san));old.ok(old.run([cc,*old.FLAGS,*(old.SAN if san else []),HERE/'runtime.c','-o',exe]));z=old.run([exe],limit=True);old.ok(z);assert len(z.stdout.splitlines())==4 and not z.stderr;row.update(passed=True,groups=4);exe.unlink()
            except Exception as e:row['error']=repr(e)
            rows.append(row)
        exe=a.out/('runtime-negative-'+cc);old.ok(old.run([cc,*old.FLAGS,HERE/'runtime.c','-o',exe]));
        for mode,err in [('missing','missing resource cleanup plan'),('duplicate','duplicate acquisition site'),('order','unexpected resource acquisition site'),('unplanned','unplanned file resource'),('repeat','unexpected resource acquisition site'),('corrupt','resource cleanup order mismatch')]:
            row=dict(case='runtime-'+cc+'-'+mode,passed=False)
            try:z=old.run([exe,mode]);assert z.returncode==70 and err.encode() in z.stderr,z;row.update(passed=True,diagnostic=z.stderr.decode().strip())
            except Exception as e:row['error']=repr(e)
            rows.append(row)
        exe.unlink()
    summary=dict(cases=len(rows),passed=sum(r['passed'] for r in rows),**{k:sum(r.get(k,0) for r in rows) for k in ('scopes','edge_slots','acquisition_sites','edges','native_lanes','sanitizer_lanes','groups')},rows=rows);(a.out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n');print({k:v for k,v in summary.items() if k!='rows'});print('failures:',[r for r in rows if not r['passed']]);return int(summary['passed']!=summary['cases'])
if __name__=='__main__':raise SystemExit(main())

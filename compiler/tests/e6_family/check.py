#!/usr/bin/env python3
"""Nominal file-backed resource qualification, no Python production dependency."""
import argparse, collections, importlib.util, json, re
from pathlib import Path
HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('contract',HERE.parent/'e6_contract'/'check.py');contract=importlib.util.module_from_spec(spec);spec.loader.exec_module(contract)
old=contract.old
POS={'families':'0\n-1\n0\nfamilies passed\n','stress':'family cleanup passed\n','mixed':'0\n-1\nmixed families passed\n','branch':'0\n-1\n0\n-1\nbranch families passed\n'}
def replay(report,code):
    bindings={b['id']:b for b in report['bindings']}; expected=collections.defaultdict(list)
    count=0;types=set()
    for e in report['expressions']:
        r=e.get('resource_operation')
        if not r:continue
        nominal=r['nominal_type'];types.add(nominal)
        assert nominal=='FileResource' or nominal.startswith('e6r__'),r
        if r['source_binding']>=0: assert bindings[r['source_binding']]['type']==nominal,r
        if r['destination_binding']>=0: assert bindings[r['destination_binding']]['type']==nominal,r
        if r['kind']=='open':expected[r['cleanup_owner']].append(dict(site=e['id'],binding=r['destination_binding'],nominal_type=nominal,dispose='file-close-if-live'))
        count+=1
    assert len(types)==2,types
    plans={};slots=0
    for e in report['operation_cfg']['resource_cleanup_edges']:
        owner=e['cleanup_owner'];want=sorted(expected[owner],key=lambda x:x['site'],reverse=True)
        assert e['typed_acquisitions']==want,(e,want)
        slots+=len(want);plans[owner]=tuple(x['site'] for x in want)
    assert set(expected)<=set(plans)
    actual=[]
    for m in contract.PLAN.finditer(code):
        ids=tuple(int(x) for x in m[1].split(',')) if m[1] else ()
        assert len(ids)==int(m[2]);actual.append(ids)
    assert collections.Counter(actual)==collections.Counter(plans.values()),(actual,plans)
    assert collections.Counter(map(int,contract.OPEN.findall(code)))==collections.Counter(x for ids in plans.values() for x in ids)
    return dict(operations=count,cleanup_slots=slots)
def main():
    ap=argparse.ArgumentParser();ap.add_argument('compiler',type=Path);ap.add_argument('out',type=Path);a=ap.parse_args();a.out.mkdir(parents=True,exist_ok=True);c=a.compiler.resolve();rows=[]
    for f in sorted(HERE.glob('*.idiom')):
        row={'case':f.stem,'passed':False};code=a.out/(f.stem+'.c');plain=a.out/(f.stem+'.default.c');rep=a.out/(f.stem+'.json')
        try:
            z=old.run([c,'emit','--ownership-required',f,code]);p=old.run([c,'emit',f,plain]);row['strict_rc']=z.returncode;row['default_rc']=p.returncode
            if f.stem in POS:
                old.ok(z);old.ok(p);assert code.read_bytes()==plain.read_bytes()
                old.ok(old.run([c,'semantic','--ownership-required',f,rep]));row.update(replay(json.loads(rep.read_text()),code.read_text()))
                normal=san_count=0
                for cc in ('gcc','clang'):
                    for san in (False,True):
                        exe=a.out/(f.stem+'-'+cc+'-'+str(san));old.ok(old.run([cc,*old.FLAGS,*(old.SAN if san else []),code,'-o',exe]));r=old.run([exe],limit=True);old.ok(r);assert r.stdout==POS[f.stem].encode() and not r.stderr,r;exe.unlink()
                        if san:san_count+=1
                        else:normal+=1
                row.update(native_lanes=normal,sanitizer_lanes=san_count)
            else:
                assert z.returncode!=0 and p.returncode!=0 and not code.exists() and not plain.exists(),(z,p)
                row.update(diagnostic=z.stderr.decode(errors='replace').strip() or z.stdout.decode(errors='replace').strip())
            row['passed']=True
        except Exception as e:row['error']=repr(e)
        rows.append(row)
    summary=dict(cases=len(rows),passed=sum(r['passed'] for r in rows),**{k:sum(r.get(k,0) for r in rows) for k in ('operations','cleanup_slots','native_lanes','sanitizer_lanes')},rows=rows);(a.out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n');print(json.dumps(summary,indent=2));return int(summary['passed']!=summary['cases'])
if __name__=='__main__':raise SystemExit(main())

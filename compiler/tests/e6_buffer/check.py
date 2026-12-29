#!/usr/bin/env python3
"""Mixed physical resources: native compilation, contract replay and tamper tests.
Python is independent qualification tooling only; no compiler preprocessing."""
import argparse, collections, importlib.util, json, re
from pathlib import Path
HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('old',HERE.parent/'e6_native_resource'/'check.py');old=importlib.util.module_from_spec(spec);spec.loader.exec_module(old)
PLAN=re.compile(r'idiom_issue_resource_plan\((?:\(const uint64_t\[\]\)\{([^{}]*)\}|NULL), (\d+)\);')
KEY=re.compile(r'(UINT64_C\(9223372036854775808\) \| )?(\d+)')
OPEN=re.compile(r'idiom_(file_open|buffer_allocate)_planned\([^;\n]*, (\d+)\)')
POS={'mixed':'0\n0\n-1\n0\nmixed resources passed\n','failure':'buffer failure recovered\n','stress':'0\n'*200+'stress passed\n','branch':'0\n0\nbranch buffer passed\n'}
NEG={'bad_branch':'E6R-OWN002','bad_copy':'E6R-T002','bad_cross_acquisition':'S0-T004','bad_cross_move':'S0-T004','bad_cross_scope':'E6R-OWN002','bad_double_close':'E6R-OWN002','bad_file_to_buffer':'S0-T004','bad_size_type':'S0-T004','bad_unscoped':'E6R-T002','bad_use_after_move':'E6R-OWN002'}

def replay(report,code):
    """Independent provenance over immutable direct acquisitions/moves only.
    Not a general path-correlated native cleanup scheduler."""
    bindings={b['id']:b for b in report['bindings']};expected=collections.defaultdict(list);provenance={};types=set();n=0
    for e in sorted(report['expressions'],key=lambda e:e['id']):
        r=e.get('resource_operation');
        if not r:continue
        kind=r['kind'];nom=r['nominal_type'];src=r['source_binding'];dst=r['destination_binding'];types.add(nom)
        if src>=0: assert bindings[src]['type']==nom and src in provenance,(r,provenance)
        if dst>=0: assert bindings[dst]['type']==nom and dst not in provenance,r
        if kind=='open':
            assert src==-1
            provenance[dst]=e['id']; expected[r['cleanup_owner']].append(dict(site=e['id'],binding=dst,nominal_type=nom,dispose='buffer-free-if-live' if nom=='BufferResource' else 'file-close-if-live'))
        elif kind=='move':provenance[dst]=provenance[src]
        n+=1
    assert 'BufferResource' in types
    plans={};slots=0
    for e in report['operation_cfg']['resource_cleanup_edges']:
        owner=e['cleanup_owner'];want=sorted(expected[owner],key=lambda x:x['site'],reverse=True)
        assert e['typed_acquisitions']==want,(e,want)
        slots+=len(want);plans[owner]=tuple((x['site'],x['nominal_type']=='BufferResource') for x in want)
    assert set(expected)<=set(plans)
    actual=[]
    for m in PLAN.finditer(code):
        vals=[]
        if m[1]:
            for x in m[1].split(','):
                k=KEY.fullmatch(x.strip());assert k,x;vals.append((int(k[2]),bool(k[1])))
        assert len(vals)==int(m[2]);actual.append(tuple(vals))
    assert collections.Counter(actual)==collections.Counter(plans.values()),(actual,plans)
    assert collections.Counter((int(s),k=='buffer_allocate') for k,s in OPEN.findall(code))==collections.Counter(x for ids in plans.values() for x in ids)
    states=report['operation_cfg']['resource_cleanup_binding_states'];count=0
    for st in states:
        b=st['binding'];assert b in provenance and bindings[b]['type']==st['nominal_type'];count+=1
    return dict(operations=n,cleanup_slots=slots,provenance_bindings=len(provenance),provenance_exit_states=count,provenance={str(k):v for k,v in provenance.items()})

def compile_run(code,exe,cc,san=False):
    old.ok(old.run([cc,*old.FLAGS,*(old.SAN if san else []),code,'-o',exe]));return old.run([exe],limit=True)

def main():
    ap=argparse.ArgumentParser();ap.add_argument('compiler',type=Path);ap.add_argument('out',type=Path);a=ap.parse_args();a.out.mkdir(parents=True,exist_ok=True);c=a.compiler.resolve();rows=[]
    for f in sorted(HERE.glob('*.idiom'))+[HERE/'modules/main.idiom']:
        name='module' if f.parent.name=='modules' else f.stem;row=dict(case=name,passed=False);code=a.out/(name+'.c');plain=a.out/(name+'.default.c');rep=a.out/(name+'.json')
        try:
            z=old.run([c,'emit','--ownership-required',f,code]);p=old.run([c,'emit',f,plain]);row.update(strict_rc=z.returncode,default_rc=p.returncode)
            if name in POS or name=='module':
                old.ok(z);old.ok(p);assert code.read_bytes()==plain.read_bytes()
                old.ok(old.run([c,'semantic','--ownership-required',f,rep]));row.update(replay(json.loads(rep.read_text()),code.read_text()))
                for cc in ('gcc','clang'):
                    for san in (False,True):
                        exe=a.out/(name+'-'+cc+'-'+str(san));r=compile_run(code,exe,cc,san);old.ok(r);assert r.stdout==(POS.get(name,'0\n-1\n')).encode() and not r.stderr,r;exe.unlink()
                row.update(native_lanes=2,sanitizer_lanes=2)
            else:
                assert z.returncode and p.returncode and not code.exists() and not plain.exists(),(z,p)
                row['diagnostic']=(z.stdout+z.stderr).decode(errors='replace').strip();assert NEG[name] in row['diagnostic'] and NEG[name].encode() in p.stdout+p.stderr,row
            row['passed']=True
        except Exception as e:row['error']=repr(e)
        rows.append(row)
    # Tamper the actual compiler-generated mixed plan, retaining the site ID.
    mixed=a.out/'mixed.c'
    if mixed.exists():
        text=mixed.read_text();m=PLAN.search(text);assert m and m[1]
        variants={'wrong-kind':m[0].replace('UINT64_C(9223372036854775808) | ','',1),'missing': '', 'wrong-order':m[0].replace(m[1],', '.join(reversed(m[1].split(', '))))}
        for name,plan in variants.items():
            for cc in ('gcc','clang'):
                row=dict(case='tamper-'+name+'-'+cc,passed=False)
                try:
                    code=a.out/(row['case']+'.c');code.write_text(text[:m.start()]+plan+text[m.end():]);exe=a.out/(row['case']+'.bin');z=compile_run(code,exe,cc);assert z.returncode==70 and b'IDIOM-RUNTIME-ERROR' in z.stderr,z;row.update(passed=True,diagnostic=z.stderr.decode().strip());exe.unlink()
                except Exception as e:row['error']=repr(e)
                rows.append(row)
    summary=dict(cases=len(rows),passed=sum(r['passed'] for r in rows),**{k:sum(r.get(k,0) for r in rows) for k in ('operations','cleanup_slots','provenance_bindings','provenance_exit_states','native_lanes','sanitizer_lanes')},rows=rows);(a.out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n');print(json.dumps(summary,indent=2));return int(summary['passed']!=summary['cases'])
if __name__=='__main__':raise SystemExit(main())

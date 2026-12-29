#!/usr/bin/env python3
"""Native managed-resource contracts: strict/default source admission, IR, GC and negative tests."""
import argparse,json,os,re,subprocess,tempfile
from pathlib import Path
HERE=Path(__file__).resolve().parent; ROOT=HERE.parents[1]
parser=argparse.ArgumentParser();parser.add_argument('compiler',type=Path);parser.add_argument('output',type=Path);a=parser.parse_args();a.output.mkdir(parents=True,exist_ok=False);compiler=a.compiler.resolve();rows=[]
ENV={**os.environ,'IDIOM_RUNTIME_DIR':str(ROOT/'bootstrap/user_runtime'),'IDIOM_STDLIB_DIR':str(ROOT/'stdlib'),'ASAN_OPTIONS':'detect_leaks=1:halt_on_error=1','UBSAN_OPTIONS':'halt_on_error=1'}
FLAGS=['-std=c99','-pedantic-errors','-Wall','-Wextra','-Werror','-Wno-unused-function','-pthread','-I',str(ROOT/'bootstrap/user_runtime')]
def run(cmd,rc=0):
    p=subprocess.run(list(map(str,cmd)),capture_output=True,timeout=150,env=ENV);assert p.returncode==rc,(cmd,p.returncode,p.stdout[-600:],p.stderr[-800:]);return p

def check(name,fn):
    row={'case':name,'passed':False}
    try:row.update(fn() or {});row['passed']=True
    except Exception as e:row['error']=repr(e)
    rows.append(row)
    print(name, 'PASS' if row['passed'] else row['error'],flush=True)

def positive(name,src,expected,boxed=True):
    c=a.output/(name+'.c');d=a.output/(name+'-default.c');j=a.output/(name+'.json')
    run([compiler,'emit','--ownership-required',src,c]);run([compiler,'emit',src,d]);assert c.read_bytes()==d.read_bytes()
    run([compiler,'semantic','--ownership-required',src,j]);ir=json.loads(j.read_text());text=c.read_text();contracts=ir['resource_contracts'];assert contracts
    if boxed:
        assert 'idiom_issue_custom_box_plan(' in text and 'idiom_custom_box_acquire_planned(' in text
        assert all(x['payload']!='integer' for x in contracts),contracts
        slots=[slot for edge in ir['operation_cfg']['resource_cleanup_edges'] for slot in edge['typed_acquisitions'] if slot['nominal_type'].startswith('e6r__')]
        assert slots and all(s['payload_type'] in {x['payload'] for x in contracts} for s in slots)
        if name=='modules':assert len({x['nominal'] for x in contracts})==len({x['payload'] for x in contracts})==len({x['acquire'] for x in contracts})==2
    forced=a.output/(name+'-forced.c');forced.write_text(text.replace('idiom_gc_maybe_collect();','if (!idiom_context_current()->in_resource_callback) idiom_gc_collect();'))
    count=0
    for cc in ('gcc','clang'):
        for mode in ('normal','sanitizer','forced'):
            exe=a.output/(name+'-'+cc+'-'+mode);san=['-fsanitize=address,undefined','-fno-omit-frame-pointer','-g','-no-pie'] if mode!='normal' else ['-O2'];run([cc,*FLAGS,*san,forced if mode=='forced' else c,'-o',exe]);p=run([exe]);assert p.stdout.decode()==expected,(p.stdout,expected);assert not p.stderr;exe.unlink();count+=1
    return {'source_execution_lanes':count,'contract_count':len(contracts)}
for name,expected in [('record','41\n41\n41\n0\nsnapshot\ndone\n'),('exception','34\n34\n12\n12\nrecovered\n'),('modules','17\n23\nbeta\nalpha\n')]:
    check(name,lambda name=name,expected=expected:positive(name,HERE/(name+'.idiom'),expected))
check('scalar-module',lambda:positive('scalar-module',ROOT/'tests/e6_custom/module_probe.idiom','7\n7\n',False))
check('transfer',lambda:positive('transfer',HERE/'transfer.idiom','construct\nconstruct\n41\ndispose\n41\n41\nchild done\n55\ndispose\n55\n55\ndone\n'))
check('transfer-exception',lambda:positive('transfer-exception',HERE/'transfer_exception.idiom','construct\nconstruct\n41\ndispose\n41\n41\ndispose\n55\n55\nrecovered\ndone\n'))
check('transfer-multihop',lambda:positive('transfer-multihop',HERE/'transfer_multihop.idiom','construct\n8\ndispose\n8\ngrandchild done\nchild done\ndone\n',False))
def transfer_ir():
    ir=json.loads((a.output/'transfer.json').read_text());g=ir['operation_cfg'];slots={s['site']:s for e in g['resource_cleanup_edges'] for s in e['typed_acquisitions']};transfers=[s for s in slots.values() if 'transfer_from' in s];assert len(transfers)==1,transfers
    child=transfers[0];parent=slots[child['transfer_from']];assert parent['nominal_type']==child['nominal_type']
    origin=child['site'];edges=[e for e in g['resource_cleanup_edges'] if e['from']==origin and e['issue']=='FileResourceFailure'];vectors=[e for e in g['resource_cleanup_vectors'] if e['from']==origin and e['issue']=='FileResourceFailure'];assert edges and vectors
    for e in edges:
        ordered=[s['site'] for s in e['typed_acquisitions']];rows=[v['vector'] for v in vectors if v['scope']==e['scope'] and v['to']==e['to']];assert rows
        if child['site'] in ordered:assert all(v[ordered.index(child['site'])]=='1' for v in rows),rows
        if parent['site'] in ordered:assert all(v[ordered.index(parent['site'])]=='2' for v in rows),rows
    text=(a.output/'transfer.c').read_text();assert f"idiom_issue_custom_transfer_plan({origin}, {parent['site']})" in text;assert re.search(r'idiom_custom_transfer_planned_exact\([^,]+, '+str(parent['site'])+', '+str(origin)+r'\)',text)
    return {'transfer_sites':len(transfers),'rollback_exit_vectors':len(vectors)}
check('transfer-ir-rollback',transfer_ir)
for fail in (1,2):
    def fault(fail=fail):
        expected='construct\nconstruct\ndispose\n55\n55\ndispose\n41\n41\nrecovered\ndone\n'
        for cc in ('gcc','clang'):
            exe=a.output/f'transfer-fail-{fail}-{cc}';run([cc,*FLAGS,'-fsanitize=address,undefined','-fno-omit-frame-pointer','-g','-no-pie','-include',HERE/'fault.h',f'-DFAIL_AT={fail}',a.output/'transfer.c','-o',exe]);p=run([exe]);assert p.stdout.decode()==expected,(p.stdout,expected);assert not p.stderr;exe.unlink()
        return {'allocation_fault_lanes':2}
    check(f'transfer-allocation-{fail}',fault)

base=(HERE/'record.idiom').read_text()
for name,text,diagnostic in [
 ('unknown-payload',base.replace('payload Detail acquire','payload Missing acquire'),'E6R-C001'),
 ('wrong-constructor',base.replace('giving back Detail implements','giving back integer implements').replace('give back build Detail providing\n            code as input_number\n            words as list of string containing rendered','give back input_number'),'E6R-C001'),
 ('wrong-disposer',base.replace('taking payload_record of type Detail','taking payload_record of type integer'),'E6R-C001'),
 ('checked-callback',base.replace('create rendered of type string set to text of integer input_number','create rendered of type string set to read checked file at "/dev/zero"'),'E6R-C002'),
 ('copy-resource',base.replace('read resource move at owner_first','owner_first'),'E6R-T002'),
 ('use-after-move',base.replace('read resource payload at owner_second','read resource payload at owner_first'),'E6R-OWN002'),
 ('wrong-payload-type',base.replace('create mutable snapshot of type Detail','create mutable snapshot of type integer'),None),
 ('resource-routine-interface',base.replace('taking payload_record of type Detail','taking payload_record of type resource Tracked'),None),
]:
    def neg(name=name,text=text,diagnostic=diagnostic):
        src=a.output/(name+'.idiom');src.write_text(text);out=a.output/(name+'.c')
        for mode in ([],['--ownership-required']):
            p=run([compiler,'emit',*mode,src,out],2);assert not out.exists();assert not diagnostic or ('|'+diagnostic+'|').encode() in p.stderr,p.stderr
        return {'negative_admission_lanes':2}
    check(name,neg)
transfer=(HERE/'transfer.idiom').read_text()
for name,text in [
 ('transfer-after-move',transfer.replace('read resource transfer at owner_moved','read resource transfer at owner_parent')),
 ('same-scope-transfer',transfer.replace('read resource move at owner_parent','read resource transfer at owner_parent')),
 ('cross-scope-move',transfer.replace('read resource transfer at owner_moved','read resource move at owner_moved')),
 ('use-after-transfer',transfer.replace('read resource payload at owner_other','read resource payload at owner_moved')),
 ('skipped-parent',transfer.replace('                resources\n                    create owner_child','                resources\n                    resources\n                        create owner_child').replace('                    create owner_local','                        create owner_local').replace('                    create snapshot','                        create snapshot').replace('                    show code from snapshot','                        show code from snapshot')),
 ('cross-family-transfer',transfer.replace('    routine makeDetail','    resource family Another payload Detail acquire makeDetail dispose dropDetail\n    routine makeDetail').replace('create owner_child of type resource Tracked','create owner_child of type resource Another')),
]:
    def neg_transfer(name=name,text=text):
        src=a.output/(name+'.idiom');src.write_text(text);dst=a.output/(name+'.c')
        for mode in ([],['--ownership-required']):
            p=run([compiler,'emit',*mode,src,dst],2);assert b'E6R-OWN002' in p.stderr or b'S0-T004' in p.stderr,p.stderr;assert not dst.exists()
        return {'negative_admission_lanes':2}
    check(name,neg_transfer)
for name,regex,replacement in [
 ('missing-transfer-plan',r'idiom_issue_custom_transfer_plan\([^;]+\);',''),
 ('wrong-transfer-source',r'(idiom_custom_transfer_planned_exact\([^,]+, )\d+(, \d+\))',r'\g<1>999999\2'),
 ('acquire-in-transfer-slot',r'idiom_custom_transfer_planned_exact\([^,]+, \d+, (\d+)\)',r'idiom_custom_box_acquire_planned(41, \1)'),
]:
    def mutation(name=name,regex=regex,replacement=replacement):
        code,n=re.subn(regex,replacement,(a.output/'transfer.c').read_text(),count=1);assert n==1;dst=a.output/(name+'.c');dst.write_text(code)
        for cc in ('gcc','clang'):
            exe=a.output/(name+'-'+cc);run([cc,*FLAGS,dst,'-o',exe]);p=run([exe],70);assert p.stderr;exe.unlink()
        return {'mutated_c_rejections':2}
    check(name,mutation)
for name,regex,replacement in [('missing-box-plan',r'idiom_issue_custom_box_plan\([^;]+\);',''),('wrong-origin',r'idiom_issue_note_origin\(_idiom_issue_frame_mark, (\d+)\), idiom_buffer_allocate_planned',r'idiom_issue_note_origin(_idiom_issue_frame_mark, 999999), idiom_buffer_allocate_planned')]:
    def tamper(name=name,regex=regex,replacement=replacement):
        src=a.output/(('record' if name=='missing-box-plan' else 'exception')+'.c');text,n=re.subn(regex,replacement,src.read_text(),count=1);assert n==1;dst=a.output/(name+'.c');dst.write_text(text)
        for cc in ('gcc','clang'):
            exe=dst.with_name(name+'-'+cc);run([cc,*FLAGS,dst,'-o',exe]);p=run([exe],70);assert p.stderr;exe.unlink()
        return {'mutated_c_rejections':2}
    check(name,tamper)
def typed_interfaces():
    ir=json.loads(run([compiler,'typed-interfaces',HERE/'modules.idiom']).stdout);exports=[e for m in ir['modules'] for e in m['exports'] if e['category']=='resource'];assert len(exports)==2,exports
    assert len({e['signature']['nominal_type'] for e in exports})==len({e['signature']['payload'] for e in exports})==2
    assert all(e['signature']['calling_convention']=='not-supported' for e in exports)
    return {'typed_resource_interfaces':len(exports)}
check('typed-resource-interfaces',typed_interfaces)
summary={'cases':len(rows),'passed':sum(x['passed'] for x in rows),'rows':rows};(a.output/'summary.json').write_text(json.dumps(summary,indent=2)+'\n');raise SystemExit(summary['cases']!=summary['passed'])

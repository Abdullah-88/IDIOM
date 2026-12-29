"""Focused E3/E4/E5 continuation checks; repository-owned trusted programs only."""
from pathlib import Path
import argparse,json,os,shutil,subprocess,tempfile
from .__main__ import ROOT,BS,FLAGS
from .e3d_separate import build


def main():
    p=argparse.ArgumentParser();p.add_argument('--compiler',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();exe=a.compiler.resolve();rows=[]
    base=dict(os.environ,IDIOM_RUNTIME_DIR=str(BS/'user_runtime'),ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1');base.pop('IDIOM_STDLIB_DIR',None)
    def run(args,w,env=None):
        q=subprocess.run(list(map(str,args)),cwd=w,env=env or base,capture_output=True,text=True,timeout=90);return q.returncode,q.stdout,q.stderr
    def test(name,observed,expected=True):
        ok=observed==expected;rows.append(dict(case=name,observed=observed,expected=expected,passed=ok));print(('PASS ' if ok else 'FAIL ')+name,flush=True)
    with tempfile.TemporaryDirectory(prefix='idiom-e5b-') as td:
        w=Path(td);discovery=ROOT/'tests/e5b/discovery';listabi=ROOT/'tests/e5b/listabi';std=ROOT/'tests/e5b/stdlib';env=dict(base,IDIOM_STDLIB_DIR=str(ROOT/'stdlib'))
        q=run([exe,'test','--timeout','10','--discover',discovery],w);test('deterministic discovery; helper ignored',(q[0],q[1],q[2].endswith('idiom test: 2/2 passed\n')),(0,'first\nsecond\n',True))
        slow=w/'slow.idiom';slow.write_text('module Slow contains\n    routine main of type action implements\n        while true loop\n            verify true\n');q=run([exe,'test','--timeout','1',slow,discovery/'01-pass.test.idiom'],w);test('deadline and later test continue',(q[0],q[1], 'exit 124' in q[2], q[2].endswith('idiom test: 1/2 passed\n')),(1,'first\n',True,True))
        q=run([exe,'test','--timeout','0',slow],w);test('zero deadline rejected',q[0],2)
        q=run([exe,'test','--timeout','-1',slow],w);test('negative deadline rejected',q[0],2)
        q=run([exe,'test','--timeout','3601',slow],w);test('excessive deadline rejected',q[0],2)
        q=run([exe,'test','--timeout','1s',slow],w);test('noninteger deadline rejected',q[0],2)
        empty=w/'empty';empty.mkdir();test('empty discovery fails',run([exe,'test','--discover',empty],w)[0],3)
        (empty/'linked.test.idiom').symlink_to(discovery/'01-pass.test.idiom');test('symlink discovery rejects',run([exe,'test','--discover',empty],w)[0],3)
        test('explicit missing input fails',run([exe,'test',w/'missing.idiom'],w)[0],1)
        test('old explicit-file behavior',run([exe,'test',discovery/'01-pass.test.idiom'],w)[:2],(0,'first\n'))
        expected='99\nsaved\nextra\nfalse\n';test('whole-program list ABI behavior',run([exe,'run',listabi/'main.idiom'],w),(0,expected,''))
        proj=w/'listabi';shutil.copytree(listabi,proj);entry=proj/'main.idiom';lib=proj/'Values.idiom';original=lib.read_text();cache=w/'cache'
        hits=lambda r:{s['stage']:s['cache_hit'] for s in r['stages']}
        for cc,san in [('gcc',False),('clang',False),('clang',True)]:
            dest=w/(cc+str(san));r=build(exe,entry,dest,cache,cc,san);test(cc+' list ABI '+str(san),run([dest/'program'],w),(0,expected,''))
            test(cc+' list ABI unresolved imported routine '+str(san),'U idiom_e3d_export_6_Values_addText' in run(['nm','-u',dest/'application/module.o'],w)[1])
        r=build(exe,entry,w/'repeat',cache,'gcc',False);test('unchanged list ABI objects all reused',hits(r),{'runtime':True,'leaf:Values':True,'application':True})
        lib.write_text(original.replace('append 99','append 100'));r=build(exe,entry,w/'edited',cache,'gcc',False);test('list ABI body edit rebuilds only library',hits(r),{'runtime':True,'leaf:Values':False,'application':True});test('edited library linked result',run([w/'edited/program'],w),(0,expected.replace('99','100'),''))
        lib.write_text(original.replace('inputNumbers of type list of integer','inputNumbers of type list of boolean').replace('set to inputNumbers','set to empty list of integer'))
        try:build(exe,entry,w/'bad',cache,'gcc',False);ok=False
        except (RuntimeError,ValueError):ok=not (w/'bad').exists()
        test('list element mismatch rejects publication',ok);lib.write_text(original)
        recproj=w/'records';shutil.copytree(ROOT/'tests/e5b/recordabi',recproj);rec_entry=recproj/'main.idiom';record_expected='saved\nupdated\n7\ntrue\n'
        test('whole-program nominal record ABI',run([exe,'run',rec_entry],w),(0,record_expected,''))
        for cc,san in [('gcc',False),('clang',False),('clang',True)]:
            dest=w/('record-'+cc+str(san));r=build(exe,rec_entry,dest,None,cc,san);test(cc+' record ABI '+str(san),run([dest/'program'],w),(0,record_expected,''))
            q=run(['nm','-u',dest/'application/module.o'],w);test(cc+' distinct record imported symbols '+str(san),'U idiom_e3d_export_5_Alpha_makeParcel' in q[1] and 'U idiom_e3d_export_4_Beta_makeParcel' in q[1])
        rec_dest=w/'record-gccFalse';lto=w/'record-lto';q=run(['gcc',*FLAGS,'-O1','-flto','-Werror=lto-type-mismatch','-I',rec_dest/'runtime',rec_dest/'runtime/runtime.c',rec_dest/'leaf-Alpha/native.c',rec_dest/'leaf-Beta/native.c',rec_dest/'application/native.c','-o',lto],w);test('record C cross-TU type check with GCC LTO',q,(0,'',''))
        if q[0]==0:test('record LTO executable',run([lto],w),(0,record_expected,''))
        recapp=rec_entry.read_text();rec_entry.write_text(recapp.replace('changeParcel from A taking first','changeParcel from A taking second'))
        try:build(exe,rec_entry,w/'record-bad',None,'gcc',False);ok=False
        except RuntimeError as err:ok=not (w/'record-bad').exists() and 'S0-T004' in str(err)
        except ValueError:ok=False
        test('wrong nominal record rejects independent consumer',ok);rec_entry.write_text(recapp)
        rec_lib=recproj/'Alpha.idiom';orig_rec=rec_lib.read_text();rec_cache=w/'record-cache';build(exe,rec_entry,w/'record-cache-first',rec_cache,'gcc',False)
        rec_lib.write_text(orig_rec.replace('"updated"','"new"'));r=build(exe,rec_entry,w/'record-cache-body',rec_cache,'gcc',False);test('record private body edit invalidates owner only',hits(r),{'runtime':True,'leaf:Alpha':False,'leaf:Beta':True,'application':True});test('record changed body executes',run([w/'record-cache-body/program'],w),(0,record_expected.replace('updated','new'),''))
        rec_lib.write_text(orig_rec.replace('property numbers of type list of integer','property numbers of type list of integer\n        property extraFlag of type boolean').replace('numbers as list of integer containing 7','numbers as list of integer containing 7\n            extraFlag as false'));r=build(exe,rec_entry,w/'record-cache-layout',rec_cache,'gcc',False);test('record layout change invalidates consumer',hits(r),{'runtime':True,'leaf:Alpha':False,'leaf:Beta':True,'application':False});test('changed record layout executes',run([w/'record-cache-layout/program'],w),(0,record_expected,''))
        # Standard library lookup is explicit; no implicit global sources.
        test('stdlib absent by default',run([exe,'check',std/'main.idiom'],w)[0],2)
        values='9223372036854775807\n-9223372036854775808\noverflow\noverflow\ninvalid\ninvalid\ninvalid\n7\n/tmp/é\n/absolute\nchild\n'
        test('integer parsing and path behavior',run([exe,'run',std/'main.idiom'],w,env),(0,values,''))
        json_expected=['é\n\t\r"\\',-9223372036854775808,False,['é','x\ny',''],[]]
        q=run([exe,'run',std/'json.idiom'],w,env);test('JSON serializations independently parsed',(q[0], [json.loads(x) for x in q[1].splitlines()], q[2]),(0,json_expected,''))
        for name,expected_out in [('main',values),('json',None)]:
            c=w/(name+'.c');test(name+' emits',run([exe,'emit',std/(name+'.idiom'),c],w,env),(0,'',''))
            if c.exists():
                binary=w/(name+'-san');q=run(['clang',*FLAGS,'-O0','-fsanitize=address,undefined','-fno-omit-frame-pointer','-I',BS/'user_runtime',c,'-o',binary],w);test(name+' sanitizer build',q,(0,'',''))
                if q[0]==0:
                    q=run([binary],w);observed=q[1] if expected_out is not None else [json.loads(x) for x in q[1].splitlines()];test(name+' sanitizer execution',(q[0],observed,q[2]),(0,expected_out if expected_out is not None else json_expected,''))
        project=w/'project';project.mkdir();(project/'src').mkdir();(project/'idiom.toml').write_text('name = "Project"\nentry = "src/main.idiom"\n');shutil.copyfile(std/'main.idiom',project/'src/main.idiom');library=w/'library';shutil.copytree(ROOT/'stdlib',library);libenv=dict(base,IDIOM_STDLIB_DIR=str(library))
        test('stdlib project lock',run([exe,'lock'],project,libenv)[0],0);lock=(project/'idiom.lock').read_text();test('stdlib origin recorded','stdlib/StdNumbers.idiom' in lock and 'stdlib/StdPaths.idiom' in lock)
        test('locked stdlib build',run([exe,'check','--locked'],project,libenv)[0],0)
        path=library/'StdPaths.idiom';path.write_text(path.read_text()+'\n-- changed\n');test('stdlib edit invalidates lock',run([exe,'lock-check'],project,libenv)[0],2)
        test('lock update accepts new library',run([exe,'lock','--update'],project,libenv)[0],0)
        shutil.copyfile(path,project/'src/StdPaths.idiom');test('local shadow changes locked origin',run([exe,'lock-check'],project,libenv)[0],2)
        test('explicit local library can be resolved with fallback',run([exe,'check'],project,libenv)[0],0)
    a.output.write_text(json.dumps(rows,indent=2,ensure_ascii=False)+'\n');print(len(rows),sum(r['passed'] for r in rows));return int(not all(r['passed'] for r in rows))
if __name__=='__main__':raise SystemExit(main())

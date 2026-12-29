"""E4A assertions, native explicit-file runner, E5A library and E3D DAG tests."""
from pathlib import Path
import argparse,json,os,shutil,subprocess,tempfile
from .__main__ import ROOT,BS,FLAGS
from .e3d_separate import build

def main():
    p=argparse.ArgumentParser();p.add_argument('--compiler',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    compiler=a.compiler.resolve();rows=[]
    env=dict(os.environ,IDIOM_RUNTIME_DIR=str(BS/'user_runtime'),ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1')
    def run(args,cwd):
        q=subprocess.run([str(x) for x in args],cwd=cwd,env=env,capture_output=True,text=True,timeout=90)
        return q.returncode,q.stdout,q.stderr
    def test(name,observed,expected=True):
        ok=observed==expected;rows.append(dict(case=name,observed=observed,expected=expected,passed=ok));print(('PASS ' if ok else 'FAIL ')+name+(f' {observed!r}' if not ok else ''),flush=True)
    with tempfile.TemporaryDirectory(prefix='idiom-e4a-') as td:
        w=Path(td);src=ROOT/'tests/e4a';app=ROOT/'tests/e5a/src/main.idiom'
        failtext='IDIOM-RUNTIME-ERROR: assertion failed\n'
        stdtext='division guarded\noverflow guarded\napples, pears\nlibrary checks passed\n'
        for name,inp,target in [('assertions',src/'assertions.idiom',(0,'assertions passed\n','')),('stdlib',app,(0,stdtext,'')),('false',src/'failing.idiom',(70,'',failtext))]:
            c=w/(name+'.c');test(name+' emit',run([compiler,'emit',inp,c],w),(0,'',''))
            if not c.is_file():continue
            for tag,cc,flags in [('gcc','gcc',[]),('clang','clang',[]),('san','clang',['-fsanitize=address,undefined','-fno-omit-frame-pointer'])]:
                binary=w/(name+'-'+tag);q=run([cc,*FLAGS,'-O0',*flags,'-I',BS/'user_runtime',c,'-o',binary],w);test(name+' '+tag+' build',q,(0,'',''))
                if q[0]==0:test(name+' '+tag+' execute',run([binary],w),target)
        for verb in ('verify','expect','ensure'):
            for expr,diag in [('4','S0-T004'),('missingBinding','S0-T003')]:
                p=w/'bad.idiom';p.write_text(f'module Bad contains\n    routine main of type action implements\n        {verb} {expr}\n');out=w/'keep.c';out.write_text('KEEP\n');q=run([compiler,p,out],w);test(verb+' rejects '+expr,(q[0],diag in q[2],out.read_text()),(2,True,'KEEP\n'))
        p=w/'short.idiom';p.write_text('module ShortCircuit contains\n    routine main of type action implements\n        verify true or 1 divided by 0 is 0\n        create skipped of type boolean set to false and 1 divided by 0 is 0\n        expect not skipped\n')
        test('assertions preserve short-circuit evaluation',run([compiler,'run',p],w),(0,'',''))
        q=run([compiler,'test',src/'assertions.idiom',app],w);test('native test success',(q[0],q[1],q[2].endswith('idiom test: 2/2 passed\n')),(0,'assertions passed\n'+stdtext,True))
        q=run([compiler,'test',src/'failing.idiom',src/'assertions.idiom'],w);test('native runner continues after failure',(q[0],q[1],q[2].endswith('idiom test: 1/2 passed\n')),(1,'assertions passed\n',True))
        test('native test rejects empty argument list',run([compiler,'test'],w)[0],2)
        # A diamond dependency graph independently compiles each library against only direct signature stubs.
        proj=w/'dag';shutil.copytree(ROOT/'tests/e3d/dag/src',proj);entry=proj/'main.idiom';base=proj/'Base.idiom';orig=base.read_text();cache=w/'cache';expected='2\n102\nbase-42\n';stages={'runtime','leaf:Base','module:Left','module:Right','application'}
        hits=lambda r:{s['stage']:s['cache_hit'] for s in r['stages']}
        hashes=lambda r:{s['stage']:s['object_sha256'] for s in r['stages']}
        first=w/'first';r=build(compiler,entry,first,cache,'gcc',False);test('diamond unique object inventory',hits(r),dict.fromkeys(stages,False));test('diamond runtime',run([first/'program'],w),(0,expected,''));test('whole-program parity',run([compiler,'run',entry],w),(0,expected,''))
        q=run(['nm','-u',first/'module-Left/module.o'],w);test('intermediate module retains unresolved Base reference',q[0]==0 and 'U idiom_e3d_export_4_Base_adjust' in q[1])
        test('application contains no Base source',not (first/'application/Base.idiom').exists());test('Left uses signature only','plus 1' not in (first/'module-Left/Base.idiom').read_text())
        second=w/'second';r2=build(compiler,entry,second,cache,'gcc',False);test('unchanged diamond object reuse',hits(r2),dict.fromkeys(stages,True));test('object hash equality',hashes(r2),hashes(r))
        base.write_text(orig.replace('n plus 1','n plus 2'));third=w/'third';r3=build(compiler,entry,third,cache,'gcc',False);test('body-only transitive change rebuilds Base only',hits(r3),dict(dict.fromkeys(stages,True),**{'leaf:Base':False}));test('changed result',run([third/'program'],w),(0,'3\n103\nbase-42\n',''))
        # Change a signature spelling without changing behavior. Direct consumers rebuild, application need not.
        base.write_text(orig.replace('taking n of type integer giving back integer','taking inputValue of type integer giving back integer').replace('give back n plus 1','give back inputValue plus 1'));fourth=w/'fourth';r4=build(compiler,entry,fourth,cache,'gcc',False);test('interface change invalidates direct consumers only',hits(r4),{'runtime':True,'leaf:Base':False,'module:Left':False,'module:Right':False,'application':True});test('signature edit runtime',run([fourth/'program'],w),(0,expected,''))
        base.write_text(orig.replace('    export label','    import leftValue from Left\n    export label'))
        try:build(compiler,entry,w/'cycle',cache,'gcc',False);ok=False
        except (ValueError,RuntimeError):ok=not (w/'cycle').exists()
        test('cycle rejects without publication',ok);base.write_text(orig)
        san=w/'san';build(compiler,entry,san,None,'clang',True);test('sanitizer diamond cross-module string lifetime',run([san/'program'],w),(0,expected,''))
    a.output.write_text(json.dumps(rows,indent=2)+'\n');print(len(rows),sum(x['passed'] for x in rows));return int(not all(x['passed'] for x in rows))
if __name__=='__main__':raise SystemExit(main())

"""Executable and incremental-linking checks for the bounded leaf backend."""
from pathlib import Path
import argparse,json,os,shutil,subprocess,tempfile
from .__main__ import ROOT,BS
from .e3d_separate import build,file_sha

def main():
    p=argparse.ArgumentParser();p.add_argument('--compiler',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    compiler=a.compiler.resolve();rows=[]
    def test(name,observed,expected=True):
        ok=observed==expected;rows.append(dict(case=name,observed=observed,expected=expected,passed=ok));print(('PASS ' if ok else 'FAIL ')+name+(f' {observed!r}' if not ok else ''),flush=True)
    def run(cmd):
        r=subprocess.run([str(x) for x in cmd],capture_output=True,text=True,timeout=90,env=dict(os.environ,ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1',IDIOM_RUNTIME_DIR=str(BS/'user_runtime')))
        return r.returncode,r.stdout,r.stderr
    with tempfile.TemporaryDirectory(prefix='e3d-leaf-test-') as td:
        w=Path(td);proj=w/'project';shutil.copytree(ROOT/'tests/e3d/separate/src',proj);entry=proj/'main.idiom';alpha=proj/'Alpha.idiom';beta=proj/'Beta.idiom';cache=w/'cache'
        orig=alpha.read_text();app=entry.read_text();expected='2\n101\nalpha-42\ntrue\n2\n'
        hits=lambda r:{s['stage']:s['cache_hit'] for s in r['stages']}
        hashes=lambda r:{s['stage']:s['object_sha256'] for s in r['stages']}
        miss={'runtime':False,'leaf:Alpha':False,'leaf:Beta':False,'application':False};allhits={k:True for k in miss}
        first=w/'first';r=build(compiler,entry,first,cache,'gcc',False);test('all four independent objects built',hits(r),miss)
        test('linked program runtime',run([first/'program','one','two']),(0,expected,''))
        test('whole-program parity',run([compiler,'run',entry,'--','one','two']),(0,expected,''))
        q=run(['nm','-u',first/'application/module.o']);test('consumer has unresolved imported symbols',q[0]==0 and 'U idiom_e3d_export_5_Alpha_label' in q[1] and 'U idiom_e3d_export_4_Beta_label' in q[1])
        q=run(['nm','-g','--defined-only',first/'leaf-Alpha/module.o']);test('Alpha object supplies separate exported implementation',q[0]==0 and 'T idiom_e3d_export_5_Alpha_label' in q[1] and 'T idiom_e3d_private_5_Alpha_helper' in q[1])
        q=run(['nm','-g','--defined-only',first/'leaf-Beta/module.o']);test('Beta object independent private identity',q[0]==0 and 'T idiom_e3d_private_4_Beta_helper' in q[1])
        test('leaf C has no consumer source','alpha-42' not in (first/'leaf-Alpha/unit.idiom').read_text() and '5000' not in (first/'leaf-Alpha/unit.idiom').read_text())
        test('consumer receives stubs not actual bodies','plus 100' not in (first/'application/Beta.idiom').read_text() and 'give back 0' in (first/'application/Beta.idiom').read_text())
        for stage in ['leaf-Alpha','leaf-Beta','application']:
            q=run(['nm','-u',first/stage/'module.o']);test(stage+' uses shared GC runtime','U idiom_gc_root_mark' in q[1])
        q=run(['nm','-g','--defined-only',first/'runtime/module.o']);test('single shared GC implementation','T idiom_gc_root_mark' in q[1] and 'T idiom_gc_collect' in q[1])
        second=w/'second';s=build(compiler,entry,second,cache,'gcc',False);test('unchanged build reuses all objects',hits(s),allhits);test('all cached object hashes match',hashes(s),hashes(r));test('cached executable runtime',run([second/'program','one','two']),(0,expected,''))
        alpha.write_text(orig.replace('n plus 1','n plus 7'));third=w/'third';t=build(compiler,entry,third,cache,'gcc',False);test('body-only change rebuilds only Alpha',hits(t),dict(allhits,**{'leaf:Alpha':False}));test('body change preserves consumer object',hashes(t)['application'],hashes(r)['application']);test('body edit linked result',run([third/'program','one','two']),(0,expected.replace('2\n101','8\n101',1),''))
        # A parameter-name change is conservatively a signature change, despite the same ABI type.
        alpha.write_text(alpha.read_text().replace('routine evaluate of type calculation taking n of type integer','routine evaluate of type calculation taking inputValue of type integer').replace('give back helper taking n','give back helper taking inputValue'))
        fourth=w/'fourth';v=build(compiler,entry,fourth,cache,'gcc',False);test('signature change rebuilds Alpha and consumer',hits(v),dict(allhits,**{'leaf:Alpha':False,'application':False}));test('signature edit linked result',run([fourth/'program','one','two']),(0,expected.replace('2\n101','8\n101',1),''))
        alpha.write_text(orig.replace('routine evaluate of type calculation taking n of type integer','routine evaluate of type calculation taking n of type boolean').replace('give back helper taking n','give back 0'))
        try:build(compiler,entry,w/'bad',cache,'gcc',False);ok=False
        except (ValueError,RuntimeError):ok=not (w/'bad').exists()
        test('incompatible interface rejects consumer without publication',ok);alpha.write_text(orig)
        # A corrupted local object cache payload is not reused.
        leaf_key=next(x['key'] for x in r['stages'] if x['stage']=='leaf:Alpha');(cache/leaf_key/'module.o').write_bytes(b'corrupt')
        fifth=w/'fifth';z=build(compiler,entry,fifth,cache,'gcc',False);test('corrupted leaf object regenerated',hits(z)['leaf:Alpha'],False);test('recovered build executes',run([fifth/'program','one','two']),(0,expected,''))
        try:build(compiler,entry,fifth,cache,'gcc',False);ok=False
        except ValueError:ok=run([fifth/'program','one','two'])==(0,expected,'')
        test('existing output preserved',ok)
        san=w/'san';build(compiler,entry,san,None,'clang',True);test('ASan/UBSan separate objects and cross-TU string roots',run([san/'program','one','two']),(0,expected,''))
        # Unsupported aggregate export rejects before linking, and no alternative compiler is tried.
        alpha.write_text(orig+'    export HiddenRecord\n    blueprint HiddenRecord generic over T defines\n        property number of type T\n')
        try:build(compiler,entry,w/'unsupported',cache,'gcc',False);ok=False
        except (ValueError,RuntimeError):ok=not (w/'unsupported').exists()
        test('unsupported generic aggregate export rejects prototype',ok)
    a.output.write_text(json.dumps(rows,indent=2)+'\n');print(len(rows),sum(x['passed'] for x in rows));return int(not all(x['passed'] for x in rows))
if __name__=='__main__':raise SystemExit(main())

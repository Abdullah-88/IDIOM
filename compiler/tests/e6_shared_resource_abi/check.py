"""Cross-object runtime integration: real emitted IDIOM handlers + C providers."""
from pathlib import Path
import argparse, json, os, subprocess, tempfile
from idiom.e3d_separate import build, file_sha
from idiom.__main__ import ROOT, FLAGS

def main():
    p=argparse.ArgumentParser();p.add_argument('--compiler',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    fixture=ROOT/'tests/e6_shared_resource_abi'; original=ROOT/'tests/e6_native_call_abi'; rows=[]
    env=dict(os.environ,ASAN_OPTIONS=os.environ.get('ASAN_OPTIONS','detect_leaks=1:halt_on_error=1'),UBSAN_OPTIONS='halt_on_error=1')
    def run(args):
        q=subprocess.run(list(map(str,args)),capture_output=True,text=True,env=env,timeout=60)
        if q.returncode or q.stderr: raise RuntimeError(f'{args}: {q.returncode}: {q.stderr}')
        return q.stdout
    expected='precommit\nverified 0\npostcommit\nverified 1\nverified 2\nshared runtime passed\n'
    with tempfile.TemporaryDirectory(prefix='idiom-resource-abi-') as td:
        w=Path(td)
        for provider,consumer,sanitize in [('gcc','clang',False),('clang','gcc',False),('clang','clang',True),('gcc','gcc',True)]:
            dest=w/f'{provider}-{consumer}-{sanitize}';receipt=build(a.compiler.resolve(),fixture/'main.idiom',dest,w/'cache',consumer,sanitize)
            rt=dest/'runtime';opts=[*FLAGS,'-O1' if sanitize else '-O2','-I',rt,'-I',original]+(['-fsanitize=address,undefined','-fno-omit-frame-pointer','-fno-pie'] if sanitize else [])
            # Never change the compiler-emitted consumer or runtime object. Only
            # the test provider is handwritten; discard original Hook stub object.
            run([provider,*opts,'-c',fixture/'hook.c','-o',dest/'hook.o'])
            run([provider,*opts,'-c',original/'routines.c','-o',dest/'routines.o'])
            binary=dest/'mixed';run([consumer,'-pthread',*(['-fsanitize=address,undefined','-no-pie'] if sanitize else []),rt/'module.o',dest/'application/module.o',dest/'hook.o',dest/'routines.o','-o',binary])
            observed=run([binary]);assert observed==expected,observed
            syms=run(['nm','-g','--defined-only',rt/'module.o']);assert syms.count(' T idiom_rabi_enter\n')==1 and syms.count(' T idiom_issue_take\n')==1
            uses=run(['nm','-u',dest/'application/module.o']);assert 'U idiom_e3d_export_4_Hook_doTransfer' in uses and 'U idiom_issue_take' in uses
            row=dict(provider=provider,consumer=consumer,sanitizer=sanitize,passed=True,output=observed,compiler_sha256=file_sha(a.compiler),runtime_sha256=file_sha(rt/'module.o'),consumer_sha256=file_sha(dest/'application/module.o'),abi_sha256=receipt['inputs']['resource_abi'])
            rows.append(row);print(f'PASS {provider}/{consumer} sanitizer={sanitize}',flush=True)
            # Exercise the newly recovered correlated custom plan and ABI frames
            # in the same shared runtime, on normal and exceptional exits.
            planned=dest/'planned.o';run([provider,*opts,'-c',fixture/'planned.c','-o',planned])
            pb=dest/'planned';run([consumer,'-pthread',*(['-fsanitize=address,undefined','-no-pie'] if sanitize else []),rt/'module.o',planned,'-o',pb])
            observed_plan=run([pb]);assert observed_plan.startswith('PASS planned custom resource + ABI frames: 400'),observed_plan
            rows.append(dict(case='planned custom and ABI mixed cleanup',provider=provider,consumer=consumer,sanitizer=sanitize,passed=True,paths=400,output=observed_plan));print(f'PASS planned custom/ABI {provider}/{consumer} sanitizer={sanitize}',flush=True)

        # Cache the exact runtime ABI and public header. Corrupt just the header;
        # the runtime stage must not trust the damaged entry.
        first=w/'cache-probe';r=build(a.compiler.resolve(),fixture/'main.idiom',first,w/'cache','gcc',False)
        second=w/'cache-probe2';s=build(a.compiler.resolve(),fixture/'main.idiom',second,w/'cache','gcc',False)
        assert all(x['cache_hit'] for x in s['stages']);key=r['stages'][0]['key'];(w/'cache'/key/'idiom_resource_abi.h').write_bytes(b'bad\n')
        third=w/'cache-probe3';t=build(a.compiler.resolve(),fixture/'main.idiom',third,w/'cache','gcc',False)
        assert t['stages'][0]['cache_hit'] is False;assert (third/'runtime/idiom_resource_abi.h').read_bytes()==(ROOT/'bootstrap/user_runtime/idiom_resource_abi.h').read_bytes()
        rows.append(dict(case='cached header corruption rejected and rebuilt',passed=True));print('PASS cache header integrity',flush=True)
    a.output.write_text(json.dumps(rows,indent=2)+'\n');return 0
if __name__=='__main__': raise SystemExit(main())

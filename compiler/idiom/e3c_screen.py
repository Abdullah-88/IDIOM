"""E3C bounded routine-namespace and library-closure regressions.
Only trusted repository-owned programs are executed. Negative controls must not emit C.
"""
from pathlib import Path
import argparse, hashlib, json, os, shutil, subprocess, tempfile
from .__main__ import ROOT, BS, FLAGS


def main():
    p=argparse.ArgumentParser();p.add_argument('--compiler',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    exe=a.compiler.resolve();rows=[]
    env=dict(os.environ,IDIOM_RUNTIME_DIR=str(BS/'user_runtime'),ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1')
    def call(args,cwd,extra=None):
        r=subprocess.run([str(x) for x in args],cwd=cwd,env=dict(env,**(extra or {})),capture_output=True,text=True,timeout=90)
        return r.returncode,r.stdout,r.stderr
    def test(name,observed,expected=True):
        ok=observed==expected;rows.append(dict(case=name,observed=observed,expected=expected,passed=ok));print(('PASS ' if ok else 'FAIL ')+name+(f' {observed!r}' if not ok else ''),flush=True)
    with tempfile.TemporaryDirectory(prefix='idiom-e3c-') as td:
        w=Path(td);proj=w/'project';shutil.copytree(ROOT/'tests/e3c/collisions',proj);src=proj/'src/main.idiom';alpha=proj/'src/Alpha.idiom';beta=proj/'src/Beta.idiom'
        baseline={x:x.read_text() for x in (src,alpha,beta)}
        def reset():
            for x,text in baseline.items():x.write_text(text)
        def invoke(*args,more=None):return call([exe,*args],proj,more)
        def reject(label,code):
            out=proj/'keep.c';out.write_text('KEEP\n');q=invoke('emit',str(src),str(out));test(label,(q[0],q[1],code in q[2],out.read_text()),(2,'',True,'KEEP\n'));reset()
        def native(label,expected):
            out=proj/(label+'.c');test(label+' emit',invoke('emit',str(src),str(out)),(0,'',''))
            if not out.exists():return
            for tag,cc,flags in [('gcc','gcc',[]),('clang','clang',[]),('san','clang',['-fsanitize=address,undefined','-fno-omit-frame-pointer'])]:
                binary=proj/(label+'-'+tag);q=call([cc,*FLAGS,'-O0',*flags,'-I',BS/'user_runtime',out,'-o',binary],proj);test(label+' '+tag+' compile',q,(0,'',''))
                if q[0]==0:test(label+' '+tag+' runtime',call([binary],proj),(0,expected,''))
        native('collision','2\n101\n')
        src.write_text(baseline[src].replace('show answer from A taking 1','show mathematical (answer from A taking 1)'));native('parenthesized_collision','2\n101\n');reset()
        test('deterministic C emission',invoke('emit',str(src),str(proj/'again.c')),(0,'',''));test('deterministic C bytes',(proj/'again.c').read_bytes()==(proj/'collision.c').read_bytes())
        # Both independent exported routines are instantiated under distinct identities.
        for file,add in [(alpha,0),(beta,0)]:
            file.write_text(f'module {file.stem} contains\n    export identity\n    routine identity of type calculation generic over T taking n of type T giving back T implements\n        give back n\n')
        src.write_text('module App contains\n    import identity from Alpha as A\n    import identity from Beta as B\n    routine main of type action implements\n        show identity from A taking 12\n        show identity from B taking "hello"\n')
        native('generic','12\nhello\n');reset()
        # Same concrete type in both libraries must still select distinct specializations.
        for file,value in [(alpha,11),(beta,22)]:
            file.write_text(f'module {file.stem} contains\n    export score\n    routine score of type calculation generic over T taking n of type T giving back integer implements\n        give back {value}\n')
        src.write_text('module App contains\n    import score from Alpha as A\n    import score from Beta as B\n    routine main of type action implements\n        show score from A taking 7\n        show score from B taking 7\n')
        native('same_type_generic','11\n22\n');reset()
        # Own declarations win over explicitly aliased imports, including recursion.
        src.write_text('module App contains\n    import answer from Alpha as A\n    routine answer of type calculation taking n of type integer giving back integer implements\n        if n is 0 then\n            give back 5\n        create nextValue of type integer set to n minus 1\n        give back answer taking nextValue\n    routine main of type action implements\n        show answer taking 2\n        show answer from A taking 3\n')
        native('local','5\n4\n');reset()
        src.write_text(baseline[src].replace('show answer from A taking 1','show answer taking 1'));reject('ambiguous bare call','E3C-NS001')
        src.write_text(baseline[src].replace('show answer from A','show helper from A'));reject('qualified private helper','E3-MOD011')
        src.write_text(baseline[src].replace('show answer from A','show helper'));reject('bare private helper','E3-MOD010')
        src.write_text(baseline[src].replace('show answer from A','show helper from B'));reject('other private helper','E3-MOD011')
        src.write_text(baseline[src].replace('show answer from A','show answer from Unknown'));reject('unknown qualifier','E3-MOD011')
        src.write_text(baseline[src].replace('from Beta as B','from Beta as A'));reject('alias collision','E3-MOD006')
        src.write_text(baseline[src].replace('from Beta as B','from Beta'));reject('duplicate unaliased imports','E3-MOD006')
        alpha.write_text(baseline[alpha]+baseline[alpha][baseline[alpha].index('    routine helper'):]);reject('same module duplicate','E3-MOD006')
        src.write_text(baseline[src].replace('        show answer from A taking 1','        create answer of type integer set to 1\n        show answer'));native('local_value_collision','1\n101\n');reset()
        src.write_text(baseline[src].replace('answer from A taking 1','E3CInternal_1_1 taking 1'));reject('generated name injection','E3C-NS003')
        alpha.write_text(baseline[alpha]+'-- fake comment\u2028    routine extra of type action implements\n        show "bad"\n');reject('alternate line separators','E3-FMT001')
        alpha.write_text(baseline[alpha]+'    blueprint Shared defines\n        property value of type integer\n');beta.write_text(baseline[beta]+'    blueprint Shared defines\n        property value of type integer\n');test('E3D independent private types',invoke('check'),(0,'',''));reset()
        # Verify type diagnostics are mapped to the original call token after a rewrite.
        src.write_text(baseline[src].replace('answer from A taking 1','answer from A taking "bad"'))
        q=invoke('check',more={'IDIOM_MODULE_DIAGNOSTICS':'1'});test('rewritten call diagnostic location',(q[0],str(src)+':5:35' in q[2], 'resolved column' in q[2]),(2,True,True));reset()
        # Export inventory includes exact per-module hashes and excludes private symbols.
        q=invoke('interfaces');expected='IDIOM-E3C-EXPORTS1\n'+''.join(f'module\t{name}\t{hashlib.sha256(file.read_bytes()).hexdigest()}\n'+(f'export\t{name}::answer\troutine\t3\n' if file!=src else '') for name,file in [('Alpha',alpha),('Beta',beta),('App',src)])
        test('export inventory',(q[0],q[1],q[2]),(0,expected,''));test('private not exported','helper' not in q[1])
        test('library closure check',invoke('check-module',str(alpha)),(0,'',''))
        alpha.write_text(baseline[alpha].replace('    export answer','    import answer from Beta as B\n    export answer').replace('give back helper taking n','give back answer from B taking n'))
        test('library check with imported colliding routine',invoke('check-module',str(alpha)),(0,'',''));reset()
        alpha.write_text(baseline[alpha].replace('give back n plus 1','give back "bad"'));q=invoke('check-module',str(alpha));test('library private body checked',(q[0],q[1],q[2].startswith('IDIOM-S1|S0-')),(2,'',True));reset()
        alpha.write_text(baseline[alpha].replace('    export answer\n',''));q=invoke('check-module',str(alpha));test('library export required',(q[0],'E3C-LIB001' in q[2]),(2,True));reset()
        q=invoke('check-module',str(src));test('application not library',(q[0],'E3C-LIB001' in q[2]),(2,True))
        alpha.write_text(baseline[alpha].replace('give back helper taking n','give back main taking n'));q=invoke('check-module',str(alpha));test('synthetic entry inaccessible',(q[0],'E3C-LIB001' in q[2]),(2,True));reset()
        # Same module graph is cached, and every source edit is still invalidating.
        test('project lock',invoke('lock'),(0,'Wrote idiom.lock\n',''));q=invoke('run','--cached','--locked');test('collision cache miss',(q[0],q[1],'cache miss' in q[2]),(0,'2\n101\n',True));q=invoke('run','--cached','--locked');test('collision cache hit',(q[0],q[1],'cache hit' in q[2]),(0,'2\n101\n',True))
        beta.write_text(baseline[beta].replace('plus 100','plus 200'));q=invoke('check','--locked');test('collision lock invalidation',(q[0],'E3B-LOCK002' in q[2]),(2,True));q=invoke('run','--cached');test('collision cache invalidation',(q[0],q[1],'cache miss' in q[2]),(0,'2\n201\n',True));reset()
        test('cache removal',invoke('cache-clean'),(0,'',''))
    a.output.write_text(json.dumps(rows,indent=2)+'\n');print(len(rows),sum(r['passed'] for r in rows));return int(not all(r['passed'] for r in rows))

if __name__=='__main__':raise SystemExit(main())

"""E3A native module/project integration regressions. Only repository-owned inputs run."""
from pathlib import Path
import argparse, os, subprocess, tempfile, shutil, json
from .__main__ import ROOT, BS, FLAGS

def main():
    p=argparse.ArgumentParser();p.add_argument('--compiler',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();exe=a.compiler.resolve();rows=[]
    env=dict(os.environ,IDIOM_RUNTIME_DIR=str(BS/'user_runtime'),ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1')
    def call(args,w,more=None):
        q=subprocess.run(list(map(str,args)),cwd=w,env=dict(env,**(more or {})),capture_output=True,timeout=45);return q.returncode,q.stdout.decode(errors='replace'),q.stderr.decode(errors='replace')
    def test(name,obs,want):
        rows.append({'case':name,'observed':obs,'expected':want,'pass':obs==want});print(('PASS ' if obs==want else 'FAIL ')+name+(' '+repr(obs) if obs!=want else ''),flush=True)
    def emit_and_run(name,src,w,want):
        c=w/(name+'.c');test(name+' emit',call([exe,'emit',src,c],w),(0,'',''))
        if not c.exists():return
        for tag,cc,extra in [('gcc','gcc',[]),('clang','clang',[]),('san','clang',['-fsanitize=address,undefined','-fno-omit-frame-pointer'])]:
            out=w/(name+'-'+tag);q=call([cc,*FLAGS,'-O0',*extra,'-I',BS/'user_runtime',c,'-o',out],w);test(name+' '+tag+' build',q,(0,'',''))
            if q[0]==0:test(name+' '+tag+' runtime',call([out],w),(0,want,''))
    def put(w,name,text):p=w/name;p.write_text(text);return p
    base='module Root contains\n    import answer from Lib\n    routine main of type action implements\n        show answer taking 1\n'
    lib='module Lib contains\n    export answer\n    routine answer of type calculation taking n of type integer giving back integer implements\n        give back n plus 41\n'
    with tempfile.TemporaryDirectory(prefix='idiom-e3-') as td:
        w=Path(td);src=put(w,'main.idiom',base);dep=put(w,'Lib.idiom',lib)
        emit_and_run('basic',src,w,'42\n')
        c=w/'basic.c';c2=w/'again.c';test('deterministic emission',call([exe,src,c2],w),(0,'',''));test('deterministic bytes',c.read_bytes()==c2.read_bytes(),True)
        shop=w/'shop';shutil.copytree(ROOT/'tests/e3/shop',shop);emit_and_run('shop',shop/'src/main.idiom',w,'apples\n')
        test('project run',call([exe,'run'],shop),(0,'apples\n',''));test('project check',call([exe,'check'],shop),(0,'',''));test('project build',call([exe,'build'],shop),(0,'',''));test('project binary',call([shop/'.idiom-build/program'],shop),(0,'apples\n',''))
        old=(shop/'.idiom-build/program').read_bytes();q=call([exe,'build'],shop);test('project existing output preserved',(q[0],(shop/'.idiom-build/program').read_bytes()==old),(3,True))
        (shop/'.idiom-build/unrelated').write_text('keep');q=call([exe,'clean'],shop);test('clean refuses unrelated file',(q[0],(shop/'.idiom-build/unrelated').read_text()),(3,'keep'));(shop/'.idiom-build/unrelated').unlink();test('project clean',call([exe,'clean'],shop),(0,'',''));test('project artifacts removed',not (shop/'.idiom-build').exists(),True)
        # New projects, argument forwarding, and init preserving sources.
        test('new',call([exe,'new','Demo'],w),(0,'',''));demo=w/'Demo';test('new project execution',call([exe,'run'],demo),(0,'Hello, IDIOM\n',''));q=call([exe,'new','Demo'],w);test('new refuses overwrite',q[0],3)
        (demo/'src/main.idiom').write_text('module Main contains\n    routine main of type action implements\n        show argument at index 0\n');test('project argv',call([exe,'run','--','a b;$(echo nope)'],demo),(0,'a b;$(echo nope)\n',''))
        q=call([exe,'init','Demo'],demo);test('init refuses existing manifest',q[0],3)
        init=w/'Init';init.mkdir();(init/'src').mkdir();existing=init/'src/main.idiom';existing.write_text('module Existing contains\n    routine main of type action implements\n        show "kept"\n');old=existing.read_bytes();test('init existing source',call([exe,'init','Init'],init),(0,'',''));test('init source preserved',existing.read_bytes()==old,True);test('init project execution',call([exe,'run'],init),(0,'kept\n',''))
        (demo/'idiom.toml').write_text('name="Demo"\nentry="../main.idiom"\n');test('manifest escape rejected',call([exe,'check'],demo)[0],3)
        # A user-defined choice exported from a library exposes its variant names.
        dep.write_text('module Lib contains\n    export Result\n    choices Result enumerate\n        choice Good taking integer\n        choice Bad\n');src.write_text('module Root contains\n    import Result from Lib\n    routine main of type action implements\n        create v of type Result set to choice Good taking 17\n        match v with\n            when Good as n then\n                show n\n            when Bad then\n                show "bad"\n');emit_and_run('choice',src,w,'17\n')
        def reject(name,code):
            target=w/'keep.c';target.write_text('KEEP\n');q=call([exe,src,target],w);test(name,(q[0],q[1],q[2].split('|')[1] if '|' in q[2] else q[2],target.read_text()),(2,'',code,'KEEP\n'))
        src.write_text(base);dep.write_text(lib.replace('    export answer\n',''));reject('private import','E3-MOD004')
        dep.write_text(lib.replace('module Lib','module Wrong'));reject('module header mismatch','E3-MOD002')
        dep.unlink();reject('missing module','E3-MOD007')
        dep.symlink_to(shop/'src/Models.idiom');reject('symlink module rejected','E3-IO001');dep.unlink()
        os.mkfifo(dep);reject('FIFO module rejected','E3-IO001');dep.unlink()
        dep.write_text(lib+'    routine hidden of type calculation taking n of type integer giving back integer implements\n        give back n\n');src.write_text(base.replace('show answer taking','show hidden taking'));reject('guessed private call','E3-MOD010')
        src.write_text(base);dep.write_text(lib.replace('    export answer','    export missing'));reject('undefined export','E3-MOD004')
        dep.write_text(lib.replace('    export answer','    import main from Root\n    export answer'));reject('main import rejected','E3-MOD003')
        dep.write_text(lib.replace('    export answer','    import backFn from Root\n    export answer'));src.write_text(base.replace('    routine main','    export backFn\n    routine backFn of type calculation taking n of type integer giving back integer implements\n        give back n\n    routine main'));reject('cycle rejected','E3-MOD005')
        src.write_text(base);dep.write_text(lib+'    routine main of type action implements\n        show 0\n');reject('library entry rejected','E3-MOD009')
        dep.write_text(lib);src.write_text(base.replace('    routine main','    routine answer of type calculation taking n of type integer giving back integer implements\n        give back n\n    routine main'));reject('global collision','E3-MOD006')
        src.write_text(base.replace('    routine main','    import answer from Lib\n    routine main'));reject('duplicate import','E3-MOD006')
        src.write_text(base.replace('from Lib','from ../Lib'));reject('path traversal syntax','E3-MOD003')
        src.write_text(base);dep.write_text(lib.replace('give back n plus 41','give back "wrong"'));q=call([exe,src,w/'keep.c'],w);test('library type checking',(q[0],q[2].startswith('IDIOM-S1|S0-'),(w/'keep.c').read_text()),(2,True,'KEEP\n'))
        dep.write_text(lib);old=dep.read_bytes();q=call([exe,src,dep],w);test('dependency output alias',(q[0],dep.read_bytes()==old),(2,True));alias=w/'alias.c';os.link(dep,alias);q=call([exe,src,alias],w);test('hardlink dependency alias',(q[0],dep.read_bytes()==old),(2,True));alias.unlink()
        dep.write_bytes(b'module Lib contains\r\n');reject('bad dependency encoding','E3-FMT001');dep.write_text(lib)
        # Explicit import boundary (transitive library is loaded, but not visible).
        put(w,'Leaf.idiom','module Leaf contains\n    export leaf\n    routine leaf of type calculation taking n of type integer giving back integer implements\n        give back n\n');dep.write_text(lib.replace('    export answer','    import leaf from Leaf\n    export answer'));src.write_text(base.replace('show answer taking','show leaf taking'));reject('transitive access without import','E3-MOD010')
        # Module names must follow the compiler's identifier restrictions.
        src.write_text(base.replace('from Lib','from if'));put(w,'if.idiom',lib.replace('module Lib','module if'));reject('reserved module name','E3-MOD003')
        src.write_text(base);dep.write_text(lib.replace('give back n plus 41','give back "wrong"'));q=call([exe,src,w/'keep.c'],w,{'IDIOM_MODULE_DIAGNOSTICS':'1'});test('original file diagnostic',(q[0],str(dep)+':4:' in q[2],(w/'keep.c').read_text()),(2,True,'KEEP\n'))
        dep.write_text(lib);test('graph order',call([exe,'graph',src],w),(0,'Lib\t'+str(dep)+'\nRoot\t'+str(src)+'\n',''))
        q=call([exe,'graph'],shop);test('project graph order',(q[0],[line.split('\t')[0] for line in q[1].splitlines()],q[2]),(0,['Models','Products','Utility','Shop'],''))
        # Vendor a local dependency into an initialized project without overwriting.
        dep.write_text(lib);test('add dependency',call([exe,'add',dep],init),(0,'Added deps/Lib.idiom\n',''));test('vendored exact bytes',(init/'deps/Lib.idiom').read_bytes()==dep.read_bytes(),True)
        existing.write_text(base);test('vendored project execution',call([exe,'run'],init),(0,'42\n',''));q=call([exe,'add',dep],init);test('add refuses overwrite',(q[0],(init/'deps/Lib.idiom').read_bytes()==dep.read_bytes()),(3,True))
        q=call([exe,'add',src],init);test('add refuses executable module',q[0],3)
        # Ensure module directives cannot splice into a declaration body.
        src.write_text(base.replace('    routine main of type action implements\n','    routine main of type action implements\n    export main\n'));reject('directive cannot splice body','E3-MOD001')
        # Graph resource limits and input protection: these never run user code.
        src.write_text(base);dep.write_text(lib+'--'+'x'*4194304+'\n');reject('combined input budget','E3-LIM001');dep.write_text(lib)
        chain=w/'chain';chain.mkdir()
        for i in range(1,34):
            tail=f'    import f{i+1} from M{i+1}\n' if i<33 else ''
            put(chain,f'M{i}.idiom',f'module M{i} contains\n    export f{i}\n'+tail+f'    routine f{i} of type calculation taking n of type integer giving back integer implements\n        give back n\n')
        chain_src=put(chain,'main.idiom','module Chain contains\n    import f1 from M1\n    routine main of type action implements\n        show f1 taking 1\n');q=call([exe,'emit',chain_src,w/'keep.c'],w);test('dependency depth limit',(q[0],q[2].split('|')[1],(w/'keep.c').read_text()),(2,'E3-LIM001','KEEP\n'))
        huge=w/'many';huge.mkdir();imports=[]
        for i in range(128):
            imports.append(f'    import f{i} from M{i}\n');put(huge,f'M{i}.idiom',f'module M{i} contains\n    export f{i}\n    routine f{i} of type calculation taking n of type integer giving back integer implements\n        give back n\n')
        many_src=put(huge,'main.idiom','module Many contains\n'+''.join(imports)+'    routine main of type action implements\n        show 0\n');q=call([exe,'emit',many_src,w/'keep.c'],w);test('module count limit',(q[0],q[2].split('|')[1],(w/'keep.c').read_text()),(2,'E3-LIM001','KEEP\n'))
        # The native clean operation must not follow a symlink.
        demo_build=init/'.idiom-build';outside=w/'outside';outside.mkdir();(outside/'keep').write_text('keep');demo_build.symlink_to(outside,target_is_directory=True);q=call([exe,'clean'],init);test('clean refuses symlink',(q[0],(outside/'keep').read_text()),(3,'keep'));demo_build.unlink()
        symlink=w/'Linked.idiom';symlink.symlink_to(dep);q=call([exe,'add',symlink],init);test('add refuses symlink',q[0],3)
        # Project-local dependencies are reloaded, not silently cached.
        utility=shop/'deps/Utility.idiom';utility.write_text(utility.read_text().replace('give back describe taking value','give back "updated"'));test('dependency edit reflected',call([exe,'run'],shop),(0,'updated\n',''))
        shutil.copy(utility,shop/'src/Utility.idiom');q=call([exe,'check'],shop);test('ambiguous dependency rejected',(q[0],q[2].split('|')[1]),(2,'E3-MOD006'))
    a.output.write_text(json.dumps(rows,indent=2)+'\n');print(len(rows),sum(r['pass'] for r in rows));return int(not all(r['pass'] for r in rows))
if __name__=='__main__':raise SystemExit(main())

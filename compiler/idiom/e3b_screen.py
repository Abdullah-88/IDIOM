"""E3B bounded qualifications, manifests, source locks and C cache checks."""
from pathlib import Path
import argparse, hashlib, json, os, shutil, subprocess, tempfile
from .__main__ import BS, ROOT, FLAGS

def main():
    p=argparse.ArgumentParser();p.add_argument('--compiler',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();exe=a.compiler.resolve();rows=[]
    env=dict(os.environ,IDIOM_RUNTIME_DIR=str(BS/'user_runtime'))
    def call(args,cwd,more=None):
        r=subprocess.run([str(x) for x in args],cwd=cwd,env=dict(env,**(more or {})),capture_output=True,text=True,timeout=60);return r.returncode,r.stdout,r.stderr
    def test(name,observed,expected=True):
        ok=observed==expected;rows.append(dict(case=name,observed=observed,expected=expected,passed=ok));print(('PASS ' if ok else 'FAIL ')+name+(f' {observed!r}' if not ok else ''),flush=True)
    with tempfile.TemporaryDirectory(prefix='idiom-e3b-') as td:
        w=Path(td);test('new',call([exe,'new','Demo'],w),(0,'',''));proj=w/'Demo';src=proj/'src/main.idiom';lib=proj/'src/Lib.idiom';manifest=proj/'idiom.toml';cache=proj/'.idiom-cache';lock=proj/'idiom.lock'
        lib0='module Lib contains\n    export answer\n    routine answer of type calculation taking n of type integer giving back integer implements\n        give back n plus 41\n    routine hidden of type calculation taking n of type integer giving back integer implements\n        give back n\n';lib.write_text(lib0)
        source='module App contains\n    import answer from Lib\n    routine main of type action implements\n        show answer from Lib taking 1\n        show "Lib::answer" -- Lib::hidden\n';src.write_text(source)
        def invoke(*args,more=None):return call([exe,*args],proj,more)
        test('qualified reference',invoke('run'),(0,'42\nLib::answer\n',''))
        src.write_text(source.replace('import answer from Lib','import answer from Lib as Math').replace('show answer from Lib','show answer from Math'))
        test('qualified alias',invoke('run'),(0,'42\nLib::answer\n',''))
        alias=src.read_text()
        def reject(label,text,code):
            src.write_text(text);out=proj/'keep.c';out.write_text('KEEP\n');q=invoke('emit',str(src),str(out));test(label,(q[0],code in q[2],out.read_text()),(2,True,'KEEP\n'));src.write_text(alias)
        reject('wrong qualifier',alias.replace('answer from Math','answer from Lib'),'E3-MOD011')
        reject('qualified private name',alias.replace('answer from Math','hidden from Math'),'E3-MOD011')
        reject('unknown qualifier',alias.replace('answer from Math','answer from Unknown'),'E3-MOD011')
        reject('retired punctuation rejected',alias.replace('answer from Math','Math::answer'),'E3-MOD011')
        other=proj/'src/Other.idiom';other.write_text('module Other contains\n    export another\n    routine another of type calculation taking n of type integer giving back integer implements\n        give back n\n')
        reject('ambiguous qualifier',alias.replace('    routine main','    import another from Other as Math\n    routine main'),'E3-MOD011')
        q=invoke('emit',str(src),str(proj/'app.c'));test('qualified C emission',q,(0,'',''))
        for cc,extra in [('gcc',[]),('clang',[]),('clang',['-fsanitize=address,undefined'])]:
            q=call([cc,*FLAGS,'-O0',*extra,'-I',BS/'user_runtime',proj/'app.c','-o',proj/'app'],proj);test('qualified native build '+cc+str(extra),q,(0,'',''));test('qualified native runtime '+cc+str(extra),call([proj/'app'],proj),(0,'42\nLib::answer\n',''))
        # Source-aware loader errors retain first-line protocol.
        lib.write_text(lib0.replace('module Lib','module Wrong'));q=invoke('check',more={'IDIOM_MODULE_DIAGNOSTICS':'1'});test('loader origin',(q[0],q[2].startswith('IDIOM-S1|E3-MOD002|'),str(lib) in q[2]),(2,True,True));lib.write_text(lib0)
        src.write_text(alias.replace('taking 1','taking "bad"'));q=invoke('check',more={'IDIOM_MODULE_DIAGNOSTICS':'1'});test('qualified original line',(q[0],str(src) in q[2],'column' in q[2]),(2,True,True));src.write_text(alias)
        # Relocatable lock, compare each raw digest with Python hashlib.
        test('lock create',invoke('lock'),(0,'Wrote idiom.lock\n',''));expected='IDIOM-E3B-LOCK1\n'+''.join(f'{name} {hashlib.sha256(path.read_bytes()).hexdigest()}\n' for name,path in [('manifest',manifest),('src/Lib.idiom',lib),('src/main.idiom',src)]);test('lock digest and graph order',lock.read_text(),expected)
        test('lock check',invoke('lock-check'),(0,'Lock matches project sources\n',''));test('lock no overwrite',invoke('lock')[0],3)
        relocated=w/'Relocated';shutil.copytree(proj,relocated);test('lock relocation',call([exe,'lock-check'],relocated),(0,'Lock matches project sources\n',''))
        test('locked check',invoke('check','--locked'),(0,'',''))
        q=invoke('run','--cached','--locked');test('cache miss',(q[0],q[1],'cache miss' in q[2]),(0,'42\nLib::answer\n',True));test('cache private',cache.stat().st_mode&0o777,0o600)
        lines=cache.read_bytes().split(b'\n',3);test('cache payload digest',lines[2].decode(),hashlib.sha256(lines[3]).hexdigest());test('cache C bytes',lines[3]==(proj/'app.c').read_bytes());
        q=invoke('run','--cached','--locked');test('cache hit',(q[0],q[1],'cache hit' in q[2]),(0,'42\nLib::answer\n',True))
        q=invoke('run','--cached',more={'IDIOM_CC':'clang'});test('cache relinks with alternate C compiler',(q[0],q[1],'cache hit' in q[2]),(0,'42\nLib::answer\n',True))
        q=invoke('run','--cached',more={'IDIOM_CC':'/nonexistent-idiom-cc'});test('cache does not bypass C compiler',(q[0],'cache hit' in q[2]),(127,True))
        # Corrupt payload while leaving header; never execute it.
        before=cache.read_bytes();cache.write_bytes(before[:-1]+b'x');q=invoke('run','--cached');test('corrupt cache regeneration',(q[0],q[1],'cache miss' in q[2],cache.read_bytes()==before),(0,'42\nLib::answer\n',True,True))
        lib.write_text(lib0.replace('plus 41','plus 42'));q=invoke('run','--cached','--locked');test('stale locked dependency rejected',(q[0],'E3B-LOCK002' in q[2],cache.read_bytes()==before),(2,True,True));test('lock check edit',invoke('lock-check')[0],2)
        q=invoke('run','--cached');test('dependency change invalidates',(q[0],q[1],'cache miss' in q[2]),(0,'43\nLib::answer\n',True));test('lock update',invoke('lock','--update'),(0,'Wrote idiom.lock\n',''))
        lib.write_text(lib0.replace('give back n plus 41','give back "bad"'));q=invoke('run','--cached');test('bad changed source not cached or executed',(q[0],q[1],'cache miss' in q[2]),(2,'',True));lib.write_text(lib0.replace('plus 41','plus 42'))
        q=invoke('build','--cached','--locked');test('cached build',(q[0],'cache hit' in q[2]),(0,True));test('cached built executable',call([proj/'.idiom-build/program'],proj),(0,'43\nLib::answer\n',''));test('cache does not overwrite build output',invoke('build','--cached')[0],3);test('clean preserves cache',invoke('clean'),(0,'',''));test('cache retained',cache.exists());
        # Foreign files and links are never overwritten or removed by cache maintenance.
        test('cache clean',invoke('cache-clean'),(0,'',''));cache.write_text('foreign');os.chmod(cache,0o600);q=invoke('run','--cached');test('foreign cache preserved',(q[0],cache.read_text(),'cache not stored' in q[2]),(0,'foreign',True));test('foreign cache clean refuses',invoke('cache-clean')[0],3);cache.unlink();victim=proj/'victim';victim.write_text('keep');cache.symlink_to(victim);q=invoke('run','--cached');test('cache symlink preserved',(q[0],victim.read_text(),cache.is_symlink()),(0,'keep',True));test('cache symlink clean refuses',invoke('cache-clean')[0],3);cache.unlink()
        lock.unlink();lock.symlink_to(victim);test('lock symlink update refuses',(invoke('lock','--update')[0],victim.read_text()),(3,'keep'));lock.unlink()
        # Custom entry and optional version; lock binds manifest and entry name.
        new=proj/'src/Start.idiom';src.rename(new);manifest.write_text('name="Demo"\nentry="src/Start.idiom"\nversion="1.2.3"\n');test('custom manifest entry',invoke('run'),(0,'43\nLib::answer\n',''));test('custom entry graph',invoke('graph')[0],0);test('custom entry lock',invoke('lock')[0],0);test('entry name in lock','src/Start.idiom' in lock.read_text());
        q=invoke('run','--cached','--locked');test('custom entry cache miss',(q[0],'cache miss' in q[2]),(0,True));manifest.write_text(manifest.read_text().replace('1.2.3','1.2.4'));q=invoke('run','--cached');test('manifest content invalidates',(q[0],'cache miss' in q[2]),(0,True));test('manifest lock mismatch',invoke('lock-check')[0],2)
        manifest.write_text(manifest.read_text().replace('1.2.4','one'));test('invalid version',invoke('check')[0],3);manifest.write_text('name="Demo"\nentry="src/../victim"\n');test('entry traversal rejected',invoke('check')[0],3)
    a.output.write_text(json.dumps(rows,indent=2)+'\n');print(len(rows),sum(r['passed'] for r in rows));return int(not all(r['passed'] for r in rows))
if __name__=='__main__':raise SystemExit(main())

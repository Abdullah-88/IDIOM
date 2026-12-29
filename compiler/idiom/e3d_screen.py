"""E3D typed source namespaces and validated interface projection.
Only repository-owned positive programs are executed. Negative inputs must not
publish C or interface output. No independent object-compilation claim.
"""
from pathlib import Path
import argparse, hashlib, json, os, shutil, subprocess, tempfile
from .__main__ import ROOT, BS, FLAGS


def main():
    p=argparse.ArgumentParser();p.add_argument('--compiler',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    exe=a.compiler.resolve();rows=[]
    env=dict(os.environ,IDIOM_RUNTIME_DIR=str(BS/'user_runtime'),ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1')
    def call(args,cwd,extra=None):
        q=subprocess.run([str(x) for x in args],cwd=cwd,env=dict(env,**(extra or {})),capture_output=True,text=True,timeout=90)
        return q.returncode,q.stdout,q.stderr
    def test(name,observed,expected=True):
        ok=observed==expected;rows.append(dict(case=name,observed=observed,expected=expected,passed=ok));print(('PASS ' if ok else 'FAIL ')+name+(f' {observed!r}' if not ok else ''),flush=True)
    with tempfile.TemporaryDirectory(prefix='idiom-e3d-') as td:
        w=Path(td)
        for name,output in [('types','7\npear\n'),('contracts','5\n105\n')]:
            proj=w/name;shutil.copytree(ROOT/'tests/e3d'/name,proj)
            src=proj/'src/main.idiom';alpha=proj/'src/Alpha.idiom';beta=proj/'src/Beta.idiom'
            baseline={f:f.read_text() for f in (src,alpha,beta)}
            def reset():
                for f,text in baseline.items():f.write_text(text)
            def invoke(*args,more=None):return call([exe,*args],proj,more)
            def native(label,expected):
                out=proj/(label+'.c');q=invoke('emit',str(src),str(out));test(label+' emit',q,(0,'',''))
                if q[0]:return
                for tag,cc,flags in [('gcc','gcc',[]),('clang','clang',[]),('san','clang',['-fsanitize=address,undefined','-fno-omit-frame-pointer'])]:
                    binary=proj/(label+'-'+tag);q=call([cc,*FLAGS,'-O0',*flags,'-I',BS/'user_runtime',out,'-o',binary],proj);test(label+' '+tag+' compile',q,(0,'',''))
                    if q[0]==0:test(label+' '+tag+' runtime',call([binary],proj),(0,expected,''))
            def reject(label,code=None):
                out=proj/'keep.c';out.write_text('KEEP\n');q=invoke('emit',str(src),str(out));test(label,(q[0],q[1],q[2].startswith('IDIOM-S1|') and (code is None or code in q[2]),out.read_text()),(2,'',True,'KEEP\n'));reset()
            native(name,output)
            q=invoke('typed-interfaces');test(name+' typed interface exit',(q[0],q[2]),(0,''))
            if q[0]:continue
            doc=json.loads(q[1]);test(name+' interface schema',doc['format'],'IDIOM-E3D-TYPED-SOURCE-1')
            mods={m['module']:m for m in doc['modules']};aexp={e['name']:e for e in mods['Alpha']['exports']};bexp={e['name']:e for e in mods['Beta']['exports']}
            for mod,f in [('Alpha',alpha),('Beta',beta)]:test(name+' '+mod+' source digest',mods[mod]['source_sha256'],hashlib.sha256(f.read_bytes()).hexdigest())
            test(name+' deterministic interface',invoke('typed-interfaces'),q)
            test(name+' private bodies excluded',not any('body' in str(e['signature']) for m in mods.values() for e in m['exports']))
            if name=='types':
                test('distinct Parcel identity',aexp['Parcel']['identity']!=bexp['Parcel']['identity'])
                test('Alpha property type',aexp['Parcel']['signature']['properties'][0]['type']['name'],'integer')
                test('Beta property type',bexp['Parcel']['signature']['properties'][0]['type']['name'],'string')
                test('generic Holder parameter',aexp['Holder']['signature']['type_parameter'],'T')
                test('Alpha choice payload type',aexp['Result']['signature']['variants'][0]['payload'][0]['type']['name'],aexp['Parcel']['identity'])
                test('Beta choice payload type',bexp['Result']['signature']['variants'][0]['payload'][0]['type']['name'],bexp['Parcel']['identity'])
                test('distinct Found identity',aexp['Result']['signature']['variants'][0]['identity']!=bexp['Result']['signature']['variants'][0]['identity'])
                test('Alpha routine result',aexp['makeParcel']['signature']['result']['name'],aexp['Parcel']['identity'])
                test('Beta routine parameter',bexp['readParcel']['signature']['parameters'][0]['type']['name'],bexp['Parcel']['identity'])
                # Different import visitation order must not change colliding identities.
                lines=baseline[src].splitlines();imports=lines[1:11];src.write_text('\n'.join([lines[0],*imports[5:],*imports[:5],*lines[11:]])+'\n')
                r=invoke('typed-interfaces');test('reordered import projection',r[0],0)
                if r[0]==0:
                    ident=lambda d:{m['module']+'::'+e['name']:e['identity'] for m in d['modules'] for e in m['exports']}
                    test('colliding names stable under graph order',ident(json.loads(r[1])),ident(doc))
                reset()
                src.write_text(baseline[src].replace('readParcel from A taking itemA','readParcel from B taking itemA'));reject('cross-module wrong nominal type')
                src.write_text(baseline[src].replace('choice Found from A taking payload from boxA','choice Found from B taking payload from boxA').replace('contents from boxA','payload from boxA'));reject('wrong choice constructor family')
                src.write_text(baseline[src].replace('when Found from A as itemA','when Found from B as itemA'));reject('wrong match family')
                src.write_text(baseline[src].replace('of type Parcel from A set to','of type Parcel set to',1));reject('ambiguous unqualified type','E3C-NS001')
                src.write_text(baseline[src].replace('    import Parcel from Alpha as A\n',''));reject('missing type import','E3-MOD011')
                src.write_text(baseline[src].replace('Parcel from A set to makeParcel from A','Parcel from Unknown set to makeParcel from A'));reject('invalid type qualifier','E3-MOD011')
                src.write_text(baseline[src].replace('create first of type Parcel from A','create Parcel of type Parcel from A'));reject('colliding local binding fails closed')
                alpha.write_text(baseline[alpha]+baseline[alpha][baseline[alpha].index('    blueprint Parcel'):baseline[alpha].index('    blueprint Holder')]);reject('same-module duplicate blueprint','E3-MOD006')
                alpha.write_text(baseline[alpha].replace('    export Parcel\n',''));reject('private type import','E3-MOD004')
                alpha.write_text(baseline[alpha].replace('generic over T','generic over Parcel').replace('of type T','of type Parcel'));reject('colliding generic binder fails closed','E3C-NS002')
                # Same-type generic instances remain nominally distinct.
                src.write_text(baseline[src].replace('create chosenA of type Result from A','create mutable wrongBox of type Holder from A of integer set to build Holder from A of integer providing\n            payload as 9\n        create otherBox of type Holder from B of integer set to build Holder from B of integer providing\n            payload as 9\n        set wrongBox to otherBox\n        create chosenA of type Result from A'));reject('same-actual generic nominal mismatch')
                # Type projection is not allowed to publish signatures for ill-typed bodies.
                alpha.write_text(baseline[alpha].replace('give back data from p','give back "bad"'));r=invoke('typed-interfaces');test('invalid body blocks interface publication',(r[0],r[1],r[2].startswith('IDIOM-S1|')),(2,'',True));reset()
                r=invoke('typed-interfaces','--library',str(alpha));test('standalone typed library',(r[0],r[2]),(0,''))
                if r[0]==0:test('standalone signature names',[e['name'] for e in json.loads(r[1])['modules'][0]['exports']],list(aexp))
                r=invoke('typed-interfaces','--library',str(src));test('application rejected as library',(r[0],r[1],'E3C-LIB001' in r[2]),(2,'',True))
                # Ownership across colliding record names, independently copied lists.
                src.write_text(baseline[src]+'''        create mutable parcels of type list of Parcel from A set to list of Parcel from A containing first
        create mutable copied of type list of Parcel from A set to parcels
        append first into copied
        show length of parcels
        show length of copied
        show readParcel from A taking item at index 1 in copied
''');native('list_copy','7\npear\n1\n2\n7\n');reset()
            else:
                test('distinct contract identity',aexp['Metric']['identity']!=bexp['Metric']['identity'])
                test('Alpha required method',aexp['Metric']['signature']['requirements'][0]['name'],'measureA')
                test('Beta required method',bexp['Metric']['signature']['requirements'][0]['name'],'measureB')
                test('generic bound resolves Alpha',aexp['scoreA']['signature']['bound'],aexp['Metric']['identity'])
                test('generic bound resolves Beta',bexp['scoreB']['signature']['bound'],bexp['Metric']['identity'])
                src.write_text(baseline[src].replace('scoreA taking first','scoreA taking second'));reject('same-layout cross-contract mismatch')
                beta.write_text(baseline[beta].replace('measureB','measureA'));reject('duplicate method namespace remains unsupported','E3-MOD006')
            test(name+' lock',invoke('lock'),(0,'Wrote idiom.lock\n',''))
            q=invoke('run','--cached','--locked');test(name+' cache miss',(q[0],q[1],'cache miss' in q[2]),(0,output,True))
            q=invoke('run','--cached','--locked');test(name+' cache hit',(q[0],q[1],'cache hit' in q[2]),(0,output,True))
            alpha.write_text(baseline[alpha]+'-- source change\n');q=invoke('check','--locked');test(name+' lock invalidation',(q[0],'E3B-LOCK002' in q[2]),(2,True));reset()
    a.output.write_text(json.dumps(rows,indent=2)+'\n');print(len(rows),sum(r['passed'] for r in rows));return int(not all(r['passed'] for r in rows))

if __name__=='__main__':raise SystemExit(main())

"""E1 feature and CLI regression tests using only repository-owned programs."""
from __future__ import annotations
import argparse,json,os,subprocess,tempfile
from pathlib import Path
from .__main__ import ROOT, BS, FLAGS

def main():
    p=argparse.ArgumentParser();p.add_argument('--compiler',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--expected-version',default='IDIOM 1.0-dev R13-loan-interface-preview');a=p.parse_args();exe=a.compiler.resolve();rows=[]
    env=dict(os.environ,IDIOM_RUNTIME_DIR=str(BS/'user_runtime'),ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1')
    def call(args,cwd,**kw):
        q=subprocess.run(list(map(str,args)),cwd=cwd,env=kw.pop('env',env),capture_output=True,timeout=30,**kw);return (q.returncode,q.stdout.decode('utf8','replace'),q.stderr.decode('utf8','replace'))
    def test(label,observed,expected):rows.append({'case':label,'observed':observed,'expected':expected,'pass':observed==expected})
    with tempfile.TemporaryDirectory(prefix='idiom-e1-') as td:
        w=Path(td);hello=ROOT/'examples/positive/01_hello.idiom';bad=ROOT/'tests/e1/boolean_list_wrong_type.idiom'
        test('version',call([exe,'version'],w),(0,a.expected_version+'\n',''))
        q=call([exe,'help'],w);test('help',(q[0], 'idiom build' in q[1],q[2]),(0,True,''))
        test('emit positional',call([exe,hello,w/'legacy.c'],w),(0,'',''))
        test('emit command',call([exe,'emit',hello,w/'new.c'],w),(0,'',''));test('emit equality',(w/'legacy.c').read_bytes()==(w/'new.c').read_bytes(),True)
        test('check valid',call([exe,'check',hello],w),(0,'',''))
        q=call([exe,'check',bad],w);test('check invalid',q,(2,'','IDIOM-S1|S0-T004|4|9\n'))
        dest=w/'path with spaces';test('native build',call([exe,'build',hello,'-o',dest],w),(0,'',''));test('built executable',call([dest],w),(0,'Hello, IDIOM\n',''))
        before=dest.read_bytes();q=call([exe,'build',hello,'-o',dest],w);test('existing executable preserved',(q[0],dest.read_bytes()==before),(3,True))
        q=call([exe,'build',bad,'-o',w/'bad-output'],w);test('no invalid executable publication',(q[0],(w/'bad-output').exists()),(2,False))
        q=call([exe,'build',hello,'-o',w/'cc-failure'],w,env=dict(env,IDIOM_CC='/no/such/compiler'));test('tool failure no publication',(q[0],(w/'cc-failure').exists()),(127,False))
        test('run',call([exe,'run',hello],w),(0,'Hello, IDIOM\n',''))
        test('run arguments exact',call([exe,'run',ROOT/'tests/e1/args.idiom','--','a b','$(echo nope)'],w),(0,'a b\n$(echo nope)\n',''))
        test('wrong run usage',call([exe,'run',hello,'bad'],w),(2,'','IDIOM-S1|S1-CLI001|0|0\n'))
        test('same source output',call([exe,'build',hello,'-o',hello],w),(2,'','IDIOM-S1|S1-CLI002|0|0\n'))
        positives={
            'tests/e1/boolean_lists.idiom':'true\nfalse\n2\nfalse\n',
            'tests/e1/boolean_generic.idiom':'true\n',
            'tests/e1/boolean_loop_borrow.idiom':'false\nfalse\n4\n',
            'tests/e1/boolean_move.idiom':'true\nfalse\n',
            'tests/cases/attachments/scalar_boolean.idiom':'true\n',
            'tests/spec_gaps/boolean_list.idiom':'1\n',
        }
        for n,(file,expected) in enumerate(positives.items()):
            src=ROOT/file;c=w/f'feature{n}.c';test(file+' emit',call([exe,'emit',src,c],w),(0,'',''))
            if not c.exists():continue
            for tag,cc,extra in [('gcc','gcc',[]),('clang','clang',[]),('san','clang',['-fsanitize=address,undefined','-fno-omit-frame-pointer'])]:
                out=w/f'f{n}-{tag}';q=call([cc,*FLAGS,'-O0',*extra,'-I',BS/'user_runtime',c,'-o',out],w);test(file+' '+tag+' build',q,(0,'',''))
                if q[0]==0:test(file+' '+tag+' runtime',call([out],w),(0,expected,''))
        test('inherited wrong bool element type',call([exe,'check',ROOT/'tests/cases/attachments/scalar_boolean_bad.idiom'],w),(2,'','IDIOM-S1|S0-T004|3|50\n'))
        test('boolean bounds trap',call([exe,'run',ROOT/'tests/e1/boolean_list_trap.idiom'],w),(70,'','IDIOM-RUNTIME-ERROR: list index out of bounds\n'))
    a.output.write_text(json.dumps(rows,indent=2)+'\n');print(len(rows),sum(x['pass'] for x in rows));return int(not all(x['pass'] for x in rows))
if __name__=='__main__':raise SystemExit(main())

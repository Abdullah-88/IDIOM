"""Exercise the actual emitted worker with a failure at every publication allocation."""
import os,subprocess as sp,sys,tempfile
from pathlib import Path
exe,cc=sys.argv[1:]
root=Path(__file__).resolve().parents[2]
env=dict(os.environ,ASAN_OPTIONS='detect_leaks=0:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1')
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp)
    unit=d/'unit.c'
    sp.run([exe,'emit','--ownership-required',root/'examples/r97/channel.idiom',unit],check=True)
    src=unit.read_text()
    # Count only application payload allocations, never compiler or libc internals.
    start=src.index('struct output97 {')
    end=src.index('static bool graph_section',start)
    probe=r'''
#include <assert.h>
static int attempts97,live97;
static void *allocate97(size_t bytes){
    if(++attempts97==atoi(getenv("FAIL_AT")))return NULL;
    void *ptr=calloc(1,bytes);assert(ptr);live97++;return ptr;
}
static void release97(void *p){
    if(p){assert(live97>0);live97--;free(p);}
}
'''
    body=src[start:end].replace('calloc(1,sizeof *v)','allocate97(sizeof *v)').replace('malloc(len)','allocate97(len)').replace('free(v->text);free(v);','release97(v->text);release97(v);')
    instrumented=src[:start]+probe+body+src[end:]
    instrumented=instrumented.replace('idiom_cleanup();return rc;',r'assert(!live97);fprintf(stderr,"attempts=%d\n",attempts97);idiom_cleanup();return rc;')
    unit.write_text(instrumented)
    for mode in ('-static','-pie','-fsanitize=address,undefined'):
        opts=[mode]+(['-no-pie'] if mode.startswith('-fsanitize') else [])
        sp.run([cc,'-std=c99','-O1','-pthread','-I',root/'bootstrap/user_runtime',*opts,unit,'-lm','-o',d/'program'],check=True)
        def run(k):
            p=sp.run([d/'program','leaf'],capture_output=True,timeout=8,env=dict(env,FAIL_AT=str(k)),check=True)
            assert p.stderr.startswith(b'attempts='),p
            return p.stdout,int(p.stderr.split(b'=')[1])
        success,count=run(0)
        assert count>8 and success==b'parent\n1\nleaf\n0\n'*2+b'leaf\n0\n'
        for k in range(1,count+1):
            assert run(k)==(b'graph publication failed\n',k)
        print('PASS',cc,mode,count,'worker allocation failures, no partial publication or retained payloads')

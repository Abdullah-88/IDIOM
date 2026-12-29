"""Inject a delayed resolver, inspect child reaping and check timeout cleanup."""
from pathlib import Path
import os,sys,subprocess as sp,tempfile
root=Path(__file__).resolve().parents[2]
src=(root/'examples/r84/events.idiom').read_text()
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp)
    f=d/'test.idiom'
    c=d/'test.c'
    cb=d/'observe.c'
    cb.write_text(r'''
#define _POSIX_C_SOURCE 200809L
#include <stdlib.h>
#include <unistd.h>
#include <sys/wait.h>
#include <time.h>
#include <errno.h>
#include <netdb.h>
#include <assert.h>
#include <dirent.h>
static int descriptors(void){
    int count=0;
    DIR *dir=opendir("/proc/self/fd");
    assert(dir);
    while(readdir(dir))count++;
    closedir(dir);
    return count;
}
static int baseline;
static void verify(void){
    struct timespec delay={0,200000000};
    nanosleep(&delay,NULL);
    int status=0;
    assert(waitpid(-1,&status,WNOHANG)==-1&&errno==ECHILD);
    assert(descriptors()==baseline);
}
static void __attribute__((constructor)) observe(void){
    baseline=descriptors();
    assert(!atexit(verify));
}
int __wrap_getaddrinfo(const char *name,const char *port,const struct addrinfo *hints,struct addrinfo **list){
    (void)name;(void)port;(void)hints;(void)list;
    struct timespec delay={0,80000000};
    nanosleep(&delay,NULL);
    return EAI_AGAIN;
}
''')
    env=dict(os.environ,ASAN_OPTIONS='detect_leaks=0:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1')
    for variant,action,expected in [
        ('deadline','await resolution lookup within 5 milliseconds',b'resolution timeout\n'),
        ('cancel','cancel resolution lookup',b'process timeout\n'),
        ('failure','await resolution lookup within 2000 milliseconds',b'resolution failed\n')]:
        f.write_text(src.replace('await resolution lookup showing addresses within 2000 milliseconds',action))
        sp.run([sys.argv[1],'emit','--ownership-required',f,c],check=True,timeout=30)
        sp.run([sys.argv[2],'-std=c99','-O1','-pthread','-fsanitize=address,undefined','-no-pie','-I',root/'bootstrap/user_runtime',c,cb,'-lm','-Wl,--wrap=getaddrinfo','-o',d/'unit'],check=True,timeout=90)
        p=sp.run([d/'unit'],capture_output=True,env=env,timeout=5)
        assert not p.returncode and not p.stderr and p.stdout==expected,p
        print('PASS',variant,'delayed DNS cleanup, child reaped and descriptor count restored')

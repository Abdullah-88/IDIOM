/* S1-BOOT-1-COMPAT-1 candidate, not an admission grant.
 * Build with -DIDIOM_BOOTSTRAP_C='"absolute/path/bootstrap.c"'.
 * The generated IDIOM compiler owns lexing, parsing and core semantics.
 * R59 includes a C extension for file ownership and task-group lowering.
 * POSIX.1-2008 platform dependency; requires separate compatibility approval.
 */
#define _XOPEN_SOURCE 700
#include <sys/stat.h>
#include <unistd.h>
#include <errno.h>
#include <fcntl.h>
#include <sys/wait.h>
#include <limits.h>
#include <dirent.h>
#include <signal.h>
#include <time.h>
#ifndef IDIOM_BOOTSTRAP_C
#error IDIOM_BOOTSTRAP_C must name the generated C99
#endif
#define main idiom_development_main
#include IDIOM_BOOTSTRAP_C
#undef main
#define S1_SOURCE_MAX ((size_t)4194304)
#define S1_OUTPUT_MAX ((size_t)33554432)
/* The compiler runtime memoizes lengths only for managed immutable strings.
 * Copy validated input once so repeated byte access is not quadratic in source size.
 * The caller roots the result before invoking generated compiler code. */
static const char *platform_managed_source(const char *raw) {
    size_t n=strlen(raw);
    char *managed=idiom_alloc(n+1);
    memcpy(managed,raw,n+1);
    return managed;
}
static int platform_error(int rc, const char *code) {
    fprintf(stderr,"IDIOM-S1|%s|0|0\n",code); return rc;
}
static bool platform_same(const char *input, const char *output) {
    if (!strcmp(input,output)) return true;
    char *a=realpath(input,NULL), *b=realpath(output,NULL);
    bool same=a && b && !strcmp(a,b);
    free(a);free(b);
    /* A conservative additional safety check for hard-link aliases. */
    struct stat x,y;
    if (!same && !stat(input,&x) && !stat(output,&y))
        same=x.st_dev==y.st_dev && x.st_ino==y.st_ino;
    return same;
}
static bool platform_utf8(const unsigned char *p,size_t n,bool *nul) {
    /* Frozen runtime validator forbids NUL; UTF-8 itself permits NUL.
       Check each NUL-delimited segment first, then apply the lexer gate. */
    size_t start=0; *nul=false;
    for(size_t i=0;i<n;i++) if(!p[i]) {
        if(!idiom_valid_utf8(p+start,i-start)) return false;
        *nul=true;start=i+1;
    }
    return idiom_valid_utf8(p+start,n-start);
}
/* Publish using a pinned directory descriptor. Never follow a temporary symlink.
 * Directory writers are assumed cooperative, not hostile same-uid processes. */
typedef struct { int fd; char *dir; const char *leaf; } Target;
static bool same_inode(const struct stat *a,const struct stat *b) {return a->st_dev==b->st_dev && a->st_ino==b->st_ino;}
static Target target_open(const char *path) {
    Target t={-1,NULL,NULL}; const char *slash=strrchr(path,'/');
    t.leaf=slash?slash+1:path;size_t n=slash?(size_t)(slash-path):1;if(!n)n=1;
    t.dir=malloc(n+1);if(!t.dir)return t;
    if(slash)memcpy(t.dir,path,n);else t.dir[0]='.';t.dir[n]=0;
    if(*t.leaf && strcmp(t.leaf,".") && strcmp(t.leaf,".."))t.fd=open(t.dir,O_RDONLY|O_DIRECTORY|O_CLOEXEC);
    return t;
}
static bool target_stable(const Target *t) {struct stat a,b;return t->fd>=0&&!fstat(t->fd,&a)&&!stat(t->dir,&b)&&same_inode(&a,&b);}
static bool target_alias(const Target *t,const struct stat *src) {struct stat a;return t->fd>=0&&!fstatat(t->fd,t->leaf,&a,0)&&same_inode(&a,src);}
static int platform_atomic(const Target *t,const struct stat *src,const char *data,size_t n) {
    if(!target_stable(t))return platform_error(3,"S1-IO001");
    if(target_alias(t,src))return platform_error(2,"S1-CLI002");
    char tmp[96];int fd=-1;
    for(unsigned i=0;i<128;i++) {
        int k=snprintf(tmp,sizeof tmp,".idiom-s1-%ld-%u",(long)getpid(),i);
        if(k<0||(size_t)k>=sizeof tmp)return platform_error(3,"S1-IO001");
        if(!strcmp(tmp,t->leaf))continue;
        fd=openat(t->fd,tmp,O_WRONLY|O_CREAT|O_EXCL|O_NOFOLLOW|O_CLOEXEC,0600);
        if(fd>=0)break;
        if(errno!=EEXIST)return platform_error(3,"S1-IO001");
    }
    if(fd<0)return platform_error(3,"S1-IO001");
    struct stat own,entry;
    if(fstat(fd,&own)){close(fd);unlinkat(t->fd,tmp,0);return platform_error(3,"S1-IO001");}
    bool ok=true;size_t off=0;
    while(ok&&off<n) {ssize_t w=write(fd,data+off,n-off);if(w<0&&errno==EINTR)continue;if(w<=0){ok=false;break;}off+=(size_t)w;}
    if(close(fd))ok=false;
    int rc=3;
    if(ok&&target_stable(t)&&!fstatat(t->fd,tmp,&entry,AT_SYMLINK_NOFOLLOW)&&same_inode(&own,&entry)) {
        if(target_alias(t,src))rc=2;
        else if(!renameat(t->fd,tmp,t->fd,t->leaf))return 0;
    }
    if(!fstatat(t->fd,tmp,&entry,AT_SYMLINK_NOFOLLOW)&&same_inode(&own,&entry))unlinkat(t->fd,tmp,0);
    return platform_error(rc,rc==2?"S1-CLI002":"S1-IO001");
}
static int platform_diagnostic(const char *message) {
    /* Exact ASCII single-line contract for known compiler diagnostics;
       unsupported development codes remain visibly unsupported. */
    const char *p=message;
    if(strncmp(p,"IDIOM-S1|",9)) return platform_error(2,"S1-COMPACT-UNSUPPORTED");
    p+=9;size_t code=0;
    while((*p>='A'&&*p<='Z')||(*p>='0'&&*p<='9')||*p=='-'){p++;code++;}
    if(!code||*p++!='|')return platform_error(2,"S1-COMPACT-UNSUPPORTED");
    for(int field=0;field<2;field++) {
        size_t digits=0;while(*p>='0'&&*p<='9'){p++;digits++;}
        if(!digits||(field==0&&*p++!='|'))return platform_error(2,"S1-COMPACT-UNSUPPORTED");
    }
    if(*p=='\n')p++;
    if(*p)return platform_error(2,"S1-COMPACT-UNSUPPORTED");
    const char *style=getenv("IDIOM_DIAGNOSTICS");
    if(style && !strcmp(style,"human")){
        static const struct {const char *id,*hint;} hints[]={
            {"E6B-REF001","A local borrowed resource needs an immutable, explicitly typed name and a single live owner."},
            {"E6B-REF002","Check the live owner, resource family and loan scope. A borrowed owner cannot be consumed or closed."},
            {"E6C-MUTEX001","Check the graph for undeclared, moved, borrowed or repeated mutexes and invalid dependencies."},
            {"E5-ASYNC001","Check request types and arguments. Await or cancel every live handle once before recovery."},
            {"E6C-SCOPE001","Check the channel type, worker argument, receive and join order, and message balance."},
            {"S0-C003","A comparison contract takes two Self parameters and returns boolean."},
            {"S0-C006","Match the contract arity, concrete parameter types and result."},
            {"S0-C007","A comparison requires two values of the same concrete type with a matching implementation."},
            {"S0-T003","Unknown binding. Check spelling and whether the variable is in scope."},
            {"S0-T004","Type mismatch. Check the operands and declared type. Use mathematical(asReal(x)) or mathematical(asInteger(x)) for explicit numeric conversion."},
            {"S0-T008","Integer literal outside the signed 64-bit range."},
            {"S0-P004","Unsupported expression or statement. A range needs a positive step and a loop body."},
            {"S0-P002","Expected an identifier. Choose a distinct name for the index and element."},
            {"S0-P001","Unexpected token. Check delimiters and required keywords."},
            {"S0-L002","Invalid token. Decimal literals require digits on both sides of the point."}
        };
        for(size_t i=0;i<sizeof hints/sizeof hints[0];++i){
            if(strlen(hints[i].id)==code && !strncmp(message+9,hints[i].id,code)){
                char line[24],column[24];
                if(sscanf(message+10+code,"%23[0-9]|%23[0-9]",line,column)==2){
                    fprintf(stderr,"line %s, column %s [%s] %s\n",line,column,hints[i].id,hints[i].hint);
                    return 2;
                }
            }
        }
    }
    fputs(message,stderr);if(p==message||p[-1]!='\n')fputc('\n',stderr);return 2;
}
#include "modules.h"
#include "incremental.h"
#include "effects.h"
#ifndef IDIOM_CAPACITY_ONLY
#include "r61.h"
#include "async78.h"
#else
static char *r59compile(const char *s,bool mode){(void)s;(void)mode;return NULL;}
#endif
/* A private formatter snapshot resolves imports at the original module. */
static const char *r61_format_origin;
static int e6a_report_mode=0;
static int compile_c(int argc,char **argv) {
    if(argc!=3)return platform_error(2,"S1-CLI001");
    if(platform_same(argv[1],argv[2])||(r12_effect_file&&platform_same(r12_effect_file,argv[2])))return platform_error(2,"S1-CLI002");
    /* Open the actual input once, without waiting for a FIFO peer. Validate
     * the opened descriptor, not a pathname stat susceptible to substitution.
     * Retain historical input-symlink semantics for regular target files. */
    int input_fd=open(argv[1],O_RDONLY|O_NONBLOCK|O_CLOEXEC);
    if(input_fd<0)return platform_error(3,"S1-IO001");
    struct stat src;
    if(fstat(input_fd,&src)||!S_ISREG(src.st_mode)){close(input_fd);return platform_error(3,"S1-IO001");}
    FILE *f=fdopen(input_fd,"rb");
    if(!f){close(input_fd);return platform_error(3,"S1-IO001");}
    Target t=target_open(argv[2]);unsigned char *source=NULL;char *merged=NULL,*lock=NULL;E3Graph *graph=NULL;int rc=0;char key[65];bool cache_key=false;char *effect_output=NULL,*extension=NULL;
    if(!t.dir){rc=platform_error(2,"S1-LIM004");goto done;}
    if(target_alias(&t,&src)){rc=platform_error(2,"S1-CLI002");goto done;}
    source=malloc(S1_SOURCE_MAX+1);if(!source){rc=platform_error(2,"S1-LIM004");goto done;}
    size_t n=fread(source,1,S1_SOURCE_MAX+1,f);
    if(ferror(f)){rc=platform_error(3,"S1-IO001");goto done;}
    if(n>S1_SOURCE_MAX){rc=platform_error(2,"S1-LIM001");goto done;}
    if(memchr(source,'\r',n)){rc=platform_error(2,"S1-FMT001");goto done;}
    bool nul;if(!platform_utf8(source,n,&nul)){rc=platform_error(2,"S1-ENC001");goto done;}
    if(nul){fprintf(stderr,"IDIOM-S1|S0-L001|1|1\n");rc=2;goto done;}
    source[n]=0;
    if(e3c_library_mode||e3_has_import((const char *)source)){
        graph=e3_resolve(r61_format_origin?r61_format_origin:argv[1],argv[2],(const char *)source,n,&src,&merged);
        if(!graph){rc=platform_error(2,"E3-LIM001");goto done;}
        if(graph->err||!merged){rc=e3_diagnostic(graph);idiom_cleanup();goto done;}
        idiom_cleanup();
        if(e3c_library_mode){
            /* Compile an exported library closure with an inert entry stub.
             * No source routine may reference or define this artificial main. */
            bool exported=false;for(int i=0;i<graph->ns;i++)if(graph->sym[i].owner==0&&graph->sym[i].exported)exported=true;
            if(!exported){rc=platform_error(2,"E3C-LIB001");goto done;}
            const char *stub="    routine main of type action implements\n        show \"\"\n";
            size_t k=strlen(merged);if(strlen(stub)>S1_SOURCE_MAX-k){rc=platform_error(2,"E3-LIM001");goto done;}memcpy(merged+k,stub,strlen(stub)+1);
        }
    }
    if(e3b_cached||e3b_locked){
        lock=e3b_lock_text(graph,(const char *)source,n);
        if(!lock){rc=platform_error(3,"E3B-LOCK001");goto done;}
        if(e3b_locked&&!e3b_lock_matches(lock)){rc=platform_error(2,"E3B-LOCK002");goto done;}
        if(e3b_cached){cache_key=e3b_key(lock,merged?merged:(const char *)source,key);size_t cached_n=0;char *cached=cache_key?e3b_cache_read(key,&cached_n):NULL;
            if(cached){fprintf(stderr,"idiom: C emission cache hit\n");rc=platform_atomic(&t,&src,cached,cached_n);free(cached);goto done;}
            fprintf(stderr,"idiom: C emission cache miss\n");
        }
    }
    const char *compiler_source=platform_managed_source(merged?merged:(const char *)source);
    idiom_gc_root(&compiler_source,idiom_gc_trace_string);
    if(r12_effect_file||r12_effect_export){
        idiom_record_CompactResult report=idiom_r_compact_compile_mode(compiler_source,false,1);
        if(*report.f_rejection){rc=platform_diagnostic(report.f_rejection);if(graph)e3_origin(graph,report.f_rejection);idiom_cleanup();goto done;}
        idiom_gc_root(&report,idiom_gc_trace_record_CompactResult);
        rc=r12_report(report.f_emitted,r12_effect_file,r12_effect_export?&effect_output:NULL);
        if(rc){idiom_cleanup();goto done;}
        /* The report tree and result roots must not outlive their stack
         * frames. Re-root the same already-resolved source bytes. */
        idiom_cleanup();
        compiler_source=platform_managed_source(merged?merged:(const char *)source);
        idiom_gc_root(&compiler_source,idiom_gc_trace_string);
    }
    idiom_record_CompactResult result;
    if(r12_effect_export)result=(idiom_record_CompactResult){.f_emitted=effect_output,.f_rejection=""};
    else result=e6a_report_mode?idiom_r_compact_compile_mode(compiler_source,false,e6a_report_mode):idiom_r_compact_compile(compiler_source);
    /* An extension may only admit its own closed AST subset. Never replace
       no-escaping checks, external effects, or module resolution. */
    if(!graph&&!r12_effect_file&&!r12_effect_export&&
       (e6a_report_mode==0||e6a_report_mode==1||e6a_report_mode==3||e6a_report_mode==6||e6a_report_mode==7||e6a_report_mode==9)&&
       (*result.f_rejection||e6a_report_mode==9)&&
       (strstr(compiler_source," start task connect at ")||strstr(compiler_source,"TcpListener")||strstr(compiler_source,"TcpResource")||strstr(compiler_source," backed by BufferResource")||strstr(compiler_source,"FileResource")||strstr(compiler_source,"channel"))){
        idiom_gc_root(&result,idiom_gc_trace_record_CompactResult);
        extension=r59compile(compiler_source,e6a_report_mode==1||e6a_report_mode==7||e6a_report_mode==9);
        if(extension)result=(idiom_record_CompactResult){.f_emitted=extension,.f_rejection=""};
#ifndef IDIOM_CAPACITY_ONLY
        else if(*r76_diag&&(strstr(r76_diag,"E6C-MUTEX001")||strstr(r76_diag,"E6B-REF002")||!strcmp(result.f_rejection,"IDIOM-S1|S0-P003|0|0")||!strncmp(result.f_rejection,"IDIOM-S1|E6R-P001|",18)||!strncmp(result.f_rejection,"IDIOM-S1|E5",11)))
            result.f_rejection=r76_diag;
#endif
    }
#ifndef IDIOM_CAPACITY_ONLY
    if(!graph&&!r12_effect_file&&!r12_effect_export&&*result.f_rejection&&
       (e6a_report_mode==0||e6a_report_mode==1||e6a_report_mode==6||e6a_report_mode==7||e6a_report_mode==9)&&
       strstr(compiler_source," of type AsyncFailure then")){
        idiom_gc_root(&result,idiom_gc_trace_record_CompactResult);
        extension=requests78_compile(compiler_source,e6a_report_mode!=0&&e6a_report_mode!=6);
        if(extension)result=(idiom_record_CompactResult){.f_emitted=extension,.f_rejection=""};
        else if(*r76_diag)result.f_rejection=r76_diag;
    }
#endif
    if(*result.f_rejection){rc=platform_diagnostic(result.f_rejection);if(graph)e3_origin(graph,result.f_rejection);}
    else {
        size_t size=strlen(result.f_emitted);
        if(size>S1_OUTPUT_MAX)rc=platform_error(2,"S1-LIM003");
        else if(!size||result.f_emitted[size-1]!='\n'||(size>1&&result.f_emitted[size-2]=='\n')||memchr(result.f_emitted,'\r',size)||!idiom_valid_utf8((const unsigned char *)result.f_emitted,size))rc=platform_error(2,"S1-ABI001");
        else if(platform_same(argv[1],argv[2]))rc=platform_error(2,"S1-CLI002");
        else {
            if(graph)for(int i=0;i<graph->count;i++)if(target_alias(&t,&graph->m[i].st)){rc=platform_error(2,"S1-CLI002");break;}
            if(!rc)rc=platform_atomic(&t,&src,result.f_emitted,size);
            if(!rc&&cache_key&&!e3b_cache_store(key,result.f_emitted,size,&src))fprintf(stderr,"idiom: cache not stored\n");
        }
    }
    idiom_cleanup();
done:
    free(extension);free(effect_output);free(lock);free(merged);if(graph)e3_free(graph);free(source);if(t.fd>=0)close(t.fd);fclose(f);free(t.dir);return rc;
}

/* E1 native toolchain. The generated IDIOM compiler is the only frontend.
 * All external processes receive argv arrays, never shell text. */
static int cli_error(const char *message) { fprintf(stderr,"idiom: %s\n",message); return 3; }
static int cli_usage(void) {
    puts("IDIOM 1.0-dev R102-development\nUsage:\n  idiom export-lifetime SOURCE HEADER TYPE=ID ...\n  idiom workspace check|lint|build|run MANIFEST [OPTIONS]\n  idiom roots check|lint|build|run ENTRY ROOT ... [OPTIONS]\n  idiom borrow-compose FIRST SECOND [MORE ...] OUTPUT\n  idiom emit SOURCE OUTPUT.c\n  idiom semantic [--no-escaping|--expressions|--ownership-required|--resource-signatures|--resource-cfg-check] SOURCE OUTPUT.json\n  idiom effects SOURCE OUTPUT.contract\n  idiom emit|check|build|run --effects CONTRACT [--ownership-required] SOURCE ...\n  idiom emit|check|build|run --semantic-check SOURCE ...\n  idiom emit|check|build|run --no-escaping SOURCE ...\n  idiom emit|check|build|run --ownership-required SOURCE ...\n  idiom SOURCE OUTPUT.c  (compatible positional form)\n  idiom check SOURCE\n  idiom build SOURCE -o EXECUTABLE\n  idiom build --separate SOURCE -o EXECUTABLE\n  idiom run --separate SOURCE [-- ARG ...]\n  idiom borrow-export PROVIDER CONTRACT\n  idiom borrow-use CONTRACT CLIENT check|run|build [OUTPUT]\n  idiom resource-contract STORE OUTPUT ROOT PROVIDER:T=TYPE ...\n  idiom resource-consume STORE CACHE CONTRACT\n  idiom resource-specialize STORE CACHE ROOT NAME:T=FAMILY [...]\n  idiom resource-inspect STORE NAME\n  idiom resource-binary-template SOURCE STORE NAME [DEPENDENCIES...]\n  idiom resource-template SOURCE STORE NAME [DEPENDENCIES...]\n  idiom resource-instantiate CLIENT STORE OUTPUT ROOT NAME:T=FAMILY [...]\n  idiom resource-pack SOURCE STORE NAME [--type=FAMILY] [DEPENDENCY ...]\n  idiom resource-link SOURCE STORE OUTPUT [DEPENDENCY ...]\n  idiom interface-pack DRIVER NEW_DIRECTORY\n  idiom build --interface-only [--ownership-required] SOURCE -o EXECUTABLE\n  idiom run --interface-only [--ownership-required] SOURCE [-- ARG ...]\n  idiom run SOURCE [-- ARG ...]\n  idiom bootstrap SOURCE_ROOT NEW_DIRECTORY\n  idiom new NAME | init NAME | clean\n  idiom add LOCAL_MODULE.idiom | graph [SOURCE]\n  idiom interfaces [SOURCE] | check-module LIBRARY.idiom\n  idiom typed-interfaces [SOURCE] | typed-interfaces --library SOURCE\n  idiom build | check | run [-- ARG ...] (project)\n  idiom build [--cached] [--locked] | run [--cached] [--locked] [-- ARG ...]\n  idiom lock [--update] | lock-check | cache-clean [--separate]\n  idiom test [--individual|--list|--select SUITE.TEST] [--timeout SECONDS] SOURCE [SOURCE ...]\n  idiom test [--individual|--list] [--timeout SECONDS] --discover DIRECTORY\n  idiom check|build|run --ownership-required --project [--locked] [-- ARG ... (run only)]\n  idiom test --ownership-required [test options] SOURCE ...\n  idiom build --separate --project [--locked] [--cached]\n  idiom run --separate --project [--locked] [--cached] [-- ARG ...]\n  idiom review [--ownership-required] SOURCE ...\n  idiom fmt SOURCE [-o OUTPUT] | fmt --check SOURCE | fmt --diff SOURCE\n  idiom lint [--ownership-required] SOURCE | doc [--markdown] [SOURCE] | doc [--markdown] --library SOURCE\n  idiom doctor | version [--verbose]\n  idiom debug --build SOURCE NEW_DIRECTORY\n  idiom debug --breakpoints DIRECTORY | idiom debug --lldb-breakpoints DIRECTORY\n  idiom debug --source DIRECTORY [ROW] | debug --lines DIRECTORY | debug --locate DIRECTORY HEX_ADDRESS\n  idiom format [--check|--diff]\n  idiom debug --gdb-at|--lldb-at DIRECTORY ROW\n  idiom debug --gdb|--lldb DIRECTORY [-- ARG ...]\n  idiom bench --iterations N SOURCE | profile check|run SOURCE [-- ARG ...]\n  idiom help\nEnvironment: IDIOM_RUNTIME_DIR (user runtime headers), IDIOM_STDLIB_DIR (override installed library; empty disables), IDIOM_CC (C compiler executable, default gcc), IDIOM_PURITY_PUBLIC_KEY (explicit trust key for signed concrete-value leaf purity contracts), IDIOM_TIMINGS=1 (opt-in frontend/C99/program timing to stderr).");
    puts("Project commands (diagnose, capture and data conversions may require Python)\n  idiom test | lint | format [--check] | diagnose SOURCE\n  idiom capture SECONDS PROGRAM [ARG ...]\n  idiom data csv-jsonl FILE | data fold | data table-json FILE\n  idiom files DIRECTORY  (native Linux)");
    return 0;
}
static int cli_process(char *const argv[]) {
    pid_t child=fork();
    if(child<0)return cli_error("cannot fork");
    if(!child){execvp(argv[0],argv);fprintf(stderr,"idiom: cannot execute %s: %s\n",argv[0],strerror(errno));_exit(127);}
    int st;pid_t r;do{r=waitpid(child,&st,0);}while(r<0&&errno==EINTR);
    if(r<0)return cli_error("cannot wait for child");
    if(WIFEXITED(st))return WEXITSTATUS(st);
    if(WIFSIGNALED(st))return 128+WTERMSIG(st);
    return 3;
}
static bool cli_runtime(char *out,size_t cap) {
    const char *env=getenv("IDIOM_RUNTIME_DIR");
    if(env&&*env){int n=snprintf(out,cap,"%s",env);return n>=0&&(size_t)n<cap;}
    char exe[PATH_MAX];ssize_t n=readlink("/proc/self/exe",exe,sizeof exe-1);
    if(n<0||(size_t)n>=sizeof exe-1)return false;
    exe[n]=0;char *slash=strrchr(exe,'/');if(!slash)return false;*slash=0;
    /* Installed layout, then repository build/native layout. */
    const char *dirs[]={"../share/idiom/runtime","../../bootstrap/user_runtime","../bootstrap/user_runtime"};
    for(size_t i=0;i<sizeof dirs/sizeof dirs[0];++i){char path[PATH_MAX];int k=snprintf(out,cap,"%s/%s",exe,dirs[i]);if(k<0||(size_t)k>=cap)continue;k=snprintf(path,sizeof path,"%s/idiom_stage0_runtime.h",out);if(k>=0&&(size_t)k<sizeof path&&!access(path,R_OK))return true;}
    return false;
}
/* Opt-in phase timings are developer diagnostics, never compilation inputs. */
static bool cli_timings(void){const char *v=getenv("IDIOM_TIMINGS");return v&&!strcmp(v,"1");}
static void cli_phase(const char *phase,struct timespec start,int status){
    struct timespec end;if(clock_gettime(CLOCK_MONOTONIC,&end))return;
    double ms=(double)(end.tv_sec-start.tv_sec)*1000.0+(double)(end.tv_nsec-start.tv_nsec)/1000000.0;
    fprintf(stderr,"idiom timing: %s %.3f ms status=%d\n",phase,ms,status);
}
static int cli_compile(const char *mode,int argc,char **argv) {
    bool check=!strcmp(mode,"check"), build=!strcmp(mode,"build"), run=!strcmp(mode,"run");
    if((check&&argc!=3)||(build&&(argc!=5||strcmp(argv[3],"-o")))||(run&&(argc<3||(argc>3&&strcmp(argv[3],"--")))))return platform_error(2,"S1-CLI001");
    const char *src=argv[2],*dest=build?argv[4]:NULL;
    char tmp[PATH_MAX],cfile[PATH_MAX],binary[PATH_MAX],runtime[PATH_MAX];
    if(build){
        if(platform_same(src,dest))return platform_error(2,"S1-CLI002");
        struct stat st;if(!lstat(dest,&st))return cli_error("output already exists");
        if(errno!=ENOENT)return cli_error("cannot inspect output");
        Target t=target_open(dest);if(t.fd<0){free(t.dir);return cli_error("output directory unavailable");}
        int k=snprintf(tmp,sizeof tmp,"%s/.idiom-build-XXXXXX",t.dir);close(t.fd);free(t.dir);if(k<0||(size_t)k>=sizeof tmp)return cli_error("output path too long");
    }else{memcpy(tmp,"/tmp/idiom-run-XXXXXX",sizeof "/tmp/idiom-run-XXXXXX");}
    if(!mkdtemp(tmp))return cli_error("cannot create private work directory");
    int a=snprintf(cfile,sizeof cfile,"%s/program.c",tmp),b=snprintf(binary,sizeof binary,"%s/program",tmp);int rc=3;
    if(a<0||b<0||(size_t)a>=sizeof cfile||(size_t)b>=sizeof binary){rmdir(tmp);return cli_error("work path too long");}
    char *emit[]={argv[0],(char *)src,cfile,NULL};struct timespec start;bool timed=cli_timings()&&!clock_gettime(CLOCK_MONOTONIC,&start);rc=compile_c(3,emit);if(timed)cli_phase("frontend",start,rc);
    if(rc||check)goto finish;
    if(!cli_runtime(runtime,sizeof runtime)){rc=cli_error("runtime headers not found; set IDIOM_RUNTIME_DIR");goto finish;}
    char *cc=getenv("IDIOM_CC");if(!cc||!*cc)cc="gcc";
    char *opt=getenv("IDIOM_OPT");
    if(!opt||!*opt)opt="-O2";
    if(strcmp(opt,"-O0")&&strcmp(opt,"-Og")&&strcmp(opt,"-O2")&&strcmp(opt,"-O3")&&strcmp(opt,"-Os")){
        rc=cli_error("invalid IDIOM_OPT");goto finish;
    }
    char *ccargs[]={cc,"-std=c99","-pedantic-errors","-Wall","-Wextra","-Werror","-Wno-unused-function","-pthread",opt,"-I",runtime,cfile,"-lm","-o",binary,NULL};
    /* Avoid option-like relative paths (e.g. directory named '-foo'). */
    if(cfile[0]=='-'||binary[0]=='-'){rc=cli_error("use an absolute output path or ./ prefix");goto finish;}
    timed=cli_timings()&&!clock_gettime(CLOCK_MONOTONIC,&start);rc=cli_process(ccargs);if(timed)cli_phase("c99",start,rc);if(rc)goto finish;
    if(build){if(link(binary,dest))rc=cli_error("cannot publish executable (output exists or filesystem error)");}
    else {
        size_t extra=argc>4?(size_t)(argc-4):0;
        char **args=calloc(extra+2,sizeof *args);if(!args){rc=cli_error("out of memory");goto finish;}
        args[0]=binary;for(size_t i=0;i<extra;i++)args[i+1]=argv[i+4];timed=cli_timings()&&!clock_gettime(CLOCK_MONOTONIC,&start);rc=cli_process(args);if(timed)cli_phase("program",start,rc);free(args);
    }
finish:
    unlink(cfile);unlink(binary);rmdir(tmp);return rc;
}
/* Explicit source checkout: bootstrap always uses the invoked executable, not
 * a hidden older seed. The checkout's shell helper is trusted build code. */
static int cli_bootstrap(int argc,char **argv) {
    if(argc!=4)return platform_error(2,"S1-CLI001");
    char root[PATH_MAX],script[PATH_MAX],exe[PATH_MAX],dest[PATH_MAX];
    if(!realpath(argv[2],root))return cli_error("source checkout unavailable");
    int k=snprintf(script,sizeof script,"%s/tools/bootstrap-native.sh",root);
    if(k<0||(size_t)k>=sizeof script||access(script,R_OK))return cli_error("bootstrap script unavailable");
    ssize_t n=readlink("/proc/self/exe",exe,sizeof exe-1);
    if(n<0||(size_t)n>=sizeof exe-1)return cli_error("cannot locate invoking compiler");
    exe[n]=0;
    if(argv[3][0]=='/')k=snprintf(dest,sizeof dest,"%s",argv[3]);
    else {char cwd[PATH_MAX];if(!getcwd(cwd,sizeof cwd))return cli_error("cannot get working directory");k=snprintf(dest,sizeof dest,"%s/%s",cwd,argv[3]);}
    if(k<0||(size_t)k>=sizeof dest)return cli_error("destination path too long");
    char *args[]={"sh",script,dest,exe,NULL};return cli_process(args);
}
#include "project.h"
#include "project_incremental.h"
#include "separate.h"
#include "developer.h"
/* Explicit shallow discovery, sorted; timeout covers compile and execution.
 * Trusted tests only: process groups are not a sandbox. */
static int cli_test_process(char *const args[],unsigned seconds) {
    if(!seconds)return cli_process(args);
    struct timespec start,now,delay={0,20000000L};
    if(clock_gettime(CLOCK_MONOTONIC,&start))return cli_error("cannot read clock");
    pid_t child=fork();if(child<0)return cli_error("cannot fork test");
    if(!child){if(setpgid(0,0))_exit(127);execvp(args[0],args);_exit(127);}
    if(setpgid(child,child)&&errno!=EACCES&&errno!=ESRCH){kill(child,SIGKILL);while(waitpid(child,NULL,0)<0&&errno==EINTR){}return cli_error("cannot create test process group");}
    for(;;){int st;pid_t got=waitpid(child,&st,WNOHANG);
        if(got==child){if(WIFEXITED(st))return WEXITSTATUS(st);if(WIFSIGNALED(st))return 128+WTERMSIG(st);return 3;}
        if(got<0&&errno!=EINTR)return cli_error("cannot wait for test");
        if(clock_gettime(CLOCK_MONOTONIC,&now)){kill(-child,SIGKILL);while(waitpid(child,NULL,0)<0&&errno==EINTR){}return cli_error("cannot read clock");}
        if(now.tv_sec-start.tv_sec>(time_t)seconds||(now.tv_sec-start.tv_sec==(time_t)seconds&&now.tv_nsec>=start.tv_nsec)){
            kill(-child,SIGKILL);while(waitpid(child,NULL,0)<0&&errno==EINTR){}return 124;}
        nanosleep(&delay,NULL);
    }
}
static int cli_test_compare(const void *a,const void *b){return strcmp(*(char *const *)a,*(char *const *)b);}
/* The checked compiler emits one selection guard for each suite test.
 * Read the generated inventory, compile once, and run each in a fresh process.
 * Generated C is not rewritten. Ordinary test files execute once as before. */
static int cli_test_individual(const char *exe,const char *src,unsigned seconds,size_t *total,size_t *failures,bool list_only,const char *selection,bool strict) {
    char tmp[]="/tmp/idiom-tests-XXXXXX",cfile[PATH_MAX],binary[PATH_MAX],runtime[PATH_MAX];
    if(!mkdtemp(tmp)){++*total;++*failures;return cli_error("cannot create test work directory");}
    snprintf(cfile,sizeof cfile,"%s/program.c",tmp);snprintf(binary,sizeof binary,"%s/program",tmp);
    char *emit[]={(char *)exe,"emit",(char *)src,cfile,NULL};
    char *strict_emit[]={(char *)exe,"emit","--ownership-required",(char *)src,cfile,NULL};
    int status=cli_test_process(strict?strict_emit:emit,seconds),rc=0;
    char *labels[4096];size_t n=0;char *line=NULL;size_t cap=0;FILE *f=NULL;
    if(status)goto failed;
    f=fopen(cfile,"r");if(!f){status=3;goto failed;}
    const char *prefix="if (idiom_test_selected(\"";
    const char *suffix="\")) {";
    while(getline(&line,&cap,f)>=0){
        char *p=line;while(*p==' '||*p=='\t')p++;
        if(strncmp(p,prefix,strlen(prefix)))continue;
        p+=strlen(prefix);char *end=strstr(p,suffix);
        if(!end||end==p||n==4096){status=3;goto failed;}
        if(strcmp(end+strlen(suffix),"\n")){status=3;goto failed;}
        *end=0;unsigned dots=0;
        for(char *q=p;*q;q++){if(*q=='.')dots++;else if(!((*q>='a'&&*q<='z')||(*q>='A'&&*q<='Z')||(*q>='0'&&*q<='9')||*q=='_')){status=3;goto failed;}}
        if(dots!=1){status=3;goto failed;}
        for(size_t j=0;j<n;j++)if(!strcmp(labels[j],p)){status=3;goto failed;}
        labels[n]=strdup(p);if(!labels[n]){status=3;goto failed;}n++;
    }
    if(ferror(f)){status=3;goto failed;}fclose(f);f=NULL;
    if(list_only){
        if(!n)printf("%s\n",src);
        for(size_t j=0;j<n;j++)printf("%s::%s\n",src,labels[j]);
        if(ferror(stdout)){status=3;goto failed;}
        *total+=n?n:1;goto finish;
    }
    if(selection){
        bool found=false;for(size_t j=0;j<n;j++)if(!strcmp(selection,labels[j]))found=true;
        if(!found){fprintf(stderr,"idiom test: no such suite test: %s::%s\n",src,selection);status=2;goto failed;}
    }
    if(!cli_runtime(runtime,sizeof runtime)){status=3;goto failed;}
    char *cc=getenv("IDIOM_CC");if(!cc||!*cc)cc="gcc";
    char *ccargs[]={cc,"-std=c99","-pedantic-errors","-Wall","-Wextra","-Werror","-Wno-unused-function","-pthread","-O2","-I",runtime,cfile,"-lm","-o",binary,NULL};
    status=cli_test_process(ccargs,seconds);if(status)goto failed;
    if(!n){
        char *args[]={binary,NULL};status=cli_test_process(args,seconds);
        fprintf(stderr,"idiom test: %s (exit %d): %s\n",status?"FAIL":"PASS",status,src);++*total;if(status){++*failures;rc=1;}
    }
    for(size_t j=0;j<n;j++){
        if(selection&&strcmp(selection,labels[j]))continue;
        char *args[]={binary,"--idiom-test-select",labels[j],NULL};status=cli_test_process(args,seconds);
        fprintf(stderr,"idiom test: %s (exit %d): %s::%s\n",status?"FAIL":"PASS",status,src,labels[j]);++*total;if(status){++*failures;rc=1;}
    }
    goto finish;
failed:
    fprintf(stderr,"idiom test: FAIL (exit %d): %s [build or inventory]\n",status,src);++*total;++*failures;rc=1;
finish:
    if(f)fclose(f);
    free(line);
    for(size_t j=0;j<n;j++)free(labels[j]);
    unlink(cfile);unlink(binary);rmdir(tmp);return rc;
}
static int cli_test(int argc,char **argv) {
    unsigned seconds=0;int i=2;bool individual=false,list_only=false,strict=false;const char *selection=NULL;
    while(i<argc){
        if(!strcmp(argv[i],"--ownership-required")){if(strict)return platform_error(2,"S1-CLI001");strict=true;i++;continue;}
        if(!strcmp(argv[i],"--individual")){if(individual||list_only||selection)return platform_error(2,"S1-CLI001");individual=true;i++;continue;}
        if(!strcmp(argv[i],"--list")){if(individual||list_only||selection)return platform_error(2,"S1-CLI001");list_only=true;i++;continue;}
        if(!strcmp(argv[i],"--select")){if(individual||list_only||selection||i+1>=argc||!argv[i+1][0]||argv[i+1][0]=='-')return platform_error(2,"S1-CLI001");selection=argv[i+1];i+=2;continue;}
        if(!strcmp(argv[i],"--timeout")){
            if(seconds||i+1>=argc||!argv[i+1][0])return platform_error(2,"S1-CLI001");
            const char *p=argv[i+1];for(;*p;p++)if(*p<'0'||*p>'9')return platform_error(2,"S1-CLI001");
            errno=0;unsigned long value=strtoul(argv[i+1],NULL,10);if(errno||value<1||value>3600)return platform_error(2,"S1-CLI001");seconds=(unsigned)value;i+=2;continue;
        }
        break;
    }
    if(i>=argc||(selection&&(argc-i!=1||!strcmp(argv[i],"--discover"))))return platform_error(2,"S1-CLI001");
    if(argv[i][0]=='-'&&strcmp(argv[i],"--discover"))return platform_error(2,"S1-CLI001");
    char *paths[256];size_t count=0;bool discovered=!strcmp(argv[i],"--discover");int rc=0;
    if(discovered){
        if(i+2!=argc)return platform_error(2,"S1-CLI001");
        struct stat st;if(lstat(argv[i+1],&st)||!S_ISDIR(st.st_mode))return cli_error("invalid test directory");
        DIR *dir=opendir(argv[i+1]);if(!dir)return cli_error("cannot open test directory");
        struct dirent *entry;const char *suffix=".test.idiom";size_t slen=strlen(suffix);
        for(;;){errno=0;entry=readdir(dir);if(!entry){if(errno)rc=cli_error("cannot read test directory");break;}
            size_t len=strlen(entry->d_name);if(len<=slen||strcmp(entry->d_name+len-slen,suffix))continue;
            char path[PATH_MAX];int k=snprintf(path,sizeof path,"%s/%s",argv[i+1],entry->d_name);
            if(k<0||(size_t)k>=sizeof path||lstat(path,&st)||!S_ISREG(st.st_mode)||count==256){rc=cli_error("invalid discovered test or test limit exceeded");break;}
            paths[count]=strdup(path);if(!paths[count]){rc=cli_error("out of memory");break;}count++;
        }
        closedir(dir);if(!rc&&!count)rc=cli_error("no .test.idiom files found");if(rc)goto finish;
        qsort(paths,count,sizeof paths[0],cli_test_compare);
    }else {if(argc-i>256)return platform_error(2,"S1-CLI001");for(;i<argc;i++)paths[count++]=argv[i];}
    char exe[PATH_MAX];ssize_t n=readlink("/proc/self/exe",exe,sizeof exe-1);
    if(n<0||(size_t)n>=sizeof exe-1){rc=cli_error("cannot locate invoking compiler");goto finish;}
    exe[n]=0;size_t failures=0,total=0;
    for(size_t j=0;j<count;j++){
        if(individual||list_only||selection){(void)cli_test_individual(exe,paths[j],seconds,&total,&failures,list_only,selection,strict);continue;}
        total++;
        char *args[]={exe,"run",paths[j],NULL};char *strict_args[]={exe,"run","--ownership-required",paths[j],NULL};int status=cli_test_process(strict?strict_args:args,seconds);
        fprintf(stderr,"idiom test: %s (exit %d): %s\n",status?"FAIL":"PASS",status,paths[j]);if(status)failures++;
    }
    if(!list_only){fprintf(stderr,"idiom test: %zu/%zu passed\n",total-failures,total);}
    rc=failures?1:0;
finish:
    if(discovered){for(size_t j=0;j<count;j++)free(paths[j]);}
    return rc;
}

#ifndef IDIOM_CAPACITY_ONLY
#include "r61_link.h"
#include "bounds100.h"
#include "templates79.h"
#include "contracts94.h"
#include "roots95.h"
#endif
#include "r72.h"
#include "project74.h"
#include "project75.h"
#include "lifetime102.h"
int main(int argc,char **argv) {
    if(argc>=2&&!strcmp(argv[1],"export-lifetime"))return export_lifetime102(argc,argv);
    if(argc==2&&!strcmp(argv[1],"test"))return r75project(true,false);
    if(argc==2&&!strcmp(argv[1],"format"))return r75project(false,false);
    if(argc==3&&!strcmp(argv[1],"format")&&!strcmp(argv[2],"--diff"))return r75project(false,true);
    if(argc==2&&!strcmp(argv[1],"lint"))return project74_check(false);
    if(argc==3&&!strcmp(argv[1],"format")&&!strcmp(argv[2],"--check"))return project74_check(true);
    if(argc==4&&!strcmp(argv[1],"data")&&!strcmp(argv[2],"table-json"))return r73_native_tool(argv[3]);
    if(argc==3&&!strcmp(argv[1],"files"))return r72_files(argv[2]);
    if(argc>1&&(!strcmp(argv[1],"capture")||!strcmp(argv[1],"data")||!strcmp(argv[1],"diagnose")||!strcmp(argv[1],"format")||(argc==2&&(!strcmp(argv[1],"lint")||!strcmp(argv[1],"test")||!strcmp(argv[1],"fmt")))||(argc==3&&!strcmp(argv[1],"fmt")&&!strcmp(argv[2],"--check"))))return r72_tools(argc,argv);
#ifndef IDIOM_CAPACITY_ONLY
    if(argc>=2&&!strcmp(argv[1],"workspace"))return workspace96(argc,argv);
    if(argc>=2&&!strcmp(argv[1],"roots"))return roots95(argc,argv);
    if(argc>=2&&!strcmp(argv[1],"borrow-compose"))return compose95(argc,argv);
    if(argc>=2&&!strcmp(argv[1],"specialize-bound")){
        int end=3;
        while(end<argc&&strcmp(argv[end],"--"))end++;
        if(end+1>=argc||(strcmp(argv[end+1],"borrow-export")&&strcmp(argv[end+1],"resource-binary-template")))
            return cli_error("expected specialize-bound ARCHIVE [INTEGERS...] -- borrow-export|resource-binary-template ...");
        bound100=evaluate100(argv[2],end-3,argv+3);
        if(bound100<0)return cli_error("invalid binary expression or bindings");
        argv+=end;argc-=end;
    }
    if(argc>=2&&(!strcmp(argv[1],"borrow-export")||!strcmp(argv[1],"borrow-use")))return borrow94(argc,argv);
    if(argc>=2&&!strcmp(argv[1],"resource-contract"))return contract81(argc,argv);
    if(argc>=2&&!strcmp(argv[1],"resource-consume"))return consume81(argc,argv);
    if(argc>=2&&!strcmp(argv[1],"resource-resolve"))return resolve90(argc,argv);
    if(argc>=2&&!strcmp(argv[1],"resource-specialize"))return specialize80(argc,argv);
    if(argc>=2&&!strcmp(argv[1],"resource-inspect"))return inspect79(argc,argv);
    if(argc>=2&&!strcmp(argv[1],"resource-binary-template"))return archive79(argc,argv);
    if(argc>=2&&!strcmp(argv[1],"resource-template"))return archive79(argc,argv);
    if(argc>=2&&!strcmp(argv[1],"resource-instantiate"))return instantiate79(argc,argv);
    if(argc>=2&&(!strcmp(argv[1],"resource-pack")||!strcmp(argv[1],"resource-link")))return r60_link(argc,argv);
#endif
    if(argc>=2&&!strcmp(argv[1],"effects")){
        if(argc!=4)return platform_error(2,"S1-CLI001");
        r12_effect_export=true;char *args[]={argv[0],argv[2],argv[3],NULL};return compile_c(3,args);
    }
    if(argc>=3&&(!strcmp(argv[1],"emit")||!strcmp(argv[1],"check")||!strcmp(argv[1],"build")||!strcmp(argv[1],"run"))&&!strcmp(argv[2],"--effects")){
        if(argc<5)return platform_error(2,"S1-CLI001");
        r12_effect_file=argv[3];int at=4;
        if(!strcmp(argv[at],"--ownership-required")){e6a_report_mode=6;at++;}
        if(at>=argc||argv[at][0]=='-')return platform_error(2,"S1-CLI001");
        for(int i=at;i<argc;i++)argv[i-at+2]=argv[i];
        argc=argc-at+2;
        if(!strcmp(argv[1],"emit")){if(argc!=4)return platform_error(2,"S1-CLI001");char *args[]={argv[0],argv[2],argv[3],NULL};return compile_c(3,args);}
        return cli_compile(argv[1],argc,argv);
    }
    if(argc>=2&&!strcmp(argv[1],"interface-pack")){
        if(argc!=4)return platform_error(2,"S1-CLI001");
        r11_pack_dir=argv[3];char *a[]={argv[0],"run","--separate",argv[2],NULL};return e3n_cli(4,a);
    }
    if(argc>=3&&(!strcmp(argv[1],"build")||!strcmp(argv[1],"run"))&&!strcmp(argv[2],"--interface-only")){
        r11_interface_mode=true;
        if(argc>3&&!strcmp(argv[3],"--ownership-required")){e6a_report_mode=6;for(int i=3;i<argc;i++)argv[i]=argv[i+1];argc--;}
        return e3n_cli(argc,argv);
    }
    if(argc>=2&&!strcmp(argv[1],"debug"))return r10_debug(argc,argv);
    if(argc>=2&&!strcmp(argv[1],"review"))return batch81(argc,argv);
    if(argc>=2&&!strcmp(argv[1],"fmt"))return r9_format(argc,argv);
    if(argc>=2&&!strcmp(argv[1],"lint"))return r9_lint(argc,argv);
    if(argc>=2&&!strcmp(argv[1],"doc"))return r9_doc(argc,argv);
    if(argc==2&&!strcmp(argv[1],"doctor"))return r9_doctor();
    if(argc>=2&&!strcmp(argv[1],"bench"))return r9_bench(argc,argv);
    if(argc>=2&&!strcmp(argv[1],"profile"))return r9_profile(argc,argv);
    if(argc==3&&!strcmp(argv[1],"version")&&!strcmp(argv[2],"--verbose"))return r9_version(true);
    if(argc>=4&&(!strcmp(argv[1],"build")||!strcmp(argv[1],"run"))&&!strcmp(argv[2],"--separate")&&!strcmp(argv[3],"--project"))return r9_separate_project(argc,argv);
    if(argc>=3&&(!strcmp(argv[1],"build")||!strcmp(argv[1],"run"))&&!strcmp(argv[2],"--separate"))return e3n_cli(argc,argv);
    if(argc>=2&&!strcmp(argv[1],"semantic")){int at=2;e6a_report_mode=1;if(argc>2&&!strcmp(argv[2],"--no-escaping")){at++;e6a_report_mode=2;}else if(argc>2&&!strcmp(argv[2],"--expressions")){at++;e6a_report_mode=5;}else if(argc>2&&!strcmp(argv[2],"--ownership-required")){at++;e6a_report_mode=7;}else if(argc>2&&!strcmp(argv[2],"--resource-signatures")){at++;e6a_report_mode=8;}else if(argc>2&&!strcmp(argv[2],"--resource-cfg-check")){at++;e6a_report_mode=9;}if(argc!=at+2)return platform_error(2,"S1-CLI001");char *args[]={argv[0],argv[at],argv[at+1],NULL};return compile_c(3,args);}
    /* Strict project mode deliberately bypasses the C-emission cache. The
     * lock, when requested, is checked on the same merged input as the gate. */
    if(argc>=4&&(!strcmp(argv[1],"check")||!strcmp(argv[1],"build")||!strcmp(argv[1],"run"))&&!strcmp(argv[2],"--ownership-required")&&!strcmp(argv[3],"--project")){
        int at=4;bool run=!strcmp(argv[1],"run");
        if(at<argc&&!strcmp(argv[at],"--locked")){e3b_locked=true;at++;}
        if(at<argc&&(!run||strcmp(argv[at],"--")))return platform_error(2,"S1-CLI001");
        e6a_report_mode=6;
        for(int i=at;i<argc;i++)argv[i-at+2]=argv[i];
        return e3_project(argv[1],argc-at+2,argv);
    }
    /* Explicit-file analysis gates: validate and analyze the same concrete AST
     * before native emission. Deliberately not combined with project cache flags. */
    if(argc>=3&&(!strcmp(argv[1],"emit")||!strcmp(argv[1],"check")||!strcmp(argv[1],"build")||!strcmp(argv[1],"run"))&&(!strcmp(argv[2],"--semantic-check")||!strcmp(argv[2],"--no-escaping")||!strcmp(argv[2],"--ownership-required"))){
        e6a_report_mode=!strcmp(argv[2],"--ownership-required")?6:(!strcmp(argv[2],"--no-escaping")?4:3);
        if(argc<4)return platform_error(2,"S1-CLI001");
        for(int i=2;i<argc;i++){argv[i]=argv[i+1];}
        argc--;
        if(!strcmp(argv[1],"emit")){if(argc!=4)return platform_error(2,"S1-CLI001");char *args[]={argv[0],argv[2],argv[3],NULL};return compile_c(3,args);}
        return cli_compile(argv[1],argc,argv);
    }
    if(argc>=2&&!strcmp(argv[1],"test"))return cli_test(argc,argv);
    if(argc>=2&&!strcmp(argv[1],"lock")){if(argc==2||(argc==3&&!strcmp(argv[2],"--update")))return e3b_lock_command(false,argc==3);return platform_error(2,"S1-CLI001");}
    if(argc==2&&!strcmp(argv[1],"lock-check"))return e3b_lock_command(true,false);
    if(argc==3&&!strcmp(argv[1],"cache-clean")&&!strcmp(argv[2],"--separate"))return r9_cache_clean();
    if(argc==2&&!strcmp(argv[1],"cache-clean"))return e3b_cache_clean();
    if(argc>=3&&(!strcmp(argv[1],"build")||!strcmp(argv[1],"run")||!strcmp(argv[1],"check"))&&(!strcmp(argv[2],"--cached")||!strcmp(argv[2],"--locked")))return e3b_project_flags(argc,argv);

    if(argc>=2&&!strcmp(argv[1],"add")){if(argc!=3)return platform_error(2,"S1-CLI001");return e3_vendor(argv[2]);}
    if(argc>=2&&!strcmp(argv[1],"typed-interfaces")){if(argc==2&&e3_manifest())return e3d_print_typed_interfaces(e3b_entry,false);if(argc==3)return e3d_print_typed_interfaces(argv[2],false);if(argc==4&&!strcmp(argv[2],"--library"))return e3d_print_typed_interfaces(argv[3],true);return platform_error(2,"S1-CLI001");}
    if(argc>=2&&!strcmp(argv[1],"interfaces")){if(argc==2&&e3_manifest())return e3c_print_interfaces(e3b_entry);if(argc==3)return e3c_print_interfaces(argv[2]);return platform_error(2,"S1-CLI001");}
    if(argc>=2&&!strcmp(argv[1],"check-module")){if(argc!=3)return platform_error(2,"S1-CLI001");e3c_library_mode=true;return cli_compile("check",argc,argv);}
    if(argc>=2&&!strcmp(argv[1],"graph")){if(argc==2&&e3_manifest())return e3_print_graph(e3b_entry);if(argc==3)return e3_print_graph(argv[2]);return platform_error(2,"S1-CLI001");}
    if(argc>=2&&!strcmp(argv[1],"new")){if(argc!=3||!e3_valid_name(argv[2]))return platform_error(2,"S1-CLI001");if(mkdir(argv[2],0755)||chdir(argv[2]))return cli_error("cannot create project directory");return e3_init(argv[2]);}
    if(argc>=2&&!strcmp(argv[1],"init")){if(argc!=3)return platform_error(2,"S1-CLI001");return e3_init(argv[2]);}
    if(argc>=2&&((argc==2&&(!strcmp(argv[1],"build")||!strcmp(argv[1],"check")||!strcmp(argv[1],"clean")))||(!strcmp(argv[1],"run")&&(argc==2||!strcmp(argv[2],"--")))))return e3_project(argv[1],argc,argv);
    if(argc>=2&&!strcmp(argv[1],"bootstrap"))return cli_bootstrap(argc,argv);
    if(argc==2&&(!strcmp(argv[1],"help")||!strcmp(argv[1],"--help")||!strcmp(argv[1],"-h")))return cli_usage();
    if(argc==2&&(!strcmp(argv[1],"version")||!strcmp(argv[1],"--version")))return r9_version(false);
    if(argc>=2&&!strcmp(argv[1],"emit")){if(argc!=4)return platform_error(2,"S1-CLI001");char *args[]={argv[0],argv[2],argv[3],NULL};return compile_c(3,args);}
    if(argc>=2&&(!strcmp(argv[1],"check")||!strcmp(argv[1],"build")||!strcmp(argv[1],"run")))return cli_compile(argv[1],argc,argv);
    return compile_c(argc,argv);
}

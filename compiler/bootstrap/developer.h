/* R9 bounded native developer commands. Native frontend is the sole semantic
 * authority. Formatter normalizes safe inter-token spacing and verifies native C99 equivalence. */
#define IDIOM_VERSION "IDIOM 1.0-dev R102-development"
#define IDIOM_CORE_SHA "aa0eb93599a2a29f776ff1f45152da381145d4b4f3d63068b271d55bd6bc47de"
static int r9_version(bool verbose){
    puts(IDIOM_VERSION);
    if(verbose){size_t n;char h[65];char *exe=e3b_read_file("/proc/self/exe",32*1024*1024,&n,true,false);if(!exe)return cli_error("cannot fingerprint executable");e3b_digest(exe,n,h);free(exe);
        printf("core-source-sha256: %s\nexecutable-sha256: %s\ntarget: linux-x86_64\nbackend: C99\nbuild-toolchain: %s\nseparate-abi: 1\nrelease: development-preview\n",IDIOM_CORE_SHA,h,__VERSION__);}
    return 0;
}
static int r9_doctor(void){
    char runtime[PATH_MAX],p[PATH_MAX];int bad=0;puts(IDIOM_VERSION);
    if(!cli_runtime(runtime,sizeof runtime)){puts("runtime: missing");bad++;}
    else{printf("runtime: %s\n",runtime);for(size_t i=0;i<sizeof e3n_runtime_pins/sizeof e3n_runtime_pins[0];i++){
        size_t n;char hash[65];char *raw=NULL;if(e3_path(p,runtime,e3n_runtime_pins[i].name,""))raw=e3b_read_file(p,S1_OUTPUT_MAX,&n,false,false);
        bool ok=false;if(raw){e3b_digest(raw,n,hash);ok=!strcmp(hash,e3n_runtime_pins[i].sha);free(raw);}printf("runtime %s: %s\n",e3n_runtime_pins[i].name,ok?"OK":"FAIL");if(!ok)bad++;}}
    const char *env=getenv("IDIOM_STDLIB_DIR");if(env&&!*env)puts("stdlib: disabled by environment");else{char stdlib[PATH_MAX];const char *found=e3_stdlib_directory(stdlib,sizeof stdlib);bool ok=found&&e3_directory(found);printf("stdlib: %s\n",ok?found:"not found");if(!ok)bad++;}
    char *cc=getenv("IDIOM_CC");if(!cc||!*cc)cc="gcc";printf("C compiler: %s\n",cc);fflush(stdout);char *args[]={cc,"--version",NULL};if(cli_process(args))bad++;
    /* A real compile/link/execute smoke test checks compiler, linker, and runtime. */
    if(!bad){char work[]="/tmp/idiom-doctor-XXXXXX",src[PATH_MAX];if(!mkdtemp(work))bad++;else{
        if(!e3_path(src,work,"health.idiom","")||!e3_create_file(src,"module Health contains\n    routine main of type action implements\n        show \"IDIOM doctor: native smoke OK\"\n"))bad++;
        else{char *a[]={"idiom","run",src,NULL};if(cli_compile("run",3,a))bad++;}e3n_remove_work(work);}}
    printf("doctor: %s\n",bad?"FAIL":"OK");return bad?3:0;
}
static int r9_format(int argc,char **argv){
    bool diff=argc==4&&!strcmp(argv[2],"--diff");
    bool check=diff||(argc==4&&!strcmp(argv[2],"--check"));if(!check&&argc!=3&&argc!=5)return platform_error(2,"S1-CLI001");
    if(argc==5&&strcmp(argv[3],"-o"))return platform_error(2,"S1-CLI001");
    const char *source=argv[check?3:2];size_t n;char *raw=e3b_read_file(source,S1_SOURCE_MAX,&n,false,false);if(!raw)return cli_error("cannot read regular source");
    bool nul=false;if(!platform_utf8((const unsigned char*)raw,n,&nul)||nul||memchr(raw,'\r',n)){free(raw);return cli_error("fmt requires LF UTF-8 source");}
    char *formatted=malloc(n+2);if(!formatted){free(raw);return cli_error("out of memory");}
    size_t used=0,start=0;while(start<n){size_t end=start;while(end<n&&raw[end]!='\n')end++;size_t trim=end;while(trim>start&&(raw[trim-1]==' '||raw[trim-1]=='\t'))trim--;
        size_t at=start;while(at<trim&&raw[at]==' ')formatted[used++]=raw[at++];
        bool quoted=false,escaped=false;while(at<trim){char c=raw[at++];
            if(quoted){formatted[used++]=c;if(escaped)escaped=false;else if(c=='\\')escaped=true;else if(c=='"')quoted=false;continue;}
            if(c=='"'){quoted=true;formatted[used++]=c;continue;}
            if(c=='-'&&at<trim&&raw[at]=='-'){formatted[used++]=c;memcpy(formatted+used,raw+at,trim-at);used+=trim-at;break;}
            formatted[used++]=c;if(c==' ')while(at<trim&&raw[at]==' ')at++;
        }
        formatted[used++]='\n';
        start=end+1;
    }formatted[used]=0;
    char work[]="/tmp/idiom-fmt-XXXXXX",src[PATH_MAX],a[PATH_MAX],b[PATH_MAX];int rc=3;bool made=mkdtemp(work)!=NULL;
    if(!made||!e3_path(src,work,"unit.idiom","")||!e3_path(a,work,"original.c","")||!e3_path(b,work,"formatted.c",""))goto finish;
    if(!e3n_write(src,raw,n))goto finish;
    r61_format_origin=source;
    char *args[]={argv[0],src,a,NULL};rc=compile_c(3,args);if(rc)goto finish;
    rc=3;if(unlink(src)||!e3n_write(src,formatted,used))goto finish;
    args[2]=b;rc=compile_c(3,args);if(rc)goto finish;
    size_t an,bn;char *aa=e3b_read_file(a,S1_OUTPUT_MAX,&an,false,false),*bb=e3b_read_file(b,S1_OUTPUT_MAX,&bn,false,false);bool same=aa&&bb&&an==bn&&!memcmp(aa,bb,an);free(aa);free(bb);
    if(!same){rc=cli_error("formatter changed native C99");goto finish;}
    if(diff){
        rc=0;
        size_t row=1;
        for(size_t i=0,j=0;i<n&&j<used;row++){
            size_t a=i,b=j;
            while(i<n&&raw[i]!='\n')i++;
            while(j<used&&formatted[j]!='\n')j++;
            if(i-a!=j-b||memcmp(raw+a,formatted+b,j-b)||i==n){
                printf("@@ -%zu +%zu @@\n-%.*s\n",row,row,(int)(i-a),raw+a);
                if(i==n)puts("\\ No newline at end of file");
                printf("+%.*s\n",(int)(j-b),formatted+b);
                rc=1;
            }
            i++;j++;
        }
        if(fflush(stdout))rc=3;
    }
    else if(check){rc=used==n&&!memcmp(raw,formatted,n)?0:1;if(rc)fprintf(stderr,"idiom fmt: canonical whitespace differs\n");}
    else if(argc==5){rc=e3n_write(argv[4],formatted,used)?0:cli_error("format output exists or cannot be created");}
    else rc=fwrite(formatted,1,used,stdout)==used&&!fflush(stdout)?0:3;
finish:r61_format_origin=NULL;if(made)e3n_remove_work(work);free(raw);free(formatted);return rc;
}
static int r9_lint(int argc,char **argv){
    bool strict=argc==4&&!strcmp(argv[2],"--ownership-required");if(argc!=3&&!strict)return platform_error(2,"S1-CLI001");
    const char *source=argv[strict?3:2];size_t n;char *raw=e3b_read_file(source,S1_SOURCE_MAX,&n,false,false);if(!raw)return cli_error("cannot read regular source");
    if(strict)e6a_report_mode=6;
    char *a[]={argv[0],"check",(char *)source,NULL};int rc=cli_compile("check",3,a);if(rc){free(raw);return rc;}
    size_t start=0,line=1;unsigned warnings=0;while(start<n){size_t end=start;while(end<n&&raw[end]!='\n')end++;size_t trim=end;while(trim>start&&(raw[trim-1]==' '||raw[trim-1]=='\t'))trim--;
        bool quote=false,escape=false,leading=true;
        for(size_t i=start;i<trim;i++){
            char c=raw[i];
            if(quote){
                if(escape)escape=false;
                else if(c=='\\')escape=true;
                else if(c=='"')quote=false;
                continue;
            }
            if(c=='-'&&i+1<trim&&raw[i+1]=='-')break;
            if(c!=' ')leading=false;
            if(c=='"')quote=true;
            if(!leading&&c==' '&&i+1<trim&&raw[i+1]==' '){
                printf("%s:%zu:%zu: warning R80-W003: repeated space between tokens\n",source,line,i-start+1);
                warnings++;
                while(i+1<trim&&raw[i+1]==' ')i++;
            }
        }
        if(trim!=end){printf("%s:%zu:%zu: warning R9-W001: trailing horizontal whitespace\n",source,line,trim-start+1);warnings++;}
        start=end+1;line++;}
    if(n&&raw[n-1]!='\n'){printf("%s:%zu: warning R9-W002: missing final newline\n",source,line-1);warnings++;}
    free(raw);printf("lint: %u warning(s)\n",warnings);return warnings?1:0;
}
static int r9_doc(int argc,char **argv){
    /* Both JSON and Markdown derive from the same native typed AST. */
    int at=2;if(at<argc&&!strcmp(argv[at],"--markdown")){e3d_markdown=true;at++;}
    if(argc==at+1)return e3d_print_typed_interfaces(argv[at],false);
    if(argc==at+2&&!strcmp(argv[at],"--library"))return e3d_print_typed_interfaces(argv[at+1],true);
    if(argc==at&&e3_manifest())return e3d_print_typed_interfaces(e3b_entry,false);
    return platform_error(2,"S1-CLI001");
}
static int r9_profile(int argc,char **argv){
    if(argc<4||(strcmp(argv[2],"check")&&strcmp(argv[2],"run")))return platform_error(2,"S1-CLI001");
    if(setenv("IDIOM_TIMINGS","1",1))return cli_error("cannot set timing environment");
    const char *mode=argv[2];argv[1]=argv[0];return cli_compile(mode,argc-1,argv+1);
}
static int r9_bench(int argc,char **argv){
    if(argc!=5||strcmp(argv[2],"--iterations"))return platform_error(2,"S1-CLI001");
    char *end;errno=0;long count=strtol(argv[3],&end,10);if(errno||*end||count<1||count>100)return platform_error(2,"S1-CLI001");
    struct timespec start,finish;double total=0,min=0,max=0;
    for(long i=0;i<count;i++){if(clock_gettime(CLOCK_MONOTONIC,&start))return cli_error("clock unavailable");char *a[]={argv[0],"check",argv[4],NULL};int rc=cli_compile("check",3,a);if(rc)return rc;if(clock_gettime(CLOCK_MONOTONIC,&finish))return cli_error("clock unavailable");double ms=(finish.tv_sec-start.tv_sec)*1000.0+(finish.tv_nsec-start.tv_nsec)/1000000.0;total+=ms;if(i==0||ms<min)min=ms;if(ms>max)max=ms;}
    printf("check benchmark: iterations=%ld min_ms=%.3f mean_ms=%.3f max_ms=%.3f\n",count,min,total/count,max);return 0;
}

static int r9_separate_project(int argc,char **argv){
    if(!e3_manifest())return cli_error("invalid or missing project manifest");
    int at=4;while(at<argc){if(!strcmp(argv[at],"--locked")&&!e3b_locked)e3b_locked=true;
        else if(!strcmp(argv[at],"--cached")&&!r9_unit_cached)r9_unit_cached=true;
        else break;
        at++;}
    bool build=!strcmp(argv[1],"build");if(at<argc&&(build||strcmp(argv[at],"--")))return platform_error(2,"S1-CLI001");
    if(build){if(mkdir(".idiom-build",0755))return cli_error("build directory exists; run idiom clean first");
        if(!e3_create_file(".idiom-build/.owner","IDIOM E3A project build\n")){rmdir(".idiom-build");return cli_error("cannot mark build directory");}
        char *a[]={argv[0],"build","--separate",e3b_entry,"-o",".idiom-build/program",NULL};int rc=e3n_cli(6,a);
        if(rc){unlink(".idiom-build/.owner");rmdir(".idiom-build");}return rc;}
    char **a=calloc((size_t)(argc-at+5),sizeof *a);if(!a)return cli_error("out of memory");
    a[0]=argv[0];a[1]="run";a[2]="--separate";a[3]=e3b_entry;for(int i=at;i<argc;i++)a[i-at+4]=argv[i];
    int rc=e3n_cli(argc-at+4,a);free(a);return rc;
}

/* R10 persistent source-level C debugger bundle. Generated C line locations,
 * not native IDIOM source-level DWARF. No program execution during build. */
#define R10_DEBUG_MARK "IDIOM-R10-DEBUG-C99-1\n"
static int r10_debug(int argc,char **argv){
    if(argc==5&&!strcmp(argv[2],"--build")){
        const char *source=argv[3],*dest=argv[4];char work[PATH_MAX],cfile[PATH_MAX],binary[PATH_MAX],runtime[PATH_MAX],marker[PATH_MAX];
        if(mkdir(dest,0700))return cli_error("debug directory must be new");
        if(!realpath(dest,work)){rmdir(dest);return cli_error("cannot resolve debug directory");}
        int rc=3;
        if(!e3_path(cfile,work,"program.c","")||!e3_path(binary,work,"program","")||!e3_path(marker,work,".owner",""))goto fail;
        char snapshot[PATH_MAX];size_t size=0;
        char *contents=e3b_read_file(source,S1_SOURCE_MAX,&size,false,false);
        bool copied=contents&&e3_path(snapshot,work,"source.idiom","")&&e3n_write(snapshot,contents,size);
        free(contents);if(!copied)goto fail;
        r61_format_origin=source;
        char *emit[]={argv[0],snapshot,cfile,NULL};rc=compile_c(3,emit);
        r61_format_origin=NULL;if(rc)goto fail;
        rc=3;if(!cli_runtime(runtime,sizeof runtime)||!e3n_runtime_copy(runtime,work)){rc=cli_error("debug runtime missing or pin mismatch");goto fail;}
        char *cc=getenv("IDIOM_CC");if(!cc||!*cc)cc="gcc";
        char *args[]={cc,"-std=c99","-pedantic-errors","-Wall","-Wextra","-Werror","-Wno-unused-function","-pthread","-g","-O0","-fno-omit-frame-pointer","-I",work,cfile,"-lm","-o",binary,NULL};
        rc=cli_process(args);if(rc)goto fail;
        if(!e3n_write(marker,R10_DEBUG_MARK,strlen(R10_DEBUG_MARK))){rc=cli_error("cannot mark debug bundle");goto fail;}
        printf("Debug bundle: %s\nGenerated C99 and DWARF executable retained. Extended resource and task statements map to source.idiom. Other code maps to C99.\n",work);return 0;
fail:   e3n_remove_work(work);return rc;
    }
    bool locating=argc==5&&!strcmp(argv[2],"--locate");
    bool listing=argc==4&&!strcmp(argv[2],"--lines");
    bool lldb84=argc==4&&!strcmp(argv[2],"--lldb-breakpoints");
    bool breaks=lldb84||(argc==4&&!strcmp(argv[2],"--breakpoints"));
    bool stop86=argc==5&&(!strcmp(argv[2],"--gdb-at")||!strcmp(argv[2],"--lldb-at"));
    bool source_map=stop86||breaks||(argc==4||argc==5)&&!strcmp(argv[2],"--source");
    unsigned long selected=0;
    if(source_map&&argc==5){
        if(strlen(argv[4])>9||strspn(argv[4],"0123456789")!=strlen(argv[4])||
           !(selected=strtoul(argv[4],NULL,10)))return cli_error("expected a positive source row");
    }
    if(source_map||locating||listing||(argc>=4&&(!strcmp(argv[2],"--gdb")||!strcmp(argv[2],"--lldb"))&&(argc==4||!strcmp(argv[4],"--")))){

        char work[PATH_MAX],binary[PATH_MAX],marker[PATH_MAX];struct stat st;
        if(!realpath(argv[3],work)||!e3_path(binary,work,"program","")||!e3_path(marker,work,".owner",""))return cli_error("invalid debug bundle");
        size_t n;char *mark=e3b_read_file(marker,128,&n,false,true);bool ok=mark&&n==strlen(R10_DEBUG_MARK)&&!memcmp(mark,R10_DEBUG_MARK,n);free(mark);
        if(!ok||lstat(binary,&st)||!S_ISREG(st.st_mode)||access(binary,X_OK))return cli_error("invalid debug bundle");
        if(source_map){
            char path[PATH_MAX];
            if(!e3_path(path,work,"source.idiom",""))return 3;
            char *src=e3b_read_file(path,S1_SOURCE_MAX,&n,false,true);
            if(!src)return cli_error("source snapshot unavailable");
            size_t rows=1;
            for(char *p=src;*p;p++)if(*p=='\n')rows++;
            char **starts=calloc(rows+1,sizeof *starts);
            if(!starts){free(src);return 3;}
            size_t line=1;starts[1]=src;
            for(char *p=src;*p;p++)if(*p=='\n'){*p=0;starts[++line]=p+1;}
            char *code=e3_path(path,work,"program.c","")?e3b_read_file(path,64u<<20,&n,false,true):NULL;
            if(!code){free(starts);free(src);return cli_error("generated code unavailable");}
            int mapped=0;size_t physical=1;
            for(char *p=code;*p;physical++){
                char *end=strchr(p,'\n');if(end)*end=0;
                if(!strncmp(p,"#line ",6)){
                    char *tail=NULL;
                    unsigned long row=strtoul(p+6,&tail,10);
                    const char *next=end?end+1:"";
                    next+=strspn(next," \t");
                    if(*next&&*next!='#'&&*next!='\n'&&(!selected||row==selected)&&row>0&&row<=rows&&!strcmp(tail," \"source.idiom\"")){
                        if(breaks){
                            if(starts[row]){printf(lldb84?"breakpoint set --file source.idiom --line %lu\n":"break source.idiom:%lu\n",row);starts[row]=NULL;mapped++;}
                        }else printf("source.idiom:%lu program.c:%zu %s\n",row,physical+1,starts[row]);if(!breaks)mapped++;
                    }
                }
                if(!end)break;
                p=end+1;
            }
            free(code);free(starts);free(src);
            if(mapped&&stop86){
                char command[128];
                bool llvm=!strcmp(argv[2],"--lldb-at");
                snprintf(command,sizeof command,llvm?"breakpoint set --file source.idiom --line %lu":"break source.idiom:%lu",selected);
                char *args[]={llvm?"lldb":"gdb",llvm?"-o":"-ex",command,llvm?"-o":"-ex","run",llvm?"--":"--args",binary,NULL};
                return cli_process(args);
            }
            return mapped?0:cli_error(selected?"no mappings for selected row":"no IDIOM line directives in this bundle");
        }
        if(locating){
            const char *pc=argv[4];
            if(!strncmp(pc,"0x",2))pc+=2;
            if(!*pc||strlen(pc)>16||strspn(pc,"0123456789abcdefABCDEF")!=strlen(pc))
                return cli_error("expected a static hexadecimal instruction address");
            char *locate[]={"addr2line","-f","-e",binary,argv[4],NULL};
            return cli_process(locate);
        }
        if(listing){
            char *lines[]={"readelf","--debug-dump=decodedline","--wide",binary,NULL};
            return cli_process(lines);
        }
        bool gdb=!strcmp(argv[2],"--gdb");char **args=calloc((size_t)argc+1,sizeof *args);if(!args)return cli_error("out of memory");
        args[0]=gdb?"gdb":"lldb";args[1]=gdb?"--args":"--";args[2]=binary;for(int i=5;i<argc;i++)args[i-2]=argv[i];
        int rc=cli_process(args);free(args);return rc;
    }
    return platform_error(2,"S1-CLI001");
}

/* Isolate per-file frontend state and continue after individual failures. */
static int batch81(int argc,char **argv){
    if(argc<3||(argc==3&&!strcmp(argv[2],"--ownership-required")))return cli_error("review SOURCE ... or review --ownership-required SOURCE ...");
    bool strict=!strcmp(argv[2],"--ownership-required");
    int first=strict?3:2,rc=0;
    for(int i=first;i<argc;i++){
        char *fmt[]={argv[0],"fmt","--check",argv[i],NULL};
        char *lint[]={argv[0],"lint",strict?"--ownership-required":argv[i],strict?argv[i]:NULL,NULL};
        int a=cli_process(fmt),b=cli_process(lint);
        printf("%s fmt=%d lint=%d\n",argv[i],a,b);
        if(a||b)rc=(a>1||b>1||rc>1)?2:1;
    }
    return rc;
}

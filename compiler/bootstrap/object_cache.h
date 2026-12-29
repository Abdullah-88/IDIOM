/* R10 bounded persistent ELF cache. Only a trusted distribution GCC toolchain
 * is cached. Hash the exact preprocessed input and toolchain dependencies.
 * Cooperative filesystem writers; no concurrent toolchain replacement. */
#define R10_OBJ_MAGIC "IDIOM-R10-ELF64-1\n"
#define R10_OBJ_MAX ((size_t)64*1024*1024)
static char r10_toolchain[65];
extern char **environ;
static bool r10_tool_file(E3BSha *s,const char *path){
    char actual[PATH_MAX];struct stat st;
    if(!realpath(path,actual)||stat(actual,&st)||!S_ISREG(st.st_mode)||st.st_uid!=0||(st.st_mode&022))return false;
    size_t n;char *data=e3b_read_file(actual,R10_OBJ_MAX,&n,false,false);if(!data)return false;
    char h[65];e3b_digest(data,n,h);free(data);e3b_sha_add(s,actual,strlen(actual)+1);e3b_sha_add(s,h,65);return true;
}
static bool r10_resolve_program(const char *name,char out[PATH_MAX]){
    if(strchr(name,'/'))return realpath(name,out)!=NULL&&access(out,X_OK)==0;
    const char *path=getenv("PATH");if(!path)return false;
    while(true){const char *end=strchr(path,':');size_t n=end?(size_t)(end-path):strlen(path);char buf[PATH_MAX];
        if(n>=PATH_MAX)return false;
        int k=n?snprintf(buf,sizeof buf,"%.*s/%s",(int)n,path,name):snprintf(buf,sizeof buf,"./%s",name);
        if(k>0&&k<(int)sizeof buf&&access(buf,X_OK)==0&&realpath(buf,out))return true;
        if(!end)return false;
        path=end+1;
    }
}
static int r10_process_in(const char *dir,char *const args[],int output){
    pid_t pid=fork();if(pid<0)return 3;
    if(!pid){if(chdir(dir)||(output>=0&&dup2(output,STDOUT_FILENO)<0))_exit(126);execvp(args[0],args);_exit(127);}
    int st;while(waitpid(pid,&st,0)<0){if(errno!=EINTR)return 3;}return WIFEXITED(st)?WEXITSTATUS(st):3;
}
static char *r10_capture(const char *work,char *const args[]){
    char file[PATH_MAX];if(!e3_path(file,work,"fingerprint.tmp",""))return NULL;
    int fd=open(file,O_WRONLY|O_CREAT|O_EXCL|O_NOFOLLOW|O_CLOEXEC,0600);if(fd<0)return NULL;
    int rc=r10_process_in(work,args,fd);close(fd);size_t n;char *raw=rc?NULL:e3b_read_file(file,1024*1024,&n,false,true);unlink(file);return raw;
}
static bool r10_dependencies(E3BSha *s,const char *work,char *exe){
    if(!r10_tool_file(s,exe))return false;
    /* ldd only on the trusted distribution driver, cc1 and assembler. */
    char *args[]={"/usr/bin/ldd",exe,NULL};char *raw=r10_capture(work,args);if(!raw)return false;
    bool ok=true,any=false;char *save=NULL;
    for(char *line=strtok_r(raw,"\n",&save);line;line=strtok_r(NULL,"\n",&save)){
        while(*line==' '||*line=='\t')line++;
        if(!strncmp(line,"linux-vdso.so.",14))continue;
        char *arrow=strstr(line,"=>"),*p=arrow?arrow+2:line;while(*p==' '||*p=='\t')p++;
        char *end=strpbrk(p," \t");if(end)*end=0;
        if(*p!='/'||!r10_tool_file(s,p)){ok=false;break;}any=true;
    }
    free(raw);return ok&&any;
}
static bool r10_fingerprint(char *cc,const char *work){
    char resolved[PATH_MAX],system[PATH_MAX],cwd[PATH_MAX];
    if((strchr(cc,'/')&&cc[0]!='/')||!r10_resolve_program(cc,resolved)||!realpath("/usr/bin/gcc",system)||strcmp(resolved,system)||!getcwd(cwd,sizeof cwd))return false;
    /* Relative PATH entries, search overrides and dynamic interposition can
     * hide dependencies. Do not cache under these configurations. */
    const char *path=getenv("PATH");if(!path)return false;
    for(const char *p=path;;){if(*p!='/')return false;const char *end=strchr(p,':');if(!end)break;p=end+1;}
    const char *blocked[]={"LD_","GCC_","COMPILER_PATH=","LIBRARY_PATH=","CPATH=","C_INCLUDE_PATH=","GCONV_PATH=","DEPENDENCIES_OUTPUT=","SUNPRO_DEPENDENCIES="};
    for(char **e=environ;*e;e++)for(size_t i=0;i<sizeof blocked/sizeof *blocked;i++)if(!strncmp(*e,blocked[i],strlen(blocked[i])))return false;
    E3BSha s=e3b_sha_init();e3b_sha_add(&s,R10_OBJ_MAGIC,strlen(R10_OBJ_MAGIC));e3b_sha_add(&s,cwd,strlen(cwd)+1);
    for(char **e=environ;*e;e++)e3b_sha_add(&s,*e,strlen(*e)+1);
    size_t n;char *self=e3b_read_file("/proc/self/exe",R10_OBJ_MAX,&n,true,false);if(!self)return false;e3b_sha_add(&s,self,n);free(self);
    if(!r10_dependencies(&s,work,resolved))return false;
    const char *opts[]={"-print-prog-name=cc1","-print-prog-name=as","-print-file-name=specs","-dumpspecs"};
    for(int i=0;i<4;i++){
        char *args[]={resolved,(char *)opts[i],NULL};char *raw=r10_capture(work,args);if(!raw)return false;
        e3b_sha_add(&s,raw,strlen(raw)+1);bool ok=true;
        if(i<3){raw[strcspn(raw,"\r\n")]=0;char tool[PATH_MAX];
            if(i==2){if(strcmp(raw,"specs"))ok=r10_tool_file(&s,raw);}
            else {ok=r10_resolve_program(raw,tool);if(ok&&i==1){char sysas[PATH_MAX];ok=realpath("/usr/bin/as",sysas)&&!strcmp(tool,sysas);}if(ok&&i==0)ok=!strncmp(tool,"/usr/lib",8)&&!strcmp(strrchr(tool,'/')+1,"cc1");if(ok)ok=r10_dependencies(&s,work,tool);}
        }
        free(raw);if(!ok)return false;
    }
    e3b_sha_finish(&s,r10_toolchain);return true;
}
static bool r10_elf(const unsigned char *p,size_t n){
    return n>=64&&!memcmp(p,"\177ELF",4)&&p[4]==2&&p[5]==1&&p[6]==1&&p[16]==1&&p[17]==0&&p[18]==62&&p[19]==0;
}
static bool r10_object_get(const char *key,const char *obj){
    char path[PATH_MAX];if(!e3_path(path,R9_CACHE_DIR,key,".elf"))return false;
    size_t n,magic=strlen(R10_OBJ_MAGIC),head=magic+130;char *raw=e3b_read_file(path,R10_OBJ_MAX+256,&n,false,true),digest[65];if(!raw)return false;
    bool ok=n>head&&!memcmp(raw,R10_OBJ_MAGIC,magic)&&!memcmp(raw+magic,key,64)&&raw[magic+64]=='\n'&&raw[head-1]=='\n';
    if(ok){e3b_digest(raw+head,n-head,digest);ok=!memcmp(raw+magic+65,digest,64)&&r10_elf((unsigned char *)raw+head,n-head);}
    if(ok)ok=e3n_write(obj,raw+head,n-head);
    free(raw);return ok;
}
static void r10_object_put(const char *key,const char *obj){
    size_t n;char *raw=e3b_read_file(obj,R10_OBJ_MAX,&n,false,false);if(!raw)return;
    if(!r10_elf((unsigned char *)raw,n)){free(raw);return;}
    char dest[PATH_MAX],tmp[]=R9_CACHE_DIR "/.object-XXXXXX",digest[65];if(!e3_path(dest,R9_CACHE_DIR,key,".elf")){free(raw);return;}
    int fd=mkstemp(tmp);if(fd<0){free(raw);return;}FILE *f=fdopen(fd,"wb");if(!f){close(fd);unlink(tmp);free(raw);return;}
    e3b_digest(raw,n,digest);bool ok=fprintf(f,"%s%s\n%s\n",R10_OBJ_MAGIC,key,digest)>0&&fwrite(raw,1,n,f)==n;if(fclose(f))ok=false;
    if(ok)(void)link(tmp,dest);
    unlink(tmp);free(raw);
}
static int r10_compile_object(char *cc,const char *work,char *source,char *obj,const char *label){
    if(!r9_unit_cached||!*r10_toolchain)return e3n_compile_object(cc,work,source,obj);
    char pre[PATH_MAX],name[64];const char *base=strrchr(source,'/');base=base?base+1:source;
    int len=snprintf(name,sizeof name,"%s.i",base);if(len<0||len>=(int)sizeof name||!e3_path(pre,work,name,""))return e3n_compile_object(cc,work,source,obj);
    char *args[]={cc,"-std=c99","-pedantic-errors","-Wall","-Wextra","-Werror","-Wno-unused-function","-pthread","-O2","-I",".","-E",(char *)base,"-o",name,NULL};
    if(r10_process_in(work,args,-1))return e3n_compile_object(cc,work,source,obj);
    size_t n;char *raw=e3b_read_file(pre,R10_OBJ_MAX,&n,false,false);if(!raw)return e3n_compile_object(cc,work,source,obj);
    E3BSha s=e3b_sha_init();e3b_sha_add(&s,R10_OBJ_MAGIC,strlen(R10_OBJ_MAGIC));e3b_sha_add(&s,r10_toolchain,65);e3b_sha_add(&s,base,strlen(base)+1);e3b_sha_add(&s,raw,n);free(raw);char key[65];e3b_sha_finish(&s,key);
    bool hit=r10_object_get(key,obj);fprintf(stderr,"idiom ELF cache: %s %s\n",hit?"hit":"miss",label);if(hit)return 0;
    char *obase=strrchr(obj,'/');obase=obase?obase+1:obj;
    char *compile[]={cc,"-std=c99","-pedantic-errors","-Wall","-Wextra","-Werror","-Wno-unused-function","-pthread","-O2","-x","cpp-output","-c",name,"-o",obase,NULL};
    int rc=r10_process_in(work,compile,-1);if(!rc)r10_object_put(key,obj);return rc;
}

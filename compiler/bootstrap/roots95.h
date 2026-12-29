static int compose95(int argc,char **argv){
    if(argc<5)return cli_error("borrow-compose FIRST SECOND [MORE ...] OUTPUT");
    Borrow94 b[2];
    for(int arg=2;arg<argc-1;arg++){
        int i=arg==2?0:1;
        size_t n;char digest[65],*raw=e3b_read_file(argv[arg],sizeof *b,&n,false,false);
        if(!raw||n!=sizeof *b){free(raw);return cli_error("invalid contract size");}
        memcpy(b+i,raw,n);e3b_digest(raw,n-65,digest);free(raw);
        if(memcmp(digest,b[i].digest,65)||!valid94(b+i))return cli_error("invalid contract");
        if(!i)continue;
        if(b[0].width!=b[1].arity)return cli_error("contract arity mismatch");
        for(int k=0;k<b[1].width;k++)b[1].origin[k]=b[0].origin[b[1].origin[k]];
        b[1].arity=b[0].arity;
        b[0]=b[1];
    }
    e3b_digest((char*)(b+1),sizeof *b-65,b[1].digest);
    return valid94(b+1)&&e3n_write(argv[argc-1],(char*)(b+1),sizeof *b)?0:cli_error("cannot publish contract");
}
static int roots95(int argc,char **argv){
    struct stat entry,st;
    if(argc<5||(strcmp(argv[2],"check")&&strcmp(argv[2],"lint")&&strcmp(argv[2],"run")&&strcmp(argv[2],"build"))||
       lstat(argv[3],&entry)||!S_ISREG(entry.st_mode))return cli_error("roots check|lint|build|run ENTRY ROOT ...");
    char dir[]="/tmp/idiom-roots-XXXXXX",target[512]={0},path[4096],out[512];
    if(!mkdtemp(dir))return cli_error("cannot stage project");
    int i=4,rc=1;DIR *d=NULL;struct dirent *e;
    for(;i<argc&&argv[i][0]!='-';i++){
        if(lstat(argv[i],&st)||!S_ISDIR(st.st_mode)||!(d=opendir(argv[i])))goto fail;
        for(;;){
            errno=0;e=readdir(d);if(!e){if(errno)goto fail;break;}
            size_t n=strlen(e->d_name);
            if(n<=6||strcmp(e->d_name+n-6,".idiom"))continue;
            if(snprintf(path,sizeof path,"%s/%s",argv[i],e->d_name)>=(int)sizeof path||
               lstat(path,&st)||!S_ISREG(st.st_mode))goto fail;
            snprintf(out,sizeof out,"%s/%s",dir,e->d_name);
            if(!access(out,F_OK)){rc=cli_error("ambiguous import");goto cleanup;}
            char *raw=e3b_read_file(path,S1_SOURCE_MAX,&n,false,false);
            bool ok=raw&&e3n_write(out,raw,n);free(raw);if(!ok)goto fail;
            if(entry.st_dev==st.st_dev&&entry.st_ino==st.st_ino)strcpy(target,out);
        }
        closedir(d);d=NULL;
    }
    if(!*target)goto fail;
    argv[1]=argv[2];argv[2]=target;
    memmove(argv+3,argv+i,(argc-i+1)*sizeof *argv);
    pid_t child=fork();int status;
    if(!child){execv("/proc/self/exe",argv);_exit(127);}
    if(child<0)goto fail;
    while(waitpid(child,&status,0)<0)if(errno!=EINTR)goto fail;
    rc=WIFEXITED(status)?WEXITSTATUS(status):1;
    goto cleanup;
fail:
    rc=cli_error("invalid project root or entry");
cleanup:
    if(d)closedir(d);
    if((d=opendir(dir))){
        while((e=readdir(d)))unlinkat(dirfd(d),e->d_name,0);
        closedir(d);
    }
    rmdir(dir);return rc;
}

/* Explicit manifest. Resolve inputs beside the manifest and leave output paths
   and the working directory of the user program unchanged. */
typedef struct {
    char *paths[65],*manifests[64];
    bool complete[64];char versions[64][48];
    int count,seen;
} Workspace97;
static bool triple100(const char *p,size_t n,unsigned v[3]){
    for(int i=0;i<3;i++){
        size_t width=0;
        unsigned value=0;
        while(width<n&&p[width]>='0'&&p[width]<='9'){
            if(width>=9)return false;
            value=value*10+(p[width++]-'0');
        }
        if(!width||(width>1&&*p=='0'))return false;
        v[i]=value;
        if(i==2)return width==n;
        if(width>=n||p[width]!='.')return false;
        n-=width+1;p+=width+1;
    }
    return false;
}
static int compare100(const unsigned a[3],const unsigned b[3]){
    for(int i=0;i<3;i++)if(a[i]!=b[i])return a[i]<b[i]?-1:1;
    return 0;
}
static bool matches99(const char *required,const char *actual){
    if(!required)return true;
    size_t n=strlen(required);
    if(n>3&&required[0]=='['&&required[n-1]==')'){
        const char *comma=strchr(required,',');
        unsigned lo[3],hi[3],v[3];
        return comma&&triple100(required+1,(size_t)(comma-required-1),lo)&&
            triple100(comma+1,(size_t)(required+n-2-comma),hi)&&
            triple100(actual,strlen(actual),v)&&compare100(lo,v)<=0&&compare100(v,hi)<0;
    }
    if(n>=3&&required[n-1]=='*'&&required[n-2]=='.')
        return !strncmp(required,actual,n-1)&&actual[n-1]!=0;
    return !strcmp(required,actual);
}
static bool expand97(Workspace97 *w,const char *path,int depth,const char *required){
    char base[PATH_MAX],joined[PATH_MAX];size_t n;
    if(depth>=32||!realpath(path,base))return false;
    for(int k=0;k<w->seen;k++)if(!strcmp(w->manifests[k],base))return w->complete[k]&&matches99(required,w->versions[k]);
    if(w->seen>=64)return false;
    int id=w->seen++;
    if(!(w->manifests[id]=strdup(base)))return false;
    char *raw=e3b_read_file(base,65536,&n,false,false),*state=NULL;
    if(!raw||memchr(raw,0,n)){free(raw);return false;}
    strrchr(base,'/')[1]=0;
    bool entry=false,root=false;
    for(char *row=strtok_r(raw,"\n",&state);row;row=strtok_r(NULL,"\n",&state)){
        n=strlen(row);if(n&&row[n-1]=='\r')row[--n]=0;
        if(!n||row[0]=='#')continue;
        if(depth&&!strncmp(row,"version ",8)){
            char *v=row+8;
            if(*w->versions[id]||!*v||strlen(v)>=48||v[strspn(v,"0123456789.")]||*v=='.'||v[strlen(v)-1]=='.'||strstr(v,".."))goto done;
            strcpy(w->versions[id],v);continue;
        }
        bool dep=!strncmp(row,"dependency ",11);
        const char *tag=!depth&&!entry?"entry ":dep?"dependency ":"root ";
        if(strncmp(row,tag,strlen(tag)))goto done;
        row+=strlen(tag);
        char *version=dep?strstr(row," at version "):NULL;
        if(version){*version=0;version+=12;if(!*version)goto done;}
        if(!*row||*row=='/'||snprintf(joined,sizeof joined,"%s%s",base,row)>=(int)sizeof joined)goto done;
        if(dep){
            if(!expand97(w,joined,depth+1,version))goto done;
        }else{
            if(w->count==65||!(w->paths[w->count]=strdup(joined)))goto done;
            w->count++;
            if(!depth&&!entry)entry=true;
            else root=true;
        }
    }
    w->complete[id]=root&&matches99(required,w->versions[id]);
done:
    free(raw);return w->complete[id];
}
static int workspace96(int argc,char **argv){
    if(argc<4||(argc>4&&argv[4][0]!='-'))return cli_error("workspace check|lint|build|run MANIFEST [OPTIONS]");
    Workspace97 w={0};int rc=1;
    if(expand97(&w,argv[3],0,NULL)){
        char **args=calloc((size_t)argc+68,sizeof *args);
        if(args){
            args[0]=argv[0];args[1]="roots";args[2]=argv[2];
            memcpy(args+3,w.paths,w.count*sizeof *args);
            memcpy(args+3+w.count,argv+4,(argc-4)*sizeof *args);
            rc=roots95(argc+w.count-1,args);free(args);
        }
    }else rc=cli_error("invalid or cyclic workspace dependency");
    for(int k=0;k<w.count;k++)free(w.paths[k]);
    for(int k=0;k<w.seen;k++)free(w.manifests[k]);
    return rc;
}

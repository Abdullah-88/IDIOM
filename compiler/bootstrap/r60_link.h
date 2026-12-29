/* Trusted local store. Each direct edge pins the full child interface.
 * Visit once, verify every edge, link only private snapshots. */
typedef struct {char name[64],hash[65],path[PATH_MAX];bool ready;} R60Unit;
typedef struct {const char *store,*work;int count;char compiler[65];R60Unit units[63];} R60Graph;
static bool r60_name(const char *s){
    return *s&&strlen(s)<64&&strspn(s,"abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_")==strlen(s);
}
static R60Unit *r60_visit(R60Graph *g,const char *name,const char *expected){
    if(!r60_name(name))return NULL;
    for(int i=0;i<g->count;i++){
        R60Unit *u=g->units+i;
        if(!strcmp(name,u->name))return u->ready&&(!expected||!strcmp(u->hash,expected))?u:NULL;
    }
    if(g->count>=63)return NULL;
    R60Unit *u=g->units+g->count++;strcpy(u->name,name);
    char path[PATH_MAX],cc[65],obj[65],id[64],extra;size_t n;
    if(!e3_path(path,g->store,name,".r60"))return NULL;
    char *data=e3b_read_file(path,16384,&n,false,false);
    if(!data)return NULL;
    e3b_digest(data,n,u->hash);
    if(!n||data[n-1]!='\n'||memchr(data,0,n)||(expected&&strcmp(expected,u->hash)))goto fail;
    char *cursor=NULL,*line=strtok_r(data,"\n",&cursor);
    if(!line||sscanf(line,"R60-FILE-1 %63s %64s %64s%c",id,cc,obj,&extra)!=3||strcmp(id,name)||strcmp(cc,g->compiler))goto fail;
    while((line=strtok_r(NULL,"\n",&cursor))){
        char dep[64],hash[65];
        if(sscanf(line,"%63s %64s%c",dep,hash,&extra)!=2||!r60_visit(g,dep,hash))goto fail;
    }
    free(data);
    if(!e3_path(path,g->store,name,".o")||!e3_path(u->path,g->work,name,".o"))return NULL;
    data=e3b_read_file(path,S1_OUTPUT_MAX,&n,false,false);
    if(!data)return NULL;
    e3b_digest(data,n,cc);
    u->ready=!strcmp(cc,obj)&&e3n_write(u->path,data,n);
    free(data);return u->ready?u:NULL;
fail:free(data);return NULL;
}
static int r60_link(int argc,char **argv){
    bool pack=!strcmp(argv[1],"resource-pack");
    if(argc<5||argc>66||(pack&&!r60_name(argv[4])))return cli_error("resource-pack SOURCE STORE NAME [DEPS...] or resource-link SOURCE STORE OUTPUT [DEPS...]");
    int rc=3;size_t n=0,len=0;char work[]="/tmp/idiom-link-XXXXXX";
    char runtime[PATH_MAX],file[PATH_MAX],out[PATH_MAX],shared[PATH_MAX],obj[PATH_MAX],meta[PATH_MAX];
    R60Graph g={.store=argv[3],.work=work};R60Unit *deps[63];
    char *source=NULL,*combined=NULL,*code=NULL,*bytes=NULL,*manifest=NULL;
    if(!mkdtemp(work))return cli_error("temporary directory unavailable");
    if(!cli_runtime(runtime,sizeof runtime)||!e3n_runtime_copy(runtime,work)||
       !e3_path(file,work,"unit.c","")||!e3_path(out,work,"product","")||
       !e3_path(shared,work,"idiom_shared_runtime.c",""))goto done;
    bytes=e3b_read_file("/proc/self/exe",128u<<20,&n,true,false);
    if(!bytes)goto done;
    e3b_digest(bytes,n,g.compiler);free(bytes);bytes=NULL;
    for(int i=5;i<argc;i++)if(!(deps[i]=r60_visit(&g,argv[i],NULL)))goto done;
    source=e3b_read_file(argv[2],S1_SOURCE_MAX,&n,false,false);
    bool nul=false;
    if(!source||!platform_utf8((unsigned char*)source,n,&nul)||nul||memchr(source,'\r',n)||e3_has_import(source))goto done;
    FILE *stream=open_memstream(&combined,&len);if(!stream)goto done;
    fprintf(stream,"%s\n",source);
    for(int i=5;i<argc;i++)fprintf(stream,"    routine %s of type calculation taking inputFile of type FileResource giving back FileResource implements\n        give back inputFile\n",argv[i]);
    if(pack)fprintf(stream,"    routine main of type action implements\n        attempt\n            create original of type FileResource set to read resource open at \"/dev/zero\"\n            create forwarded of type FileResource set to %s taking original\n            show read resource byte at forwarded\n        recover taking failure of type FileResourceFailure then\n            show \"caught\"\n",argv[4]);
    if(fclose(stream)||len>S1_SOURCE_MAX)goto done;
    const char *managed=platform_managed_source(combined);
    idiom_gc_root_node *mark=idiom_gc_root_mark();idiom_gc_root(&managed,idiom_gc_trace_string);
    r60_unit_count=argc-5+(pack?2:1);r60_provider=pack?argv[4]:NULL;
    code=r59compile(managed,false);
    idiom_gc_root_restore(mark);idiom_cleanup();
    if(!code)goto done;
    char *first=strstr(code,"/* R59 BEGIN "),*entry=strstr(code,"\nint main(");
    if(!first||!entry||entry<first)goto done;
    if(pack){
        char *end=strstr(first,"\n/* R59 END */");
        if(!end)goto done;
        end[1]=0;
    }else memmove(first,entry,strlen(entry)+1);
    if(!e3n_write(file,code,strlen(code)))goto done;
    char *cc=getenv("IDIOM_CC");if(!cc||!*cc)cc="gcc";
    char *args[86]={cc,"-std=c99","-pthread","-O2","-DIDIOM_R59_OBJECT","-I",work,file,"-o",out};
    int count=10;
    if(pack)args[count++]="-c";
    else{
        args[count++]=shared;
        for(int i=0;i<g.count;i++)args[count++]=g.units[i].path;
    }
    if(cli_process(args))goto done;
    bytes=e3b_read_file(out,S1_OUTPUT_MAX,&n,false,false);if(!bytes)goto done;
    if(!pack){
        if(e3n_write(argv[4],bytes,n)){
            if(!chmod(argv[4],0755))rc=0;
            else unlink(argv[4]);
        }
        goto done;
    }
    char hash[65];e3b_digest(bytes,n,hash);
    stream=open_memstream(&manifest,&len);if(!stream)goto done;
    fprintf(stream,"R60-FILE-1 %s %s %s\n",argv[4],g.compiler,hash);
    for(int i=5;i<argc;i++)fprintf(stream,"%s %s\n",deps[i]->name,deps[i]->hash);
    if(fclose(stream)||!e3_path(obj,g.store,argv[4],".o")||!e3_path(meta,g.store,argv[4],".r60"))goto done;
    if(e3n_write(obj,bytes,n)){
        if(e3n_write(meta,manifest,len))rc=0;
        else unlink(obj);
    }
done:
    free(source);free(combined);free(code);free(bytes);free(manifest);e3n_remove_work(work);
    return rc?cli_error("resource unit, dependency, runtime or output failed validation"):0;
}

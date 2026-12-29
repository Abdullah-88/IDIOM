/* Trusted local store. Each direct edge pins the full child interface.
 * Visit once, verify every edge, link only private snapshots. */
typedef struct {char name[64],signature[35],hash[65],path[PATH_MAX];bool ready;} R60Unit;
typedef struct {const char *store,*work;int count;char compiler[65];R60Unit units[63];} R60Graph;
static bool r60_name(const char *s){
    return *s&&strlen(s)<64&&strspn(s,"abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_")==strlen(s);
}
/* The first code names the result. Remaining codes are ordered input slots. */
static const char *r62_family(char code){
    switch(code){
    case 'F':return "FileResource";
    case 'S':return "TcpResource";
    case 'L':return "TcpListener";
    case 'I':return "integer";
    default:return "action";
    }
}
static bool r61_signature(const char *sig){

    return *sig&&strchr("FSLA",*sig)&&strlen(sig+1)<=32&&strpbrk(sig+1,"FSLBCT")&&
           strspn(sig+1,"FSLIBCT")==strlen(sig+1);
}
static bool r61_infer(const char *source,const char *name,char sig[35]){
    idiom_gc_root_node *mark=idiom_gc_root_mark();
    const char *managed=platform_managed_source(source);
    idiom_gc_root(&managed,idiom_gc_trace_string);
    idiom_record_CompactResult ast=idiom_r_compact_compile_mode(managed,false,10);
    idiom_gc_root(&ast,idiom_gc_trace_record_CompactResult);
    bool ok=false;
    if(*ast.f_rejection)goto finish;
    idiom_record_NodeTree t=idiom_r_scan_tree(ast.f_emitted);
    idiom_gc_root(&t,idiom_gc_trace_record_NodeTree);
    if(*t.f_error)goto finish;
    R59 r={.tree=t.f_items};
    int root=r59get(&r,0,"root"),rs=r59get(&r,root,"routines"),rid=rs+1;
    if(rs<1||r59count(&r,rs)!=1||strcmp(name,r59str(&r,rid,"name")))goto finish;
    const char *contract=idiom_r_r68_signature(r.tree,rid);
    if(*contract&&strlen(contract)<35){
        strcpy(sig,contract);
        ok=r61_signature(sig);
    }
finish:idiom_gc_root_restore(mark);idiom_cleanup();return ok;
}
/* Only used for type checking. Synthetic bodies are stripped before linking. */
static void r62_input(FILE *f,char code,int j){
    const char *open=code=='F'?"open at \"/dev/zero\"":code=='L'?"listen at 0":"connect at 1";
    fprintf(f,"%screate input%d of type %s set to read resource %s\n",j?"            ":"        ",j,r62_family(code),open);
}
static char r65_base(char c){return c=='B'?'F':c=='C'?'S':c=='T'?'L':c;}
static void r61_stub(FILE *f,const R60Unit *u){
    const char *sig=u->signature;
    fprintf(f,"    routine %s of type %s taking ",u->name,*sig=='A'?"action":"calculation");
    int same=0;
    for(int j=1;sig[j];j++){
        fprintf(f,"%sinput%d of type %s%s",j==1?"":" and ",j,sig[j]==r65_base(sig[j])?"":"borrowed ",r62_family(r65_base(sig[j])));

        if(sig[j]==*sig)same=j;
    }
    if(*sig=='A')fputs(" implements\n        show 0\n",f);
    else{
        fprintf(f," giving back %s implements\n",r62_family(*sig));
        if(!same)r62_input(f,*sig,0);
        fprintf(f,"        give back input%d\n",same);
    }
}
static void r61_entry(FILE *f,const char *name,const char *sig){
    fputs("    routine main of type action implements\n        attempt\n",f);
    for(int j=1;sig[j];j++)if(sig[j]!='I')r62_input(f,r65_base(sig[j]),j);
    if(*sig=='A')fputs("            perform ",f);
    else fprintf(f,"            create forwarded of type %s set to ",r62_family(*sig));
    fprintf(f,"%s taking ",name);
    for(int j=1;sig[j];j++){
        if(j>1)fputs(" and ",f);
        if(sig[j]!='I')fprintf(f,"input%d",j);else fputs("0",f);
    }
    if(*sig!='A')fputs("\n            show read resource close at forwarded",f);
    fputs("\n        recover taking failure of type FileResourceFailure then\n            show \"caught\"\n",f);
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
    if(!line||sscanf(line,"R65-OWNER-5 %63s %64s %64s %34s%c",id,cc,obj,u->signature,&extra)!=4||!r61_signature(u->signature)||strcmp(id,name)||strcmp(cc,g->compiler))goto fail;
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
/* Specialize resource families across mixed parameters. Restrict substitution to
 * signature and local type positions. The compiler checks the concrete body. */
static char *r64_specialize(const char *source,const char *family){
    const char *types[26]={0};
    const char *names[26]={0};size_t lengths[26]={0};
    unsigned count=0,declared=0,used=0;
    const char *bindings=strchr(family,'=')?family:NULL;
    unsigned supplied=0;
    if(bindings){
        for(const char *it=bindings;*it;){
            const char *comma=it+strcspn(it,",");
            const char *eq=memchr(it,'=',(size_t)(comma-it));
            if(!eq||eq==it||eq+1==comma||++supplied>26||(*comma&&!comma[1]))return NULL;
            it=comma+(*comma!=0);
        }
    }
    const char *start=strstr(source,"\n    routine ");
    if(!start)return NULL;
    const char *end=strchr(start+1,'\n');
    if(!end)return NULL;
    const char *mark=strstr(start," generic over ");
    if(!mark||mark>=end)return NULL;
    const char *formal=mark+strlen(" generic over ");
    for(;;){
        if(formal>=end||*formal<'A'||*formal>'Z')return NULL;
        if(count==26)return NULL;
        unsigned index=count++;
        size_t width=strcspn(formal," ");
        if(width>63||formal+width>=end)return NULL;
        for(unsigned k=0;k<index;k++)
            if(lengths[k]==width&&!memcmp(names[k],formal,width))return NULL;
        names[index]=formal;lengths[index]=width;
        if(bindings){
            family=NULL;
            for(const char *it=bindings;*it;){
                const char *comma=it+strcspn(it,",");
                if((size_t)(comma-it)>width&&it[width]=='='&&!memcmp(it,formal,width)){
                    if(family)return NULL;
                    family=it+width+1;
                }
                it=comma+(*comma!=0);
            }
            if(!family)return NULL;
        }
        size_t len=strcspn(family,",");
        const char *families[]={"FileResource","TcpResource","TcpListener","integer"};
        for(unsigned k=0;k<4;k++)
            if(strlen(families[k])==len&&!memcmp(families[k],family,len))types[index]=families[k];
        if(!types[index])return NULL;
        declared|=1u<<index;
        family+=len;
        formal+=width;
        /* Resource templates have a finite family domain. Resolve every
           constraint before any text substitution or object publication. */
        if(!strncmp(formal," where ",7)){
            formal+=7;
            unsigned constrained=0;
            for(;;){
                size_t nameLen=strcspn(formal," ");
                unsigned k=0;
                while(k<count&&(lengths[k]!=nameLen||memcmp(names[k],formal,nameLen)))k++;
                if(k==count||(constrained&(1u<<k)))return NULL;
                constrained|=1u<<k;
                formal+=nameLen;
                if(!strncmp(formal," is same type as ",17)){
                    formal+=17;
                    size_t width2=strcspn(formal," ");
                    unsigned other=0;
                    while(other<count&&(lengths[other]!=width2||memcmp(names[other],formal,width2)))other++;
                    if(other==count||other==k||strcmp(types[k],types[other]))return NULL;
                    formal+=width2;
                    if(!strncmp(formal," taking ",8))break;
                    if(strncmp(formal," and ",5))return NULL;
                    formal+=5;continue;
                }
                if(strncmp(formal," conforms to ",13))return NULL;
                formal+=13;
                const char *familyName=types[k];
                if(!strncmp(formal,"Resource ",9)){
                    if(!strcmp(familyName,"integer"))return NULL;
                    formal+=8;
                }else if(!strncmp(formal,"ByteStream ",11)){
                    if(strcmp(familyName,"FileResource")&&strcmp(familyName,"TcpResource"))return NULL;
                    formal+=10;
                }else if(!strncmp(formal,"Integer ",8)){
                    if(strcmp(familyName,"integer"))return NULL;
                    formal+=7;
                }else return NULL;
                if(!strncmp(formal," taking ",8))break;
                if(strncmp(formal," and ",5))return NULL;
                formal+=5;
            }
        }
        if(!strncmp(formal," taking ",8)){
            if(bindings?count!=supplied:*family!=0)return NULL;
            break;
        }
        if(strncmp(formal," and ",5)||(!bindings&&*family!=','))return NULL;
        if(!bindings)family++;
        formal+=5;
    }
    for(const char *p=start+1;p<end;p++)
        if(!isalnum((unsigned char)*p)&&*p!=' '&&*p!='_')return NULL;
    char *output=NULL;size_t length=0;
    FILE *f=open_memstream(&output,&length);
    if(!f)return NULL;
    fwrite(source,1,(size_t)(mark-source),f);
    const char *p=formal;
    while(p<end){
        unsigned k=0;
        if((p-start>=9&&!memcmp(p-9," of type ",9))||
           (p-start>=18&&!memcmp(p-18," of type borrowed ",18))||
           (p-start>=13&&!memcmp(p-13," giving back ",13))){
            for(;k<count;k++){
                if((size_t)(end-p)>lengths[k]&&p[lengths[k]]==' '&&!memcmp(p,names[k],lengths[k])){
                    fputs(types[k],f);used|=1u<<k;p+=lengths[k];break;
                }
            }
            if(k<count)continue;
        }
        fputc(*p++,f);
    }
    /* Substitute local annotations only at a declaration boundary.
       A same-spelled binding, comment, string or callee remains unchanged. */
    p=end;
    while(*p){
        const char *line=p+1,*tail=strchr(line,'\n');
        if(!tail)tail=line+strlen(line);
        const char *word=line;
        while(word<tail&&*word==' ')word++;
        const char *replace=NULL;unsigned key=0;
        if(!strncmp(word,"create ",7)){
            const char *id=word+7;
            if(!strncmp(id,"mutable ",8))id+=8;
            const char *kind=id;
            while(kind<tail&&(isalnum((unsigned char)*kind)||*kind=='_'))kind++;
            if(kind>id&&!strncmp(kind," of type ",9)){
                kind+=9;
                if(!strncmp(kind,"borrowed ",9))kind+=9;
                for(;key<count;key++)
                    if((size_t)(tail-kind)>=lengths[key]+8&&!memcmp(kind,names[key],lengths[key])&&
                       !memcmp(kind+lengths[key]," set to ",8)){replace=kind;break;}
            }
        }
        if(replace){
            fwrite(p,1,replace-p,f);
            fputs(types[key],f);
            p=replace+lengths[key];
        }
        fwrite(p,1,tail-p,f);
        p=tail;
    }
    if(fclose(f)||used!=declared||length>S1_SOURCE_MAX){free(output);return NULL;}
    return output;
}
static int r60_link(int argc,char **argv){
    bool pack=!strcmp(argv[1],"resource-pack");
    if(argc<5||argc>66||(pack&&!r60_name(argv[4])))return cli_error("resource-pack SOURCE STORE NAME [DEPS...] or resource-link SOURCE STORE OUTPUT [DEPS...]");
    int first_dep=pack&&argc>5&&!strncmp(argv[5],"--type=",7)?6:5;
    int rc=3;size_t n=0,len=0;char work[]="/tmp/idiom-link-XXXXXX";
    char runtime[PATH_MAX],file[PATH_MAX],out[PATH_MAX],shared[PATH_MAX],obj[PATH_MAX],meta[PATH_MAX];
    R60Graph g={.store=argv[3],.work=work};R60Unit *deps[66];
    char *source=NULL,*combined=NULL,*code=NULL,*bytes=NULL,*manifest=NULL;
    if(!mkdtemp(work))return cli_error("temporary directory unavailable");
    if(!cli_runtime(runtime,sizeof runtime)||!e3n_runtime_copy(runtime,work)||
       !e3_path(file,work,"unit.c","")||!e3_path(out,work,"product","")||
       !e3_path(shared,work,"idiom_shared_runtime.c",""))goto done;
    bytes=e3b_read_file("/proc/self/exe",128u<<20,&n,true,false);
    if(!bytes)goto done;
    e3b_digest(bytes,n,g.compiler);free(bytes);bytes=NULL;
    for(int i=first_dep;i<argc;i++)if(!(deps[i]=r60_visit(&g,argv[i],NULL)))goto done;
    source=e3b_read_file(argv[2],S1_SOURCE_MAX,&n,false,false);
    bool nul=false;
    if(!source||!platform_utf8((unsigned char*)source,n,&nul)||nul||memchr(source,'\r',n)||e3_has_import(source))goto done;
    if(first_dep==6){
        char *instance=r64_specialize(source,argv[5]+7);
        if(!instance)goto done;
        free(source);source=instance;
    }
    FILE *stream=open_memstream(&combined,&len);if(!stream)goto done;
    fprintf(stream,"%s\n",source);
    char signature[35]={0};
    for(int i=first_dep;i<argc;i++)r61_stub(stream,deps[i]);
    if(pack){
        if(!r61_infer(source,argv[4],signature)){fclose(stream);goto done;}
        r61_entry(stream,argv[4],signature);
    }
    if(fclose(stream)||len>S1_SOURCE_MAX)goto done;
    const char *managed=platform_managed_source(combined);
    idiom_gc_root_node *mark=idiom_gc_root_mark();idiom_gc_root(&managed,idiom_gc_trace_string);
    r60_unit_count=argc-first_dep+(pack?2:1);r60_provider=pack?argv[4]:NULL;
    code=r59compile(managed,false);
    idiom_gc_root_restore(mark);idiom_cleanup();
    if(!code)goto done;
    char *first=strstr(code,"/* R59 BEGIN "),*entry=strstr(code,"\nint main(");
    if(!first||!entry||entry<first)goto done;
    if(pack){
        char *end=strstr(first,"\n/* R59 END */");
        if(!end)goto done;
        char *tables=strstr(entry,"\n/* R62 SLOT TABLES */");
        if(tables)memmove(end+1,tables,strlen(tables)+1);
        else end[1]=0;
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
    fprintf(stream,"R65-OWNER-5 %s %s %s %s\n",argv[4],g.compiler,hash,signature);
    for(int i=first_dep;i<argc;i++)fprintf(stream,"%s %s\n",deps[i]->name,deps[i]->hash);
    if(fclose(stream)||!e3_path(obj,g.store,argv[4],".o")||!e3_path(meta,g.store,argv[4],".r60"))goto done;
    if(e3n_write(obj,bytes,n)){
        if(e3n_write(meta,manifest,len))rc=0;
        else unlink(obj);
    }
done:
    free(source);free(combined);free(code);free(bytes);free(manifest);e3n_remove_work(work);
    return rc?cli_error("resource unit, dependency, runtime or output failed validation"):0;
}

/* E3A project interface: restricted TOML manifest and explicit local files.
 * No network, shell evaluation, recursive deletion or external package code. */
static bool e3_regular(const char *p){struct stat st;return !lstat(p,&st)&&S_ISREG(st.st_mode);}
static bool e3_directory(const char *p){struct stat st;return !lstat(p,&st)&&S_ISDIR(st.st_mode);}
static bool e3_create_file(const char *path,const char *text){int fd=open(path,O_WRONLY|O_CREAT|O_EXCL|O_NOFOLLOW|O_CLOEXEC,0644);if(fd<0)return false;size_t n=strlen(text),off=0;bool ok=true;while(off<n){ssize_t k=write(fd,text+off,n-off);if(k<0&&errno==EINTR)continue;if(k<=0){ok=false;break;}off+=(size_t)k;}if(close(fd))ok=false;if(!ok)unlink(path);return ok;}
static bool e3_valid_name(const char *s){if(!*s||!e3_letter((unsigned char)*s)||strlen(s)>=E3_WORD)return false;for(;*s;s++)if(!e3_char((unsigned char)*s))return false;return true;}
static int e3_init(const char *name){if(!e3_valid_name(name))return cli_error("project name must be an ASCII identifier");struct stat st;if(!lstat("idiom.toml",&st)||errno!=ENOENT)return cli_error("manifest already exists or inaccessible");if(mkdir("src",0755)&&errno!=EEXIST)return cli_error("cannot create src");if(!e3_directory("src"))return cli_error("src must be a real directory");bool created=false;
    if(lstat("src/main.idiom",&st)){if(errno!=ENOENT||!e3_create_file("src/main.idiom","module Main contains\n    routine main of type action implements\n        show \"Hello, IDIOM\"\n"))return cli_error("cannot create entry");created=true;}else if(!S_ISREG(st.st_mode))return cli_error("entry must be a regular file");
    char manifest[512];int n=snprintf(manifest,sizeof manifest,"name = \"%s\"\nentry = \"src/main.idiom\"\n",name);if(n<0||(size_t)n>=sizeof manifest||!e3_create_file("idiom.toml",manifest)){if(created)unlink("src/main.idiom");return cli_error("cannot create manifest");}return 0;}
/* Accepted manifest is a deliberately tiny TOML subset: name and entry
 * quoted ASCII strings only. Entry must be a regular src/NAME.idiom; optional numeric version. No ignored unknown keys. */
static bool e3b_entry_valid(const char *p){size_t n=strlen(p);if(n<11||n>=sizeof e3b_entry||strncmp(p,"src/",4)||strcmp(p+n-6,".idiom"))return false;char name[E3_WORD+16];size_t k=n-10;memcpy(name,p+4,k);name[k]=0;return e3_valid_name(name)&&e3_regular(p);}
static bool e3b_version_valid(const char *p){if(strlen(p)>32)return false;for(int i=0;i<3;i++){if(*p<'0'||*p>'9')return false;while(*p>='0'&&*p<='9')p++;if(i<2){if(*p!='.')return false;p++;}}return !*p;}
static bool e3_manifest(void){if(!e3_regular("idiom.toml")||!e3_directory("src"))return false;int fd=open("idiom.toml",O_RDONLY|O_NONBLOCK|O_NOFOLLOW|O_CLOEXEC);if(fd<0)return false;struct stat st;if(fstat(fd,&st)||!S_ISREG(st.st_mode)){close(fd);return false;}FILE *f=fdopen(fd,"rb");if(!f){close(fd);return false;}char buf[4097];size_t n=fread(buf,1,sizeof buf,f);bool ok=!ferror(f)&&n<sizeof buf&&!memchr(buf,0,n)&&!memchr(buf,'\r',n);fclose(f);if(!ok)return false;buf[n]=0;bool name=false,entry=false,version=false;char *s=buf;
    while(*s){char *end=strchr(s,'\n');if(end)*end=0;while(*s==' '||*s=='\t')s++;if(*s&&*s!='#'){char *eq=strchr(s,'=');if(!eq)return false;char *p=eq;while(p>s&&(p[-1]==' '||p[-1]=='\t'))p--;*p=0;char *v=eq+1;while(*v==' '||*v=='\t')v++;if(*v++!='"')return false;char *q=strchr(v,'"');if(!q)return false;*q++=0;while(*q==' '||*q=='\t')q++;if(*q&&*q!='#')return false;if(!strcmp(s,"name")&&!name&&e3_valid_name(v))name=true;else if(!strcmp(s,"entry")&&!entry&&e3b_entry_valid(v)){entry=true;strcpy(e3b_entry,v);}else if(!strcmp(s,"version")&&!version&&e3b_version_valid(v))version=true;else return false;}if(!end)break;s=end+1;}
    return name&&entry;}
static int e3_project(const char *mode,int argc,char **argv){if(!e3_manifest())return cli_error("invalid or missing idiom.toml / project entry");char *source=e3b_entry;if(!strcmp(mode,"check")){char *a[]={argv[0],"check",source,NULL};return cli_compile("check",3,a);}if(!strcmp(mode,"run")){size_t extra=argc>2?(size_t)(argc-2):0;char **a=calloc(extra+4,sizeof *a);if(!a)return cli_error("out of memory");a[0]=argv[0];a[1]="run";a[2]=source;for(size_t i=0;i<extra;i++)a[i+3]=argv[i+2];int rc=cli_compile("run",(int)extra+3,a);free(a);return rc;}
    /* Project outputs use a dedicated directory. Existing outputs require
     * explicit clean; clean refuses unrelated directories/files. */
    if(!strcmp(mode,"build")){if(mkdir(".idiom-build",0755)){return cli_error("build directory exists; run idiom clean first");}if(!e3_create_file(".idiom-build/.owner","IDIOM E3A project build\n")){rmdir(".idiom-build");return cli_error("cannot mark build directory");}char *a[]={argv[0],"build",source,"-o",".idiom-build/program",NULL};int rc=cli_compile("build",5,a);if(rc){unlink(".idiom-build/.owner");rmdir(".idiom-build");}return rc;}
    if(!strcmp(mode,"clean")){struct stat st;if(lstat(".idiom-build",&st))return errno==ENOENT?0:cli_error("cannot inspect build directory");if(!S_ISDIR(st.st_mode)||!e3_regular(".idiom-build/.owner"))return cli_error("not an IDIOM build directory");char marker[64];int fd=open(".idiom-build/.owner",O_RDONLY|O_NOFOLLOW|O_NONBLOCK);if(fd<0)return cli_error("cannot read marker");ssize_t n=read(fd,marker,sizeof marker);close(fd);const char *expected="IDIOM E3A project build\n";if(n!=(ssize_t)strlen(expected)||memcmp(marker,expected,(size_t)n))return cli_error("invalid build marker");
        DIR *d=opendir(".idiom-build");if(!d)return cli_error("cannot inspect build directory");struct dirent *ent;bool safe=true;while((ent=readdir(d)))if(strcmp(ent->d_name,".")&&strcmp(ent->d_name,"..")&&strcmp(ent->d_name,".owner")&&strcmp(ent->d_name,"program"))safe=false;closedir(d);if(!safe)return cli_error("unrelated files in build directory");if(!lstat(".idiom-build/program",&st)){if(!S_ISREG(st.st_mode)||unlink(".idiom-build/program"))return cli_error("unsafe build output");}else if(errno!=ENOENT)return cli_error("cannot inspect build output");if(unlink(".idiom-build/.owner")||rmdir(".idiom-build"))return cli_error("cannot clean build directory");return 0;}return cli_error("unknown project command");}
/* Vendor one explicit local source file. Validate its header/export inventory;
 * actual type checking occurs on the next project check/build. No re-export,
 * remote fetch, scripts, or overwrite. Dependencies are source-controlled. */
static int e3_vendor(const char *source){
    if(!e3_manifest())return cli_error("invalid or missing project manifest");
    if(!e3_regular(source))return cli_error("dependency must be a regular non-symlink file");
    E3Graph *g=calloc(1,sizeof *g);if(!g)return cli_error("out of memory");g->count=1;int rc=3;
    if(!e3_read(g,0,source)||!e3_scan(g,0,NULL)){rc=e3_diagnostic(g);goto done;}
    bool exported=false;for(int i=0;i<g->ns;i++)if(g->sym[i].exported)exported=true;
    if(e3_find(g,"main")>=0||!exported){rc=cli_error("dependency must export a declaration and have no main");goto done;}
    char dest[PATH_MAX],local[PATH_MAX];struct stat st;if(!e3_path(dest,"deps",g->m[0].name,".idiom")||!e3_path(local,"src",g->m[0].name,".idiom")){rc=cli_error("dependency path too long");goto done;}
    if(!lstat(local,&st)||errno!=ENOENT){rc=cli_error("conflicting local module");goto done;}
    if(mkdir("deps",0755)&&errno!=EEXIST){rc=cli_error("cannot create deps");goto done;}
    if(!e3_directory("deps")||!e3_create_file(dest,g->m[0].raw)){rc=cli_error("cannot vendor dependency; destination exists or unsafe directory");goto done;}
    printf("Added %s\n",dest);rc=0;
done:idiom_cleanup();e3_free(g);return rc;
}
/* Inspect dependency order without compiling or running user code. */
static int e3_print_graph(const char *source){
    E3Graph *first=calloc(1,sizeof *first);if(!first)return cli_error("out of memory");first->count=1;int rc=0;char *merged=NULL;
    if(!e3_read(first,0,source)){rc=e3_diagnostic(first);goto done;}
    E3Graph *g=e3_resolve(source,NULL,first->m[0].raw,first->bytes,&first->m[0].st,&merged);
    if(!g){rc=cli_error("out of memory");goto done;}
    if(g->err||!merged)rc=e3_diagnostic(g);
    else for(int i=0;i<g->no;i++){E3Module *m=&g->m[g->order[i]];printf("%s\t%s\n",m->name,m->path);}
    e3_free(g);
done:free(merged);e3_free(first);idiom_cleanup();return rc;
}

/* Raw export inventory, not a compiled interface or an ABI promise. Exact
 * module content fingerprints are included; cache still keys the full graph. */
static int e3c_print_interfaces(const char *source){
    E3Graph *first=calloc(1,sizeof *first);if(!first)return cli_error("out of memory");first->count=1;int rc=0;char *merged=NULL;
    if(!e3_read(first,0,source)){rc=e3_diagnostic(first);goto done;}
    E3Graph *g=e3_resolve(source,NULL,first->m[0].raw,first->bytes,&first->m[0].st,&merged);
    if(!g){rc=cli_error("out of memory");goto done;}
    if(g->err||!merged)rc=e3_diagnostic(g);
    else {puts("IDIOM-E3C-EXPORTS1");for(int i=0;i<g->no;i++){
        int id=g->order[i];E3Module *m=&g->m[id];char digest[65];e3b_digest(m->raw,strlen(m->raw),digest);printf("module\t%s\t%s\n",m->name,digest);
        for(int j=0;j<g->ns;j++){E3Symbol *sym=&g->sym[j];if(sym->owner!=id||!sym->exported)continue;
            printf("export\t%s::%s\t%s\t%d\n",m->name,sym->name,sym->category,sym->line);
            for(int k=0;k<g->ns;k++)if(g->sym[k].owner==id&&!g->sym[k].primary&&!strcmp(g->sym[k].family,sym->name))printf("member\t%s::%s\t%s\t%d\n",m->name,g->sym[k].name,sym->name,g->sym[k].line);
        }
    }}
    e3_free(g);
done:free(merged);e3_free(first);idiom_cleanup();return rc;
}

/* E3D checked source interfaces. The actual IDIOM frontend parses and validates
 * the resolved graph. Project only declaration signatures from its AST; never
 * infer ABI layout from a declaration line or accept this as a compiled module.
 * A failed validation/projection publishes no stdout. */
static int64_t e3d_member(idiom_list_rec_JNode t,int64_t p,const char *name){
    if(p<0||(uint64_t)p>=t.len)return -1;
    int64_t last=t.data[p].f_last;
    if(last<=p||(uint64_t)last>t.len)return -1;
    for(int64_t i=p+1;i<last;){idiom_record_JNode *n=&t.data[i];
        if(n->f_parent==p&&!strcmp(n->f_key,name))return i;
        if(n->f_last<=i||n->f_last>last)return -1;
        i=n->f_last;
    }
    return -1;
}
static const char *e3d_value(idiom_list_rec_JNode t,int64_t p,const char *field){
    int64_t i=e3d_member(t,p,field);return i<0?"":t.data[i].f_value;
}
static int64_t e3d_decl(idiom_list_rec_JNode t,const char *array,const char *name){
    int64_t p=e3d_member(t,0,array);if(p<0)return -1;
    for(int64_t i=p+1;i<t.data[p].f_last;){
        if(!strcmp(e3d_value(t,i,"name"),name))return i;
        if(t.data[i].f_last<=i||t.data[i].f_last>t.data[p].f_last)return -1;
        i=t.data[i].f_last;
    }
    return -1;
}
static void e3d_json(FILE *f,const char *s){
    fputc('"',f);for(const unsigned char *p=(const unsigned char*)s;*p;p++){
        if(*p=='"'||*p=='\\'){fputc('\\',f);fputc(*p,f);}
        else if(*p<32)fprintf(f,"\\u%04x",(unsigned)*p);
        else fputc(*p,f);
    }fputc('"',f);
}
static void e3d_json_field(FILE *f,const char *key,const char *value){e3d_json(f,key);fputc(':',f);e3d_json(f,value);}
static bool e3d_type(FILE *f,idiom_list_rec_JNode t,int64_t p,unsigned depth){
    if(p<0||(uint64_t)p>=t.len||depth>64)return false;
    if(!strcmp(t.data[p].f_kind,"scalar")&&!strcmp(t.data[p].f_value,"null")){fputs("null",f);return true;}
    const char *name=e3d_value(t,p,"name");int64_t elem=e3d_member(t,p,"element");
    if(!*name||elem<0)return false;
    fputc('{',f);e3d_json_field(f,"name",name);fputs(",\"element\":",f);
    if(!e3d_type(f,t,elem,depth+1))return false;
    fputc('}',f);return true;
}
static bool e3d_fields(FILE *f,idiom_list_rec_JNode t,int64_t p,const char *array,const char *name){
    int64_t a=e3d_member(t,p,array);if(a<0)return false;fputc('[',f);bool first=true;
    for(int64_t i=a+1;i<t.data[a].f_last;){
        const char *nm=e3d_value(t,i,name);if(!*nm)return false;
        if(!first)fputc(',',f);
        first=false;fputc('{',f);e3d_json_field(f,"name",nm);fputs(",\"type\":",f);
        if(!e3d_type(f,t,e3d_member(t,i,"typ"),0))return false;
        fputc('}',f);if(t.data[i].f_last<=i||t.data[i].f_last>t.data[a].f_last)return false;
        i=t.data[i].f_last;
    }
    fputc(']',f);return true;
}
static bool e3d_routine_sig(FILE *f,idiom_list_rec_JNode t,int64_t p){
    if(p<0||strcmp(e3d_value(t,p,"node"),"Routine"))return false;
    fputc('{',f);e3d_json_field(f,"name",e3d_value(t,p,"name"));fputc(',',f);e3d_json_field(f,"kind",e3d_value(t,p,"kind"));
    fputc(',',f);e3d_json_field(f,"type_parameter",e3d_value(t,p,"type_param"));fputc(',',f);e3d_json_field(f,"bound",e3d_value(t,p,"bound"));
    fputs(",\"parameters\":",f);if(!e3d_fields(f,t,p,"params","ident"))return false;
    fputs(",\"result\":",f);if(!e3d_type(f,t,e3d_member(t,p,"result"),0))return false;
    fputc('}',f);return true;
}
static const char *e3d_identity(const E3Symbol *s){return s->renamed?s->lowered:s->name;}
static bool e3d_sig(FILE *f,E3Graph *g,idiom_list_rec_JNode t,const E3Symbol *sym){
    const char *nm=e3d_identity(sym);int64_t p;
    if(sym->routine)return e3d_routine_sig(f,t,e3d_decl(t,"routines",nm));
    if(!strcmp(sym->category,"resource")){
        /* This is a source contract only, never an independent call ABI.
         * The frontend has already validated the full merged program. */
        char nominal[sizeof sym->lowered+8];
        int k=snprintf(nominal,sizeof nominal,"e6r__%s",nm);
        if(k<0||(size_t)k>=sizeof nominal)return false;
        const char *payload="",*acquire="",*dispose="";
        if(*sym->payload){
            int acq=e3_find_owned(g,sym->owner,sym->acquire),drop=e3_find_owned(g,sym->owner,sym->dispose);
            int pidx=e3_find_owned(g,sym->owner,sym->payload);
            if(acq<0||drop<0||(!strcmp(sym->payload,"integer")?false:pidx<0))return false;
            payload=!strcmp(sym->payload,"integer")?"integer":e3d_identity(&g->sym[pidx]);
            acquire=e3d_identity(&g->sym[acq]);dispose=e3d_identity(&g->sym[drop]);
            if(e3d_decl(t,"routines",acquire)<0||e3d_decl(t,"routines",dispose)<0)return false;
            if(strcmp(payload,"integer")&&e3d_decl(t,"blueprints",payload)<0)return false;
        }
        fputc('{',f);e3d_json_field(f,"nominal_type",nominal);
        fputc(',',f);e3d_json_field(f,"ownership","lexical-affine");
        fputc(',',f);e3d_json_field(f,"calling_convention","not-supported");
        if(*payload){
            fputc(',',f);e3d_json_field(f,"acquisition_input","integer");
            fputc(',',f);e3d_json_field(f,"payload",payload);
            fputc(',',f);e3d_json_field(f,"acquire",acquire);
            fputc(',',f);e3d_json_field(f,"dispose",dispose);
        }else{fputc(',',f);e3d_json_field(f,"representation","file");}
        fputc('}',f);return true;
    }
    if(!strcmp(sym->category,"blueprint")||!strcmp(sym->category,"issue")){
        p=e3d_decl(t,"blueprints",nm);if(p<0)return false;
        fputc('{',f);e3d_json_field(f,"type_parameter",e3d_value(t,p,"type_param"));fputs(",\"properties\":",f);
        if(!e3d_fields(f,t,p,"properties","name"))return false;
        fputc('}',f);return true;
    }
    if(!strcmp(sym->category,"choices")){
        if(e3d_decl(t,"blueprints",nm)<0)return false;
        fputs("{\"variants\":[",f);bool first=true;
        for(int k=0;k<g->ns;k++){
            E3Symbol *v=&g->sym[k];if(v->owner!=sym->owner||v->primary||strcmp(v->family,sym->name))continue;
            char constructor[sizeof v->lowered+32];int size=snprintf(constructor,sizeof constructor,"e2internal_ctor_%s",e3d_identity(v));
            if(size<0||(size_t)size>=sizeof constructor)return false;
            p=e3d_decl(t,"routines",constructor);if(p<0)return false;
            if(!first)fputc(',',f);
            first=false;fputc('{',f);e3d_json_field(f,"name",v->name);fputc(',',f);e3d_json_field(f,"identity",e3d_identity(v));
            fputs(",\"payload\":",f);if(!e3d_fields(f,t,p,"params","ident"))return false;fputc('}',f);
        }
        if(first)return false;
        fputs("]}",f);return true;
    }
    if(!strcmp(sym->category,"contract")){
        p=e3d_decl(t,"contracts",nm);if(p<0)return false;
        int64_t a=e3d_member(t,p,"requirements");if(a<0)return false;fputs("{\"requirements\":[",f);bool first=true;
        for(int64_t i=a+1;i<t.data[a].f_last;){
            if(!first)fputc(',',f);
            first=false;if(!e3d_routine_sig(f,t,i))return false;
            if(t.data[i].f_last<=i||t.data[i].f_last>t.data[a].f_last)return false;
            i=t.data[i].f_last;
        }
        fputs("]}",f);return true;
    }
    return false;
}
static bool e3d_markdown=false;
static bool e3d_md_type(FILE *f,idiom_list_rec_JNode t,int64_t p,unsigned depth){
    if(p<0||(uint64_t)p>=t.len||depth>64)return false;
    if(!strcmp(t.data[p].f_kind,"scalar")&&!strcmp(t.data[p].f_value,"null")){fputs("action",f);return true;}
    const char *name=e3d_value(t,p,"name");int64_t elem=e3d_member(t,p,"element");if(!*name||elem<0)return false;
    const char *optional[]={"e2internal_OptionalInteger","e2internal_OptionalBoolean","e2internal_OptionalString","e2internal_Optional__mono__integer","e2internal_Optional__mono__boolean","e2internal_Optional__mono__string"};
    const char *display[]={"optional integer","optional boolean","optional string"};
    for(int i=0;i<6;i++)if(!strcmp(name,optional[i])){fputs(display[i%3],f);return !ferror(f);}
    const char *prefix="e2internal_OptionalType_";
    if(!strncmp(name,prefix,strlen(prefix))){
        const char *digits=name+strlen(prefix);char *end=NULL;errno=0;unsigned long len=strtoul(digits,&end,10);
        if(!errno&&end!=digits&&*end=='_'&&len==strlen(end+1)&&len&&e3_letter((unsigned char)end[1])){
            bool word=true;for(const char *c=end+1;*c;c++)if(!e3_char((unsigned char)*c))word=false;
            if(word){fprintf(f,"optional %s",end+1);return !ferror(f);}
        }
    }
    fputs(name,f);if(strcmp(t.data[elem].f_kind,"scalar")||strcmp(t.data[elem].f_value,"null")){fputs(" of ",f);return e3d_md_type(f,t,elem,depth+1);}return !ferror(f);
}
static bool e3d_md_fields(FILE *f,idiom_list_rec_JNode t,int64_t p,const char *array,const char *field,const char *prefix,const char *separator){
    int64_t a=e3d_member(t,p,array);if(a<0)return false;bool first=true;
    for(int64_t i=a+1;i<t.data[a].f_last;){const char *name=e3d_value(t,i,field);if(!*name)return false;
        fputs(first?prefix:separator,f);first=false;fprintf(f,"%s of type ",name);if(!e3d_md_type(f,t,e3d_member(t,i,"typ"),0))return false;
        if(t.data[i].f_last<=i||t.data[i].f_last>t.data[a].f_last)return false;
        i=t.data[i].f_last;
    }return !ferror(f);
}
static bool e3d_md_routine(FILE *f,idiom_list_rec_JNode t,int64_t p,const char *name){
    if(p<0||strcmp(e3d_value(t,p,"node"),"Routine"))return false;
    fprintf(f,"routine %s of type %s",name,e3d_value(t,p,"kind"));
    const char *tp=e3d_value(t,p,"type_param"),*bound=e3d_value(t,p,"bound");
    if(*tp&&strcmp(tp,"null")){fprintf(f," generic over %s",tp);if(*bound&&strcmp(bound,"null"))fprintf(f," constrained by %s",bound);}
    if(!e3d_md_fields(f,t,p,"params","ident"," taking "," and "))return false;
    if(!strcmp(e3d_value(t,p,"kind"),"calculation")){fputs(" giving back ",f);if(!e3d_md_type(f,t,e3d_member(t,p,"result"),0))return false;}
    return !ferror(f);
}
static bool e3d_md_export(FILE *f,E3Graph *g,idiom_list_rec_JNode t,const E3Symbol *sym){
    const char *nm=e3d_identity(sym);int64_t p;
    /* Validate the same full signature even for Markdown. The renderer is
     * deliberately a display of the contract, not a new frontend. */
    FILE *validation=tmpfile();if(!validation)return false;bool valid=e3d_sig(validation,g,t,sym);fclose(validation);if(!valid)return false;
    fprintf(f,"### %s `%s`\n\n```idiom\n",sym->category,sym->name);
    if(sym->routine){if(!e3d_md_routine(f,t,e3d_decl(t,"routines",nm),sym->name))return false;}
    else if(!strcmp(sym->category,"blueprint")||!strcmp(sym->category,"issue")){
        p=e3d_decl(t,"blueprints",nm);if(p<0)return false;fprintf(f,"%s %s",sym->category,sym->name);const char *tp=e3d_value(t,p,"type_param");if(*tp&&strcmp(tp,"null"))fprintf(f," generic over %s",tp);fputs(!strcmp(sym->category,"issue")?" carries":" defines",f);
        if(!e3d_md_fields(f,t,p,"properties","name","\n    property ","\n    property "))return false;
    }else if(!strcmp(sym->category,"resource")){
        fprintf(f,"resource family %s",sym->name);if(*sym->payload)fprintf(f," payload %s acquire %s dispose %s",sym->payload,sym->acquire,sym->dispose);
    }else if(!strcmp(sym->category,"choices")){
        fprintf(f,"choices %s enumerate",sym->name);for(int k=0;k<g->ns;k++){
            E3Symbol *v=&g->sym[k];if(v->owner!=sym->owner||v->primary||strcmp(v->family,sym->name))continue;
            char ctor[sizeof v->lowered+32];int n=snprintf(ctor,sizeof ctor,"e2internal_ctor_%s",e3d_identity(v));if(n<0||(size_t)n>=sizeof ctor)return false;
            p=e3d_decl(t,"routines",ctor);if(p<0)return false;fprintf(f,"\n    choice %s",v->name);if(!e3d_md_fields(f,t,p,"params","ident"," taking "," and "))return false;
        }
    }else if(!strcmp(sym->category,"contract")){
        fprintf(f,"contract %s abstracts",sym->name);p=e3d_decl(t,"contracts",nm);if(p<0)return false;int64_t a=e3d_member(t,p,"requirements");if(a<0)return false;
        for(int64_t i=a+1;i<t.data[a].f_last;){fputs("\n    ",f);if(!e3d_md_routine(f,t,i,e3d_value(t,i,"name")))return false;if(t.data[i].f_last<=i||t.data[i].f_last>t.data[a].f_last)return false;i=t.data[i].f_last;}
    }else return false;
    fprintf(f,"\n```\n\nSemantic identity: `%s`\n\n",nm);return !ferror(f);
}
static int e3d_print_typed_interfaces(const char *source,bool library){
    E3Graph *first=calloc(1,sizeof *first),*g=NULL;if(!first)return cli_error("out of memory");
    first->count=1;int rc=0;char *merged=NULL;FILE *report=NULL;
    if(!e3_read(first,0,source)){rc=e3_diagnostic(first);goto done;}
    e3c_library_mode=library;
    g=e3_resolve(source,NULL,first->m[0].raw,first->bytes,&first->m[0].st,&merged);
    if(!g){rc=cli_error("out of memory");goto done;}
    if(g->err||!merged){rc=e3_diagnostic(g);goto done;}
    idiom_cleanup();
    if(library){
        bool exported=false;for(int i=0;i<g->ns;i++)if(g->sym[i].owner==0&&g->sym[i].exported)exported=true;
        if(!exported){rc=platform_error(2,"E3C-LIB001");goto done;}
        const char *stub="    routine main of type action implements\n        show \"\"\n";size_t k=strlen(merged);
        if(strlen(stub)>S1_SOURCE_MAX-k){rc=platform_error(2,"E3-LIM001");goto done;}
        memcpy(merged+k,stub,strlen(stub)+1);
    }
    /* Compile first; this validates all ordinary bodies and symbolic/concrete
     * generic paths using the normal compiler. No emitted program is executed. */
    const char *compiler_source=platform_managed_source(merged);
    idiom_gc_root(&compiler_source,idiom_gc_trace_string);
    idiom_record_CompactResult validated=idiom_r_compact_compile(compiler_source);
    if(*validated.f_rejection){rc=platform_diagnostic(validated.f_rejection);e3_origin(g,validated.f_rejection);goto done;}
    if(!*validated.f_emitted){rc=platform_error(2,"E3D-IFACE001");goto done;}
    idiom_cleanup();
    compiler_source=platform_managed_source(merged);
    idiom_gc_root(&compiler_source,idiom_gc_trace_string);
    idiom_record_TokenResult tokens=idiom_r_scan(compiler_source);if(*tokens.f_error){rc=platform_diagnostic(tokens.f_error);goto done;}
    idiom_gc_root(&tokens,idiom_gc_trace_record_TokenResult);
    idiom_record_ParseResult parsed=idiom_r_parse_module(tokens.f_tokens);if(*parsed.f_error){rc=platform_diagnostic(parsed.f_error);goto done;}
    idiom_gc_root(&parsed,idiom_gc_trace_record_ParseResult);
    idiom_record_NodeTree tree=idiom_r_scan_tree(parsed.f_syntax);if(*tree.f_error||!tree.f_items.len){rc=platform_error(2,"E3D-IFACE001");goto done;}
    idiom_gc_root(&tree,idiom_gc_trace_record_NodeTree);
    report=tmpfile();if(!report){rc=cli_error("cannot open temporary interface report");goto done;}
    if(e3d_markdown)fputs("# IDIOM API reference\n\nChecked public source contracts (not a binary ABI guarantee). Internal nominal names may appear in types.\n\n",report);else fputs("{\"format\":\"IDIOM-E3D-TYPED-SOURCE-1\",\"modules\":[",report);
    for(int z=0;z<g->no;z++){
        int id=g->order[z];E3Module *m=&g->m[id];char digest[65];e3b_digest(m->raw,strlen(m->raw),digest);
        if(e3d_markdown){fprintf(report,"## Module `%s`\n\nSource SHA-256: `%s`\n\n",m->name,digest);for(int j=0;j<g->ns;j++){E3Symbol *sym=&g->sym[j];if(sym->owner==id&&sym->primary&&sym->exported&&!e3d_md_export(report,g,tree.f_items,sym)){rc=platform_error(2,"E3D-IFACE001");goto done;}}continue;}
        if(z)fputc(',',report);
        fputc('{',report);e3d_json_field(report,"module",m->name);fputc(',',report);e3d_json_field(report,"source_sha256",digest);fputs(",\"exports\":[",report);
        bool start=true;for(int j=0;j<g->ns;j++){
            E3Symbol *sym=&g->sym[j];if(sym->owner!=id||!sym->primary||!sym->exported)continue;
            if(!start)fputc(',',report);
            start=false;fputc('{',report);e3d_json_field(report,"name",sym->name);fputc(',',report);e3d_json_field(report,"category",sym->category);fputc(',',report);e3d_json_field(report,"identity",e3d_identity(sym));
            fputs(",\"signature\":",report);if(!e3d_sig(report,g,tree.f_items,sym)){rc=platform_error(2,"E3D-IFACE001");goto done;}fputc('}',report);
        }
        fputs("]}",report);
    }
    if(!e3d_markdown)fputs("]}\n",report);
    if(fflush(report)||ferror(report)||fseek(report,0,SEEK_SET)){rc=cli_error("interface report failure");goto done;}
    char buf[8192];size_t n;while((n=fread(buf,1,sizeof buf,report))>0)if(fwrite(buf,1,n,stdout)!=n){rc=cli_error("interface output failure");goto done;}
    if(ferror(report))rc=cli_error("interface report failure");
done:
    if(report)fclose(report);
    free(merged);if(g)e3_free(g);e3_free(first);idiom_cleanup();return rc;
}

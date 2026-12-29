/* E3D: bounded routine and nominal type namespaces over whole-program module assembly. The IDIOM compiler
 * remains the only parser/type checker/C emitter for declaration bodies. */
#define E3_MAX 128
#define E3_SYMS 1024
#define E3_WORD 128
#define E3_EDGES 1024
#define E3C_PREFIX "E3CInternal_"
static bool e3c_library_mode=false;
/* Explicit binary-interface mode: never treat interface stubs as ordinary modules. */
static bool r11_interface_mode=false;
typedef struct {char name[E3_WORD],family[E3_WORD],category[16],payload[E3_WORD],acquire[E3_WORD],dispose[E3_WORD];int owner,line;bool exported,primary,routine,renamed;char lowered[3*E3_WORD+64];} E3Symbol;
typedef struct {char name[E3_WORD],module[E3_WORD],alias[E3_WORD];int owner,line;} E3Import;
typedef struct {char name[E3_WORD];char *path,*raw;struct stat st;int state;} E3Module;
typedef struct {int module,line;size_t first,count;} E3Origin;
typedef struct {size_t source_col,output_col,source_len,output_len;} E3Rewrite;
typedef struct {char name[E3_WORD];size_t indent;} E3Local;
typedef struct {size_t start,end,indent;} E3LocalDecl;
typedef struct {E3Local locals[E3_SYMS];size_t local_count;int local_owner;E3Origin *origins;size_t origins_n;E3Rewrite *rewrites;size_t rewrite_n,rewrite_cap;E3Module m[E3_MAX];E3Symbol sym[E3_SYMS];E3Import imp[E3_EDGES];int count,ns,ni,order[E3_MAX],no,line,column,current,error_module;size_t bytes;char base[PATH_MAX],deps[PATH_MAX];const char *err;} E3Graph;
static bool e3_letter(unsigned char c){return (c>='A'&&c<='Z')||(c>='a'&&c<='z')||c=='_';}
static bool e3_char(unsigned char c){return e3_letter(c)||(c>='0'&&c<='9');}
static size_t e3_indent(const char *s,size_t n){size_t i=0;while(i<n&&s[i]==' ')i++;return i;}
static bool e3_blank(const char *s,size_t n){size_t i=0;while(i<n&&(s[i]==' '||s[i]=='\t'))i++;return i==n||(i+1<n&&s[i]=='-'&&s[i+1]=='-');}
static bool e3_prefix(const char *s,size_t n,const char *w){size_t k=strlen(w);return n>=k&&!memcmp(s,w,k)&&(n==k||!e3_char((unsigned char)s[k]));}
/* Directive tokens, not a language parser. Bounded ASCII identifiers. */
static int e3_words(const char *s,size_t n,char w[][E3_WORD],int cap,bool head){size_t i=0;int k=0;while(i<n){while(i<n&&(s[i]==' '||s[i]=='\t'))i++;if(i==n||(i+1<n&&s[i]=='-'&&s[i+1]=='-'))break;if(k==cap)return head?k:-1;if(!e3_letter((unsigned char)s[i]))return -1;size_t a=i++;while(i<n&&e3_char((unsigned char)s[i]))i++;if(i-a>=E3_WORD)return -1;memcpy(w[k],s+a,i-a);w[k++][i-a]=0;if(i<n&&s[i]!=' '&&s[i]!='\t'&&!(i+1<n&&s[i]=='-'&&s[i+1]=='-'))return -1;}return k;}
static bool e3_fail(E3Graph *g,const char *err,int line){if(!g->err){g->err=err;g->line=line;g->error_module=g->current;}return false;}
/* Render-time failures already know the original scalar column. */
static bool e3_fail_at(E3Graph *g,const char *err,int line,size_t column){if(!g->err)g->column=(int)column;return e3_fail(g,err,line);}
static void e3_free(E3Graph *g){for(int i=0;i<g->count;i++){free(g->m[i].raw);free(g->m[i].path);}free(g->origins);free(g->rewrites);free(g);}
static bool e3_path(char *out,const char *dir,const char *name,const char *suffix){int n=snprintf(out,PATH_MAX,"%s/%s%s",dir,name,suffix);return n>=0&&n<PATH_MAX;}
static bool e3_inside(const char *p,const char *d){size_t n=strlen(d);return !strncmp(p,d,n)&&((n==1&&d[0]=='/')||p[n]=='/');}
static int e3_find(E3Graph *g,const char *name){for(int i=0;i<g->ns;i++)if(!strcmp(g->sym[i].name,name))return i;return -1;}
static int e3_find_owned(E3Graph *g,int owner,const char *name){for(int i=0;i<g->ns;i++)if(g->sym[i].owner==owner&&!strcmp(g->sym[i].name,name))return i;return -1;}
static bool e3_add(E3Graph *g,int id,const char *name,const char *family,bool primary,const char *category,int line){
    bool routine=primary&&!strcmp(category,"routine");
    if(g->ns==E3_SYMS)return e3_fail(g,"E3-LIM001",line);
    for(int k=0;k<g->ns;k++)if(g->sym[k].owner==id&&!strcmp(g->sym[k].name,name)){
        E3Symbol *old=&g->sym[k];
        if(primary||old->primary||strcmp(category,"choices")||strcmp(old->category,"choices")||!strcmp(old->family,family))return e3_fail(g,"E3-MOD006",line);
    }
    /* Same-category primary type declarations and choice variants may have
     * module-owned identities. Contract member collisions still fail closed. */
    for(int i=0;i<g->ns;i++)if(!strcmp(g->sym[i].name,name)){
        E3Symbol *old=&g->sym[i];
        bool compatible=old->primary==primary&&!strcmp(old->category,category)&&
            (routine||!strcmp(category,"choices")||(primary&&(!strcmp(category,"blueprint")||!strcmp(category,"contract")||!strcmp(category,"issue")||!strcmp(category,"resource"))));
        if(!compatible)return e3_fail(g,"E3-MOD006",line);
    }
    E3Symbol *s=&g->sym[g->ns++];strcpy(s->name,name);strcpy(s->family,family);strcpy(s->category,category);s->owner=id;s->line=line;s->primary=primary;s->routine=routine;return true;
}
static bool e3_has_import(const char *s){while(*s){const char *e=strchr(s,'\n');size_t n=e?(size_t)(e-s):strlen(s);if(e3_indent(s,n)==4&&e3_prefix(s+4,n-4,"import"))return true;if(!e)break;s=e+1;}return false;}
static bool e3_identifier(const char *s){return !idiom_r_reserved(s)&&!idiom_r_forbidden_specialization(s);}
static bool e3_scan(E3Graph *g,int id,const char *expected){g->current=id;E3Module *m=&g->m[id];bool header=false, body=false;char family[E3_WORD]="",category[E3_WORD]="";char exports[E3_SYMS][E3_WORD];int ne=0;const char *s=m->raw;
    if(strstr(s,E3C_PREFIX))return e3_fail(g,"E3C-NS003",0);
    /* The core lexer recognizes additional line separators. Reject these in
     * module mode to prevent source-graph/lexer boundary disagreement. */
    for(const unsigned char *u=(const unsigned char*)s;*u;u++)if(*u==11||*u==12||(*u>=28&&*u<=30)||(*u==0xc2&&u[1]==0x85)||(*u==0xe2&&u[1]==0x80&&(u[2]==0xa8||u[2]==0xa9)))return e3_fail(g,"E3-FMT001",0);
    for(int line=1;*s;line++){const char *e=strchr(s,'\n');size_t n=e?(size_t)(e-s):strlen(s),in=e3_indent(s,n);char w[10][E3_WORD];
        if(!e3_blank(s,n)){
            if(!header){if(in||e3_words(s,n,w,5,false)!=3||strcmp(w[0],"module")||strcmp(w[2],"contains")||!e3_identifier(w[1]))return e3_fail(g,"E3-MOD001",line);if(expected&&strcmp(expected,w[1]))return e3_fail(g,"E3-MOD002",line);for(int i=0;i<id;i++)if(!strcmp(g->m[i].name,w[1]))return e3_fail(g,"E3-MOD006",line);strcpy(m->name,w[1]);header=true;}
            else if(in<4||(!body&&in>4))return e3_fail(g,"E3-MOD001",line);
            else if(in==4){const char *p=s+4;size_t k=n-4;family[0]=category[0]=0;body=false;
                if(e3_prefix(p,k,"import")){int nw=e3_words(p,k,w,6,false);if((nw!=4&&nw!=6)||(nw==6&&(strcmp(w[4],"as")||!e3_identifier(w[5])))||strcmp(w[2],"from")||!e3_identifier(w[1])||!e3_identifier(w[3])||!strcmp(w[1],"main"))return e3_fail(g,"E3-MOD003",line);if(g->ni==E3_EDGES)return e3_fail(g,"E3-LIM001",line);for(int i=0;i<g->ni;i++)if(g->imp[i].owner==id){E3Import *prior=&g->imp[i];if(!strcmp(prior->name,w[1])&&(!strcmp(prior->module,w[3])||!*prior->alias||nw!=6||!strcmp(prior->alias,w[5])))return e3_fail(g,"E3-MOD006",line);if(strcmp(prior->module,w[3])&&!strcmp(*prior->alias?prior->alias:prior->module,nw==6?w[5]:w[3]))return e3_fail(g,"E3-MOD011",line);}E3Import *q=&g->imp[g->ni++];strcpy(q->name,w[1]);strcpy(q->module,w[3]);if(nw==6)strcpy(q->alias,w[5]);q->line=line;q->owner=id;}
                else if(e3_prefix(p,k,"export")){if(e3_words(p,k,w,5,false)!=2||ne==E3_SYMS||!e3_identifier(w[1]))return e3_fail(g,"E3-MOD003",line);for(int i=0;i<ne;i++)if(!strcmp(exports[i],w[1]))return e3_fail(g,"E3-MOD006",line);strcpy(exports[ne++],w[1]);}
                else if(e3_prefix(p,k,"resource")){
                    int nw=e3_words(p,k,w,10,false);
                    if((nw!=3&&nw!=9)||strcmp(w[1],"family")||!e3_identifier(w[2])||!strcmp(w[2],"main"))return e3_fail(g,"E3-MOD001",line);
                    if(nw==9&&(strcmp(w[3],"payload")|| (strcmp(w[4],"integer")&&!e3_identifier(w[4])) ||strcmp(w[5],"acquire")||!e3_identifier(w[6])||strcmp(w[7],"dispose")||!e3_identifier(w[8])))return e3_fail(g,"E3-MOD001",line);
                    if(!e3_add(g,id,w[2],w[2],true,"resource",line))return false;
                    if(nw==9){E3Symbol *r=&g->sym[g->ns-1];strcpy(r->payload,w[4]);strcpy(r->acquire,w[6]);strcpy(r->dispose,w[8]);}
                }
                else if(e3_words(p,k,w,2,true)==2&&(!strcmp(w[0],"routine")||!strcmp(w[0],"blueprint")||!strcmp(w[0],"contract")||!strcmp(w[0],"choices")||!strcmp(w[0],"issue"))){body=true;strcpy(category,w[0]);strcpy(family,w[1]);if(id&&!strcmp(family,"main"))return e3_fail(g,"E3-MOD009",line);if(!e3_add(g,id,family,family,true,category,line))return false;}
                else if(e3_prefix(p,k,"implementation"))body=true;
                else if(e3_prefix(p,k,"suite")&&id==0)body=true;
                else return e3_fail(g,"E3-MOD001",line);
            }else if(in==8&&*family&&(!strcmp(category,"choices")||!strcmp(category,"contract"))&&e3_words(s+8,n-8,w,2,true)==2){if((!strcmp(category,"choices")&&!strcmp(w[0],"choice"))||(!strcmp(category,"contract")&&!strcmp(w[0],"routine")))if(!e3_add(g,id,w[1],family,false,category,line))return false;}
        }
        if(!e)break;
        s=e+1;
    }
    if(!header)return e3_fail(g,"E3-MOD001",1);
    for(int i=0;i<ne;i++){int j=e3_find_owned(g,id,exports[i]);if(j<0||g->sym[j].owner!=id||!g->sym[j].primary)return e3_fail(g,"E3-MOD004",0);g->sym[j].exported=true;}return true;
}
static bool e3_read(E3Graph *g,int id,const char *p){g->current=id;E3Module *m=&g->m[id];int fd=open(p,O_RDONLY|O_NONBLOCK|O_CLOEXEC|O_NOFOLLOW);if(fd<0)return e3_fail(g,"E3-IO001",0);if(fstat(fd,&m->st)||!S_ISREG(m->st.st_mode)){close(fd);return e3_fail(g,"E3-IO001",0);}for(int i=0;i<id;i++)if(same_inode(&g->m[i].st,&m->st)){close(fd);return e3_fail(g,"E3-MOD006",0);}size_t cap=S1_SOURCE_MAX-g->bytes;char *s=malloc(cap+2);if(!s){close(fd);return e3_fail(g,"E3-LIM001",0);}FILE *f=fdopen(fd,"rb");if(!f){close(fd);free(s);return e3_fail(g,"E3-IO001",0);}size_t n=fread(s,1,cap+1,f);bool bad=ferror(f);fclose(f);if(bad||n>cap){free(s);return e3_fail(g,bad?"E3-IO001":"E3-LIM001",0);}bool nul=false;if(memchr(s,'\r',n)||!platform_utf8((unsigned char *)s,n,&nul)||nul){free(s);return e3_fail(g,"E3-FMT001",0);}s[n]=0;m->raw=s;m->path=strdup(p);g->bytes+=n;return m->path!=NULL||e3_fail(g,"E3-LIM001",0);}
/* Explicit override (including an empty value to disable lookup) wins.
 * Only the installed sibling share directory is implicit; no CWD search. */
static const char *e3_stdlib_directory(char *path,size_t cap){
    const char *env=getenv("IDIOM_STDLIB_DIR");if(env)return env;
    char exe[PATH_MAX];ssize_t n=readlink("/proc/self/exe",exe,sizeof exe-1);
    if(n<0||(size_t)n>=sizeof exe-1)return NULL;
    exe[n]=0;char *slash=strrchr(exe,'/');if(!slash)return NULL;*slash=0;
    int k=snprintf(path,cap,"%s/../share/idiom/stdlib",exe);
    if(k<0||(size_t)k>=cap)return NULL;
    struct stat st;if(stat(path,&st)||!S_ISDIR(st.st_mode))return NULL;
    return path;
}
static bool e3_visit(E3Graph *g,int id,int depth){g->current=id;if(depth>32)return e3_fail(g,"E3-LIM001",0);E3Module *m=&g->m[id];if(m->state==1)return e3_fail(g,"E3-MOD005",0);if(m->state==2)return true;m->state=1;
    for(int i=0;i<g->ni;i++)if(g->imp[i].owner==id){g->current=id;E3Import *q=&g->imp[i];int dep=-1;for(int j=0;j<g->count;j++)if(!strcmp(g->m[j].name,q->module))dep=j;
        if(dep<0&&r11_interface_mode){
            char p[PATH_MAX],real[PATH_MAX];struct stat st;
            if(id||!e3_path(p,g->base,q->module,".idiom-interface")||lstat(p,&st)||!S_ISREG(st.st_mode)||!realpath(p,real)||!e3_inside(real,g->base))return e3_fail(g,"E3-MOD007",q->line);
            if(g->count==E3_MAX)return e3_fail(g,"E3-LIM001",q->line);
            dep=g->count++;if(!e3_read(g,dep,real)||!e3_scan(g,dep,q->module))return false;
        }
        if(dep<0){char p[PATH_MAX],d[PATH_MAX],lib[PATH_MAX],libdir[PATH_MAX],real[PATH_MAX];struct stat st;bool local=false,other=false,standard=false;if(!e3_path(p,g->base,q->module,".idiom"))return e3_fail(g,"E3-LIM001",q->line);if(!lstat(p,&st))local=true;else if(errno!=ENOENT)return e3_fail(g,"E3-IO001",q->line);
            if(*g->deps){if(!e3_path(d,g->deps,q->module,".idiom"))return e3_fail(g,"E3-LIM001",q->line);if(!lstat(d,&st))other=true;else if(errno!=ENOENT)return e3_fail(g,"E3-IO001",q->line);}
            /* Explicit override or installed standard library, only as fallback. */
            char installed_stdlib[PATH_MAX];const char *stdlib=e3_stdlib_directory(installed_stdlib,sizeof installed_stdlib);
            if(!local&&!other&&stdlib&&*stdlib){
                if(!realpath(stdlib,libdir)||stat(libdir,&st)||!S_ISDIR(st.st_mode)||!e3_path(lib,libdir,q->module,".idiom"))return e3_fail(g,"E3-IO001",q->line);
                if(!lstat(lib,&st))standard=true;else if(errno!=ENOENT)return e3_fail(g,"E3-IO001",q->line);
            }
            if(local&&other)return e3_fail(g,"E3-MOD006",q->line);
            if(!local&&!other&&!standard)return e3_fail(g,"E3-MOD007",q->line);
            const char *chosen=local?p:(other?d:lib),*dir=local?g->base:(other?g->deps:libdir);if(lstat(chosen,&st)||!S_ISREG(st.st_mode)||!realpath(chosen,real)||!e3_inside(real,dir))return e3_fail(g,"E3-IO001",q->line);if(g->count==E3_MAX)return e3_fail(g,"E3-LIM001",q->line);dep=g->count++;if(!e3_read(g,dep,real)||!e3_scan(g,dep,q->module))return false;
        }
        if(!e3_visit(g,dep,depth+1))return false;
        g->current=id;int j=e3_find_owned(g,dep,q->name);if(j<0||g->sym[j].owner!=dep||!g->sym[j].primary||!g->sym[j].exported)return e3_fail(g,"E3-MOD004",q->line);
    }
    m->state=2;g->order[g->no++]=id;return true;
}
/* Visibility of module symbols. Bounded lexical value-binding witnesses
 * below distinguish ordinary local uses from explicit routine calls. Full
 * type/field namespace resolution remains a semantic objective. */
static bool e3_visible(E3Graph *g,int id,int j){E3Symbol *s=&g->sym[j];if(s->owner==id)return true;for(int i=0;i<g->ni;i++)if(g->imp[i].owner==id&&!strcmp(g->imp[i].module,g->m[s->owner].name)&&!strcmp(g->imp[i].name,s->family))return true;return false;}
/* Colliding primary types and choice variants also receive nominal identities. */
static bool e3c_plan(E3Graph *g){
    /* Resource families have module-owned nominal identities even without collisions. */
    for(int i=0;i<g->ns;i++)if(!strcmp(g->sym[i].category,"resource")){
        E3Symbol *r=&g->sym[i];r->renamed=true;
        if(*r->payload){
            int a=e3_find_owned(g,r->owner,r->acquire),d=e3_find_owned(g,r->owner,r->dispose);
            int p=e3_find_owned(g,r->owner,r->payload);
            if(a<0||d<0||!g->sym[a].routine||!g->sym[d].routine|| (strcmp(r->payload,"integer")&&(p<0||strcmp(g->sym[p].category,"blueprint")))){g->current=r->owner;return e3_fail(g,"E3-MOD001",r->line);}
            g->sym[a].renamed=g->sym[d].renamed=true;
        }
    }
    for(int i=0;i<g->ns;i++)for(int j=i+1;j<g->ns;j++)if(!strcmp(g->sym[i].name,g->sym[j].name))g->sym[i].renamed=g->sym[j].renamed=true;
    for(int i=0;i<g->ni;i++){
        E3Import *q=&g->imp[i];int local=e3_find_owned(g,q->owner,q->name);
        if(local>=0&&!*q->alias){g->current=q->owner;return e3_fail(g,"E3-MOD006",q->line);}
    }
    for(int i=0;i<g->ns;i++)if(g->sym[i].renamed){
        E3Symbol *sym=&g->sym[i];
        if(!e3_identifier(sym->name)||!strncmp(sym->name,"e2internal_",11)){g->current=sym->owner;return e3_fail(g,"E3C-NS002",sym->line);}
        char lowered[sizeof sym->lowered];
        bool same_owner_variant=false;
        if(!sym->primary&&!strcmp(sym->category,"choices"))for(int j=0;j<g->ns;j++)if(j!=i&&g->sym[j].owner==sym->owner&&!strcmp(g->sym[j].name,sym->name))same_owner_variant=true;
        int len=same_owner_variant?snprintf(lowered,sizeof lowered,E3C_PREFIX "V%zu_%s_%zu_%s_%s",strlen(g->m[sym->owner].name),g->m[sym->owner].name,strlen(sym->family),sym->family,sym->name):snprintf(lowered,sizeof lowered,E3C_PREFIX "%zu_%.127s_%.127s",strlen(g->m[sym->owner].name),g->m[sym->owner].name,sym->name);
        if(len<0||(size_t)len>=sizeof sym->lowered){g->current=sym->owner;return e3_fail(g,"E3-LIM001",sym->line);}
        memcpy(sym->lowered,lowered,(size_t)len+1);
    }
    return true;
}
static int e3_qualified(E3Graph *g,int id,const char *qual,const char *name){
    int found=-1;
    for(int j=0;j<g->ns;j++)if(!strcmp(g->sym[j].name,name)){
        E3Symbol *sym=&g->sym[j];
        for(int i=0;i<g->ni;i++){E3Import *q=&g->imp[i];if(q->owner==id&&!strcmp(q->module,g->m[sym->owner].name)&&!strcmp(q->name,sym->family)&&!strcmp(qual,*q->alias?q->alias:q->module)){if(found>=0&&found!=j)return -1;found=j;}}
    }
    return found;
}
/* Resolve a nominal family before resolving its variant. Visibility is
 * inherited only through the imported family; the family qualifier must be unique. */
static int e3_family_variant(E3Graph *g,int id,const char *family,const char *variant,const char *module_qual){
    int owner=-1;
    for(int k=0;k<g->ns;k++){
        E3Symbol *f=&g->sym[k];
        if(!f->primary||strcmp(f->category,"choices")||strcmp(f->name,family)||!e3_visible(g,id,k))continue;
        if(module_qual&&e3_qualified(g,id,module_qual,family)!=k)continue;
        if(owner>=0)return -1;
        owner=f->owner;
    }
    if(owner<0)return -1;
    for(int k=0;k<g->ns;k++){
        E3Symbol *v=&g->sym[k];
        if(v->owner==owner&&!v->primary&&!strcmp(v->category,"choices")&&!strcmp(v->family,family)&&!strcmp(v->name,variant))return k;
    }
    return -1;
}
/* Source qualifiers are import aliases (or unaliased module names).
 * The lowered canonical identity remains private to the compiler. */
static bool e3_namespace(E3Graph *g,int id,const char *qual){
    for(int k=0;k<g->ni;k++){E3Import *q=&g->imp[k];if(q->owner==id&&!strcmp(qual,*q->alias?q->alias:q->module))return true;}
    return false;
}
/* Return the end of a member-first English qualification candidate. */
static size_t e3_from_tail(const char *s,size_t n,size_t end,char qual[E3_WORD]){
    size_t i=end;while(i<n&&(s[i]==' '||s[i]=='\t'))i++;
    if(i==end||!e3_prefix(s+i,n-i,"from"))return end;
    i+=4;size_t sep=i;while(i<n&&(s[i]==' '||s[i]=='\t'))i++;
    if(i==sep||i==n||!e3_letter((unsigned char)s[i]))return end;
    size_t a=i++;while(i<n&&e3_char((unsigned char)s[i]))i++;
    if(i-a>=E3_WORD)return end;
    memcpy(qual,s+a,i-a);qual[i-a]=0;return i;
}
static bool e3c_call_position(const char *s,size_t n,size_t i){while(i<n&&(s[i]==' '||s[i]=='\t'))i++;return e3_prefix(s+i,n-i,"taking");}
/* Bounded grammar-position bridge. Never rewrite an arbitrary local, field,
 * generic binder or interpolation placeholder into a type or variant. The
 * core parser and semantic checker still validate every rewritten use. */
static bool e3d_previous(const char *s,size_t *a,char word[E3_WORD]){
    size_t end=*a;while(end&&(s[end-1]==' '||s[end-1]=='\t'))end--;
    size_t start=end;while(start&&e3_char((unsigned char)s[start-1]))start--;
    if(start==end||end-start>=E3_WORD||!e3_letter((unsigned char)s[start])){word[0]=0;return false;}
    memcpy(word,s+start,end-start);word[end-start]=0;*a=start;return true;
}
static bool e3d_position(E3Graph *g,const E3Symbol *sym,const char *s,size_t n,size_t a,size_t end,int line,bool qualified){
    /* Calls can begin after punctuation, including inside mathematical
     * parentheses. Preserve the existing routine-call position rule. */
    if(sym->routine&&e3c_call_position(s,n,end))return true;
    size_t q=a;char prev[E3_WORD],before[E3_WORD];
    if(!e3d_previous(s,&q,prev))return false;
    size_t in=e3_indent(s,n);
    if(in==4&&e3_prefix(s+in,n-in,"resource")&&!qualified){
        if(sym->routine&&(!strcmp(prev,"acquire")||!strcmp(prev,"dispose")))return true;
        if(!strcmp(sym->category,"blueprint")&&!strcmp(prev,"payload"))return true;
    }
    if(!strcmp(sym->category,"resource")){
        if(!strcmp(prev,"family"))return !qualified&&line==sym->line&&in==4&&e3_prefix(s+in,n-in,"resource");
        if(!strcmp(prev,"resource"))return true; /* type expression */
        if(!strcmp(prev,"open")||!strcmp(prev,"receive"))return e3d_previous(s,&q,before)&&!strcmp(before,"resource");
        return false;
    }
    if(!qualified&&line==sym->line&&((sym->primary&&in==4&&!strcmp(prev,sym->category))||(!sym->primary&&in==8&&!strcmp(sym->category,"choices")&&!strcmp(prev,"choice"))))return true;
    if(sym->routine)return qualified&&!strcmp(prev,"perform");
    if(!sym->primary)return !strcmp(sym->category,"choices")&&(!strcmp(prev,"choice")||!strcmp(prev,"when"));
    if(!strcmp(prev,"type")||!strcmp(prev,"build")||!strcmp(prev,"optional"))return true;
    if(!strcmp(sym->category,"issue")&&(!strcmp(prev,"raise")||!strcmp(prev,"propagate")))return true;
    if(!strcmp(prev,"back"))return e3d_previous(s,&q,before)&&!strcmp(before,"giving");
    if(!strcmp(prev,"to"))return e3d_previous(s,&q,before)&&!strcmp(before,"conforms");
    if(!strcmp(prev,"implementation"))return in==4;
    if(!strcmp(prev,"for"))return in==4&&e3_prefix(s+in,n-in,"implementation");
    if(!strcmp(prev,"taking"))return in==8&&e3_prefix(s+in,n-in,"choice");
    if(!strcmp(prev,"of")&&e3d_previous(s,&q,before)){
        if(!strcmp(before,"list")||!strcmp(before,"present")||!strcmp(before,"absent"))return true;
        for(int k=0;k<g->ns;k++)if(g->sym[k].primary&&!strcmp(g->sym[k].category,"blueprint")&&!strcmp(g->sym[k].name,before))return true;
        /* In Holder from Library of Payload from Library the previous
         * token is the qualifier, not the generic blueprint name. */
        char connector[E3_WORD],head[E3_WORD];
        if(e3d_previous(s,&q,connector)&&!strcmp(connector,"from")&&e3d_previous(s,&q,head)){
            int owner=e3_qualified(g,g->current,before,head);
            if(owner>=0&&g->sym[owner].primary&&!strcmp(g->sym[owner].category,"blueprint"))return true;
        }
    }
    return false;
}
/* Map rewritten ASCII identifier spans to original scalar columns. */
static size_t e3c_scalars(const char *p,size_t n){size_t k=0;for(size_t i=0;i<n;i++)if(((unsigned char)p[i]&0xc0)!=0x80)k++;return k;}
static bool e3c_record(E3Graph *g,E3Rewrite r,int line){
    if(g->rewrite_n==131072)return e3_fail(g,"E3-LIM001",line);
    if(g->rewrite_n==g->rewrite_cap){size_t cap=g->rewrite_cap?g->rewrite_cap*2:32;E3Rewrite *p=realloc(g->rewrites,cap*sizeof *p);if(!p)return e3_fail(g,"E3-LIM001",line);g->rewrites=p;g->rewrite_cap=cap;}
    g->rewrites[g->rewrite_n++]=r;return true;
}
/* A bounded lexical witness for declarations whose binding scope is explicit
 * in the English grammar. This is not a second type checker: the native
 * parser/semantic pass must still validate declarations, scopes and uses.
 * It never authorizes an explicit call or a namespace-alias collision. */
typedef struct {size_t start,end;} E3LineWord;
static bool e3_lword(const char *s,E3LineWord t,const char *w){return t.end-t.start==strlen(w)&&!memcmp(s+t.start,w,t.end-t.start);}
static size_t e3_local_prepare(E3Graph *g,int id,const char *s,size_t n,E3LocalDecl pending[32]){
    if(g->local_owner!=id){g->local_owner=id;g->local_count=0;}
    if(e3_blank(s,n))return 0;
    size_t in=e3_indent(s,n);
    if(in<=4)g->local_count=0;
    while(g->local_count&&g->locals[g->local_count-1].indent>in)g->local_count--;
    E3LineWord words[256];size_t count=0,pos=in;
    /* Only a leading sequence of bare words is needed. Stop before literals,
     * punctuation or comments; never interpret their contents as declarations. */
    while(pos<n&&count<sizeof words/sizeof *words){
        while(pos<n&&(s[pos]==' '||s[pos]=='\t'))pos++;
        if(pos==n||!e3_letter((unsigned char)s[pos]))break;
        size_t start=pos++;while(pos<n&&e3_char((unsigned char)s[pos]))pos++;
        if(pos-start>=E3_WORD)break;
        words[count++]=(E3LineWord){start,pos};
        if(pos<n&&s[pos]!=' '&&s[pos]!='\t')break;
    }
    size_t np=0;
    if(in==4&&count&&e3_lword(s,words[0],"routine")){
        for(size_t i=2;i+3<count&&np<32;i++)if((e3_lword(s,words[i],"taking")||e3_lword(s,words[i],"and"))&&e3_lword(s,words[i+2],"of")&&e3_lword(s,words[i+3],"type"))pending[np++]=(E3LocalDecl){words[i+1].start,words[i+1].end,8};
    }else if(in>=8&&count>=4){
        size_t k=0,scope=in;
        if(e3_lword(s,words[0],"create"))k=e3_lword(s,words[1],"mutable")?2:1;
        else if((e3_lword(s,words[0],"for")&&e3_lword(s,words[1],"every"))||(e3_lword(s,words[0],"recover")&&e3_lword(s,words[1],"taking"))){k=2;scope=in+4;}
        if(k&&k+2<count&&e3_lword(s,words[k+1],"of")&&e3_lword(s,words[k+2],"type"))pending[np++]=(E3LocalDecl){words[k].start,words[k].end,scope};
        else if(e3_lword(s,words[0],"when")&&count>=5&&e3_lword(s,words[count-3],"as")&&e3_lword(s,words[count-1],"then")){
            /* The native match parser validates the variant and payload;
             * witness only its explicit arm-local binding. */
            pending[np++]=(E3LocalDecl){words[count-2].start,words[count-2].end,in+4};
        }
    }
    return np;
}
static bool e3_local_value(E3Graph *g,const char *s,size_t n,size_t a,size_t b,const E3LocalDecl *pending,size_t np){
    for(size_t i=0;i<np;i++)if(a==pending[i].start&&b==pending[i].end)return true;
    size_t in=e3_indent(s,n);
    for(size_t i=g->local_count;i>0;i--){const E3Local *l=&g->locals[i-1];if(l->indent<=in&&strlen(l->name)==b-a&&!memcmp(s+a,l->name,b-a))return true;}
    return false;
}
static void e3_local_commit(E3Graph *g,const char *s,const E3LocalDecl *pending,size_t np){
    for(size_t i=0;i<np&&g->local_count<E3_SYMS;i++){
        E3Local *l=&g->locals[g->local_count++];size_t n=pending[i].end-pending[i].start;
        memcpy(l->name,s+pending[i].start,n);l->name[n]=0;l->indent=pending[i].indent;
    }
}
/* Resolve routine-call positions in the native lexer's encoded STRING token.
 * The adapter preserves raw source spans; it does not decode Unicode values. */
static bool e3_interp_copy(E3Graph *g,const char *s,size_t a,size_t b,const char *replacement,char *out,size_t *used,size_t *sc,size_t *oc,int line){
    size_t source_len=e3c_scalars(s+a,b-a),len=replacement?strlen(replacement):b-a;
    const char *data=replacement?replacement:s+a;
    if(len>S1_SOURCE_MAX-*used)return e3_fail_at(g,"E3-LIM001",line,*sc);
    size_t output_len=e3c_scalars(data,len);
    if(replacement){E3Rewrite r={*sc,*oc,source_len,output_len};if(!e3c_record(g,r,line))return false;}
    memcpy(out+*used,data,len);*used+=len;*sc+=source_len;*oc+=output_len;return true;
}
static bool e3_interp_render_tokens(E3Graph *g,int id,const char *s,size_t n,size_t *cursor,int line,char *out,size_t *used,size_t *sc,size_t *oc,const char *raw,const size_t *span){
    size_t i=*cursor;
    if(!e3_interp_copy(g,raw,span[i],span[i+1],NULL,out,used,sc,oc,line))return false;
    i++;bool placeholder=false,inner=false;
    while(i<n){
        size_t a=i;const char *replacement=NULL;
        if(s[i]=='\\'){
            while(i<n&&s[i]=='\\')i++;
            size_t slash_count=i-a;
            if(i<n&&s[i]=='"'&&(slash_count%2)){
                if(placeholder&&((slash_count-1)/2)%2==0)inner=!inner;
                i++;
            }else if(i<n&&(slash_count%2)){
                if(s[i]=='u'){
                    /* Native JSON spelling: printable ASCII is already decoded;
                     * all remaining Unicode escapes are opaque six-byte units.
                     * A non-ASCII/control scalar cannot be a bare IDIOM word. */
                    if(n-i<5)return e3_fail_at(g,"S1-ABI001",line,*sc);
                    if(placeholder&&!inner)return e3_fail_at(g,"S0-P004",line,*sc);
                    i+=5;
                }else i++;
            }
        }else if(s[i]=='"'){
            if(!e3_interp_copy(g,raw,span[i],span[i+1],NULL,out,used,sc,oc,line))return false;
            *cursor=i+1;return true;
        }else if(!inner&&!placeholder&&(s[i]=='{'||s[i]=='}')&&i+1<n&&s[i+1]==s[i])i+=2;
        else if(!inner&&s[i]=='{'){placeholder=true;i++;}
        else if(!inner&&s[i]=='}'){placeholder=false;i++;}
        else if(placeholder&&!inner&&e3_letter((unsigned char)s[i])){
            i++;while(i<n&&e3_char((unsigned char)s[i]))i++;
            if(i-a<E3_WORD){
                char name[E3_WORD],qual[E3_WORD];memcpy(name,s+a,i-a);name[i-a]=0;
                size_t tail=e3_from_tail(s,n,i,qual);
                bool qualified=tail!=i&&e3c_call_position(s,n,tail);
                if(qualified||e3c_call_position(s,n,i)){
                    int first=e3_find(g,name),target=-1;
                    if(qualified&&e3_namespace(g,id,qual)){
                        target=e3_qualified(g,id,qual,name);
                        if(target<0||!g->sym[target].routine)return e3_fail_at(g,"E3-MOD011",line,*sc);
                    }else if(first>=0&&g->sym[first].routine){
                        if(qualified)return e3_fail_at(g,"E3-MOD011",line,*sc);
                        target=e3_find_owned(g,id,name);
                        if(target<0)for(int k=0;k<g->ns;k++)if(g->sym[k].routine&&!strcmp(g->sym[k].name,name)&&e3_visible(g,id,k)){
                            if(target>=0)return e3_fail_at(g,"E3C-NS001",line,*sc);
                            target=k;
                        }
                        if(target<0||!g->sym[target].routine)return e3_fail_at(g,"E3-MOD010",line,*sc);
                    }else{
                        /* No source-level use of a compiler-generated routine identity. */
                        for(int k=0;k<g->ns;k++)if(g->sym[k].routine&&g->sym[k].renamed&&!strcmp(g->sym[k].lowered,name))return e3_fail_at(g,"E3C-NS002",line,*sc);
                    }
                    if(target>=0){replacement=g->sym[target].renamed?g->sym[target].lowered:g->sym[target].name;if(qualified)i=tail;}
                }
            }
        }else{
            /* Count Unicode scalar columns, not individual UTF-8 bytes. */
            i++;while(i<n&&((unsigned char)s[i]&0xc0)==0x80)i++;
        }
        if(!e3_interp_copy(g,raw,span[a],span[i],replacement,out,used,sc,oc,line))return false;
    }
    *cursor=i;return true; /* Core lexer reports unterminated templates. */
}
/* Scan the exact outer string with the native lexer, then align its canonical
 * JSON token with raw lexical units. The span map does not compute scalar
 * values: only the lexer decides whether an escape is legal and its spelling.
 * Intermediate JSON bytes map to the unit start; the final boundary maps to
 * the original unit end. Rewrites never cut a canonical escape in half. */
static bool e3_interp_render(E3Graph *g,int id,const char *raw,size_t n,size_t *cursor,int line,char *out,size_t *used,size_t *sc,size_t *oc){
    size_t start=*cursor,end=start+1;
    while(end<n){
        if(raw[end]=='"'){end++;break;}
        if(raw[end]=='\\'&&end+1<n)end++;
        end++;
    }
    size_t len=end-start;
    char *source=malloc(len+1);
    if(!source)return e3_fail_at(g,"E3-LIM001",line,*sc);
    memcpy(source,raw+start,len);source[len]=0;
    idiom_gc_root_node *roots=idiom_gc_root_mark(),*temps=idiom_gc_temp_mark();
    const char *managed=platform_managed_source(source);free(source);
    idiom_gc_root(&managed,idiom_gc_trace_string);
    idiom_record_TokenResult scanned=idiom_r_scan(managed);
    idiom_gc_root(&scanned,idiom_gc_trace_record_TokenResult);
    char *text=NULL;const char *error=NULL;size_t error_col=*sc;
    if(*scanned.f_error){
        char code[64];long long row=0,col=0;
        if(sscanf(scanned.f_error,"IDIOM-S1|%63[A-Z0-9-]|%lld|%lld",code,&row,&col)==3){
            static const char *const known[]={"S0-L001","S0-L002","S0-L003","S1-LIM001","S1-LIM002","S1-FMT001"};
            for(size_t x=0;x<sizeof known/sizeof *known;x++)if(!strcmp(code,known[x]))error=known[x];
            if(row==1&&col>0&&(size_t)col<=len+1)error_col+=((size_t)col-1);
        }
        if(!error)error="S1-ABI001";
    }else if(scanned.f_tokens.len!=3||strcmp(scanned.f_tokens.data[0].f_kind,"STRING"))error="S1-ABI001";
    else {text=strdup(scanned.f_tokens.data[0].f_raw);if(!text)error="E3-LIM001";}
    idiom_gc_root_restore(roots);idiom_gc_temp_restore(temps);
    idiom_gc_maybe_collect();
    if(error)return e3_fail_at(g,error,line,error_col);
    size_t k=strlen(text),i=start+1,j=1;
    size_t *span=malloc((k+1)*sizeof *span);
    if(!span){free(text);return e3_fail_at(g,"E3-LIM001",line,*sc);}
    bool aligned=k>=2&&text[0]=='"'&&text[k-1]=='"'&&len>=2&&raw[end-1]=='"';
    span[0]=start;span[1]=i;
    while(aligned&&i<end-1&&j<k-1){
        size_t a=i,b=j;
        if(raw[i]=='\\'){
            if(i+1>=end-1){aligned=false;break;}
            i+=2;
            if(raw[i-1]=='u'){
                while(i<end-1&&raw[i]!='}')i++;
                if(i==end-1){aligned=false;break;}
                i++;
            }
        }else {i++;while(i<end-1&&((unsigned char)raw[i]&0xc0)==0x80)i++;}
        if(text[j]=='\\'){
            if(j+1>=k-1){aligned=false;break;}
            if(text[j+1]=='u'){
                if(k-1-j<6){aligned=false;break;}
                bool high=text[j+2]=='d'&&strchr("89ab",text[j+3])!=NULL;
                j+=6;
                if(high){if(k-1-j<6||text[j]!='\\'||text[j+1]!='u'){aligned=false;break;}j+=6;}
            }else j+=2;
        }else j++;
        for(size_t z=b+1;z<j;z++)span[z]=a;
        span[j]=i;
    }
    aligned=aligned&&i==end-1&&j==k-1;
    if(!aligned){free(text);free(span);return e3_fail_at(g,"S1-ABI001",line,*sc);}
    span[k]=end;size_t at=0;
    bool ok=e3_interp_render_tokens(g,id,text,k,&at,line,out,used,sc,oc,raw,span);
    if(ok)*cursor=span[at];
    free(text);free(span);return ok;
}
static bool e3_render(E3Graph *g,int id,const char *s,size_t n,int line,char *out,size_t *used){
    g->current=id;size_t first_rewrite=g->rewrite_n,source_col=1,output_col=1;
    E3LocalDecl pending[32];size_t np=e3_local_prepare(g,id,s,n,pending);
    for(size_t i=0;i<n;){size_t a=i,copy=a;const char *replacement=NULL;
        if(i+1<n&&s[i]=='-'&&s[i+1]=='-')i=n;
        else if(s[i]=='"'){
            size_t prev_at=i;char prev[E3_WORD];
            if(e3d_previous(s,&prev_at,prev)&&!strcmp(prev,"interpolate")){
                if(!e3_interp_render(g,id,s,n,&i,line,out,used,&source_col,&output_col))return false;
                continue;
            }
            i++;while(i<n&&s[i]!='"'){if(s[i]=='\\'&&i+1<n)i++;i++;}if(i<n)i++;
        }
        else if(e3_letter((unsigned char)s[i])){i++;while(i<n&&e3_char((unsigned char)s[i]))i++;
            if(i+1<n&&s[i]==':'&&s[i+1]==':')return e3_fail_at(g,"E3-MOD011",line,source_col);
            char qual[E3_WORD],name[E3_WORD];size_t tail=e3_from_tail(s,n,i,qual);
            int qualified_symbol=-1;bool namespace_use=false;
            if(tail!=i&&i-a<E3_WORD){
                memcpy(name,s+a,i-a);name[i-a]=0;
                namespace_use=e3_namespace(g,id,qual);
                size_t previous=a;char prev[E3_WORD],module_qual[E3_WORD];
                size_t family_tail=e3_from_tail(s,n,tail,module_qual);
                bool variant_position=e3d_previous(s,&previous,prev)&&(!strcmp(prev,"choice")||!strcmp(prev,"when"));
                if(variant_position&&(family_tail!=tail||!namespace_use)){
                    int family_symbol=e3_family_variant(g,id,qual,name,family_tail!=tail?module_qual:NULL);
                    if(family_symbol<0)return e3_fail_at(g,"E3-MOD011",line,source_col);
                    qualified_symbol=family_symbol;namespace_use=true;tail=family_tail;
                }else if(namespace_use){
                    qualified_symbol=e3_qualified(g,id,qual,name);
                    if(qualified_symbol<0)return e3_fail_at(g,"E3-MOD011",line,source_col);
                }else{
                    /* Unknown namespace in a routine-call or nominal-type position.
                     * An ordinary property from a value remains core syntax. */
                    int first=e3_find(g,name);
                    if(first>=0&&e3d_position(g,&g->sym[first],s,n,a,tail,line,true))return e3_fail_at(g,"E3-MOD011",line,source_col);
                }
            }
            if(namespace_use){
                E3Symbol *sym=&g->sym[qualified_symbol];
                if(!e3d_position(g,sym,s,n,a,tail,line,true))return e3_fail_at(g,"E3C-NS002",line,source_col);
                replacement=sym->renamed?sym->lowered:sym->name;i=tail;
            }else if(i-a<E3_WORD){
                char w[E3_WORD];memcpy(w,s+a,i-a);w[i-a]=0;if(e3_namespace(g,id,w))return e3_fail_at(g,"E3-MOD011",line,source_col);if(e3c_library_mode&&!strcmp(w,"main"))return e3_fail_at(g,"E3C-LIB001",line,source_col);int first=e3_find(g,w);
                if(first>=0){
                    int local_routine=e3_find_owned(g,id,w);size_t previous=a;char prev[E3_WORD];
                    bool invocation=e3c_call_position(s,n,i)||(e3d_previous(s,&previous,prev)&&!strcmp(prev,"perform"));
                    bool declaration=local_routine>=0&&e3d_position(g,&g->sym[local_routine],s,n,a,i,line,false);
                    bool value=g->sym[first].routine&&!invocation&&!declaration&&e3_local_value(g,s,n,a,i,pending,np);
                    if(value){/* Preserve a witnessed ordinary binding. */}
                    else if(!g->sym[first].renamed){if(!e3_visible(g,id,first))return e3_fail_at(g,"E3-MOD010",line,source_col);}
                    else {
                        int own=e3_find_owned(g,id,w),j=own;
                        if(!g->sym[first].primary&&!strcmp(g->sym[first].category,"choices")&&own>=0){
                            int local_count=0,declared=-1;
                            for(int k=0;k<g->ns;k++)if(g->sym[k].owner==id&&!strcmp(g->sym[k].name,w)){
                                local_count++;if(g->sym[k].line==line&&e3_indent(s,n)==8&&e3_prefix(s+8,n-8,"choice"))declared=k;
                            }
                            if(declared>=0)own=j=declared;
                            else if(local_count>1)return e3_fail_at(g,"E3C-NS001",line,source_col);
                        }
                        if(g->sym[first].routine&&!e3c_call_position(s,n,i)&&!(own>=0&&e3d_position(g,&g->sym[own],s,n,a,i,line,false)))return e3_fail_at(g,"E3C-NS002",line,source_col);
                        if(j<0)for(int k=0;k<g->ns;k++)if(!strcmp(g->sym[k].name,w)&&e3_visible(g,id,k)){
                            if(j>=0)return e3_fail_at(g,"E3C-NS001",line,source_col);
                            j=k;
                        }
                        if(j<0)return e3_fail_at(g,"E3-MOD010",line,source_col);
                        if(!e3d_position(g,&g->sym[j],s,n,a,i,own>=0?line:-1,false))return e3_fail_at(g,"E3C-NS002",line,source_col);
                        replacement=g->sym[j].lowered;
                    }
                }
            }
        }else i++;
        const char *data=replacement?replacement:s+copy;size_t len=replacement?strlen(replacement):i-copy;
        if(len>S1_SOURCE_MAX-*used)return e3_fail_at(g,"E3-LIM001",line,source_col);
        size_t source_len=e3c_scalars(s+a,i-a),output_len=e3c_scalars(data,len);
        if(replacement||copy!=a){E3Rewrite r={source_col,output_col,source_len,output_len};if(!e3c_record(g,r,line))return false;}
        source_col+=source_len;output_col+=output_len;
        memcpy(out+*used,data,len);*used+=len;
    }
    if(*used==S1_SOURCE_MAX)return e3_fail_at(g,"E3-LIM001",line,source_col);
    out[(*used)++]='\n';g->origins[g->origins_n++]=(E3Origin){id,line,first_rewrite,g->rewrite_n-first_rewrite};e3_local_commit(g,s,pending,np);return true;
}
static E3Graph *e3_resolve(const char *input,const char *output,const char *raw,size_t n,const struct stat *src,char **merged){E3Graph *g=calloc(1,sizeof *g);if(!g)return NULL;g->count=1;g->bytes=n;g->m[0].st=*src;g->m[0].raw=strdup(raw);g->m[0].path=realpath(input,NULL);if(!g->m[0].raw||!g->m[0].path){e3_fail(g,"E3-IO001",0);return g;}if(strlen(g->m[0].path)>=PATH_MAX){e3_fail(g,"E3-LIM001",0);return g;}strcpy(g->base,g->m[0].path);char *slash=strrchr(g->base,'/');if(!slash){e3_fail(g,"E3-IO001",0);return g;}if(slash==g->base)slash[1]=0;else *slash=0;
    char project[PATH_MAX],manifest[PATH_MAX],candidate[PATH_MAX];strcpy(project,g->base);slash=strrchr(project,'/');struct stat st;if(slash&&!strcmp(slash+1,"src")){if(slash==project)slash[1]=0;else *slash=0;if(e3_path(manifest,project,"idiom.toml","")&&!lstat(manifest,&st)&&S_ISREG(st.st_mode)&&e3_path(candidate,project,"deps","")&&!lstat(candidate,&st)){if(!S_ISDIR(st.st_mode)||!realpath(candidate,g->deps)||!e3_inside(g->deps,project)){e3_fail(g,"E3-IO001",0);return g;}}}
    if(!e3_scan(g,0,NULL)||!e3_visit(g,0,1)||!e3c_plan(g))return g;
    for(int i=0;i<g->count;i++)if(output&&platform_same(g->m[i].path,output)){e3_fail(g,"S1-CLI002",0);return g;}
    char *text=malloc(S1_SOURCE_MAX+1);if(!text){e3_fail(g,"E3-LIM001",0);return g;}size_t used=(size_t)snprintf(text,S1_SOURCE_MAX+1,"module %s contains\n",g->m[0].name);
    /* Each emitted line receives its original file and line. */
    g->origins=calloc(g->bytes+g->count+2,sizeof *g->origins);if(!g->origins){free(text);e3_fail(g,"E3-LIM001",0);return g;}g->origins_n=2;g->origins[1]=(E3Origin){0,1,0,0};
    for(int z=0;z<g->no;z++){int id=g->order[z];const char *s=g->m[id].raw;bool header=false;for(int line=1;*s;line++){const char *e=strchr(s,'\n');size_t len=e?(size_t)(e-s):strlen(s),in=e3_indent(s,len);if(!header){if(!e3_blank(s,len))header=true;}else if(!(in==4&&(e3_prefix(s+4,len-4,"import")||e3_prefix(s+4,len-4,"export")))){if(!e3_render(g,id,s,len,line,text,&used)){free(text);return g;}}if(!e)break;s=e+1;}}
    text[used]=0;
    if(g->origins_n>2){E3Origin last=g->origins[g->origins_n-1];g->origins[g->origins_n++]=(E3Origin){last.module,last.line+1,0,0};}
    *merged=text;return g;
}
static int e3_diagnostic(const E3Graph *g){fprintf(stderr,"IDIOM-S1|%s|%d|%d\n",g->err?g->err:"E3-LIM001",g->line,g->line?(g->column?g->column:5):0);const char *env=getenv("IDIOM_MODULE_DIAGNOSTICS");if(env&&!strcmp(env,"1")&&g->error_module>=0&&g->error_module<g->count&&g->m[g->error_module].path)fprintf(stderr,"idiom: original source %s:%d (module loader)\n",g->m[g->error_module].path,g->line);return 2;}

/* Preserve the established first diagnostic line, append optional source origin. */
static void e3_origin(const E3Graph *g,const char *message){
    const char *env=getenv("IDIOM_MODULE_DIAGNOSTICS");if(!env||strcmp(env,"1"))return;
    const char *p=strchr(message,'|');if(!p)return;p=strchr(p+1,'|');if(!p)return;char *end;long line=strtol(p+1,&end,10);if(*end!='|'||line<1||(size_t)line>=g->origins_n)return;
    E3Origin o=g->origins[line];long col=strtol(end+1,NULL,10),mapped=col,delta=0;
    if(col>0)for(size_t i=o.first;i<o.first+o.count;i++){E3Rewrite r=g->rewrites[i];
        if((size_t)col<r.output_col){mapped=col+delta;break;}
        if((size_t)col<r.output_col+r.output_len){mapped=(long)r.source_col;break;}
        delta+=(long)r.source_len-(long)r.output_len;mapped=col+delta;
    }
    if(o.count)fprintf(stderr,"idiom: original source %s:%d:%ld (resolved column %ld)\n",g->m[o.module].path,o.line,mapped,col);
    else fprintf(stderr,"idiom: original source %s:%d:%ld\n",g->m[o.module].path,o.line,mapped);
}

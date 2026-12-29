/* R12: opt-in checked recoverable-issue contracts. The native IDIOM semantic
 * graph is authoritative for inference; this adapter only reads its summaries
 * and checks the explicitly supplied upper bound. No source grammar change. */
#define R12_CONTRACT_MAX ((size_t)1048576)
#define R12_ROUTINE_MAX 4096
static const char *r12_effect_file=NULL;
static bool r12_effect_export=false;
static int64_t r12_member(idiom_list_rec_JNode t,int64_t p,const char *key){
    if(p<0||(uint64_t)p>=t.len)return -1;
    int64_t end=t.data[p].f_last;
    if(end<=p||(uint64_t)end>t.len)return -1;
    for(int64_t i=p+1;i<end;){
        idiom_record_JNode *n=&t.data[i];
        if(n->f_parent!=p||n->f_last<=i||n->f_last>end)return -1;
        if(!strcmp(n->f_key,key))return i;
        i=n->f_last;
    }
    return -1;
}
static bool r12_name(const char *p){
    size_t n=0;
    for(;*p;p++,n++){
        bool alpha=(*p>='a'&&*p<='z')||(*p>='A'&&*p<='Z')||*p=='_';
        if(!alpha&&(!n||*p<'0'||*p>'9'))return false;
        if(n>=1024)return false;
    }
    return n>0;
}
static int r12_cmp(const void *a,const void *b){return strcmp(*(const char *const *)a,*(const char *const *)b);}
typedef struct {const char *name;const char **issues;size_t count;bool seen;} R12Effect;
static int r12_row_cmp(const void *a,const void *b){return strcmp(((const R12Effect*)a)->name,((const R12Effect*)b)->name);}
static void r12_free(R12Effect *rows,size_t n){if(rows){for(size_t i=0;i<n;i++)free(rows[i].issues);free(rows);}}
/* Parse the compiler-produced report. The caller roots the report string;
 * this function roots the native JSON tree until the policy check finishes. */
static int r12_report(const char *report,const char *policy,char **output){
    idiom_record_NodeTree tree=idiom_r_scan_tree(report);
    if(*tree.f_error||!tree.f_items.len)return platform_error(2,"E6A-CONTRACT003");
    idiom_gc_root_node *mark=idiom_gc_root_mark();
    idiom_gc_root(&tree,idiom_gc_trace_record_NodeTree);
    idiom_list_rec_JNode t=tree.f_items;
    int64_t format=r12_member(t,0,"format"), arr=r12_member(t,0,"routines");
    int rc=2;R12Effect *rows=NULL;size_t n=0;char *data=NULL,*contract=NULL;
    if(format<0||strcmp(t.data[format].f_value,"IDIOM-E6A-SEMANTIC-1")||arr<0||strcmp(t.data[arr].f_kind,"array"))goto bad;
    rows=calloc(R12_ROUTINE_MAX,sizeof *rows);if(!rows)goto io;
    for(int64_t i=arr+1;i<t.data[arr].f_last;){
        int64_t name=r12_member(t,i,"name"), effects=r12_member(t,i,"escaping_issues");
        if(n==R12_ROUTINE_MAX||name<0||effects<0||strcmp(t.data[name].f_kind,"string")||!r12_name(t.data[name].f_value)||strcmp(t.data[effects].f_kind,"array"))goto bad;
        R12Effect *r=&rows[n++];r->name=t.data[name].f_value;
        int64_t count=t.data[effects].f_last-effects-1;
        if(count<0||count>4096)goto bad;
        if(count){r->issues=calloc((size_t)count,sizeof *r->issues);if(!r->issues)goto io;}
        for(int64_t j=effects+1;j<t.data[effects].f_last;j++){
            if(t.data[j].f_parent!=effects||strcmp(t.data[j].f_kind,"string")||!r12_name(t.data[j].f_value))goto bad;
            r->issues[r->count++]=t.data[j].f_value;
        }
        if(r->count>1)qsort(r->issues,r->count,sizeof *r->issues,r12_cmp);
        for(size_t j=1;j<r->count;j++)if(!strcmp(r->issues[j-1],r->issues[j]))goto bad;
        if(t.data[i].f_last<=i||t.data[i].f_last>t.data[arr].f_last)goto bad;
        i=t.data[i].f_last;
    }
    if(!n)goto bad;
    qsort(rows,n,sizeof *rows,r12_row_cmp);
    for(size_t i=1;i<n;i++)if(!strcmp(rows[i-1].name,rows[i].name))goto bad;
    if(output){
        const char header[]="IDIOM-EFFECT-CONTRACT-1\n";
        size_t size=sizeof header-1;
        for(size_t i=0;i<n;i++){
            size+=9+strlen(rows[i].name);
            for(size_t j=0;j<rows[i].count;j++)size+=1+strlen(rows[i].issues[j]);
            if(size>R12_CONTRACT_MAX)goto bad;
        }
        contract=malloc(size+1);if(!contract)goto io;
        char *p=contract;memcpy(p,header,sizeof header-1);p+=sizeof header-1;
        for(size_t i=0;i<n;i++){
            p+=sprintf(p,"routine %s",rows[i].name);
            for(size_t j=0;j<rows[i].count;j++)p+=sprintf(p," %s",rows[i].issues[j]);
            *p++='\n';
        }
        *p=0;*output=contract;contract=NULL;rc=0;goto done;
    }
    /* Read one bounded regular-file snapshot; never block on FIFO or follow
     * the final symlink. Policy files are trusted user input, not signatures. */
    int fd=open(policy,O_RDONLY|O_NONBLOCK|O_NOFOLLOW|O_CLOEXEC);
    struct stat st;
    if(fd<0)goto io;
    if(fstat(fd,&st)||!S_ISREG(st.st_mode)||st.st_size<=0||(uint64_t)st.st_size>R12_CONTRACT_MAX){close(fd);goto malformed;}
    size_t sz=(size_t)st.st_size,off=0;data=malloc(sz+1);if(!data){close(fd);goto io;}
    while(off<sz){ssize_t got=read(fd,data+off,sz-off);if(got<0&&errno==EINTR)continue;if(got<=0){close(fd);goto io;}off+=(size_t)got;}
    char extra;ssize_t got;do{got=read(fd,&extra,1);}while(got<0&&errno==EINTR);
    if(close(fd)||got!=0)goto io;
    data[sz]=0;
    if(data[sz-1]!='\n'||memchr(data,0,sz))goto malformed;
    for(size_t i=0;i<sz;i++)if(data[i]!='\n'&&(data[i]<' '||data[i]>'~'))goto malformed;
    char *line=data,*nl=strchr(line,'\n');*nl=0;
    if(strcmp(line,"IDIOM-EFFECT-CONTRACT-1"))goto malformed;
    line=nl+1;
    while(*line){
        nl=strchr(line,'\n');if(!nl)goto malformed;*nl=0;
        if(strncmp(line,"routine ",8))goto malformed;
        char *nm=line+8,*tail=strchr(nm,' ');if(tail)*tail++=0;
        if(!r12_name(nm))goto malformed;
        R12Effect needle={nm,NULL,0,false};R12Effect *r=bsearch(&needle,rows,n,sizeof *rows,r12_row_cmp);
        if(!r||r->seen)goto malformed;
        r->seen=true;
        const char *allowed[4096];size_t ac=0;
        while(tail){
            char *v=tail;tail=strchr(tail,' ');if(tail)*tail++=0;
            if(ac==4096||!r12_name(v))goto malformed;
            allowed[ac++]=v;
        }
        if(ac>1)qsort(allowed,ac,sizeof *allowed,r12_cmp);
        for(size_t j=1;j<ac;j++)if(!strcmp(allowed[j-1],allowed[j]))goto malformed;
        for(size_t j=0;j<r->count;j++)if(!bsearch(&r->issues[j],allowed,ac,sizeof *allowed,r12_cmp)){
            fprintf(stderr,"idiom: routine %s escapes undeclared checked issue %s\n",r->name,r->issues[j]);
            rc=platform_error(2,"E6A-CONTRACT001");goto done;
        }
        line=nl+1;
    }
    for(size_t i=0;i<n;i++)if(!rows[i].seen){fprintf(stderr,"idiom: missing effect contract for routine %s\n",rows[i].name);goto malformed;}
    rc=0;goto done;
bad:rc=platform_error(2,"E6A-CONTRACT003");goto done;
malformed:rc=platform_error(2,"E6A-CONTRACT002");goto done;
io:rc=platform_error(3,"E6A-CONTRACT004");
done:free(contract);free(data);r12_free(rows,n);idiom_gc_root_restore(mark);return rc;
}

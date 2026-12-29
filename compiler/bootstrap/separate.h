/* Native independent-object CLI, bounded scalar/list and finite record interface v1.
 * The native frontend checks original graph and each projected source unit.
 * No Python, shell command strings, or fallback to whole-program linking. */
#include "separate_runtime_pins.h"
#include "unit_cache.h"
#define E3N_MAX_MODULES 16
#define E3N_MAX_ROUTINES 256
#define E3N_MAX_PARAMS 32
#define E3N_IDENT 320
#define E3N_BASE_TYPES 10
#define R10_OPTIONAL_BASE 7
#define E3N_MAX_RECORDS 64
#define E3N_MAX_FIELDS 32
#define E3N_RECORD_LIST_BASE (E3N_BASE_TYPES+E3N_MAX_RECORDS)
#define E3N_RECORD_OPTIONAL_BASE (E3N_RECORD_LIST_BASE+E3N_MAX_RECORDS)
#define R11_OPTIONAL_COUNT (3+E3N_MAX_RECORDS)
/* Fixed Linux C99 scalar/list ABI. */
typedef struct {const char *source,*c,*zero;} E3NType;
static const E3NType e3n_types[]={
    {"void","void",NULL},{"integer","int64_t","0"},{"boolean","bool","false"},{"string","const char *","\"\""},
    {"list of integer","idiom_list_int","empty list of integer"},
    {"list of boolean","idiom_list_bool","empty list of boolean"},
    {"list of string","idiom_list_str","empty list of string"},
    {"optional integer","idiom_record_e2internal_Optional__mono__integer","absent of integer"},
    {"optional boolean","idiom_record_e2internal_Optional__mono__boolean","absent of boolean"},
    {"optional string","idiom_record_e2internal_Optional__mono__string","absent of string"}
};
typedef struct {char identity[E3N_IDENT],name[E3_WORD],link[E3N_IDENT];int owner,result,params[E3N_MAX_PARAMS],np;bool exported,purity_verified;} E3NRoutine;
typedef struct {char name[E3_WORD];int type;} E3NField;
typedef struct {char identity[E3N_IDENT],ctype[E3N_IDENT+32],tag[E3N_IDENT+32],list_source[E3N_IDENT+16],list_c[E3N_IDENT+32],list_tag[E3N_IDENT+32],optional_source[E3N_IDENT+16],optional_c[E3N_IDENT+64];int owner,nf;bool exported,recursive;E3NField fields[E3N_MAX_FIELDS];} E3NRecord;
/* A single CLI invocation is one graph; no persistent compiler state. */
static E3NRecord e3n_records[E3N_MAX_RECORDS];
static int e3n_nrecords=0;
static bool r11_private_template[E3_SYMS];
static bool e3n_record_list(int t){return t>=E3N_RECORD_LIST_BASE&&t<E3N_RECORD_OPTIONAL_BASE;}
static bool r11_record_optional(int t){return t>=E3N_RECORD_OPTIONAL_BASE;}
static int e3n_record_index(int t){return t-(r11_record_optional(t)?E3N_RECORD_OPTIONAL_BASE:e3n_record_list(t)?E3N_RECORD_LIST_BASE:E3N_BASE_TYPES);}
static const char *e3n_source_type(int t){return t<E3N_BASE_TYPES?e3n_types[t].source:r11_record_optional(t)?e3n_records[e3n_record_index(t)].optional_source:e3n_record_list(t)?e3n_records[e3n_record_index(t)].list_source:e3n_records[e3n_record_index(t)].identity;}
static const char *e3n_c_type(int t){return t<E3N_BASE_TYPES?e3n_types[t].c:r11_record_optional(t)?e3n_records[e3n_record_index(t)].optional_c:e3n_record_list(t)?e3n_records[e3n_record_index(t)].list_c:e3n_records[e3n_record_index(t)].ctype;}
static int e3n_error(const char *why){fprintf(stderr,"idiom separate: %s\n",why);return 2;}
static bool e3n_word(const char *s){if(!e3_letter((unsigned char)*s))return false;for(s++;*s;s++)if(!e3_char((unsigned char)*s))return false;return true;}
static int e3n_type_depth(idiom_list_rec_JNode t,int64_t p,int depth){
    if(depth>1)return -1;
    if(p<0||(uint64_t)p>=t.len)return -1;
    if(!strcmp(t.data[p].f_kind,"scalar")&&!strcmp(t.data[p].f_value,"null"))return 0;
    const char *name=e3d_value(t,p,"name");int64_t child=e3d_member(t,p,"element");if(child<0)return -1;
    if(!strcmp(name,"list")){int c=e3n_type_depth(t,child,depth+1);return c>=1&&c<=3?c+3:c>=E3N_BASE_TYPES&&c<E3N_RECORD_LIST_BASE?E3N_RECORD_LIST_BASE+e3n_record_index(c):-1;}
    if(child<0||(uint64_t)child>=t.len||strcmp(t.data[child].f_kind,"scalar")||strcmp(t.data[child].f_value,"null"))return -1;
    if(!strcmp(name,"action"))return 0;
    for(int i=1;i<=3;i++)if(!strcmp(name,e3n_types[i].source))return i;
    const char *optional_names[]={"e2internal_OptionalInteger","e2internal_OptionalBoolean","e2internal_OptionalString"};
    for(int i=0;i<3;i++)if(!strcmp(name,optional_names[i])||!strcmp(name,e3n_types[R10_OPTIONAL_BASE+i].c+strlen("idiom_record_")))return R10_OPTIONAL_BASE+i;
    for(int i=0;i<e3n_nrecords;i++){
        E3NRecord *r=&e3n_records[i];char legacy[E3N_IDENT+64];
        if(!strcmp(name,r->identity))return i+E3N_BASE_TYPES;
        size_t identity_len=strnlen(r->identity,sizeof r->identity);
        if(identity_len==sizeof r->identity)return -1;
        int legacy_n=snprintf(legacy,sizeof legacy,"e2internal_OptionalType_%zu_%.*s",identity_len,(int)(sizeof r->identity-1),r->identity);
        if(legacy_n<0||(size_t)legacy_n>=sizeof legacy)return -1;
        if(!strcmp(name,legacy)||!strcmp(name,r->optional_c+strlen("idiom_record_")))return i+E3N_RECORD_OPTIONAL_BASE;
    }
    return -1;
}
static int e3n_type(idiom_list_rec_JNode t,int64_t p){return e3n_type_depth(t,p,0);}
static bool e3n_record_inventory(E3Graph *g,idiom_list_rec_JNode t){
    e3n_nrecords=0;memset(e3n_records,0,sizeof e3n_records);
    for(int j=0;j<g->ns;j++)if(!g->sym[j].routine){
        E3Symbol *s=&g->sym[j];if(strcmp(s->category,"blueprint")||e3n_nrecords==E3N_MAX_RECORDS)return false;
        E3NRecord *r=&e3n_records[e3n_nrecords++];const char *nm=e3d_identity(s);
        if(!e3n_word(nm)||strlen(nm)>=sizeof r->identity)return false;
        strcpy(r->identity,nm);r->owner=s->owner;r->exported=s->exported;
        int n=snprintf(r->ctype,sizeof r->ctype,"idiom_record_%s",nm);
        if(n<0||(size_t)n>=sizeof r->ctype)return false;
        n=snprintf(r->tag,sizeof r->tag,"idiom_e3n_abi1_%zu_%s_%s",strlen(g->m[s->owner].name),g->m[s->owner].name,s->name);
        if(n<0||(size_t)n>=sizeof r->tag)return false;
        n=snprintf(r->list_tag,sizeof r->list_tag,"idiom_e3n_abi1_list_%zu_%s_%s",strlen(g->m[s->owner].name),g->m[s->owner].name,s->name);
        if(n<0||(size_t)n>=sizeof r->list_tag)return false;
        n=snprintf(r->list_source,sizeof r->list_source,"list of %s",nm);
        if(n<0||(size_t)n>=sizeof r->list_source)return false;
        n=snprintf(r->list_c,sizeof r->list_c,"idiom_list_rec_%s",nm);
        if(n<0||(size_t)n>=sizeof r->list_c)return false;
        n=snprintf(r->optional_source,sizeof r->optional_source,"optional %s",nm);
        if(n<0||(size_t)n>=sizeof r->optional_source)return false;
        n=snprintf(r->optional_c,sizeof r->optional_c,"idiom_record_e2internal_Optional__mono__%s",nm);
        if(n<0||(size_t)n>=sizeof r->optional_c)return false;
    }
    for(int j=0;j<e3n_nrecords;j++){
        E3NRecord *r=&e3n_records[j];int64_t p=e3d_decl(t,"blueprints",r->identity);
        if(p<0||strcmp(e3d_value(t,p,"type_param"),"null"))return false;
        int64_t a=e3d_member(t,p,"properties");if(a<0)return false;
        for(int64_t i=a+1;i<t.data[a].f_last;){
            if(r->nf==E3N_MAX_FIELDS)return false;
            const char *name=e3d_value(t,i,"name");int type=e3n_type(t,e3d_member(t,i,"typ"));
            if(type<=0||r11_record_optional(type)||!e3n_word(name)||strlen(name)>=E3_WORD)return false;
            E3NField *f=&r->fields[r->nf++];strcpy(f->name,name);f->type=type;
            if(t.data[i].f_last<=i||t.data[i].f_last>t.data[a].f_last)return false;
            i=t.data[i].f_last;
        }
        if(!r->nf)return false;
    }
    uint64_t reachable[E3N_MAX_RECORDS]={0};
    for(int j=0;j<e3n_nrecords;j++)for(int k=0;k<e3n_records[j].nf;k++){
        int type=e3n_records[j].fields[k].type;if(type>=E3N_BASE_TYPES)reachable[j]|=UINT64_C(1)<<e3n_record_index(type);
    }
    for(int k=0;k<e3n_nrecords;k++)for(int j=0;j<e3n_nrecords;j++)if(reachable[j]&(UINT64_C(1)<<k))reachable[j]|=reachable[k];
    for(int j=0;j<e3n_nrecords;j++)e3n_records[j].recursive=(reachable[j]&(UINT64_C(1)<<j))!=0;
    return true;
}
/* Only direct by-value edges contribute to infinite layout and dummy return
 * expansion. List indirection terminates default construction. */
static bool e3n_record_graph(int type,uint64_t active,int depth,unsigned *budget){
    if(type<E3N_BASE_TYPES||e3n_record_list(type)||r11_record_optional(type))return true;
    int i=e3n_record_index(type);E3NRecord *r=&e3n_records[i];uint64_t bit=UINT64_C(1)<<i;
    if(depth>=16||(active&bit)||*budget<(unsigned)r->nf)return false;
    *budget-=(unsigned)r->nf;
    for(int j=0;j<r->nf;j++)if(!e3n_record_graph(r->fields[j].type,active|bit,depth+1,budget))return false;
    return true;
}
/* Every record reachable through an exported routine must itself have an
 * explicit public identity, including the members of recursive families. */
static bool e3n_public_type(int type,uint64_t *seen){
    if(type<E3N_BASE_TYPES)return true;
    int i=e3n_record_index(type);uint64_t bit=UINT64_C(1)<<i;E3NRecord *r=&e3n_records[i];
    if(!r->exported)return false;
    if(*seen&bit)return true;
    *seen|=bit;
    for(int j=0;j<r->nf;j++)if(!e3n_public_type(r->fields[j].type,seen))return false;
    return true;
}
static bool e3n_signature(E3Graph *g,idiom_list_rec_JNode t,const E3Symbol *s,E3NRoutine *r){
    const char *ident=e3d_identity(s);int64_t p=e3d_decl(t,"routines",ident);
    if(p<0||strcmp(e3d_value(t,p,"node"),"Routine")||strcmp(e3d_value(t,p,"type_param"),"null")||!e3n_word(ident))return false;
    if(strlen(ident)>=sizeof r->identity)return false;
    strcpy(r->identity,ident);strcpy(r->name,s->name);r->owner=s->owner;r->exported=s->exported;
    int k=snprintf(r->link,sizeof r->link,"idiom_e3n_%zu_%s_%s",strlen(g->m[s->owner].name),g->m[s->owner].name,s->name);
    if(k<0||(size_t)k>=sizeof r->link)return false;
    const char *kind=e3d_value(t,p,"kind");r->result=e3n_type(t,e3d_member(t,p,"result"));
    if(r->result<0||(!strcmp(kind,"action")?r->result!=0:strcmp(kind,"calculation")||r->result==0))return false;
    int64_t a=e3d_member(t,p,"params");if(a<0)return false;
    for(int64_t i=a+1;i<t.data[a].f_last;){
        if(r->np==E3N_MAX_PARAMS)return false;
        int type=e3n_type(t,e3d_member(t,i,"typ"));if(type<=0)return false;
        r->params[r->np++]=type;
        if(t.data[i].f_last<=i||t.data[i].f_last>t.data[a].f_last)return false;
        i=t.data[i].f_last;
    }
    if(r->exported){unsigned budget=4096;uint64_t seen=0;
        if(!e3n_record_graph(r->result,0,0,&budget)||!e3n_public_type(r->result,&seen))return false;
        for(int i=0;i<r->np;i++)if(!e3n_record_graph(r->params[i],0,0,&budget)||!e3n_public_type(r->params[i],&seen))return false;}
    return true;
}
static bool e3n_needed(E3Graph *g,int id,const E3NRoutine *r){
    if(r->owner==id)return true;
    if(!r->exported)return false;
    for(int i=0;i<g->ni;i++)if(g->imp[i].owner==id&&!strcmp(g->imp[i].module,g->m[r->owner].name)&&!strcmp(g->imp[i].name,r->name))return true;
    return false;
}
static uint64_t e3n_mark_type(int type,uint64_t seen){
    if(type<E3N_BASE_TYPES)return seen;
    int i=e3n_record_index(type);uint64_t bit=UINT64_C(1)<<i;if(seen&bit)return seen;
    seen|=bit;for(int j=0;j<e3n_records[i].nf;j++)seen=e3n_mark_type(e3n_records[i].fields[j].type,seen);
    return seen;
}
static uint64_t e3n_record_mask(E3Graph *g,int id,E3NRoutine *rs,int nr){
    uint64_t seen=0;
    for(int i=0;i<e3n_nrecords;i++){
        E3NRecord *r=&e3n_records[i];bool needed=r->owner==id;
        for(int k=0;k<g->ni&&!needed;k++)if(g->imp[k].owner==id&&!strcmp(g->imp[k].module,g->m[r->owner].name)){
            int sym=e3_find_owned(g,r->owner,g->imp[k].name);
            if(sym>=0&&!strcmp(e3d_identity(&g->sym[sym]),r->identity))needed=true;
        }
        if(needed)seen=e3n_mark_type(i+E3N_BASE_TYPES,seen);
    }
    for(int j=0;j<nr;j++)if(e3n_needed(g,id,&rs[j])){
        seen=e3n_mark_type(rs[j].result,seen);
        for(int k=0;k<rs[j].np;k++)seen=e3n_mark_type(rs[j].params[k],seen);
    }
    return seen;
}
static bool e3n_default(FILE *f,int type,int indent){
    if(type<E3N_BASE_TYPES){if(!type)return false;fprintf(f,"%s\n",e3n_types[type].zero);return !ferror(f);}
    if(e3n_record_list(type)){fprintf(f,"empty %s\n",e3n_source_type(type));return !ferror(f);}
    if(r11_record_optional(type)){fprintf(f,"absent of %s\n",e3n_records[e3n_record_index(type)].identity);return !ferror(f);}
    E3NRecord *r=&e3n_records[e3n_record_index(type)];fprintf(f,"build %s providing\n",r->identity);
    for(int i=0;i<r->nf;i++){
        fprintf(f,"%*s%s as ",indent,"",r->fields[i].name);
        if(!e3n_default(f,r->fields[i].type,indent+4))return false;
    }
    return !ferror(f);
}
static bool e3n_stub_write_mode(FILE *f,const E3NRoutine *r,bool opaque){
    fprintf(f,"    routine %s of type %s",r->identity,r->result?"calculation":"action");
    for(int i=0;i<r->np;i++)fprintf(f," %s e3n_arg%d of type %s",i?"and":"taking",i,e3n_source_type(r->params[i]));
    if(r->result){
        fprintf(f," giving back %s implements\n",e3n_source_type(r->result));
        /* An interface-only placeholder is a type witness, never a purity
         * witness. An explicit observable operation makes the native
         * transitive interpolation gate reject any call path to this stub.
         * e3n_transform discards the entire foreign definition. */
        if(opaque)fputs("        show \"\"\n",f);
        fputs("        give back ",f);return e3n_default(f,r->result,12);
    }
    fputs(" implements\n        show \"\"\n",f);return !ferror(f);
}
static bool e3n_stub_write(FILE *f,const E3NRoutine *r){return e3n_stub_write_mode(f,r,false);}
static bool e3n_write(const char *path,const void *data,size_t n){
    int fd=open(path,O_WRONLY|O_CREAT|O_EXCL|O_CLOEXEC|O_NOFOLLOW,0600);if(fd<0)return false;
    const char *p=data;size_t off=0;bool ok=true;
    while(off<n){ssize_t w=write(fd,p+off,n-off);if(w<0&&errno==EINTR)continue;if(w<=0){ok=false;break;}off+=(size_t)w;}
    if(close(fd))ok=false;
    if(!ok)unlink(path);
    return ok;
}
static bool e3n_runtime_copy(const char *runtime,const char *work){
    for(size_t i=0;i<sizeof e3n_runtime_pins/sizeof *e3n_runtime_pins;i++){
        char from[PATH_MAX],to[PATH_MAX],digest[65];size_t n=0;
        if(!e3_path(from,runtime,e3n_runtime_pins[i].name,"")||!e3_path(to,work,e3n_runtime_pins[i].name,""))return false;
        char *raw=e3b_read_file(from,1024*1024,&n,false,false);if(!raw)return false;
        e3b_digest(raw,n,digest);bool ok=!strcmp(digest,e3n_runtime_pins[i].sha)&&e3n_write(to,raw,n);free(raw);if(!ok)return false;
    }
    return true;
}
/* Match native C declaration and definition types, including all parameters.
 * Parameter names differ by projection; the ABI deliberately ignores them. */
static const char *e3n_spaces(const char *p){while(*p==' '||*p=='\t')p++;return p;}
static const char *e3n_literal(const char *p,const char *s){size_t n=strlen(s);return !strncmp(p,s,n)?p+n:NULL;}
static const char *e3n_header(const char *p,const E3NRoutine *r){
    p=e3n_literal(p,e3n_c_type(r->result));if(!p||*p!=' ')return NULL;
    p=e3n_literal(e3n_spaces(p),"idiom_r_");if(!p)return NULL;
    p=e3n_literal(p,r->identity);if(!p||*p++!='(')return NULL;
    if(!r->np){p=e3n_literal(p,"void");if(!p)return NULL;}
    for(int i=0;i<r->np;i++){
        if(i){if(*p++!=',')return NULL;p=e3n_spaces(p);}
        p=e3n_literal(p,e3n_c_type(r->params[i]));if(!p||*p!=' ')return NULL;p=e3n_spaces(p);
        if(!e3_letter((unsigned char)*p))return NULL;
        do{p++;}while(e3_char((unsigned char)*p));
    }
    if(*p++!=')')return NULL;
    return e3n_spaces(p);
}
/* Only native generated function boundaries are recognized. Fail closed on
 * unknown top-level routine symbols, duplicate declarations or definitions. */
typedef struct {const char *record,*forward,*list;size_t size,forward_size,list_size,record_head;} E3NLayout;
static const char *e3n_unique_line(const char *raw,const char *expected,size_t n){
    if(!n||!expected)return NULL;
    const char *where=strstr(raw,expected);
    return where&&(where==raw||where[-1]=='\n')&&!strstr(where+n,expected)?where:NULL;
}
static bool e3n_layout(const char *raw,const E3NRecord *r,E3NLayout *layout){
    char *expected=NULL;size_t n=0;FILE *f=open_memstream(&expected,&n);if(!f)return false;
    if(r->recursive)fprintf(f,"struct %s {\n",r->ctype);else fputs("typedef struct {\n",f);
    for(int i=0;i<r->nf;i++)fprintf(f,"    %s f_%s;\n",e3n_c_type(r->fields[i].type),r->fields[i].name);
    if(r->recursive)fputs("};\n",f);else fprintf(f,"} %s;\n",r->ctype);
    bool ok=!ferror(f);if(fclose(f))ok=false;
    const char *where=ok?e3n_unique_line(raw,expected,n):NULL;
    if(where){layout->record=where;layout->size=n;layout->record_head=(size_t)(strchr(expected,'\n')-expected)+1;}
    free(expected);if(!where)return false;
    char line[2*E3N_IDENT+128];int k;
    if(r->recursive){
        k=snprintf(line,sizeof line,"typedef struct %s %s;\n",r->ctype,r->ctype);
        if(k<0||(size_t)k>=sizeof line)return false;
        layout->forward=e3n_unique_line(raw,line,(size_t)k);layout->forward_size=(size_t)k;
        if(!layout->forward)return false;
    }
    k=snprintf(line,sizeof line,"typedef struct { %s *data; size_t len; size_t cap; } %s;\n",r->ctype,r->list_c);
    if(k<0||(size_t)k>=sizeof line)return false;
    layout->list=e3n_unique_line(raw,line,(size_t)k);layout->list_size=(size_t)k;
    return layout->list!=NULL;
}
/* Canonical unified scalar optional layout. Each generated family is a
 * two-field nominal record; validate its exact ordered fields and list ABI.
 * Synthetic constructors are private to each object and checked separately. */
static int r11_optional_result(int i){return i<3?R10_OPTIONAL_BASE+i:E3N_RECORD_OPTIONAL_BASE+i-3;}
static int r11_optional_payload_list(int i){return i<3?i+4:E3N_RECORD_LIST_BASE+i-3;}
static const char *r11_optional_payload(int i){return i<3?e3n_types[i+1].source:e3n_records[i-3].identity;}
static bool r10_optional_layout(const char *raw,int i,E3NRecord *r,E3NLayout *l){
    const char *payload=r11_optional_payload(i);memset(r,0,sizeof *r);
    if(snprintf(r->identity,sizeof r->identity,"e2internal_Optional__mono__%s",payload)>=(int)sizeof r->identity)return false;
    if(snprintf(r->ctype,sizeof r->ctype,"idiom_record_%s",r->identity)>=(int)sizeof r->ctype)return false;
    const char *tag=i<3?payload:e3n_records[i-3].tag+strlen("idiom_e3n_abi1_");
    if(snprintf(r->tag,sizeof r->tag,"idiom_e3n_abi1_optional_%s",tag)>=(int)sizeof r->tag)return false;
    if(snprintf(r->list_c,sizeof r->list_c,"idiom_list_rec_%s",r->identity)>=(int)sizeof r->list_c)return false;
    if(snprintf(r->list_tag,sizeof r->list_tag,"idiom_e3n_abi1_list_optional_%s",tag)>=(int)sizeof r->list_tag)return false;
    r->recursive=i>=3&&e3n_records[i-3].recursive;
    r->nf=2;strcpy(r->fields[0].name,"e2internal_tag");r->fields[0].type=1;
    strcpy(r->fields[1].name,"e2internal_slot_1");r->fields[1].type=r11_optional_payload_list(i);
    return e3n_layout(raw,r,l);
}
static bool r10_optional_type(int t,int i){return t==r11_optional_result(i);}
static void r10_optional_constructor(E3NRoutine *r,int i,bool absent){
    memset(r,0,sizeof *r);snprintf(r->identity,sizeof r->identity,"e2internal_optional_%s__mono__%s",absent?"absent":"present",r11_optional_payload(i));
    r->np=1;r->params[0]=r11_optional_payload_list(i);r->result=r11_optional_result(i);
}
/* The stub ABI intentionally has no checked effect contract. Inspect native
 * C identifier tokens, not quoted literals or comments. Keep the accepted
 * runtime-effect subset explicit until interprocedural effects are available. */
static bool e3n_effect_free(const char *raw){
    const char *blocked[]={"idiom_issue_","idiom_rabi_","idiom_lang_task_","idiom_resource_","idiom_custom_","idiom_file_","idiom_buffer_","idiom_process_","idiom_environment_checked","idiom_clock_checked","idiom_read_file_checked","idiom_write_file_checked"};
    for(const char *p=raw;*p;){
        if(*p=='"'||*p=='\''){
            char quote=*p++;while(*p&&*p!=quote){if(*p=='\\'&&p[1])p++;p++;}if(!*p)return false;p++;
        }else if(p[0]=='/'&&p[1]=='*'){const char *end=strstr(p+2,"*/");if(!end)return false;p=end+2;}
        else if(p[0]=='/'&&p[1]=='/'){const char *end=strchr(p,'\n');if(!end)break;p=end+1;}
        else if(e3_letter((unsigned char)*p)){
            const char *start=p++;while(e3_char((unsigned char)*p))p++;
            for(size_t i=0;i<sizeof blocked/sizeof *blocked;i++){size_t n=strlen(blocked[i]);if((size_t)(p-start)>=n&&!memcmp(start,blocked[i],n))return false;}
        }else p++;
    }
    return true;
}
/* Private generic helpers have no cross-object ABI. Their concrete
 * declarations/definitions are produced by the checked native frontend.
 * Admit only known owner-local templates and pair the exact C signatures;
 * make every specialization static. No imported/exported templates. */
typedef struct {const char *header;size_t size;bool defined;} R11Private;
static bool r11_private_specialization(E3Graph *g,int id,const char *q,const char *nl){
    q+=strlen("idiom_r_");
    const char *end=q;while(end<nl&&e3_char((unsigned char)*end))end++;
    if(end==nl||*end!='(')return false;
    for(int j=0;j<g->ns;j++)if(r11_private_template[j]&&g->sym[j].owner==id){
        const char *name=e3d_identity(&g->sym[j]);size_t n=strlen(name);
        if((size_t)(end-q)>n+8&&!memcmp(q,name,n)&&!memcmp(q+n,"__mono__",8))return true;
    }
    return false;
}
static bool e3n_transform(const char *raw,FILE *f,E3Graph *g,int id,E3NRoutine *rs,int nr){
    uint64_t mask=e3n_record_mask(g,id,rs,nr);E3NLayout layouts[E3N_MAX_RECORDS]={{0}};
    for(int j=0;j<e3n_nrecords;j++)if(mask&(UINT64_C(1)<<j))if(!e3n_layout(raw,&e3n_records[j],&layouts[j]))return false;
    E3NRecord optional_records[R11_OPTIONAL_COUNT];E3NLayout optional_layouts[R11_OPTIONAL_COUNT]={{0}};E3NRoutine optional_ctor[2*R11_OPTIONAL_COUNT];unsigned optional_decl[2*R11_OPTIONAL_COUNT]={0},optional_def[2*R11_OPTIONAL_COUNT]={0};
    int optional_count=3+e3n_nrecords;
    for(int i=0;i<optional_count;i++){
        bool required=false;for(int j=0;j<nr;j++)if(e3n_needed(g,id,&rs[j])){
            if(r10_optional_type(rs[j].result,i))required=true;
            for(int k=0;k<rs[j].np;k++)if(r10_optional_type(rs[j].params[k],i))required=true;
        }
        for(int j=0;j<e3n_nrecords;j++)if(mask&(UINT64_C(1)<<j))for(int k=0;k<e3n_records[j].nf;k++)if(r10_optional_type(e3n_records[j].fields[k].type,i))required=true;
        if(required||strstr(raw,e3n_c_type(r11_optional_result(i))))if(!r10_optional_layout(raw,i,&optional_records[i],&optional_layouts[i]))return false;
        r10_optional_constructor(&optional_ctor[2*i],i,false);r10_optional_constructor(&optional_ctor[2*i+1],i,true);
    }
    unsigned declarations[E3N_MAX_ROUTINES]={0},definitions[E3N_MAX_ROUTINES]={0};
    R11Private private_specs[E3N_MAX_ROUTINES]={0};int nprivate=0;
    E3NRoutine entry={.identity="main",.result=0};unsigned dummy_decl=0,dummy_def=0,host_main=0;bool include=false;
    if(!e3n_effect_free(raw))return false;
    for(const char *p=raw;*p;){
        bool layout_done=false;
        for(int j=0;j<e3n_nrecords;j++){
            E3NLayout *l=&layouts[j];E3NRecord *r=&e3n_records[j];
            if(l->record==p){fprintf(f,"%sstruct %s {\n",r->recursive?"":"typedef ",r->tag);fwrite(p+l->record_head,1,l->size-l->record_head,f);p+=l->size;layout_done=true;break;}
            if(l->forward==p){fprintf(f,"typedef struct %s %s;\n",r->tag,r->ctype);p+=l->forward_size;layout_done=true;break;}
            if(l->list==p){fprintf(f,"typedef struct %s { %s *data; size_t len; size_t cap; } %s;\n",r->list_tag,r->ctype,r->list_c);p+=l->list_size;layout_done=true;break;}
        }
        if(layout_done)continue;
        for(int j=0;j<optional_count;j++){
            E3NLayout *l=&optional_layouts[j];E3NRecord *r=&optional_records[j];
            if(l->record==p){fprintf(f,"%sstruct %s {\n",r->recursive?"":"typedef ",r->tag);fwrite(p+l->record_head,1,l->size-l->record_head,f);p+=l->size;layout_done=true;break;}
            if(l->forward==p){fprintf(f,"typedef struct %s %s;\n",r->tag,r->ctype);p+=l->forward_size;layout_done=true;break;}
            if(l->list==p){fprintf(f,"typedef struct %s { %s *data; size_t len; size_t cap; } %s;\n",r->list_tag,r->ctype,r->list_c);p+=l->list_size;layout_done=true;break;}
        }
        if(layout_done)continue;
        const char *nl=strchr(p,'\n');if(!nl)return false;size_t n=(size_t)(nl-p)+1;
        if(n==strlen("#include \"idiom_stage0_runtime.h\"\n")&&!memcmp(p,"#include \"idiom_stage0_runtime.h\"\n",n)){
            if(include)return false;
            include=true;fputs("#include \"idiom_shared_runtime.h\"\n",f);
            for(int j=0;j<nr;j++)if(e3n_needed(g,id,&rs[j])&&strcmp(rs[j].identity,"main"))fprintf(f,"#define idiom_r_%s %s\n",rs[j].identity,rs[j].link);
            p=nl+1;continue;
        }
        if(!strncmp(p,"int main(int argc, char **argv) {\n",strlen("int main(int argc, char **argv) {\n"))){
            if(++host_main!=1)return false;
            const char *end=strstr(nl+1,"\n}\n");if(!end)return false;
            if(!id)fwrite(p,1,(size_t)(end+3-p),f);
            p=end+3;continue;
        }
        if(e3_letter((unsigned char)*p)){
            const char *q=strstr(p,"idiom_r_");
            if(q&&q<nl){
                int found=-1;const char *tail=NULL;bool dummy=false;
                for(int j=0;j<nr;j++)if(e3n_needed(g,id,&rs[j])&&(tail=e3n_header(p,&rs[j]))!=NULL){found=j;break;}
                if(found<0&&id&&(tail=e3n_header(p,&entry))!=NULL)dummy=true;
                int ctor=-1;if(found<0&&!dummy)for(int k=0;k<2*optional_count;k++)if((tail=e3n_header(p,&optional_ctor[k]))!=NULL){ctor=k;break;}
                if(found<0&&!dummy&&ctor<0){
                    if(!r11_private_specialization(g,id,q,nl)||nl<=p+2)return false;
                    /* Native emitted prototypes end in ");", definitions in ") {". */
                    if(nl[-1]==';'&&nl[-2]==')'){
                        size_t len=(size_t)(nl-1-p);if(nprivate==E3N_MAX_ROUTINES)return false;
                        for(int k=0;k<nprivate;k++)if(private_specs[k].size==len&&!memcmp(private_specs[k].header,p,len))return false;
                        private_specs[nprivate++]=(R11Private){p,len,false};
                        fputs("static ",f);fwrite(p,1,n,f);p=nl+1;continue;
                    }
                    if(nl[-1]!='{'||nl[-2]!=' '||nl[-3]!=')')return false;
                    size_t len=(size_t)(nl-2-p);int match=-1;
                    for(int k=0;k<nprivate;k++)if(private_specs[k].size==len&&!memcmp(private_specs[k].header,p,len)){match=k;break;}
                    if(match<0||private_specs[match].defined)return false;
                    private_specs[match].defined=true;
                    const char *end=strstr(nl+1,"\n}\n");if(!end)return false;
                    fputs("static ",f);fwrite(p,1,(size_t)(end+3-p),f);p=end+3;continue;
                }
                if(ctor>=0&&!optional_layouts[ctor/2].record)return false;
                unsigned *decl=ctor>=0?&optional_decl[ctor]:dummy?&dummy_decl:&declarations[found],*def=ctor>=0?&optional_def[ctor]:dummy?&dummy_def:&definitions[found];
                if(tail==nl-1&&*tail==';'){
                    if(++*decl!=1)return false;
                    if(!dummy){if(ctor>=0)fputs("static ",f);fwrite(p,1,n,f);}
                    p=nl+1;continue;
                }
                if(tail!=nl-1||*tail!='{'||++*def!=1)return false;
                const char *end=strstr(nl+1,"\n}\n");if(!end)return false;
                if(ctor>=0){fputs("static ",f);fwrite(p,1,(size_t)(end+3-p),f);}
                else if(!dummy&&rs[found].owner==id)fwrite(p,1,(size_t)(end+3-p),f);
                p=end+3;continue;
            }
        }
        fwrite(p,1,n,f);p=nl+1;
    }
    for(int k=0;k<nprivate;k++)if(!private_specs[k].defined)return false;
    if(!include||host_main!=1||(id&&(dummy_decl!=1||dummy_def!=1)))return false;
    for(int k=0;k<2*optional_count;k++)if(optional_decl[k]!=optional_def[k])return false;
    for(int j=0;j<nr;j++)if(e3n_needed(g,id,&rs[j])&&(declarations[j]!=1||definitions[j]!=1))return false;
    return !ferror(f);
}
static bool e3n_unit(E3Graph *g,const char *merged,int id,E3NRoutine *rs,int nr,char **out,size_t *size){
    FILE *f=open_memstream(out,size);if(!f)return false;bool ok=true;
    fprintf(f,"module %s contains\n",g->m[id].name);
    uint64_t mask=e3n_record_mask(g,id,rs,nr);
    for(int j=0;j<e3n_nrecords;j++)if(mask&(UINT64_C(1)<<j)){
        E3NRecord *r=&e3n_records[j];fprintf(f,"    blueprint %s defines\n",r->identity);
        for(int k=0;k<r->nf;k++)fprintf(f,"        property %s of type %s\n",r->fields[k].name,e3n_source_type(r->fields[k].type));
    }
    for(int j=0;j<nr;j++)if(rs[j].owner!=id&&e3n_needed(g,id,&rs[j]))if(!e3n_stub_write_mode(f,&rs[j],r11_interface_mode&&!rs[j].purity_verified))ok=false;
    const char *p=strchr(merged,'\n');if(!p)ok=false;else p++;
    bool active=false;
    for(size_t line=2;ok&&*p;line++){
        const char *end=strchr(p,'\n');if(!end||line>=g->origins_n){ok=false;break;}
        if(g->origins[line].module==id){
            size_t n=(size_t)(end-p),in=e3_indent(p,n);
            if(!e3_blank(p,n)&&in==4){
                active=e3_prefix(p+4,n-4,"routine");
                if(!active&&!e3_prefix(p+4,n-4,"blueprint")){ok=false;break;}
            }
            if(active)fwrite(p,1,n+1,f);
        }
        p=end+1;
    }
    if(id)fputs("    routine main of type action implements\n        show \"\"\n",f);
    if(ferror(f))ok=false;
    if(fclose(f))ok=false;
    return ok&&*size<=S1_SOURCE_MAX;
}
static int e3n_compile_object(char *cc,const char *work,char *source,char *obj){
    char *args[]={cc,"-std=c99","-pedantic-errors","-Wall","-Wextra","-Werror","-Wno-unused-function","-pthread","-O2","-I",(char *)work,"-c",source,"-o",obj,NULL};
    return cli_process(args);
}
#include "object_cache.h"
static void e3n_remove_work(const char *work){
    DIR *d=opendir(work);
    if(d){
        struct dirent *e;
        while((e=readdir(d))){
            if(strcmp(e->d_name,".")&&strcmp(e->d_name,"..")){
                char p[PATH_MAX];if(e3_path(p,work,e->d_name,""))unlink(p);
            }
        }
        closedir(d);
    }
    rmdir(work);
}
/* R11 sealed leaf-interface transport. A receipt is an integrity binding,
 * not authentication: callers must trust the provider and its native object.
 * Pack one dependency-free provider; consume multiple verified leaf providers.
 * Record renames remain excluded; routine names are reconstructed for receipts. */
static const char *r11_pack_dir=NULL;
static bool r11_provider_shape(E3Graph *g){
    if(r11_pack_dir?g->count!=2:g->count<2||g->count>E3N_MAX_MODULES)return false;
    for(int j=0;j<g->ni;j++)if(g->imp[j].owner!=0)return false;
    for(int j=0;j<g->ns;j++)if(g->sym[j].owner!=0&&!g->sym[j].routine&&g->sym[j].renamed)return false;
    for(int j=0;j<e3n_nrecords;j++)if(e3n_records[j].owner!=0&&e3n_records[j].exported){uint64_t seen=0;if(!e3n_public_type(j+E3N_BASE_TYPES,&seen))return false;}
    return true;
}
static bool r11_interface_text(E3Graph *g,E3NRoutine *rs,int nr,int id,char **out,size_t *size){
    FILE *f=open_memstream(out,size);if(!f)return false;bool ok=true;
    fprintf(f,"module %s contains\n",g->m[id].name);
    for(int j=0;j<e3n_nrecords;j++)if(e3n_records[j].owner==id&&e3n_records[j].exported)fprintf(f,"    export %s\n",e3n_records[j].identity);
    for(int j=0;j<nr;j++)if(rs[j].owner==id&&rs[j].exported)fprintf(f,"    export %s\n",rs[j].name);
    for(int j=0;j<e3n_nrecords;j++)if(e3n_records[j].owner==id&&e3n_records[j].exported){
        E3NRecord *r=&e3n_records[j];fprintf(f,"    blueprint %s defines\n",r->identity);
        for(int k=0;k<r->nf;k++)fprintf(f,"        property %s of type %s\n",r->fields[k].name,e3n_source_type(r->fields[k].type));
    }
    for(int j=0;j<nr;j++)if(rs[j].owner==id&&rs[j].exported){
        E3NRoutine public_signature=rs[j];
        strcpy(public_signature.identity,public_signature.name);
        if(!e3n_stub_write(f,&public_signature))ok=false;
    }
    if(ferror(f))ok=false;
    if(fclose(f))ok=false;
    return ok&&*size<=S1_SOURCE_MAX;
}
static bool r11_interface_receipt(char *cc,const char *name,const char *iface,size_t n,const char *obj,size_t on,char receipt[1024]){
    char compiler[65],tool[65],ih[65],oh[65],path[PATH_MAX];size_t size;
    char *raw=e3b_read_file("/proc/self/exe",R10_OBJ_MAX,&size,true,false);if(!raw)return false;
    e3b_digest(raw,size,compiler);free(raw);
    if(!r10_resolve_program(cc,path))return false;
    raw=e3b_read_file(path,R10_OBJ_MAX,&size,false,false);if(!raw)return false;
    e3b_digest(raw,size,tool);free(raw);e3b_digest(iface,n,ih);e3b_digest(obj,on,oh);
    int k=snprintf(receipt,1024,"IDIOM-LEAF-INTERFACE-1\ntarget linux-x86_64\nmodule %s\neffects no-checked-runtime-effects-v1\ncompiler %s\nc-driver %s\ninterface %s\nobject %s\n",name,compiler,tool,ih,oh);
    return k>0&&k<1024;
}
static bool r11_publish_interface(E3Graph *g,E3NRoutine *rs,int nr,char *cc,const char *object){
    char *iface=NULL,*obj=NULL,receipt[1024],ip[PATH_MAX],op[PATH_MAX],rp[PATH_MAX];size_t n=0,on=0;bool ok=false,made=false;
    if(!r11_interface_text(g,rs,nr,1,&iface,&n))goto done;
    obj=e3b_read_file(object,R10_OBJ_MAX,&on,false,false);
    if(!obj||!r10_elf((const unsigned char *)obj,on)||!r11_interface_receipt(cc,g->m[1].name,iface,n,obj,on,receipt))goto done;
    if(!e3_path(ip,r11_pack_dir,g->m[1].name,".idiom-interface")||!e3_path(op,r11_pack_dir,g->m[1].name,".o")||!e3_path(rp,r11_pack_dir,g->m[1].name,".receipt"))goto done;
    if(mkdir(r11_pack_dir,0700))goto done;
    made=true;ok=e3n_write(ip,iface,n)&&e3n_write(op,obj,on)&&e3n_write(rp,receipt,strlen(receipt));
    if(ok)fprintf(stderr,"idiom interface: packed %s\n",g->m[1].name);
done:
    if(made&&!ok){unlink(ip);unlink(op);unlink(rp);rmdir(r11_pack_dir);}
    free(iface);free(obj);return ok;
}
/* R28 signed scalar leaf contract. The configured key authorizes an attester,
 * not arbitrary interface stubs. The exact object/receipt bytes are rechecked
 * at staging, after the native unit has used the certified signature. */
static char r28_object_hash[E3N_MAX_MODULES][65],r28_receipt_hash[E3N_MAX_MODULES][65];
static bool r28_has_purity=false,r28_staging_changed=false;
/* Exact canonical Ed25519 SubjectPublicKeyInfo PEM emitted by openssl pkey.
 * The DER prefix encodes the Ed25519 OID and 32-byte public key. */
static bool r28_key_shape(const char *p,size_t n){
    const char *header="-----BEGIN PUBLIC KEY-----\nMCowBQYDK2VwAyEA",*tail="\n-----END PUBLIC KEY-----\n";
    size_t h=strlen(header),t=strlen(tail);
    if(n!=h+44+t||memcmp(p,header,h)||memcmp(p+h+44,tail,t)||p[h+43]!='=')return false;
    for(size_t i=h;i<h+43;i++){unsigned char c=(unsigned char)p[i];if(!((c>='A'&&c<='Z')||(c>='a'&&c<='z')||(c>='0'&&c<='9')||c=='+'||c=='/'))return false;}
    return true;
}
static bool r28_digest_matches(const char *p,size_t n,const char *expected){
    char h[65];e3b_digest(p,n,h);return !strcmp(h,expected);
}
static bool r28_verify_signature(const char *key,size_t kn,const char *manifest,size_t mn,const char *sig,size_t sn){
    char work[]="/tmp/idiom-purity-XXXXXX",kp[PATH_MAX],mp[PATH_MAX],sp[PATH_MAX];bool ok=false;
    if(sn!=64||!mkdtemp(work))return false;
    if(!e3_path(kp,work,"key.pem","")||!e3_path(mp,work,"manifest","")||!e3_path(sp,work,"signature","")||
       !e3n_write(kp,key,kn)||!e3n_write(mp,manifest,mn)||!e3n_write(sp,sig,sn))goto done;
    pid_t child=fork();if(child<0)goto done;
    if(!child){
        int fd=open("/dev/null",O_RDWR);if(fd<0||dup2(fd,STDIN_FILENO)<0||dup2(fd,STDOUT_FILENO)<0||dup2(fd,STDERR_FILENO)<0)_exit(127);
        if(fd>STDERR_FILENO)close(fd);
        char *args[]={"/usr/bin/openssl","pkeyutl","-verify","-rawin","-pubin","-inkey",kp,"-in",mp,"-sigfile",sp,NULL};
        char *env[]={"PATH=/usr/bin:/bin","OPENSSL_CONF=/dev/null","LC_ALL=C",NULL};
        execve(args[0],args,env);_exit(127);
    }
    int status;pid_t got;do{got=waitpid(child,&status,0);}while(got<0&&errno==EINTR);
    ok=got==child&&WIFEXITED(status)&&WEXITSTATUS(status)==0;
done:e3n_remove_work(work);return ok;
}
static bool r28_verify_provider(E3Graph *g,E3NRoutine *rs,int nr,int id,const char *key,size_t kn,const char *compiler){
    char mp[PATH_MAX],sp[PATH_MAX],op[PATH_MAX],rp[PATH_MAX],srcp[PATH_MAX],ih[65],oh[65],rh[65],sh[65],expected[8192];
    char *manifest=NULL,*sig=NULL,*obj=NULL,*receipt=NULL,*source=NULL;size_t mn=0,sn=0,on=0,rn=0,ss=0;bool ok=false;
    const char *name=g->m[id].name;struct stat st;
    if(!e3_path(mp,g->base,name,".purity")||!e3_path(sp,g->base,name,".purity.sig")||!e3_path(op,g->base,name,".o")||!e3_path(rp,g->base,name,".receipt")||!e3_path(srcp,g->base,name,".purity-source.idiom"))return false;
    /* No contract is not an error for ordinary calls; it remains opaque. */
    if(lstat(mp,&st)){if(errno!=ENOENT)return false;if(lstat(sp,&st)&&errno==ENOENT)return true;return false;}
    manifest=e3b_read_file(mp,8192,&mn,false,false);sig=e3b_read_file(sp,64,&sn,false,false);
    if(!manifest||!sig||!r28_verify_signature(key,kn,manifest,mn,sig,sn))goto done;
    obj=e3b_read_file(op,R10_OBJ_MAX,&on,false,false);receipt=e3b_read_file(rp,1024,&rn,false,false);source=e3b_read_file(srcp,S1_SOURCE_MAX,&ss,false,false);
    if(!obj||!receipt||!source||!r10_elf((const unsigned char *)obj,on))goto done;
    e3b_digest(g->m[id].raw,strlen(g->m[id].raw),ih);e3b_digest(obj,on,oh);e3b_digest(receipt,rn,rh);e3b_digest(source,ss,sh);
    for(int j=0;j<nr;j++){
        E3NRoutine *r=&rs[j];
        if(r->owner!=id||!r->exported||r->np<1||r->np>8||r->result<1)continue;
        /* ABI inventory has already verified finite public concrete layouts.
         * Bind the canonical type spelling AND exact interface bytes; the
         * latter contains all public nominal field layouts. */
        char signature[4096]="(";size_t used=1;bool valid=true,aggregate=r->result>3;
        for(int k=0;k<r->np;k++){
            int t=r->params[k];if(t<1){valid=false;break;}
            if(t>3)aggregate=true;
            int w=snprintf(signature+used,sizeof signature-used,"%s%s",k?", ":"",e3n_source_type(t));
            if(w<0||(size_t)w>=sizeof signature-used){valid=false;break;}used+=(size_t)w;
        }
        if(!valid)continue;
        int w=snprintf(signature+used,sizeof signature-used,") -> %s",e3n_source_type(r->result));
        if(w<0||(size_t)w>=sizeof signature-used)continue;
        int n=snprintf(expected,sizeof expected,"IDIOM-PURITY-LEAF-%d\npolicy %s\nmodule %s\nroutine %s\nsignature %s\ncompiler %s\ninterface %s\nobject %s\nreceipt %s\nsource %s\n",aggregate?3:2,aggregate?"source-interpolation-admission-concrete-value-v3":"source-interpolation-admission-scalar-v2",name,r->name,signature,compiler,ih,oh,rh,sh);
        /* Preserve the exact legacy unary-integer format, not a downgrade
         * for a non-integer or multi-argument signature. */
        if(r->np==1&&r->params[0]==1&&r->result==1&&mn>=sizeof("IDIOM-PURITY-LEAF-1\n")-1&&!memcmp(manifest,"IDIOM-PURITY-LEAF-1\n",sizeof("IDIOM-PURITY-LEAF-1\n")-1))
            n=snprintf(expected,sizeof expected,"IDIOM-PURITY-LEAF-1\npolicy source-interpolation-admission-unary-integer-v1\nmodule %s\nroutine %s\nsignature integer -> integer\ncompiler %s\ninterface %s\nobject %s\nreceipt %s\nsource %s\n",name,r->name,compiler,ih,oh,rh,sh);
        if(n>0&&(size_t)n<sizeof expected&&(size_t)n==mn&&!memcmp(expected,manifest,mn)){
            r->purity_verified=true;r28_has_purity=true;strcpy(r28_object_hash[id],oh);strcpy(r28_receipt_hash[id],rh);ok=true;break;
        }
    }
done:free(manifest);free(sig);free(obj);free(receipt);free(source);return ok;
}
static const char *r28_purity_contracts(E3Graph *g,E3NRoutine *rs,int nr){
    const char *path=getenv("IDIOM_PURITY_PUBLIC_KEY");if(!path||!*path)return NULL;
    size_t kn=0,cn=0;char *key=e3b_read_file(path,16384,&kn,false,false),*exe=e3b_read_file("/proc/self/exe",R10_OBJ_MAX,&cn,true,false);const char *error="E3-PURITY001";
    if(key&&exe&&r28_key_shape(key,kn)){char compiler[65];e3b_digest(exe,cn,compiler);error=NULL;for(int id=1;id<g->count;id++)if(!r28_verify_provider(g,rs,nr,id,key,kn,compiler)){error="E3-PURITY002";break;}}
    free(key);free(exe);return error;
}
static bool r11_load_interface(E3Graph *g,E3NRoutine *rs,int nr,int id,char *cc,const char *dest){
    char *iface=NULL,*obj=NULL,*receipt=NULL,expected[1024],op[PATH_MAX],rp[PATH_MAX];size_t n=0,on=0,rn=0;bool ok=false;
    if(!r11_interface_text(g,rs,nr,id,&iface,&n)||n!=strlen(g->m[id].raw)||memcmp(iface,g->m[id].raw,n))goto done;
    if(!e3_path(op,g->base,g->m[id].name,".o")||!e3_path(rp,g->base,g->m[id].name,".receipt"))goto done;
    obj=e3b_read_file(op,R10_OBJ_MAX,&on,false,false);receipt=e3b_read_file(rp,1024,&rn,false,false);
    if(*r28_object_hash[id]&&(!obj||!receipt||!r28_digest_matches(obj,on,r28_object_hash[id])||!r28_digest_matches(receipt,rn,r28_receipt_hash[id]))){r28_staging_changed=true;goto done;}
    if(!obj||!receipt||!r10_elf((const unsigned char *)obj,on)||!r11_interface_receipt(cc,g->m[id].name,iface,n,obj,on,expected))goto done;
    if(rn!=strlen(expected)||memcmp(receipt,expected,rn))goto done;
    ok=e3n_write(dest,obj,on);
    if(ok)fprintf(stderr,"idiom interface: reused verified %s object\n",g->m[id].name);
done:free(iface);free(obj);free(receipt);return ok;
}
static int e3n_cli(int argc,char **argv){
    bool build=!strcmp(argv[1],"build");if((build&&(argc!=6||strcmp(argv[4],"-o")))||(!build&&(argc<4||(argc>4&&strcmp(argv[4],"--")))))return platform_error(2,"S1-CLI001");
    const char *source=argv[3],*dest=build?argv[5]:NULL;char work[PATH_MAX],runtime[PATH_MAX],binary[PATH_MAX];Target target={-1,NULL,NULL};bool made=false;
    E3Graph *first=calloc(1,sizeof *first),*g=NULL;E3NRoutine *rs=calloc(E3N_MAX_ROUTINES,sizeof *rs);char *merged=NULL;int nr=0,rc=2;
    char *units[E3N_MAX_MODULES]={0};size_t unit_sizes[E3N_MAX_MODULES]={0};char objects[E3N_MAX_MODULES+1][PATH_MAX];
    if(!first||!rs){rc=cli_error("out of memory");goto done;}first->count=1;
    if(!e3_read(first,0,source)){rc=e3_diagnostic(first);goto done;}
    g=e3_resolve(source,dest,first->m[0].raw,first->bytes,&first->m[0].st,&merged);
    if(!g){rc=cli_error("out of memory");goto done;}if(g->err||!merged){rc=e3_diagnostic(g);goto done;}
    if(e3b_locked){char *lock=e3b_lock_text(g,first->m[0].raw,first->bytes);bool match=lock&&e3b_lock_matches(lock);free(lock);if(!match){rc=platform_error(2,"E3B-LOCK002");goto done;}}
    if(r9_unit_cached&&!r9_cache_directory()){rc=cli_error("separate cache must be a private directory");goto done;}
    if(g->count<2||g->count>E3N_MAX_MODULES||g->ns>E3N_MAX_ROUTINES){rc=e3n_error("requires 2–16 modules and at most 256 routines");goto done;}
    for(int j=0;j<g->ns;j++)if(!g->sym[j].routine&&strcmp(g->sym[j].category,"blueprint")){rc=e3n_error("v1 admits routines and finite plain records only");goto done;}
    idiom_cleanup();const char *src=platform_managed_source(merged);idiom_gc_root(&src,idiom_gc_trace_string);
    idiom_record_CompactResult checked=e6a_report_mode==6?idiom_r_compact_compile_mode(src,false,6):idiom_r_compact_compile(src);
    if(*checked.f_rejection){rc=platform_diagnostic(checked.f_rejection);e3_origin(g,checked.f_rejection);goto done;}
    if(!*checked.f_emitted){rc=e3n_error("original graph did not emit C99");goto done;}
    if(!e3n_effect_free(checked.f_emitted)){rc=e3n_error("checked issue, resource or task effect not supported by separate ABI v1");goto done;}
    idiom_cleanup();src=platform_managed_source(merged);idiom_gc_root(&src,idiom_gc_trace_string);
    idiom_record_TokenResult tokens=idiom_r_scan(src);if(*tokens.f_error){rc=platform_diagnostic(tokens.f_error);goto done;}
    idiom_gc_root(&tokens,idiom_gc_trace_record_TokenResult);
    idiom_record_ParseResult parsed=idiom_r_parse_module(tokens.f_tokens);if(*parsed.f_error){rc=platform_diagnostic(parsed.f_error);goto done;}
    idiom_gc_root(&parsed,idiom_gc_trace_record_ParseResult);
    idiom_record_NodeTree tree=idiom_r_scan_tree(parsed.f_syntax);if(*tree.f_error||!tree.f_items.len){rc=e3n_error("cannot read native typed signatures");goto done;}
    idiom_gc_root(&tree,idiom_gc_trace_record_NodeTree);
    if(!e3n_record_inventory(g,tree.f_items)){rc=e3n_error("unsupported record ABI inventory");goto done;}
    for(int j=0;j<e3n_nrecords;j++){unsigned budget=4096;if(!e3n_record_graph(j+E3N_BASE_TYPES,0,0,&budget)){rc=e3n_error("cyclic or oversized record ABI");goto done;}}
    memset(r11_private_template,0,sizeof r11_private_template);
    for(int j=0;j<g->ns;j++)if(g->sym[j].routine){
        int64_t pos=e3d_decl(tree.f_items,"routines",e3d_identity(&g->sym[j]));
        if(pos>=0&&strcmp(e3d_value(tree.f_items,pos,"type_param"),"null")&&!g->sym[j].exported){
            r11_private_template[j]=true;continue;
        }
        if(!e3n_signature(g,tree.f_items,&g->sym[j],&rs[nr])){fprintf(stderr,"signature: %s, result %d, params %d\n",g->sym[j].name,rs[nr].result,rs[nr].np);rc=e3n_error("unsupported signature; v1 requires concrete scalar/list or exported finite record interfaces");goto done;}nr++;
    }
    if((r11_pack_dir||r11_interface_mode)&&!r11_provider_shape(g)){rc=e3n_error("interface v1 requires dependency-free providers, unrenamed record identities and public type closure; pack one provider at a time");goto done;}
    if(r11_interface_mode){const char *purity_error=r28_purity_contracts(g,rs,nr);if(purity_error){rc=platform_error(2,purity_error);goto done;}}
    size_t total_units=0;
    for(int id=0;id<g->count;id++){
        if(r11_interface_mode&&id)continue;
        if(!e3n_unit(g,merged,id,rs,nr,&units[id],&unit_sizes[id])||unit_sizes[id]>S1_SOURCE_MAX*2-total_units){rc=e3n_error("unit projection failed or exceeded combined budget");goto done;}
        total_units+=unit_sizes[id];
    }
    idiom_cleanup();
    if(!cli_runtime(runtime,sizeof runtime)){rc=cli_error("runtime headers not found; set IDIOM_RUNTIME_DIR");goto done;}
    if(build){
        struct stat st;if(!lstat(dest,&st)||errno!=ENOENT){rc=cli_error("output exists or cannot be inspected");goto done;}
        target=target_open(dest);if(target.fd<0){rc=cli_error("output directory unavailable");goto done;}
        if(snprintf(work,sizeof work,"%s/.idiom-separate-XXXXXX",target.dir)>=(int)sizeof work||work[0]=='-'){rc=cli_error("invalid output path");goto done;}
    }else strcpy(work,"/tmp/idiom-separate-XXXXXX");
    if(!mkdtemp(work)){rc=cli_error("cannot create private work directory");goto done;}made=true;
    if(!e3n_runtime_copy(runtime,work)){rc=e3n_error("shared runtime missing or pin mismatch");goto done;}
    char *cc=getenv("IDIOM_CC");if(!cc||!*cc)cc="gcc";
    if(r9_unit_cached&&!r10_fingerprint(cc,work))fprintf(stderr,"idiom ELF cache: bypass (unsupported toolchain closure)\n");
    char runtime_c[PATH_MAX];if(!e3_path(runtime_c,work,"idiom_shared_runtime.c","")||!e3_path(objects[0],work,"runtime.o","")){rc=cli_error("work path too long");goto done;}
    rc=r10_compile_object(cc,work,runtime_c,objects[0],"runtime");if(rc)goto done;
    for(int z=0;z<g->no;z++){
        int id=g->order[z];char name[32],cfile[PATH_MAX];snprintf(name,sizeof name,"unit%d.c",id);if(!e3_path(cfile,work,name,"")){rc=cli_error("work path too long");goto done;}
        snprintf(name,sizeof name,"unit%d.o",id);if(!e3_path(objects[z+1],work,name,"")){rc=cli_error("work path too long");goto done;}
        if(r11_interface_mode&&id){
            if(!r11_load_interface(g,rs,nr,id,cc,objects[z+1])){rc=r28_staging_changed?platform_error(2,"E3-PURITY003"):e3n_error("interface receipt or object rejected");goto done;}
            continue;
        }
        char key[65];bool keyed=r9_unit_cached&&e6a_report_mode!=6&&!r28_has_purity&&r9_unit_key(units[id],unit_sizes[id],key);
        char *cached=keyed?r9_unit_get(key):NULL;const char *emission=cached;
        if(r9_unit_cached)fprintf(stderr,"idiom separate cache: %s %s\n",cached?"hit":"miss",g->m[id].name);
        if(!cached){src=platform_managed_source(units[id]);idiom_gc_root(&src,idiom_gc_trace_string);
            idiom_record_CompactResult emitted=(e6a_report_mode==6||r28_has_purity)?idiom_r_compact_compile_mode(src,false,6):idiom_r_compact_compile(src);
            if(*emitted.f_rejection){rc=platform_diagnostic(emitted.f_rejection);goto done;}
            emission=emitted.f_emitted;}
        int fd=open(cfile,O_WRONLY|O_CREAT|O_EXCL|O_NOFOLLOW|O_CLOEXEC,0600);
        if(fd<0){free(cached);rc=cli_error("cannot create object source");goto done;}
        FILE *f=fdopen(fd,"w");if(!f){close(fd);free(cached);rc=cli_error("cannot open object source stream");goto done;}
        bool ok=e3n_transform(emission,f,g,id,rs,nr);if(fclose(f))ok=false;
        if(ok&&keyed&&!cached)r9_unit_put(key,emission);
        free(cached);
        idiom_cleanup();if(!ok){rc=e3n_error("emitted ABI/effect inventory rejected (v1 excludes resource, checked issue and task operations)");goto done;}
        rc=r10_compile_object(cc,work,cfile,objects[z+1],g->m[id].name);if(rc)goto done;
    }
    if(!e3_path(binary,work,"program","")){rc=cli_error("work path too long");goto done;}
    char *link_args[E3N_MAX_MODULES+8];int at=0;link_args[at++]=cc;link_args[at++]="-pthread";
    for(int z=0;z<=g->no;z++)link_args[at++]=objects[z];
    link_args[at++]="-o";link_args[at++]=binary;link_args[at]=NULL;
    rc=cli_process(link_args);if(rc)goto done;
    if(r11_pack_dir){if(!r11_publish_interface(g,rs,nr,cc,objects[1]))rc=e3n_error("cannot publish new interface bundle");}
    else if(build){if(!target_stable(&target)||linkat(AT_FDCWD,binary,target.fd,target.leaf,0))rc=cli_error("cannot publish separate executable");}
    else{char **args=calloc((size_t)argc+1,sizeof *args);if(!args){rc=cli_error("out of memory");goto done;}args[0]=binary;for(int i=5;i<argc;i++)args[i-4]=argv[i];rc=cli_process(args);free(args);}
done:
    idiom_cleanup();for(int id=0;id<E3N_MAX_MODULES;id++)free(units[id]);free(rs);free(merged);if(g)e3_free(g);if(first)e3_free(first);if(made)e3n_remove_work(work);if(target.fd>=0)close(target.fd);free(target.dir);return rc;
}

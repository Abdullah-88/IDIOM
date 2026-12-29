#include "mutex93.h"
static const char g65_prelude[]=
"\n"
"#include \"idiom_task_graph.h\"\n"
"#include \"events96.h\"\n"
"#include \"leases96.h\"\n"
"#include <sched.h>\n"
"struct graph_job {struct e6c_job job; struct e6c_cancel_token *cancel;const char *label;int line;struct bank96 *bank;struct lease96 *lease;struct queue96 results;const unsigned *mapping;char **argv;uint64_t required,shared,acquired;bool *listFields;unsigned char actual[64];bool broken,typed;const char *strings84[8];int64_t numbers84[8];bool flags84[8];};\n"
"static bool graph_stop(struct e6c_job *w){\n"
"    return e6c_cancelled(((struct graph_job *)w)->cancel);\n"
"}\n"
"static bool graph_unlock(struct graph_job *g){\n"
"    if(g->lease&&release96(g->bank,&g->lease))g->broken=true;\n"
"    return !g->broken;\n"
"}\n"
"static bool graph_lock_set(struct graph_job *g,uint64_t required,uint64_t shared){\n"
"    struct request96 request[64];size_t n=0;\n"
"    for(unsigned i=0;i<64;i++){\n"
"        uint64_t bit=UINT64_C(1)<<i;\n"
"        if(required&bit)request[n++]=(struct request96){g->mapping?g->mapping[i]:i,(shared&bit)!=0};\n"
"    }\n"
"    while(n&&!graph_stop(&g->job)){\n"
"        int rc=claim96(g->bank,request,n,&g->lease);\n"
"        if(!rc)break;\n"
"        if(rc!=EBUSY){g->broken=true;return false;}\n"
"        sched_yield();\n"
"    }\n"
"    return !graph_stop(&g->job);\n"
"}\n"
"struct output97 {int64_t value;bool list;char *text;};\n"
"static void discard97(void *ptr){\n"
"    struct output97 *v=ptr;\n"
"    if(v->list)free((void*)(intptr_t)v->value);\n"
"    free(v->text);free(v);\n"
"}\n"
"static bool publish97(struct graph_job *g){\n"
"    struct e6c_job *job=&g->job;\n"
"    if(!job->count)return true;\n"
"    struct message90 *messages=calloc(job->count,sizeof *messages);\n"
"    if(!messages){r61_raise(job,\"graph publication failed\");return false;}\n"
"    for(size_t j=0;j<job->count;j++){\n"
"        struct output97 *v=calloc(1,sizeof *v);\n"
"        if(!v)goto failed;\n"
"        messages[j]=(struct message90){97,v,discard97};\n"
"        v->list=GRAPH_LISTS||g->listFields[j];\n"
"        v->value=job->values[j];job->values[j]=0;\n"
"        if(!v->list&&GRAPH_TEXTS&&job->texts[j]){\n"
"            size_t len=strlen(job->texts[j])+1;\n"
"            v->text=malloc(len);\n"
"            if(!v->text)goto failed;\n"
"            memcpy(v->text,job->texts[j],len);\n"
"        }\n"
"    }\n"
"    if(publish96(&g->results,messages,job->count)==DELIVERED90){free(messages);return true;}\n"
"failed:\n"
"    for(size_t j=0;j<job->count;j++)drop90(messages+j);\n    free(messages);\n"
"    r61_raise(job,\"graph publication failed\");return false;\n"
"}\n"
"static bool graph_section(struct e6c_job *job,uint64_t formals,uint64_t readers){\n"
"    struct graph_job *g=(struct graph_job *)job;\n"
"    if(!graph_unlock(g))return false;\n"
"    uint64_t required=0,shared=0;\n"
"    for(int j=0;j<64;j++)if(formals&(UINT64_C(1)<<j)){\n"
"        uint64_t bit=UINT64_C(1)<<g->actual[j];\n"
"        required|=bit;\n"
"        if(readers&(UINT64_C(1)<<j))shared|=bit;\n"
"    }\n"
"    return graph_lock_set(g,required,shared);\n"
"}\n"
"static bool execute_node(void *p,struct e6c_cancel_token *token){\n"
"    struct graph_job *g=p;\n"
"    g->cancel=token;\n"
"    bool ok=graph_lock_set(g,g->required,g->shared);\n"
"    if(ok)g->job.compute(&g->job);\n"
"    return graph_unlock(g)&&ok&&!graph_stop(&g->job)&&!g->job.queue->failed&&publish97(g);\n"
"}\n"
;
static const char g65_main[]=
"\n"
"int main(int argc,char **argv){\n"
"    idiom_set_arguments(argc,argv);\n"
"#ifdef FAN99\n    for(int base=1;base<argc;){\n        int width=argc-base<64/FAN99?argc-base:64/FAN99;\n#ifdef IDIOM_TOPOLOGY100_H\n        width=(int)widths100[base];\n#endif\n        char *args99[64][3]={0};\n#else\n    {\n#endif\n"
"    struct graph_job jobs[64]={0};\n"
"    struct e6c_channel channels[64];\n"
"    struct idiom_graph_node nodes[64];\n"
"    struct graph_job *owners[64]={0};uint64_t active=0,deps[64]={0};\n"
"    struct bank96 bank;size_t opened97=0;if(init_bank96(&bank))return 1;\n"
"    size_t mapping[64]={0},count=0,initialized=0;\n"
"    int rc=1;\n"
;
static const char g65_end[]=
"\n"
"#ifdef FAN99\n    for(int copy=0;copy<width;copy++){\n        int shift=copy*FAN99;\n        args99[copy][0]=argv[0];\n        args99[copy][1]=argv[base+copy];\n        for(int j=0;j<FAN99;j++){\n            int pos=shift+j;\n            if(copy){jobs[pos]=jobs[j];deps[pos]=deps[j]<<shift;}\n            active|=UINT64_C(1)<<pos;\n        }\n    }\n#endif\n"
"    for(size_t i=0;i<64;i++)if(active&(UINT64_C(1)<<i))mapping[i]=count++;\n"
"    for(size_t i=0;i<64;i++)if(active&(UINT64_C(1)<<i)){\n"
"        size_t k=mapping[i];owners[k]=&jobs[i];\n"
"        if(!e6c_channel_init(&channels[k],1))goto finish;\n"
"        initialized++;\n"
"        size_t slots=jobs[i].job.count;\n"
"        jobs[i].job.values=calloc(slots,sizeof *jobs[i].job.values);\n"
"        jobs[i].job.texts=calloc(slots,sizeof *jobs[i].job.texts);\n"
"        jobs[i].listFields=calloc(slots,sizeof *jobs[i].listFields);\n"
"        if(!jobs[i].job.values||!jobs[i].job.texts||!jobs[i].listFields)goto finish;\n"
"        channels[k].lists=GRAPH_LISTS;\n"
"        jobs[i].argv=argv;jobs[i].bank=&bank;\n"
"        if(!open96(&jobs[i].results,97))goto finish;\n"
"        opened97++;\n"
"        jobs[i].job.queue=&channels[k];\n"
"        jobs[i].job.arguments=argc-1;\n"
"#ifdef FAN99\n        jobs[i].argv=args99[i/FAN99];\n        jobs[i].job.arguments=1;\n#endif\n"
"        uint64_t pred=0;\n"
"        for(size_t j=0;j<64;j++)if(deps[i]&active&(UINT64_C(1)<<j))pred|=UINT64_C(1)<<mapping[j];\n"
"        nodes[k]=(struct idiom_graph_node){pred,execute_node,&jobs[i]};\n"
"    }\n"
"    if(count&&!idiom_graph_run(nodes,count)){\n"
"        if(GRAPH_RECOVER)for(size_t i=0;i<count;i++)if(channels[i].issue&&(!GRAPH_TYPED||owners[i]->typed)){graph_report84(owners[i],channels[i].issue);rc=0;\n#ifdef IDIOM_TOPOLOGY100_H\nbase=argc-width;\n#endif\ngoto finish;}\n"
"        for(size_t i=0;i<count;i++)if(channels[i].issue)fprintf(stderr,\"TaskFailure[%s] source.idiom:%d: %s\\n\",owners[i]->label,owners[i]->line,channels[i].issue);\n"
"        goto finish;\n"
"    }\n"
"    for(size_t i=0;i<64;i++)if(active&(UINT64_C(1)<<i)){\n"
"        struct e6c_job *job=&jobs[i].job;\n"
"        for(size_t index=0;index<job->count;index++){\n"
"            struct message90 message={0};\n"
"            if(take96(&jobs[i].results,&message)!=DELIVERED90)goto finish;\n"
"            struct output97 *v=message.payload;\n"
"            job->queue->lists=v->list;\n"
"            if(v->text)puts(v->text);\n"
"            else e6c_print_bound(job->queue,v->value);\n"
"            drop90(&message);\n"
"        }\n"
"    }\n"
"    rc=0;\n"
"finish:\n"
"    for(size_t i=0;i<64;i++){\n"
"        struct graph_job *g=jobs+i;\n"
"        if(g->job.values&&g->listFields)for(size_t j=0;j<g->job.count;j++)\n"
"            if(GRAPH_LISTS||g->listFields[j])free((void*)(intptr_t)g->job.values[j]);\n"
"        free(g->job.values);free(g->job.texts);free(g->listFields);\n"
"    }\n"
"    while(initialized){\n"
"        initialized--;\n"
"        e6c_close(&channels[initialized]);e6c_channel_destroy(&channels[initialized]);\n"
"    }\n"
"    while(opened97)destroy96(&owners[--opened97]->results);\n"
"    if(destroy_bank96(&bank))rc=1;\n"
"#ifdef FAN99\n    if(rc){idiom_cleanup();return rc;}\n    base+=width;\n#else\n    idiom_cleanup();return rc;\n#endif\n    }\n"
"    idiom_cleanup();return 0;\n"
"}\n"
;

/* Parse the final graph block. Worker bodies still go through the IDIOM
 * parser and the same typed worker emitter used for task scopes. */
static bool g65name(const char *s){
    if(!s||!isalpha((unsigned char)*s))return false;
    for(;*s;s++)if(!isalnum((unsigned char)*s)&&*s!='_')return false;
    return true;
}
static bool g65parse(R59 *r,char *body){
    char *lines=NULL,*previous=body;
    int original=r->graph_line;
    char events[129]={0};
    char collections[64][64];int sizes[64]={0},members[64][384],stores=0;
    bool optional[64]={0};
    char *parents[64][64];int counts[64]={0};
    for(char *line=strtok_r(body,"\n",&lines);line;line=strtok_r(NULL,"\n",&lines)){
        while(previous<line){
            if(*previous=='\n')original++;
            previous++;
        }
        int physical=original++;
        previous=line+strlen(line)+1;
        const char *handler="        recover taking ";
        if(!strncmp(line,handler,strlen(handler))){
            char *name=line+strlen(handler),*type=strchr(name,' ');
            if(!type||strcmp(type," of type TaskFailure then"))return false;
            *type=0;
            char *show=strtok_r(NULL,"\n",&lines);
            if(!g65name(name)||!show||strncmp(show,"            show ",17)||
               strcmp(show+17,name)||strtok_r(NULL,"\n",&lines))return false;
            r->recovery=name;
            break;
        }
        if(!strncmp(line,"            create mutable ",27)){
            char name[64];int end=0;
            if(r->pool84)return false;
            char sizeIndex[8];
            bool sized=sscanf(line+27,"%63s of type list of mutex set to new list of mutex of size integer from argument at index %7[0-9]%n",name,sizeIndex,&end)==2&&end;
            if(sized||(sscanf(line+27,"%63s of type list of mutex set to new list of mutex of size number of arguments%n",name,&end)==1&&end)){
                if(sized){
                    if(atoi(sizeIndex)>=64||!r->interleaved)return false;
                    r->sizeArg94=1+atoi(sizeIndex);
                }
                if(r->nodes||stores||r->declarations||line[27+end]||!g65name(name))return false;
                strcpy(collections[stores++],name);r->pool84=sized?r->sizeArg94:1;
                for(int z=0;z<384;z++)members[0][z]=-1;
                continue;
            }
            end=0;
            if(r->nodes||stores>=64||sscanf(line+27,"%63s of type list of mutex set to empty list of mutex%n",name,&end)!=1||
               !end||line[27+end]||!g65name(name))return false;
            for(int j=0;j<stores;j++)if(!strcmp(name,collections[j]))return false;
            for(int j=0;j<r->declarations;j++)if(!strcmp(name,r->mutex_names[j]))return false;
            strcpy(collections[stores++],name);continue;
        }
        if(!strncmp(line,"            append ",19)){
            char name[64],owner[64];int end=0,m=r->declarations;
            if(r->nodes||m>=64)return false;
            if(r->pool84)return false;
            bool fresh=sscanf(line+19,"new mutex into %63s%n",name,&end)==1&&end;
            if(!fresh&&(sscanf(line+19,"move %63s into %63s%n",owner,name,&end)!=2||!end||!g65name(owner)))return false;
            if(line[19+end])return false;
            int j=0;while(j<stores&&strcmp(collections[j],name))j++;
            if(j==stores)return false;
            int target=m;
            if(!fresh){
                target=0;while(target<m&&strcmp(owner,r->mutex_names[target]))target++;
                if(target==m)return false;
            }
            snprintf(r->mutex_names[m],64,"@%d.%d",j,sizes[j]);
            members[j][sizes[j]++]=m;
            events[2*m]=fresh?'N':'M';events[2*m+1]=(char)(33+target);
            r->declarations++;continue;
        }
        if(!strncmp(line,"            create ",19)){
            int m=r->declarations,n=0;
            if(r->nodes||m>=64)return false;
            char *name=r->mutex_names[m];
            if(sscanf(line+19,"%63s%n",name,&n)!=1||!n||!g65name(name))return false;
            if(strncmp(line+19+n," of type ",9))return false;
            n+=9;
            for(int k=0;k<m;k++)if(!strcmp(name,r->mutex_names[k]))return false;
            for(int j=0;j<stores;j++)if(!strcmp(name,collections[j]))return false;
            const char *spec=line+19+n;
            if(r->pool84&&strncmp(spec,"borrowed mutex set to ",22))return false;
            char mode='N';int target=m;
            if(strcmp(spec,"mutex set to new mutex")){
                const char *alias="borrowed mutex set to ",*move="mutex set to move ";
                if(!strncmp(spec,alias,strlen(alias))){mode='B';spec+=strlen(alias);}
                else if(!strncmp(spec,move,strlen(move))){mode='M';spec+=strlen(move);}
                else return false;
                if(mode=='B'&&!strncmp(spec,"item at index ",14)){
                    char index[8],bucket[64];int end=0;
                    bool relative=!strncmp(spec+14,"number of arguments minus ",26);
                    const char *prefix87="integer from argument at index ";
                    bool parsed=!strncmp(spec+14,prefix87,strlen(prefix87));
                    if(parsed&&(!r->pool84||!r->interleaved))return false;
                    const char *at=spec+14+(parsed?strlen(prefix87):relative?26:0);
                    Selector93 expr={.p=spec+14};
                    bool arithmetic=(parsed||*expr.p=='(')&&strstr(expr.p," modulo ");
                    if(relative&&r->sizeArg94)return false;
                    if(arithmetic){
                        if(!r->pool84||!r->interleaved||!selector93(&expr,0,0)||!expr.minimum)return false;
                        if(r->sizeArg94){
                            char poolName[64];
                            if(sscanf(expr.p," modulo length of %63s in %63s%n",poolName,bucket,&end)!=2||!end||expr.p[end]||strcmp(poolName,bucket))return false;
                        }else if(sscanf(expr.p," modulo number of arguments in %63s%n",bucket,&end)!=1||!end||expr.p[end])return false;
                    }else if(sscanf(at,"%7[0-9] in %63s%n",index,bucket,&end)!=2||!end||at[end])return false;
                    int j=0;while(j<stores&&strcmp(bucket,collections[j]))j++;
                    if(j==stores)return false;
                    int idx=arithmetic?0:(int)idiom_r_r86_selection(relative,atoi(index),r->pool84!=0,r->interleaved);
                    if(idx<0||idx>=128)return false;
                    if(arithmetic)idx=320+m;else if(parsed)idx+=128;
                    if(r->pool84){
                        int minimum=arithmetic?expr.minimum:parsed?idx%64+1:idx>=64?idx-63:idx+1;
                        if(r->sizeArg94&&!parsed&&!arithmetic){
                            if(minimum>r->minLocks94)r->minLocks94=minimum;
                            minimum=1;
                        }
                        if(minimum>r->pool84)r->pool84=minimum;
                        if(members[0][idx]<0){
                            if(m>=63)return false;
                            members[0][idx]=m;
                            strcpy(r->mutex_names[m+1],name);
                            if(arithmetic)snprintf(name,64,"@pool.%d.%s",idx,expr.code);
                            else snprintf(name,64,"@pool.%d",idx);
                            events[2*m]='N';events[2*m+1]=(char)(33+m);
                            m++;r->declarations++;
                        }
                    }else if(idx>=sizes[j])return false;
                    spec=r->mutex_names[members[j][idx]];
                }else if(!g65name(spec))return false;
                target=0;
                while(target<m&&strcmp(spec,r->mutex_names[target]))target++;
                if(target==m)return false;
            }
            events[2*m]=mode;events[2*m+1]=(char)(33+target);
            r->declarations++;
            continue;
        }
        if(!r->nodes&&r->declarations){
            idiom_gc_root_node *save=idiom_gc_root_mark();
            const char *trace=platform_managed_source(events);
            idiom_gc_root(&trace,idiom_gc_trace_string);
            idiom_list_int ids=idiom_r_r80_mutexes(trace);
            bool ok=ids.len==(size_t)r->declarations;
            if(ok)for(int m=0;m<r->declarations;m++)r->identities[m]=(int)ids.data[m];
            idiom_gc_root_restore(save);
            if(!ok)return false;
        }
        if(r->nodes>=64||strncmp(line,"            start ",18))return false;
        int i=r->nodes++;
        r->graph_rows[i]=physical;
        r->maximum[i]=2147483647;
        char *rest=NULL,*word=strtok_r(line+18," ",&rest);
        if(!g65name(word))return false;
        r->workers[i]=word;
        word=strtok_r(NULL," ",&rest);
        if(!word||strcmp(word,"as"))return false;
        r->labels[i]=strtok_r(NULL," ",&rest);
        if(!g65name(r->labels[i]))return false;
        for(int j=0;j<stores;j++)if(!strcmp(r->labels[i],collections[j]))return false;
        for(int m=0;m<r->declarations;m++)if(!strcmp(r->labels[i],r->mutex_names[m]))return false;
        for(int j=0;j<i;j++)if(!strcmp(r->labels[j],r->labels[i]))return false;
        word=strtok_r(NULL," ",&rest);
        char uses[65]={0};bool modes[64];int used=0;
        while(word&&!strcmp(word,"under")){
            bool reading=false;
            word=strtok_r(NULL," ",&rest);
            if(word&&!strcmp(word,"shared")){
                reading=true;r->use_rwlock=true;
                word=strtok_r(NULL," ",&rest);
            }
            if(!word||strcmp(word,"lock"))return false;
            do{
                char *name=strtok_r(NULL," ",&rest);
                if(!g65name(name))return false;
                if(used==64)return false;
                int m=0;
                if(r->declarations){
                    while(m<r->declarations&&strcmp(name,r->mutex_names[m]))m++;
                    if(m==r->declarations)return false;
                }else{
                    while(m<r->lock_count&&strcmp(name,r->lock_names[m]))m++;
                    if(m>=64)return false;
                    if(m==r->lock_count){
                        r->lock_names[r->lock_count++]=name;
                        events[2*m]='N';events[2*m+1]='!';
                    }
                }
                uses[used]=(char)(33+m);
                modes[used++]=reading;
                word=strtok_r(NULL," ",&rest);
            }while(word&&!strcmp(word,"and"));
        }
        if(used){
            r->arity86[i]=(unsigned char)used;
            idiom_gc_root_node *save=idiom_gc_root_mark();
            const char *trace=platform_managed_source(events);
            idiom_gc_root(&trace,idiom_gc_trace_string);
            const char *args=platform_managed_source(uses);
            idiom_gc_root(&args,idiom_gc_trace_string);
            idiom_list_int ids=idiom_r_r81_acquisitions(trace,args);
            bool ok=ids.len==(size_t)used;
            if(ok)for(int j=0;j<used;j++){
                int k=(int)ids.data[j];
                if(r->declarations){
                    char *name=r->mutex_names[k];
                    k=0;
                    while(k<r->lock_count&&strcmp(r->lock_names[k],name))k++;
                    if(k==r->lock_count)r->lock_names[r->lock_count++]=name;
                }
                r->actual82[i][j]=(unsigned char)k;
                if(!r->locks[i])r->locks[i]=r->lock_names[k];
                r->held[i]|=BIT(k);
                if(modes[j])r->shared[i]|=BIT(k);
            }
            idiom_gc_root_restore(save);
            if(!ok){
                snprintf(r76_diag,sizeof r76_diag,"IDIOM-S1|E6C-MUTEX001|%d|13",physical);
                return false;
            }
        }
        if(word&&!strcmp(word,"after")){
            do{
                word=strtok_r(NULL," ",&rest);
                if(!g65name(word)||counts[i]>=64)return false;
                parents[i][counts[i]++]=word;
                word=strtok_r(NULL," ",&rest);
            }while(word&&!strcmp(word,"and"));
        }
        if(word&&!strcmp(word,"if")&&counts[i]){
            word=strtok_r(NULL," ",&rest);
            if(!word||strcmp(word,"active"))return false;
            optional[i]=true;
            word=strtok_r(NULL," ",&rest);
        }
        if(word){
            if(strcmp(word,"when")||strncmp(rest,"number of arguments ",20))return false;
            const char *op=rest+20;
            bool lower=!strncmp(op,"at least ",9),upper=!strncmp(op,"at most ",8);
            if(!lower&&!upper&&strncmp(op,"is ",3))return false;
            const char *v=op+(lower?9:upper?8:3);
            if(!*v||strlen(v)>6||strspn(v,"0123456789")!=strlen(v))return false;
            if(!upper)r->minimum[i]=atoi(v);
            if(!lower)r->maximum[i]=atoi(v);
        }
    }
    if(!r->nodes)return false;
    for(int i=0;i<r->nodes;i++)for(int j=0;j<counts[i];j++){
        int k=0;
        while(k<r->nodes&&strcmp(parents[i][j],r->labels[k]))k++;
        if(k==r->nodes||(r->deps[i]&BIT(k)))return false;
        r->deps[i]|=BIT(k);
    }
    /* Project the IDIOM dependency matrix. Only the source parser
       resolves labels and interns lock names. */
    char matrix[(84+64)*64+1];
    int n=r->nodes,offset=84*n;
    for(int i=0;i<n;i++){
        for(int k=0;k<64;k++)
            matrix[64*i+k]=r->interleaved?'0':(r->shared[i]&BIT(k))?'1':(r->held[i]&BIT(k))?'2':'0';
        snprintf(matrix+64*n+20*i,21,"%010d%010d",r->minimum[i],r->maximum[i]);
    }
    for(int i=0;i<n;i++){
        for(int j=0;j<n;j++)
            matrix[offset++]=(r->deps[i]&BIT(j))?(optional[i]?'2':'1'):'0';
    }
    matrix[offset]=0;
    idiom_gc_root_node *mark=idiom_gc_root_mark();
    const char *input=platform_managed_source(matrix);
    idiom_gc_root(&input,idiom_gc_trace_string);
    idiom_list_bool result=idiom_r_r80_schedule(n,input);
    bool valid=result.len==(size_t)n*n;
    if(valid)for(int i=0;i<n;i++){
        r->deps[i]=0;
        for(int j=0;j<n;j++)if(result.data[i*n+j])r->deps[i]|=BIT(j);
    }
    idiom_gc_root_restore(mark);
    if(!valid)return false;
    return true;
}
static bool g65emit(R59 *r){
    OUT("#define GRAPH_LISTS %d\n#define GRAPH_TEXTS %d\n",r->graph_lists,r->graph_texts);
    OUT("#define GRAPH_TYPED %d\n",*issue83!=0);
    OUT("#define GRAPH_RECOVER %d\n",r->recovery!=NULL);
    OUT("#define graph_report84(g,msg) do{");
    if(!*issue83)OUT("puts(msg);");
    else for(int j=0;j<fields84.shows;j++){
        int k=fields84.order[j];
        if(fields84.types[k]=='s')OUT("puts((g)->strings84[%d]);",k);
        else if(fields84.types[k]=='b')OUT("puts((g)->flags84[%d]?\"true\":\"false\");",k);
        else OUT("idiom_show_int((g)->numbers84[%d]);",k);
    }
    OUT("}while(0)\n");
    fputs(g65_prelude,r->code);
    for(int k=0;k<r->count;k++)if(k!=r->mainfn&&!r60worker(r,k))return false;
    OUT("\n#line 1 \"idiom-graph-runtime.c\"\n");
    if(r->fan99){
        REQUIRE(r->nodes>0&&!r->pool84,1);
        for(int j=0;j<r->nodes;j++)REQUIRE(!r->minimum[j]&&r->maximum[j]==2147483647,1);
        OUT("#define FAN99 %d\n",r->nodes);
    }
    if(r->dag100)OUT("#include \"topology100.h\"\n");
    fputs(g65_main,r->code);
    if(r->pool84){
        OUT("if(argc-1<%d||argc-1>64){fputs(\"mutex list size out of range\\n\",stderr);goto finish;}\n",r->pool84);
        if(r->sizeArg94){
            OUT("const char *size94=argv[%d];if(!*size94||strlen(size94)>5||strspn(size94,\"0123456789\")!=strlen(size94))goto finish;int lockTotal84=atoi(size94);if(lockTotal84<%d||lockTotal84>65536){fputs(\"mutex list size out of range\\n\",stderr);goto finish;}\n",r->sizeArg94,r->minLocks94?r->minLocks94:1);
        }else OUT("int lockTotal84=argc-1;\n");
    }else OUT("int lockTotal84=%d;\n",r->lock_count);
    OUT("if(resize_bank96(&bank,(size_t)lockTotal84))goto finish;\n");
    for(int k=0;k<r->nodes;k++)if(r->held[k])OUT("jobs[%d].required=UINT64_C(%llu);\n",k,(unsigned long long)r->held[k]);
    for(int k=0;k<r->nodes;k++)if(r->shared[k])OUT("jobs[%d].shared=UINT64_C(%llu);\n",k,(unsigned long long)r->shared[k]);
    uint64_t live=0;
    for(int i=0;i<r->nodes;i++){
        int k=r59find(r,r->workers[i]);
        REQUIRE(k>=0&&k!=r->mainfn,1);
        R59Fn *f=&r->fn[k];
        if(sectionAt82(f->name,INT_MAX)>=0){
            REQUIRE(r->declarations&&r->held[i],1);
            OUT("jobs[%d].required=0;\n",i);
            for(int j=0;j<64;j++)if(r->actual82[i][j])
                OUT("jobs[%d].actual[%d]=%d;\n",i,j,r->actual82[i][j]);
        }

        OUT("\n#line %d \"source.idiom\"\njobs[%d].label=\"%s\";jobs[%d].line=%d;\n",
            r->graph_rows[i],i,r->labels[i],i,r->graph_rows[i]);
        OUT("#line %d \"source.idiom\"\nif(argc-1 >= %d && argc-1 <= %d){active|=UINT64_C(1)<<%d;jobs[%d].job.compute=worker%d;jobs[%d].job.count=%d;deps[%d]=UINT64_C(%llu);}\n",
            r->graph_rows[i],r->minimum[i],r->maximum[i],i,i,k,i,f->messages,i,(unsigned long long)r->deps[i]);
        r->fn[r->mainfn].edges|=BIT(k);
        r59op(r,f->node,"graph-node",i,live,live|BIT(i),k);
        live|=BIT(i);
    }
    for(int k=0;k<r->count;k++)REQUIRE(k==r->mainfn||(r->fn[r->mainfn].edges&BIT(k)),1);
    OUT("\n#line 100 \"idiom-graph-runtime.c\"\n");
    if(r->pool84&&r->lock_count){
        OUT("unsigned physical86[64]={");
        for(int j=0;j<r->lock_count;j++){
            int idx=-1;
            REQUIRE(sscanf(r->lock_names[j],"@pool.%d",&idx)==1&&idx>=0&&idx<384,1);
            if(idx<64)OUT("%d,",idx);
            else if(idx<128)OUT("lockTotal84-%d,",idx-63);
            else OUT("0,");
        }
        OUT("};\n");
        for(int j=0;j<r->lock_count;j++){
            int idx=atoi(r->lock_names[j]+6);
            if(idx>=320){
                const char *p=strchr(r->lock_names[j]+6,'.');
                REQUIRE(p&&p[1],1);
                p++;
                int sp=0;
                OUT("{uint64_t s[48];");
                while(*p){
                    char tag=*p++;
                    if(tag=='a'||tag=='c'){
                        int v=0,n=0;
                        REQUIRE(sscanf(p,"%8d,%n",&v,&n)==1&&n&&v>=0&&sp<48,1);
                        p+=n;
                        if(tag=='c')OUT("s[%d]=%du%%lockTotal84;",sp,v);
                        else{
                            REQUIRE(v<r->pool84,1);
                            OUT("{const char *v=argv[%d];if(!*v||strlen(v)>18||strspn(v,\"0123456789\")!=strlen(v)){fputs(\"invalid mutex index\\n\",stderr);goto finish;}s[%d]=strtoull(v,NULL,10)%%lockTotal84;}",v+1,sp);
                        }
                        sp++;
                    }else{
                        REQUIRE(sp>=2&&(tag=='+'||tag=='-'||tag=='*'),1);
                        OUT("s[%d]=(s[%d]%s%cs[%d])%%lockTotal84;",sp-2,sp-2,tag=='-'?"+lockTotal84":"",tag,sp-1);
                        sp--;
                    }
                }
                REQUIRE(sp==1,1);
                OUT("physical86[%d]=s[0];}\n",j);
            }else if(idx>=128)OUT("{const char *v=argv[%d];if(!*v||strlen(v)>5||strspn(v,\"0123456789\")!=strlen(v)||atoi(v)>=lockTotal84){fputs(\"mutex index out of range\\n\",stderr);goto finish;}physical86[%d]=atoi(v);}\n",idx-127,j);
        }
        for(int i=0;i<r->nodes;i++)if(r->held[i]){
            OUT("if(active&(UINT64_C(1)<<%d)){struct graph_job *g=&jobs[%d];uint64_t seen=0,shared=0;\n",i,i);
            for(int j=0;j<r->arity86[i];j++){
                int logical=r->actual82[i][j];
                OUT("{unsigned loc=physical86[%d];unsigned bitIndex95=0;while(physical86[bitIndex95]!=loc)bitIndex95++;g->mapping=physical86;loc=bitIndex95;uint64_t bit=UINT64_C(1)<<loc;"
                    "if(seen&bit){fputs(\"aliased mutex arguments\\n\",stderr);goto finish;}"
                    "seen|=bit;g->actual[%d]=loc;",logical,j);
                if(r->shared[i]&BIT(logical))OUT("shared|=bit;");
                OUT("}\n");
            }
            OUT("if(g->required)g->required=seen;g->shared=shared;}\n");
        }
    }
    fputs(g65_end,r->code);
    return true;
}

/* Native extension to the IDIOM front end. Operates only on the parser's
 * S1-AST1 tree. The ordinary validator must also accept resource modules.
 * All temporary code and proofs are discarded on any failed obligation. */
#ifndef IDIOM_R59_H
#define IDIOM_R59_H
#include <stdarg.h>
#include <ctype.h>
#define R59_MAX 64
typedef struct {int disposals[32],ops[32][16],rows[64],families[64],types91[64],n,used;uint64_t mask;} Buffers88;
static Buffers88 buffers88;
static int stagedSlots88[128];
static char r76_diag[96];
#include "dial68.h"
#include "records69.h"
#include "critical81.h"
#include "conditional80.h"
#include "issues83.h"
#include "promote83.h"
typedef struct { const char *name; int node,slot; bool file,mut; } R59Binding;
typedef struct { R59Binding b[128]; int n; uint64_t live; bool terminal; } R59Env;
typedef struct {
    const char *name;
    int node,n,files,slots;
    bool returns,entry,receiver,texts,lists,tcp_result;int messages;
    R59Binding args[32];
    uint64_t edges,tcp,listeners;
    bool listener_result;uint64_t views;
    idiom_record_R60Flow plan;
} R59Fn;
typedef struct {
    idiom_list_rec_JNode tree;
    R59Fn fn[R59_MAX];
    int count,mainfn,current,err,ops,handlerBinding;
    FILE *code,*proof;
    Dials68 *dials;
    unsigned char actual82[64][64],arity86[64];int declarations,pool84,sizeArg94,minLocks94;char mutex_names[64][64];int identities[64];
    char *locks[64],*recovery,*lock_names[64];int lock_count;uint64_t held[64],shared[64];bool use_rwlock;int graph_line,graph_rows[64],nodes,minimum[64],maximum[64];bool graph_lists,graph_texts,interleaved,fan99,dag100;char *workers[64],*labels[64];uint64_t deps[64];
    bool channels,extended,sockets,compute;
} R59;
static bool r59eq(const char *a,const char *b){return !strcmp(a,b);}
static int r59end(R59 *r,int i){return i>=0&&(size_t)i<r->tree.len?(int)r->tree.data[i].f_last:0;}
static int r59get(R59 *r,int i,const char *key){
    for(int j=i+1;j<r59end(r,i);j=r59end(r,j))
        if(r59eq(r->tree.data[j].f_key,key))return j;
    return -1;
}
static const char *r59str(R59 *r,int i,const char *k){
    int j=r59get(r,i,k);return j<0?"":r->tree.data[j].f_value;
}
#define F(i,k) r59str(r,(i),(k))
#define M(i,k) r59get(r,(i),(k))
#define END(i) r59end(r,(i))
#define IS(i,k,s) r59eq(F(i,k),(s))
#define NODE(i,s) IS(i,"node",s)
#define EACH(j,i) for(int j=(i)+1;j<END(i);j=END(j))
#define OUT(...) fprintf(r->code,__VA_ARGS__)
#define REQUIRE(test,at) do{if(!(test)){if(!r->err)r->err=(at)>0?(at):1;return false;}}while(0)
#define BIT(i) (UINT64_C(1)<<(i))
static int r59count(R59 *r,int id){int n=0;EACH(i,id)n++;return n;}
static bool r59type(R59 *r,int id,const char *s){
    return id>0&&r59eq(idiom_r_type_name(r->tree,id),s);
}
static int r59find(R59 *r,const char *s){
    for(int i=0;i<r->count;i++)if(r59eq(r->fn[i].name,s))return i;
    return -1;
}
static int r59lookup(R59Env *e,const char *s){
    for(int i=e->n-1;i>=0;i--)if(r59eq(e->b[i].name,s))return i;
    return -1;
}
/* The IDIOM plan is the sole binding and lexical cleanup authority here.
 * Bit sets are the physical frame projection used by the trace writer. */
static int r61slot(R59Env *e,int decl){
    for(int k=e->n-1;k>=0;k--)if(e->b[k].file&&e->b[k].node==decl)return e->b[k].slot;
    return -1;
}
static int r59owner(R59 *r,R59Env *e,int id){
    R59Fn *fn=&r->fn[r->current];
    for(size_t j=0;j<fn->plan.f_steps.len;j++){
        idiom_record_R61Step step=fn->plan.f_steps.data[j];
        if(step.f_site==id){
            return r61slot(e,(int)step.f_declaration);
        }
    }
    return -1;
}
static void r59op(R59 *r,int id,const char *op,int slot,uint64_t pre,uint64_t post,int target){
    fprintf(r->proof,"%s{\"routine\":%d,\"node\":%d,\"op\":\"%s\",\"slot\":%d,\"before\":\"%016llx\",\"after\":\"%016llx\",\"callee\":%d}",
        r->ops++?",":"",r->current,id,op,slot,(unsigned long long)pre,(unsigned long long)post,target);
}
static void r59quote(FILE *out,const char *s){
    fputs(idiom_r_ga_quote(s),out);
}
static bool r59expr(R59 *r,R59Env *e,int x,int depth,bool boolean){
    REQUIRE(x>0&&depth<64,x);
    int k=NODE(x,"Name")?r59lookup(e,F(x,"ident")):-1;
    int action=idiom_r_r88_expression(r->tree,x,boolean,k>=0&&!e->b[k].file);
    REQUIRE(action>0,x);
    if(action==15){
        int operand=M(x,"value");
        if(NODE(operand,"Literal")&&IS(operand,"kind","integer")&&IS(operand,"value","9223372036854775808")){
            OUT("INT64_MIN");
        }else{
            OUT("idiom_neg(");
            if(!r59expr(r,e,operand,depth+1,false))return false;
            OUT(")");
        }
    }else if(action<=10){
        int i=action-1;
        const char *ops[]={"idiom_add","idiom_sub","idiom_mul","idiom_pow","<","<=",">",">=","==","!="};
        OUT("%s(",boolean?"":ops[i]);
        if(!r59expr(r,e,M(x,"left"),depth+1,false))return false;
        OUT("%s",boolean?ops[i]:",");
        if(!r59expr(r,e,M(x,"right"),depth+1,false))return false;
        OUT(")");
    }else if(action==11||action==12){
        const char *v=F(x,"value");
        if(action==11){
            OUT("%s",v);
        }else{
            char *tail=NULL;errno=0;long long n=strtoll(v,&tail,10);
            REQUIRE(!errno&&!*tail,x);
            if(n==INT64_MIN)OUT("INT64_MIN");else OUT("(%lldLL)",n);
        }
    }else if(action==13){
        OUT("v%d",e->b[k].node);
    }else if(action==14){
        OUT("%s",r->compute?"w->arguments":"idiom_argument_count()");
    }else REQUIRE(false,x);
    return true;
}
static bool r59scalar(R59 *r,R59Env *e,int st){
    int k=r59lookup(e,F(st,"ident")),id=st;
    int action=(int)idiom_r_r86_scalar(r->tree,st,k>=0,k>=0&&e->b[k].mut,k>=0&&e->b[k].file);
    REQUIRE(action>0,st);
    bool create=action==1;
    if(create){
        REQUIRE(e->n<128,st);
        OUT("int64_t ");
    }else{
        REQUIRE(k>=0,st);
        id=e->b[k].node;
    }
    OUT("v%d=",id);
    if(!r59expr(r,e,M(st,"expr"),0,false))return false;
    OUT(";(void)v%d;\n",id);
    if(create)e->b[e->n++]=(R59Binding){F(st,"ident"),id,-1,false,IS(st,"mutable","true")};
    return true;
}
/* File owners are indexed by callee-local acquisition or parameter slot.
 * No caller state changes until every scalar and file argument is staged. */
static bool r59call(R59 *r,R59Env *e,int x,int dest){
    int id=r59find(r,F(x,"callee")),a=0;
    REQUIRE(idiom_r_r91_call(r->tree,x,id,r->mainfn),x);
    R59Fn *g=&r->fn[id];
    /* r61_plan checks arity, result position and nominal family before projection. */
    R59Fn *caller=&r->fn[r->current];
    if(id==r->current)r->extended=true;
    if(g->edges&BIT(r->current)){
        int rank=(int)idiom_r_r76_rank(r->tree,caller->node,x);
        REQUIRE(rank>=0&&rank<caller->n,x);
        OUT("if(v%d>128)idiom_rabi_raise(\"FileResourceFailure\",\"recursion budget exhausted\");\n",caller->args[rank].node);
    }
    uint64_t take=0;
    OUT("{idiom_rabi_arg args[32]={0};int64_t nums[32]={0};\n");
    EACH(j,M(x,"args")){
        if(g->args[a].file){
            int mode=idiom_r_r88_transfer(caller->plan.f_steps,j);
            int s=r59owner(r,e,j);
            REQUIRE(s>=0&&mode>0,j);
            if(mode==1)take|=BIT(s);
            OUT("args[%d]=(idiom_rabi_arg){o[%d],types[%d]};\n",g->args[a].slot,s,s);
        }else{
            OUT("nums[%d]=",a);
            if(!r59expr(r,e,j,0,false))return false;
            OUT(";\n");
        }
        ++a;
    }
    r59op(r,x,"precommit",dest,e->live,e->live,id);
    r59op(r,x,g->views?"lend":"consume",dest,e->live,e->live&~take,id);
    e->live&=~take;
    if(dest>=0)OUT("o[%d]=",dest);
    OUT("r59_%s(frame,%d,args,nums);}\n",g->name,dest<0?0:dest);
    if(dest>=0){
        r59op(r,x,"publish",dest,e->live,e->live|BIT(dest),id);
        e->live|=BIT(dest);
    }
    return true;
}
static bool r59block(R59 *r,R59Env *e,int body,int depth){
    REQUIRE(body>0&&depth<32,body);
    R59Fn *fn=&r->fn[r->current];
    int mark=e->n,staged84=0;
    EACH(i,body){
        int x=M(i,"expr");

        int line=recordLine81(split80_line(atoi(F(i,"line"))));
        if(staged84)REQUIRE(site84(line)>=0,i);
        if(line>0)OUT("\n#line %d \"source.idiom\"\n",line);
        if(r->handlerBinding){
            if(i==r->handlerBinding)continue;
            if(NODE(i,"Show")&&NODE(x,"Field")&&IS(x,"field","message")){
                int object=M(x,"owner");
                REQUIRE(idiom_r_r91_handler_use(r->tree,object,r->handlerBinding),i);
                OUT("idiom_show_string(caught);\n");
                continue;
            }
        }
        int awaiting=-1;
        if(r->dials){
            bool handled=false;
            for(int j=0;j<r->dials->count;j++){
                Dial68 *task=&r->dials->items[j];
                if(NODE(i,"Create"))REQUIRE(strcmp(F(i,"ident"),task->name),i);
                if(line!=task->start&&line!=task->end)continue;
                REQUIRE(idiom_r_r90_request(r->tree,i,x,depth,r->current==r->mainfn,line==task->start,task->stream!=0,task->opened,task->finished),i);
                if(task->stream){
                    int kind=task->stream;
                    if(line==task->start){
                        int slot=r59owner(r,e,M(x,"path"));
                        REQUIRE(slot>=0&&((kind==1?fn->listeners:fn->tcp)&BIT(slot)),i);
                        if(kind==1)OUT("struct idiom_accept_request req%d={0};if(idiom_accept_begin(&req%d,o[%d]))r60_socket_error();\n",j,j,slot);
                        else{
                            OUT("struct idiom_tcp_request req%d={0};%sunsigned char data%d[]={",j,task->bytes?"static ":"",j);
                            if(!task->bytes)OUT("%u",(unsigned)task->value);
                            for(size_t m=0;m<task->bytes;m++)OUT("%u,",(unsigned)task->payload[m]);
                            OUT("};if(idiom_tcp_begin(&req%d,o[%d],data%d,sizeof data%d,%d))r60_socket_error();\n",j,slot,j,j,kind==3);
                        }
                        task->opened=true;handled=true;
                    }else{
                        task->finished=true;
                        const char *prefix=kind==1?"accept":"tcp";
                        if(task->cancel){
                            OUT("if(idiom_%s_cancel(&req%d)!=ECANCELED)r60_socket_error();\n",prefix,j);
                            handled=true;
                        }else{
                            OUT("int status%d=0,remaining%d=3000;",j,j);
                            if(kind==1){
                                REQUIRE(idiom_r_r91_result(r->tree,i,M(i,"declared"),false),i);
                                OUT("int fd%d=-1;while((status%d=idiom_accept_poll(&req%d,&fd%d))==EINPROGRESS){",j,j,j,j);
                                awaiting=j;
                            }else{
                                OUT("while((status%d=req%d.active?idiom_tcp_poll_once(&req%d):req%d.status)==EINPROGRESS){",j,j,j,j);
                                handled=true;
                            }
                            /* Progress a peer once per cycle. Do not run a cancelled
                             * write. Accepted descriptors are only taken at await. */
                            for(int peer=0;peer<r->dials->count;peer++){
                                Dial68 *other=&r->dials->items[peer];
                                if(peer!=j&&other->opened&&!other->finished&&!other->cancel&&other->stream>=2)
                                    OUT("if(req%d.active)(void)idiom_tcp_poll_once(&req%d);",peer,peer);
                            }
                            OUT("if(!--remaining%d){(void)idiom_%s_cancel(&req%d);r60_socket_error();}poll(NULL,0,1);}if(status%d)r60_socket_error();\n",j,prefix,j,j);
                            if(kind==2)OUT("idiom_show_int(req%d.done?(int)data%d[0]:-1);\n",j,j);
                        }
                    }
                    continue;
                }
                if(line==task->start){
                    OUT("r68_start(&pending[%d],",j);
                    r59quote(r->code,task->endpoint);OUT(");\n");
                    task->opened=true;handled=true;
                }else{
                    task->finished=true;
                    if(task->cancel){
                        REQUIRE(idiom_r_r91_result(r->tree,i,0,true),i);
                        OUT("if(idiom_dial_cancel(&pending[%d])!=ECANCELED)r60_socket_error();\n",j);
                        handled=true;
                    }else{
                        REQUIRE(idiom_r_r91_result(r->tree,i,M(i,"declared"),false),i);
                        awaiting=j;
                    }
                }
            }
            if(handled)continue;
        }
        int family87=idiom_r_r87_declare(r->tree,i,r->sockets,fn->slots,e->n,
                NODE(i,"Create")&&r59lookup(e,F(i,"ident"))>=0);
        if(IS(i,"r76_view","yes")){
            int slot=r59owner(r,e,i);
            REQUIRE(slot>=0,i);
            r->extended=true;
            r59op(r,i,"view",slot,e->live,e->live,-1);
            continue;
        }
        if(NODE(i,"Borrow")){
            int slot=r59owner(r,e,i);REQUIRE(slot>=0,i);
            r->extended=true;
            r59op(r,i,IS(i,"exclusive","true")?"exclusive":"borrow",slot,e->live,e->live,-1);
            OUT("{\n");
            if(!r59block(r,e,M(i,"body"),depth+1))return false;
            OUT("}\n");
            r59op(r,i,"loan-end",slot,e->live,e->live,-1);
        }else if(NODE(i,"If")||NODE(i,"While")){
            int control=idiom_r_r87_control(r->tree,i);
            REQUIRE(control>=0,i);
            if(control==1){
                OUT("{\n");if(!r59block(r,e,M(i,"then_body"),depth+1))return false;OUT("}\n");
                continue;
            }
            if(control==2){
                /* Preserve the pre-attempt owner vector. Fresh child slots
                 * reside in a distinct frame so a failure never tears down
                 * an owner that the continuation needs. */
                char flags102[1+sizeof e->b/sizeof e->b[0]]={0},owners102[65]={0};
                for(int j=0;j<e->n;j++)flags102[j]=e->b[j].mut?'1':'0';
                int count102=0;
                for(int j=0;j<64;j++)if(e->live&BIT(j))owners102[count102++]=(char)(j+33);
                REQUIRE(idiom_r_r102_recovery(fn->entry,r->sockets||r->dials,depth,flags102,buffers88.n!=0,owners102),i);
                int handler=M(i,"else_body"),oldBinding=r->handlerBinding;
                REQUIRE(idiom_r_r86_handler(r->tree,handler),i);
                OUT("{idiom_rabi_frame parent%d=frame;idiom_rabi_arg live%d[64]={0};\n",i,i);
                if(promotion83.row)OUT("idiom_rabi_owner *outer%d=o;(void)outer%d;\n",i,i);
                int arity=0;
                for(int j=0;j<64;j++)if(e->live&BIT(j)){
                    OUT("live%d[%d]=(idiom_rabi_arg){o[%d],types[%d]};\n",i,arity++,j,j);
                }
                OUT("idiom_issue_push();if(setjmp(*idiom_issue_env())==0){\n");
                for(int arm=0;arm<2;arm++){
                    if(arm){
                        OUT("}else{const char *caught=idiom_issue_take(\"FileResourceFailure\");(void)caught;\n");
                        r->handlerBinding=handler+1;
                    }
                    OUT("idiom_rabi_frame frame;idiom_rabi_owner o[64]={0};(void)o;"
                        "r59_check(idiom_rabi_enter_modes(UINT64_C(%llu),parent%d,live%d,%d,types,64,0,0,&frame));\n",
                        (unsigned long long)(arity==64?UINT64_MAX:BIT(arity)-1),i,i,arity);
                    int ordinal=0;
                    for(int j=0;j<64;j++)if(e->live&BIT(j)){
                        OUT("r59_check(idiom_rabi_get(frame,%d,types[%d],&o[%d]));\n",ordinal++,j,j);
                    }
                    int publish=promotion83.applied;
                    if(promotion83.row)OUT("idiom_rabi_owner pending83[64]={0};(void)pending83;\n");
                    R59Env child=*e;
                    int arm85=arm?handler:M(i,"then_body");
                    promotion83.armBody[depth+1]=arm85;
                    if(!r59block(r,&child,arm85,depth+1))return false;
                    promotion83.armBody[depth+1]=0;
                    int total=0;
                    for(int j=publish;j<promotion83.applied;j++)if(promotion83.blocks[j]==arm85)total++;
                    publish=promotion83.applied-total;
                    REQUIRE(total>=0&&total<=64,i);
                    char targets[65]={0};
                    for(int j=0;j<total;j++){
                        int k=promotion83.dest[publish+j];
                        int pos=r59lookup(e,promotion83.owner[k]);
                        REQUIRE(pos>=0,i);
                        int slot=e->b[pos].slot;
                        REQUIRE(slot>=0&&slot<64,i);
                        REQUIRE(idiom_r_r89_commit(fn->plan.f_steps,e->b[pos].node,promotion83.sites[publish+j],
                            promotion83.blocks[publish+j]==arm85,promotion83.ownerBody[k]==body,e->b[pos].file,
                            atoi(F(e->b[pos].node,"line"))==promotion83.decl[k],!!(e->live&BIT(slot)),
                            buffers88.n?buffers88.types91[stagedSlots88[publish+j]]:0,
                            buffers88.types91[slot]),i);
                        targets[j]=(char)(slot+33);
                    }
                    REQUIRE(idiom_r_r84_arm((int64_t)e->live,(int64_t)child.live,child.terminal,targets),i);
                    if(total){
                        OUT("idiom_rabi_owner *targets84[]={");
                        for(int j=0;j<total;j++){
                            int slot=targets[j]-33;
                            OUT("&outer%d[%d],",i,slot);
                            r59op(r,i,"promote",slot,e->live,e->live,-1);
                        }
                        OUT("};idiom_rabi_type families87[]={");
                        for(int j=0;j<total;j++)OUT("types[%d],",targets[j]-33);
                        OUT("};r59_check(idiom_rabi_replace_group(pending83,targets84,families87,%d));\n",total);
                    }else OUT("r59_check(idiom_rabi_finish(frame));\n");
                    if(!arm)OUT("idiom_issue_pop();\n");
                }
                r->handlerBinding=oldBinding;
                OUT("}}\n");
                r59op(r,i,"recovery-join",-1,e->live,e->live,-1);
                r->extended=true;
                continue;
            }

            if(!fn->entry)r->extended=true;
            bool loop=NODE(i,"While");
            OUT("%s(",loop?"while":"if");
            if(!r59expr(r,e,M(i,"condition"),0,true))return false;
            OUT("){\n");
            R59Env yes=*e,no=*e;
            if(!r59block(r,&yes,M(i,loop?"body":"then_body"),depth+1))return false;
            OUT("}\n");
            if(!loop){
                OUT("else{\n");
                if(!r59block(r,&no,M(i,"else_body"),depth+1))return false;
                OUT("}\n");
            }

            uint64_t old=e->live;
            *e=yes.terminal?no:yes;
            r59op(r,i,loop?"backedge":"join",-1,old,e->live,-1);
        }else if(family87){
            REQUIRE(family87>0,i);
            for(int j=0;j<promotion83.count;j++)if(promotion83.decl[j]==line)promotion83.ownerBody[j]=body;
            int s=fn->slots++;
            if(family87==2)fn->tcp|=BIT(s);
            if(family87==3)fn->listeners|=BIT(s);
            if(NODE(x,"Call")){
                if(!r59call(r,e,x,s))return false;
            }else{
                int path=M(x,"path");
                if(fn->listeners&BIT(s)){
                    if(NODE(path,"Literal")&&IS(path,"kind","string")){
                        OUT("r64_listen6(frame,%d,",s);
                        r59quote(r->code,F(path,"value"));
                    }else{
                        OUT("r61_listen(frame,%d,",s);
                        if(!r59expr(r,e,path,0,false))return false;
                    }
                    OUT(",&o[%d]);\n",s);
                }else if(fn->tcp&BIT(s)){
                    if(awaiting>=0&&r->dials->items[awaiting].stream==1){
                        OUT("r61_adopt_socket(frame,%d,fd%d,IDIOM_TCP_TYPE,&o[%d]);\n",s,awaiting,s);
                    }else if(awaiting>=0){
                        OUT("r68_await(&pending[%d],frame,%d,&o[%d]);\n",awaiting,s,s);
                    }else if(IS(x,"r61_accept","yes")){
                        int ls=r59owner(r,e,path);
                        REQUIRE(ls>=0,path);
                        OUT("r61_adopt_socket(frame,%d,r61_listener(o[%d],true),IDIOM_TCP_TYPE,&o[%d]);\n",s,ls,s);
                    }else{
                        if(IS(path,"kind","string")&&NODE(path,"Literal")){
                            OUT("r61_connect_name(frame,%d,",s);r59quote(r->code,F(path,"value"));
                        }else{
                            OUT("r60_connect(frame,%d,",s);
                            if(!r59expr(r,e,path,0,false))return false;
                        }
                        OUT(",&o[%d]);\n",s);
                    }
                }else{
                REQUIRE(idiom_r_r90_operation(r->tree,x,path,END(x)-END(path),true),x);
                bool buffer=false;
                for(int z=0;z<buffers88.n;z++)if(buffers88.rows[z]==line){
                    buffers88.types91[s]=buffers88.families[z];buffer=true;buffers88.used++;buffers88.mask|=BIT(s);
                }
                if(buffer)OUT("r59_check(buffer88(frame,%d,types[%d],",s,s);
                else OUT("r59_check(idiom_rabi_file_open(frame,%d,",s);
                r59quote(r->code,F(path,"value"));OUT(",&o[%d]));\n",s);
                }
                r59op(r,i,"acquire",s,e->live,e->live|BIT(s),-1);e->live|=BIT(s);
            }
            e->b[e->n++]=(R59Binding){F(i,"ident"),i,s,true,false};
        }else if(NODE(i,"Create")||NODE(i,"SetVar")){
            if(!r59scalar(r,e,i))return false;
        }else if(NODE(i,"Invoke")){
            if(!r59call(r,e,M(i,"call"),-1))return false;
        }else if(NODE(i,"Return")){
            int s=r59owner(r,e,x);
            REQUIRE(s>=0,i);
            OUT("{idiom_rabi_owner result={0};r59_check(idiom_rabi_return(o[%d],types[%d],parent,dest,&result));return result;}\n",s,s);
            r59op(r,i,"return",s,e->live,0,-1);e->terminal=true;e->live=0;
        }else if(NODE(i,"Show")){
            if(*F(i,"r58_channel_send")){
                int s=r59owner(r,e,i);REQUIRE(s>=0,i);
                OUT("r60_send(o[%d],",s);
                if(!r59expr(r,e,x,0,false))return false;
                OUT(");\n");
                r59op(r,i,"send-byte",s,e->live,e->live,-1);
            }else if(NODE(x,"ReadFile")){
                int path=M(x,"path"),s=r59owner(r,e,path);
                REQUIRE(s>=0&&idiom_r_r90_operation(r->tree,x,path,END(x)-END(path),false),x);
                if(IS(x,"e6r_op","byte")){
                    if(IS(x,"r61_port","yes")){
                        OUT("idiom_show_int(r61_listener(o[%d],false));fflush(stdout);\n",s);
                    }
                    else if(buffers88.mask&BIT(s))OUT("idiom_show_int(peek88(o[%d],types[%d]));\n",s,s);
                    else if(fn->tcp&BIT(s))OUT("idiom_show_int(r60_receive(o[%d]));\n",s);
                    else OUT("{int64_t b;r59_check(idiom_rabi_file_read_byte(o[%d],&b));idiom_show_int(b);}\n",s);
                    r59op(r,i,"read",s,e->live,e->live,-1);
                }else{
                    int site=site84(line);
                    if(site>=0){
                        int candidate=r59lookup(e,F(path,"ident"));
                        REQUIRE(idiom_r_r89_stage(r->tree,path,depth,candidate,mark,r->current==r->mainfn,
                            r->sockets,site==promotion83.applied,promotion83.armBody[depth]==body,staged84),i);
                        promotion83.blocks[site]=body;
                        promotion83.sites[site]=path;
                        promotion83.applied++;
                        if(buffers88.n)stagedSlots88[site]=s;
                        OUT("pending83[%d]=o[%d];\n",staged84++,s);
                        r59op(r,i,"stage-promotion",s,e->live,e->live&~BIT(s),-1);
                        e->live&=~BIT(s);continue;
                    }
                    if((fn->tcp|fn->listeners|buffers88.mask)&BIT(s))OUT("r59_check(idiom_rabi_release(o[%d],types[%d]));idiom_show_int(0);\n",s,s);
                    else OUT("r59_check(idiom_rabi_file_close(o[%d]));idiom_show_int(0);\n",s);
                    r59op(r,i,"close",s,e->live,e->live&~BIT(s),-1);e->live&=~BIT(s);
                }
            }else if(NODE(x,"Literal")&&IS(x,"kind","string")){
                OUT("idiom_show_string(");r59quote(r->code,F(x,"value"));OUT(");\n");
            }else{
                OUT("idiom_show_int(");if(!r59expr(r,e,x,0,false))return false;OUT(");\n");
            }
        }else REQUIRE(false,i);
    }
    /* Lexical exits release in reverse acquisition order. The ABI unwinds
     * all remaining live slots on early return and checked failure. */
    for(size_t j=0;j<fn->plan.f_steps.len;j++){
        idiom_record_R61Step step=fn->plan.f_steps.data[j];
        if(step.f_site!=body)continue;
        if(!strcmp(step.f_operation,"view-end")){
            int owner=r61slot(e,(int)step.f_declaration);
            REQUIRE(owner>=0,body);
            r59op(r,body,"view-end",owner,e->live,e->live,-1);
            continue;
        }
        if(strcmp(step.f_operation,"drop"))continue;
        int slot=r61slot(e,(int)step.f_declaration);REQUIRE(slot>=0,body);
        OUT("r59_check(idiom_rabi_release(o[%d],types[%d]));\n",slot,slot);
        r59op(r,(int)step.f_declaration,"release",slot,e->live,e->live&~BIT(slot),-1);
        e->live&=~BIT(slot);
    }
    e->n=mark;
    return true;
}
static bool r59literal_show(R59 *r,int i){
    int x=M(i,"expr");

    OUT("idiom_show_string(");r59quote(r->code,F(x,"value"));OUT(");\n");return true;
}
static bool r59main(R59 *r,int body){
    bool seen=false;
    OUT("int main(int argc,char **argv){idiom_set_arguments(argc,argv);\n");
    EACH(i,body){
        int entry94=idiom_r_r94_entry_action(r->tree,i,seen,r->dials!=NULL);
        REQUIRE(entry94>0,i);
        if(entry94==1){if(!r59literal_show(r,i))return false;continue;}
        if(seen)r->extended=true;
        seen=true;
        if(r->dials)OUT("static struct idiom_dial pending[32];\n");
        OUT("idiom_issue_push();if(setjmp(*idiom_issue_env())==0){idiom_rabi_frame frame;idiom_rabi_owner o[64]={0};"
            "idiom_rabi_type types[64];(void)o;r59_types(types);");
        if(buffers88.n)OUT("buffer_types88(types);");
        if(r->sockets)OUT("init_slots%d(types);",r->mainfn);
        OUT("r59_check(idiom_rabi_open(types,64,&frame));\n");
        R59Env e={0};
        if(!r59block(r,&e,M(i,"then_body"),0))return false;
        bool print_issue=false;
        int arm=M(i,"else_body");
        for(int j=arm+1;j<END(arm);j++)if(NODE(j,"Field"))print_issue=true;
        OUT("r59_check(idiom_rabi_finish(frame));idiom_issue_pop();}else{%sidiom_issue_take(\"FileResourceFailure\");\n",print_issue?"const char *caught=":"(void)");
        if(r->dials)OUT("for(int t=0;t<32;t++)if(pending[t].active)idiom_dial_cancel(&pending[t]);\n");
        int handler=M(i,"else_body");
        REQUIRE(idiom_r_r86_handler(r->tree,handler),i);
        bool fresh=false;
        for(int j=END(handler+1);j<END(handler);j=END(j))
            if(idiom_r_r94_recovery_frame(r->tree,j))fresh=true;
        if(fresh){
            /* An issue unwinds the failed frame before taking the payload.
             * Handler owners get distinct storage and cannot revive a slot. */
            REQUIRE(idiom_r_r94_frame_transition(r->dials||r->sockets,e.live!=0,false),i);
            OUT("idiom_issue_push();if(setjmp(*idiom_issue_env())){"
                "fprintf(stderr,\"%%s\\n\",idiom_issue_take(\"FileResourceFailure\"));idiom_cleanup();return 1;}"
                "idiom_rabi_frame frame;idiom_rabi_owner o[64]={0};idiom_rabi_type types[64];"
                "(void)o;r59_types(types);");
            if(buffers88.n)OUT("buffer_types88(types);");
            OUT("r59_check(idiom_rabi_open(types,64,&frame));\n");
            R59Env recovery={0};
            r->handlerBinding=handler+1;
            if(!r59block(r,&recovery,handler,0))return false;
            r->handlerBinding=0;
            REQUIRE(idiom_r_r94_frame_transition(false,recovery.live!=0,recovery.terminal),handler);
            OUT("r59_check(idiom_rabi_finish(frame));idiom_issue_pop();\n");
            r->extended=true;
        }else{
        for(int j=END(handler+1);j<END(handler);j=END(j)){
            int action94=idiom_r_r92_handler_action(r->tree,j,handler+1);
            REQUIRE(action94>0,j);
            if(action94==2){
                OUT("idiom_show_string(caught);\n");
                r->extended=true;
            }else if(!r59literal_show(r,j))return false;
        }
        }
        OUT("}\n");
    }
    OUT("idiom_cleanup();return 0;}\n");
    REQUIRE(seen&&(r->dials||r->fn[r->mainfn].slots),body);
    return true;
}
static void r59sig(R59 *r,R59Fn *f){
    OUT("%s r59_%s(idiom_rabi_frame parent,size_t dest,const idiom_rabi_arg *args,const int64_t *nums)",
        f->returns?"idiom_rabi_owner":"void",f->name);
}
static bool r59resources(R59 *r){
    idiom_record_Verdict v=idiom_r_validate(r->tree,false);
    if(*v.f_code&&v.f_line>0&&strstr(v.f_code,"|")==NULL){
        int row=split80_line((int)v.f_line);
        int column=(int)v.f_column;
        if(split80_site&&v.f_line>=split80_site&&column>4)column-=4;
        snprintf(r76_diag,sizeof r76_diag,"IDIOM-S1|%.40s|%d|%d",v.f_code,row,column>0?column:1);
    }
    REQUIRE(!*v.f_code,1);
    for(int k=0;k<r->count;k++){
        R59Fn *fn=&r->fn[k];
        fn->plan=idiom_r_r61_plan(r->tree,fn->node);
        idiom_gc_root(&fn->plan,idiom_gc_trace_record_R60Flow);
        int invalid=(int)fn->plan.f_invalid;
        REQUIRE(!invalid,invalid);
    }
    idiom_record_R77Graph graph=idiom_r_r77_graph(r->tree);
    REQUIRE(!graph.f_invalid,(int)graph.f_invalid);
    REQUIRE(graph.f_reachable.len==(size_t)r->count*r->count,1);
    for(int i=0;i<r->count;i++)for(int j=0;j<r->count;j++)
        if(graph.f_reachable.data[i*r->count+j])r->fn[i].edges|=BIT(j);
    if(r->sockets){
        OUT("#define _POSIX_C_SOURCE 200809L\n#ifdef IDIOM_R59_OBJECT\n#include \"idiom_shared_runtime.h\"\n#else\n#include \"idiom_resource_abi_impl.h\"\n#endif\n#include \"idiom_network.h\"\n");
        r->extended=true;
    }
    OUT("#ifdef IDIOM_R59_OBJECT\n#include \"idiom_shared_runtime.h\"\n#else\n#include \"idiom_resource_abi_impl.h\"\n#endif\n"
        "static void r59_types(idiom_rabi_type *t){for(int i=0;i<64;i++)t[i]=IDIOM_RABI_FILE_TYPE;}\n"
        "static void r59_check(idiom_rabi_status s){if(s==IDIOM_RABI_NOMEM)idiom_rabi_raise(\"FileResourceFailure\",\"resource frame allocation failed\");"
        "if(s!=IDIOM_RABI_OK)idiom_panic(\"invalid resource plan\");}\n");
    if(r->dials&&r->dials->items[0].stream)OUT("#include \"idiom_tcp_async.h\"\n");
    if(r->sockets)for(int k=0;k<r->count;k++)
        OUT("static void init_slots%d(idiom_rabi_type *);\n",k);
    for(int k=0;k<r->count;k++){
        R59Fn *f=&r->fn[k];
        if(f->entry||IS(f->node,"r77_result","yes"))continue;
        char signature[34];
        const char *contract=idiom_r_r68_signature(r->tree,f->node);
        REQUIRE(*contract&&strlen(contract)<sizeof signature,f->node);
        strcpy(signature,contract);
        char result=signature[0];
        f->tcp_result=result=='S';
        f->listener_result=result=='L';
        f->returns=result!='A';
        EACH(p,M(f->node,"params")){
            char mode=signature[1+f->n];
            bool file=mode!='I';
            if(mode=='B'||mode=='C'||mode=='T'){
                f->views|=BIT(f->files);r->extended=true;
            }
            if(mode=='L'||mode=='T')f->listeners|=BIT(f->files);
            if(mode=='S'||mode=='C')f->tcp|=BIT(f->files);
            f->args[f->n++]=(R59Binding){F(p,"ident"),p,file?f->files++:-1,file,false};
        }
        if(f->returns&&(f->files||r->count>2))r->extended=true;

        r59sig(r,f);OUT(";\n");
    }
    for(int k=0;k<r->count;k++){
        R59Fn *f=&r->fn[k];r->current=k;
        int body=M(f->node,"body");
        if(f->entry||IS(f->node,"r77_result","yes"))continue;

        OUT("/* R59 BEGIN %s */\n",f->name);
        r59sig(r,f);
        OUT("{idiom_rabi_frame frame;idiom_rabi_owner o[64]={0};idiom_rabi_type types[64];r59_types(types);(void)nums;(void)dest;(void)o;\n");
        if(r->sockets)OUT("init_slots%d(types);\n",k);
        if(f->views)OUT("r59_check(idiom_rabi_enter_modes(UINT64_C(%llu),parent,args,%d,types,64,dest,%s,&frame));\n",
            (unsigned long long)f->views,f->files,!f->returns?"0":f->tcp_result?"IDIOM_TCP_TYPE":f->listener_result?"IDIOM_LISTENER_TYPE":"IDIOM_RABI_FILE_TYPE");
        else if(f->returns)OUT("r59_check(idiom_rabi_enter_result(parent,args,%d,types,64,dest,%s,&frame));\n",f->files,f->tcp_result?"IDIOM_TCP_TYPE":f->listener_result?"IDIOM_LISTENER_TYPE":"IDIOM_RABI_FILE_TYPE");
        else OUT("r59_check(idiom_rabi_enter(parent,args,%d,types,64,&frame));\n",f->files);
        R59Env e={0};f->slots=f->files;
        for(int j=0;j<f->n;j++){
            R59Binding b=f->args[j];e.b[e.n++]=b;
            if(b.file){
                OUT("r59_check(idiom_rabi_get(frame,%d,types[%d],&o[%d]));\n",b.slot,b.slot,b.slot);
                r59op(r,b.node,"parameter",b.slot,e.live,e.live|BIT(b.slot),-1);
                e.live|=BIT(b.slot);
            }else OUT("int64_t v%d=nums[%d];(void)v%d;\n",b.node,j,b.node);
        }
        if(!r59block(r,&e,body,0))return false;
        if(!f->returns){
            r59op(r,f->node,"finish",-1,e.live,0,-1);
            OUT("r59_check(idiom_rabi_finish(frame));\n");
        }
        OUT("}\n/* R59 END */\n");
    }
    r->current=r->mainfn;

    if(buffers88.n){
        REQUIRE(r->count==1&&!r->sockets,1);
        OUT("static void buffer_types88(idiom_rabi_type*);\n"
            "typedef struct {size_t cursor;idiom_rabi_type family;unsigned char data[];} bytes88;\n"
            "static void drop92(void *raw){bytes88 *p=raw;switch(p->family){");
        for(int d=1;d<32;d++)if(buffers88.disposals[d]){
            OUT("case %d:",8801+d);
            for(int op=0;op<buffers88.disposals[d];op++){
                if(buffers88.ops[d][op]>=10){
                    static const char *cmp[]={">","<","==",">="};
                    int code=buffers88.ops[d][op]-10;
                    OUT("if(strlen((char*)p->data)%s%d){",cmp[code/1000000],code%1000000);
                }
                else if(buffers88.ops[d][op]==5)OUT("}else{");
                else if(buffers88.ops[d][op]==6)OUT("}");
                else if(buffers88.ops[d][op]==1)OUT("printf(\"%%zu\\n\",strlen((char*)p->data));");
                else if(buffers88.ops[d][op]==3)OUT("puts((char*)p->data);");
                else if(buffers88.ops[d][op]==4)OUT("{size_t n=strlen((char*)p->data);for(size_t i=0;i<n/2;i++){unsigned char c=p->data[i];p->data[i]=p->data[n-1-i];p->data[n-1-i]=c;}for(size_t i=0;i<n;){size_t j=i;while(j+1<n&&(p->data[j]&192)==128)j++;size_t end=j+1;while(i<j){unsigned char c=p->data[i];p->data[i++]=p->data[j];p->data[j--]=c;}i=end;}}");
                else OUT("{volatile unsigned char *s=p->data;while(*s){*s=0;s++;}}");
            }
            OUT("break;");
        }
        OUT("default:break;}free(raw);}\n"
            "static idiom_rabi_status buffer88(idiom_rabi_frame f,size_t slot,idiom_rabi_type family,const char *v,idiom_rabi_owner *o){"
            "size_t n=strlen(v);bytes88 *p=calloc(1,sizeof *p+n+1);if(!p)return IDIOM_RABI_NOMEM;"
            "p->family=family;memcpy(p->data,v,n);idiom_rabi_status rc=idiom_rabi_adopt(f,slot,family,p,drop92,o);if(rc)free(p);return rc;}\n"
            "static int64_t peek88(idiom_rabi_owner o,idiom_rabi_type family){struct idiom_rabi_slot *s=idiom_rabi_resolve(idiom_rabi_current(o.frame),o,family);"
            "if(!s||s->loan_depth||!s->payload)idiom_panic(\"invalid buffer owner\");bytes88 *p=s->payload;"
            "return p->data[p->cursor]?p->data[p->cursor++]:-1;}\n");
    }
    if(!r59main(r,M(r->fn[r->mainfn].node,"body")))return false;
    if(buffers88.n){
        OUT("static void buffer_types88(idiom_rabi_type *t){");
        for(int slot=0;slot<64;slot++)if(buffers88.mask&BIT(slot))OUT("t[%d]=%d;",slot,buffers88.types91[slot]);
        OUT("}\n");
    }
    if(r->sockets)OUT("/* R62 SLOT TABLES */\n");
    if(r->sockets)for(int k=0;k<r->count;k++){
        OUT("static void init_slots%d(idiom_rabi_type *t){(void)t;\n",k);
        for(int s=0;s<64;s++)if(r->fn[k].listeners&BIT(s))OUT("t[%d]=IDIOM_LISTENER_TYPE;\n",s);
        for(int s=0;s<64;s++)if(r->fn[k].tcp&BIT(s))OUT("t[%d]=IDIOM_TCP_TYPE;\n",s);
        OUT("}\n");
    }
    REQUIRE(r->extended,1);
    return true;
}
static void r61line(R59 *r,int i){
    int line=recordLine81(split80_line(atoi(F(i,"line"))));
    if(line>0)OUT("\n#line %d \"source.idiom\"\n",line);
}
static bool r60local(R59 *r,R59Env *e,int i,int depth){
    int action95=idiom_r_r95_local(r->tree,i,depth);
    REQUIRE(action95>0,i);
    if(action95==2){
        int x=M(i,"expr");
        if(*issue83){
            const char *label=F(x,"value");
            REQUIRE(!strncmp(label,"Payload",7),i);
            int id=atoi(label+7);
            REQUIRE(id>=0&&id<fields84.raises,i);
            OUT("{struct graph_job *g84=(struct graph_job*)w;g84->typed=true;");
            for(int j=0;j<fields84.n;j++){
                const char *v=fields84.values[id][j];
                if(fields84.types[j]=='s'){
                    OUT("g84->strings84[%d]=",j);r59quote(r->code,v);OUT(";");
                }else if(fields84.types[j]=='b')OUT("g84->flags84[%d]=%s;",j,v);
                else if(!strcmp(v,"number of arguments"))OUT("g84->numbers84[%d]=w->arguments;",j);
                else OUT("g84->numbers84[%d]=%lldLL;",j,strtoll(v,NULL,10));
            }
            OUT("}r61_raise(w,");r59quote(r->code,fields84.values[id][0]);OUT(");return;\n");
            return true;
        }
        OUT("r61_raise(w,");r59quote(r->code,F(x,"value"));OUT(");return;\n");
        return true;
    }
    if(action95==1)return r59scalar(r,e,i);
    bool loop=action95==3;
    OUT("%s(",loop?"while":"if");
    if(!r59expr(r,e,M(i,"condition"),0,true))return false;
    OUT("){\n");
    if(loop)OUT("%s",r->nodes?"if(graph_stop(w))return;\n":"if(r61_stop(w))return;\n");
    R59Env yes=*e,no=*e;
    EACH(j,M(i,loop?"body":"then_body"))if(!r60local(r,&yes,j,depth+1))return false;
    if(!loop){
        OUT("}else{\n");
        EACH(j,M(i,"else_body"))if(!r60local(r,&no,j,depth+1))return false;
    }
    OUT("}\n");return true;
}
static bool r60worker(R59 *r,int k){
    R59Fn *f=&r->fn[k];int rid=f->node,ps=M(rid,"params"),n=0;
    idiom_record_WorkerContract101 contract=idiom_r_r101_worker_contract(r->tree,rid,r->nodes!=0,r->graph_texts,r->graph_lists);
    REQUIRE(contract.f_quota>0,rid);
    bool texts=contract.f_texts,lists=contract.f_lists;
    const char *name=F(ps+1,"ident");
    R59Env locals={0};R59Env snapshots={0};
    OUT("static void worker%d(struct e6c_job *w){(void)w;\n",k);
    r->compute=true;
    int lastSection=-1;bool records=recordCount81&&texts&&r->nodes;
    EACH(i,M(rid,"body")){
        if(sectionCount82){
            int row=recordLine81(atoi(F(i,"line")));
            int section=sectionAt82(f->name,row);
            if(section!=lastSection){
                REQUIRE(section>=0,i);
                Section82 *access=&sections82[section];
                OUT("\n#line %d \"source.idiom\"\n",access->row);
                OUT("if(!graph_section(w,UINT64_C(%llu),UINT64_C(%llu)))return;\n",
                    (unsigned long long)access->held,(unsigned long long)access->read);
                lastSection=section;
            }
        }
        r61line(r,i);
        int slot96=r59lookup(&snapshots,F(i,"ident"));
        int source99=M(i,"expr"),sourceSlot99=r59lookup(&snapshots,F(source99,"ident"));
        int action96=idiom_r_r96_snapshot_action(r->tree,i,records,lists,slot96,snapshots.n,sourceSlot99,
            IS(i,"ident",name)||r59lookup(&locals,F(i,"ident"))>=0);
        REQUIRE(action96,i);
        if(action96==1){
            int index=sourceSlot99;
            OUT("struct r61_list xs%d=xs%d;(void)xs%d;\n",i,snapshots.b[index].node,i);
            snapshots.b[snapshots.n++]=(R59Binding){F(i,"ident"),i,-1,false,false};
            continue;
        }
        if(action96==2){
            snapshots.b[snapshots.n++]=(R59Binding){F(i,"ident"),i,-1,false,false};
            OUT("struct r61_list xs%d={0};(void)xs%d;\n",i,i);continue;
        }
        if(action96==3){
            int index=slot96;
            int node=snapshots.b[index].node;
            OUT("if(xs%d.count>=64){r61_raise(w,\"list capacity exceeded\");return;}xs%d.values[xs%d.count++]=",node,node,node);
            if(!r59expr(r,&locals,M(i,"expr"),0,false))return false;
            OUT(";\n");continue;
        }
        int operation=(int)idiom_r_r93_worker_operation(r->tree,i,name,n,slot96>=0,r->nodes!=0);
        REQUIRE(operation>0,i);
        if(operation==1){
            if(!r60local(r,&locals,i,0))return false;
            continue;
        }
        bool recv=operation==2;
        if(!recv){
            int x=M(i,"expr");
            int index=r59lookup(&snapshots,F(x,"ident"));
            int payload97=idiom_r_r97_payload(r->tree,x,texts,r->nodes!=0,lists,records,index);
            REQUIRE(payload97,lists?x:i);
            if(payload97==1){
                int idx=M(x,"index");
                int offset=atoi(F(idx,"value"));
                OUT("if(w->arguments<=%d){r61_raise(w,\"missing channel argument\");return;}"
                    "w->texts[%d]=((struct graph_job*)w)->argv[%d];\n",offset,n,offset+1);
            }else if(payload97==2){
                OUT("if(!r61_stage(w,%d,&xs%d))return;\n",n,snapshots.b[index].node);
                if(records)OUT("((struct graph_job*)w)->listFields[%d]=true;\n",n);
            }else if(payload97==3){
                OUT("w->texts[%d]=",n);r59quote(r->code,F(x,"value"));OUT(";\n");
            }else{
                if(payload97==4)x=M(x,"value");
                OUT("w->values[%d]=",n);
                if(!r59expr(r,&locals,x,0,false))return false;
                OUT(";\n");
            }
        }
        ++n;
    }
    REQUIRE(n==contract.f_quota,rid);r->compute=false;
    f->messages=n;f->receiver=contract.f_receiver;f->texts=texts;f->lists=lists;
    OUT("}\n");return true;
}
static bool r59scope(R59 *r,int scope,int depth){
    REQUIRE(idiom_r_r93_scope_valid(r->tree,scope,depth),scope);
    int invalid=(int)idiom_r_r75_task_error(r->tree,scope);
    REQUIRE(!invalid,invalid);
    int body=M(scope,"then_body"),q=body+1;
    bool texts=r59type(r,M(q,"declared"),"channel of string");
    bool lists=r59type(r,M(q,"declared"),"channel of list of integer");
    /* IDIOM checks the declaration, payload, handle ordering and result types. */
    EACH(child,body)if(IS(child,"r59_task_scope","yes")&&!r59scope(r,child,depth+1))return false;
    int producers=0;
    OUT("static int scope%d(const char **issue)",scope);
    const char *queue=F(q,"ident");
    int jobs=0;
    R59Env handles={0};uint64_t live=0;
    OUT("{struct e6c_channel queue;struct e6c_job jobs[64];memset(jobs,0,sizeof jobs);int64_t cap=");
    R59Env empty={0};
    if(!r59expr(r,&empty,M(q,"expr"),0,false))return false;
    OUT(";if(cap<1||cap>65536){return 1;}\n");
    int i=END(q);
    while(i<END(body)&&NODE(i,"Create")&&IS(i,"e5e_handle","yes")){
        int x=M(i,"expr"),k=r59find(r,F(x,"callee"));
        const char *name=F(i,"ident");
        REQUIRE(jobs<64&&k>=0&&k<r->count,i);
        R59Fn *f=&r->fn[k];
        if(!f->receiver)producers++;
        OUT("jobs[%d].receiver=%d;jobs[%d].count=%d;jobs[%d].compute=worker%d;jobs[%d].arguments=idiom_argument_count();\n",
            jobs,f->receiver,jobs,f->messages,jobs,k,jobs);
        handles.b[handles.n++]=(R59Binding){name,i,jobs,false,false};
        r59op(r,i,"spawn",jobs,live,live|BIT(jobs),k);live|=BIT(jobs);
        r->fn[r->mainfn].edges|=BIT(k);jobs++;i=END(i);
    }

    OUT("if(!e6c_channel_init(&queue,(size_t)cap)){return 1;}queue.strings=%d;queue.lists=%d;queue.producers=%d;\n"
        "for(int j=0;j<%d;j++)if(!e6c_start_worker(&jobs[j],&queue)){e6c_scope_finish(&queue,jobs,%d,true);if(queue.issue)*issue=queue.issue;return 1;}\n",texts,lists,producers,jobs,jobs);
    R59Env values={0};
    for(;i<END(body);i=END(i)){
        r61line(r,i);
        if(IS(i,"r59_task_scope","yes")){
            OUT("if(scope%d(issue)){e6c_scope_finish(&queue,jobs,%d,true);if(queue.issue)*issue=queue.issue;return 1;}\n",i,jobs);
            r59op(r,i,"nested-scope",-1,live,live,-1);
            continue;
        }
        bool bind=NODE(i,"Create");
        int mode85=(int)idiom_r_r85_task_operation(r->tree,i,queue);
        REQUIRE(mode85>0,i);
        int source=M(i,"expr"),slot=-1;
        if(bind){
            const char *name=F(i,"ident");
            REQUIRE(values.n<128,i);
            slot=values.n++;
            values.b[slot]=(R59Binding){name,i,slot,false,false};
        }
        if(mode85==1){

            if(bind){

                OUT("int64_t result%d=0;if(e6c_receive(&queue,&result%d)!=E6C_OK){e6c_scope_finish(&queue,jobs,%d,true);if(queue.issue)*issue=queue.issue;return 1;}\n",slot,slot,jobs);
                if(texts||lists)OUT("queue.bound[queue.bound_count++]=(void *)(intptr_t)result%d;\n",slot);
            }else OUT("{int64_t value;if(e6c_receive(&queue,&value)!=E6C_OK){e6c_scope_finish(&queue,jobs,%d,true);if(queue.issue)*issue=queue.issue;return 1;}e6c_discard(&queue,value);}\n",jobs);
            continue;
        }
        if(mode85==3){
            int saved=r59lookup(&values,F(source,"ident"));
            REQUIRE(saved>=0,i);
            if(*F(values.b[saved].node,"r58_channel_receive"))OUT("e6c_print_bound(&queue,result%d);\n",saved);
            else OUT("idiom_show_int(result%d);\n",saved);
            continue;
        }
        if(mode85==2){
            continue;
        }
        int op=M(i,"expr"),arg=M(op,"value"),k=r59lookup(&handles,F(arg,"ident"));
        REQUIRE(k>=0,i);
        if(mode85==4){
            OUT("e6c_cancel_request(&jobs[%d].token);\n",k);
            r59op(r,i,"cancel",k,live,live,-1);
        }else{

            OUT("e6c_join_worker(&jobs[%d]);\n",k);
            if(bind){

                OUT("int64_t result%d=0;(void)result%d;\n",slot,slot);
            }
            r59op(r,i,"join",k,live,live&~BIT(k),-1);live&=~BIT(k);
        }
    }
    r59op(r,scope,"scope-exit",-1,live,0,-1);
    OUT("e6c_scope_finish(&queue,jobs,%d,false);if(queue.issue)*issue=queue.issue;return queue.failed?1:0;}\n",jobs);
    return true;
}
/* Scope definitions have no captures. Their parent can select and repeat
 * them at run time, with all handles joined at each boundary. */
static bool r61definitions(R59 *r,int body,int depth){
    REQUIRE(body>0&&depth<16,body);
    EACH(i,body){
        int kind92=idiom_r_r92_graph_kind(r->tree,i);
        REQUIRE(kind92>0,i);
        if(kind92==1){
            if(!r59scope(r,i,0))return false;
        }else if(kind92==3||kind92==4){
            if(!r61definitions(r,M(i,"then_body"),depth+1))return false;
            if(kind92==4&&!r61definitions(r,M(i,"else_body"),depth+1))return false;
        }else if(kind92==5){
            if(!r61definitions(r,M(i,"body"),depth+1))return false;
        }
    }
    return true;
}
static bool r61graph(R59 *r,int body,R59Env env,int handler){
    EACH(i,body){
        r61line(r,i);
        int kind92=idiom_r_r92_graph_kind(r->tree,i);
        REQUIRE(kind92>0,i);
        if(kind92==1){
            if(handler)OUT("if(scope%d(&issue))goto recover%d;\n",i,handler);
            else OUT("if(scope%d(&issue)){idiom_cleanup();return 1;}\n",i);
        }else if(kind92==3){
            int arm=M(i,"else_body"),first=arm+1;
            REQUIRE(idiom_r_r92_recovery(r->tree,first,r59count(r,arm),handler!=0),i);
            OUT("issue=\"task failed\";if(0)goto recover%d;{\n",i);
            if(!r61graph(r,M(i,"then_body"),env,i))return false;
            OUT("}goto done%d;recover%d:;\n",i,i);
            for(int j=END(first);j<END(arm);j=END(j)){
                int x=M(j,"expr");
                int action=idiom_r_r92_handler_action(r->tree,j,first);
                REQUIRE(action>0,j);
                if(action==1){
                    OUT("idiom_show_string(");r59quote(r->code,F(x,"value"));OUT(");\n");
                }else{
                    OUT("idiom_show_string(issue);\n");
                }
            }
            OUT("done%d:;\n",i);
        }else if(kind92==4||kind92==5){
            bool loop=kind92==5;OUT("%s(",loop?"while":"if");
            if(!r59expr(r,&env,M(i,"condition"),0,true))return false;
            OUT("){\n");if(!r61graph(r,M(i,loop?"body":"then_body"),env,handler))return false;
            if(!loop){OUT("}else{\n");if(!r61graph(r,M(i,"else_body"),env,handler))return false;}
            OUT("}\n");
        }else if(!r59scalar(r,&env,i))return false;
    }
    return true;
}
#include "graph65.h"
static bool r59channels(R59 *r){
    r->current=r->mainfn;
    for(int i=0;i<sectionCount82;i++)if(sections82[i].read)r->use_rwlock=true;
    if(r->nodes)OUT("#define IDIOM_GRAPH_DYNAMIC 1\n");
    if(r->use_rwlock)OUT("#define _POSIX_C_SOURCE 200809L\n");
    OUT("#include \"idiom_stage0_runtime.h\"\n#include \"idiom_blocking_int_channel.h\"\n");
    if(r->nodes)return g65emit(r);
    for(int k=0;k<r->count;k++)if(k!=r->mainfn&&!r60worker(r,k))return false;
    int body=M(r->fn[r->mainfn].node,"body");
    if(!r61definitions(r,body,0))return false;
    for(int j=0;j<r->count;j++)REQUIRE(j==r->mainfn||(r->fn[r->mainfn].edges&BIT(j)),r->fn[j].node);
    OUT("int main(int argc,char **argv){idiom_set_arguments(argc,argv);const char *issue=\"task failed\";\n");
    R59Env env={0};if(!r61graph(r,body,env,0))return false;
    OUT("idiom_cleanup();return 0;}\n");return true;
}
static int r60_unit_count;
static const char *r60_provider;
static bool r59plan(R59 *r){
    int root=M(0,"root");
    int plan=(int)idiom_r_r83_admission(r->tree,r->dials!=NULL,r60_unit_count!=0);
    if(plan<=0)return false; /* No node location supplied by the unit admission check. */
    r->channels=(plan&3)==2;
    r->sockets=(plan&3)==3;
    if(plan&4)r->extended=true;
    r->mainfn=-1;
    EACH(i,M(root,"routines")){
        const char *name=F(i,"name");
        /* Defend the fixed native table and C identifier projection. */
        REQUIRE(r->count<64,i);
        for(const unsigned char *c=(const unsigned char *)name;*c;c++)REQUIRE(isalnum(*c)||*c=='_',i);
        bool entry=r59eq(name,"main");
        if(entry)r->mainfn=r->count;
        r->fn[r->count++]=(R59Fn){.name=name,.node=i,.entry=entry};
    }
    REQUIRE(r->mainfn>=0,root);
    if(r60_unit_count){
        REQUIRE(r->count==r60_unit_count,root);
        REQUIRE(r60_provider?r59eq(r->fn[0].name,r60_provider):r->mainfn==0,root);
        r->extended=true;
    }
    fprintf(r->proof,"{\"format\":\"IDIOM-%s-1\",\"executable_admission\":true,\"operations\":[",r->channels?"TASK-SCOPE":r->sockets?"TCP-IR":"FILE-IR");
    if(r->channels){if(!r59channels(r))return false;}
    else{

        if(!r59resources(r))return false;
    }
    fprintf(r->proof,"],\"typed_decisions\":[");
    int seq=0;
    for(int i=0;i<r->count;i++)for(size_t j=0;j<r->fn[i].plan.f_steps.len;j++){
        idiom_record_R61Step step=r->fn[i].plan.f_steps.data[j];
        fprintf(r->proof,"%s{\"routine\":%d,\"site\":%d,\"binding\":%d,\"type\":\"%s\",\"op\":\"%s\"}",
            seq++?",":"",i,(int)step.f_site,(int)step.f_declaration,step.f_nominal,step.f_operation);
    }
    fprintf(r->proof,"],\"idiom_ownership_checked\":%s,\"routines\":[",r->channels?"false":"true");
    for(int j=0;j<r->count;j++){
        R59Fn *f=&r->fn[j];
        fprintf(r->proof,"%s{\"name\":\"%s\",\"node\":%d,\"consumes\":%d,\"result\":%s,\"slots\":%d,\"reachable\":\"%016llx\",\"parameters\":\"",
            j?",":"",f->name,f->node,f->files-__builtin_popcountll(f->views),f->returns?"true":"false",f->slots,(unsigned long long)f->edges);
        for(int a=0;a<f->n;a++)fputc(!f->args[a].file?'I':(f->views&BIT(f->args[a].slot))?'B':'F',r->proof);
        fprintf(r->proof,"\"}");
    }
    fprintf(r->proof,"],\"%s\":[",r->dials&&r->dials->items[0].stream?"stream_tasks":"connect_tasks");
    if(r->dials)for(int j=0;j<r->dials->count;j++){
        Dial68 *task=&r->dials->items[j];
        REQUIRE(task->opened&&task->finished,1);
        fprintf(r->proof,"%s{\"name\":\"%s\",\"start\":%d,\"end\":%d,\"operation\":\"%s\"}",
                j?",":"",task->name,task->start,task->end,task->cancel?"cancel":"await");
    }
    if(r->declarations){
        fputs("],\"mutex_bindings\":[",r->proof);
        for(int m=0;m<r->declarations;m++)
            fprintf(r->proof,"%s{\"name\":\"%s\",\"identity\":%d}",m?",":"",r->mutex_names[m],r->identities[m]);
    }
    if(r->pool84)fprintf(r->proof,"],\"mutex_pool_minimum\":%d,\"pool_checks\":[",r->pool84);
    if(*issue83)fprintf(r->proof,"],\"worker_issue\":\"%s\",\"worker_issue_fields\":[\"message\"",issue83);
    if(*issue83)for(int k=1;k<fields84.n;k++)fprintf(r->proof,",\"%s\"",fields84.names[k]);
    if(r->interleaved)fprintf(r->proof,"],\"interleaved\":true,\"section_dependencies\":[");
    fprintf(r->proof,"],\"task_failure_handler\":%s,\"graph_nodes\":[",r->recovery?"true":"false");
    for(int j=0;j<r->nodes;j++){
        fprintf(r->proof,"%s{\"name\":\"%s\",\"lock\":\"%s\",\"dependencies\":\"%016llx\",\"line\":%d",
                j?",":"",r->labels[j],r->locks[j]?r->locks[j]:"",(unsigned long long)r->deps[j],r->graph_rows[j]);
        if(r->shared[j]&&r->shared[j]!=r->held[j]){
            fputs(",\"access\":\"mixed\",\"shared_locks\":[",r->proof);
            int n=0;
            for(int k=0;k<r->lock_count;k++)if(r->shared[j]&BIT(k))
                fprintf(r->proof,"%s\"%s\"",n++?",":"",r->lock_names[k]);
            fputc(']',r->proof);
        }else if(r->shared[j])fputs(",\"access\":\"shared\"",r->proof);
        if(r->held[j] & (r->held[j]-1)){
            fputs(",\"locks\":[",r->proof);
            int count=0;
            for(int k=0;k<r->lock_count;k++)if(r->held[j]&BIT(k))
                fprintf(r->proof,"%s\"%s\"",count++?",":"",r->lock_names[k]);
            fputc(']',r->proof);
        }
        fputc('}',r->proof);
    }
    fprintf(r->proof,"]}\n");return true;
}

static char *r65compile(const char *src,bool report,R59 *graph,bool lists,bool texts,int graph_line,Dials68 *dials){
    idiom_gc_root_node *mark=idiom_gc_root_mark();
    idiom_record_CompactResult ast=idiom_r_compact_compile_mode(src,false,10);
    if(*ast.f_rejection||strncmp(ast.f_emitted,"{\"format\":\"S1-AST1\"",19))return NULL;
    idiom_gc_root(&ast,idiom_gc_trace_record_CompactResult);
    idiom_record_NodeTree t=idiom_r_scan_tree(ast.f_emitted);
    idiom_gc_root(&t,idiom_gc_trace_record_NodeTree);
    char *code=NULL,*proof=NULL;size_t nc=0,np=0;
    R59 r={0};
    if(graph)r=*graph;
    r.tree=t.f_items;r.code=open_memstream(&code,&nc);r.proof=open_memstream(&proof,&np);
    r.dials=dials;r.sockets=dials!=NULL; r.graph_line=graph_line;r.graph_lists=lists;r.graph_texts=texts;
    bool ok=!*t.f_error&&r.code&&r.proof&&r59plan(&r)&&(!dials||r.sockets);
    if(!ok&&r.err>0&&(size_t)r.err<r.tree.len&&!graph){
        int line=split80_line(atoi(r59str(&r,r.err,"line"))),col=atoi(r59str(&r,r.err,"col"));
        if(line>0&&(r.channels||strstr(src," of type borrowed ")))
            snprintf(r76_diag,sizeof r76_diag,"IDIOM-S1|%s|%d|%d",r.channels?"E6C-SCOPE001":"E6B-REF002",line,col>0?col:1);
    }
    if(r.code&&fclose(r.code))ok=false;
    if(r.proof&&fclose(r.proof))ok=false;
    idiom_gc_root_restore(mark);
    if(!ok||!report)free(proof);
    if(!ok||report)free(code);
    return ok?(report?proof:code):NULL;
}
static char *r69compile_unit(const char *src,bool report){
    const char *prefix="\n    routine main of type action implements\n        graph";
    const char *head=strstr(src,prefix);
    bool streaming=strstr(src," set to start task accept at ")||strstr(src," set to start task read byte at ")||strstr(src," set to start task send ");
    if(!head&&(streaming||strstr(src," of type task handle set to start task connect at "))){
        Dials68 plan={0};
        char *raw=streaming?stream75_source(src,&plan):dial68_source(src,&plan);
        if(!raw)return NULL;
        idiom_gc_root_node *mark=idiom_gc_root_mark();
        const char *managed=platform_managed_source(raw);
        idiom_gc_root(&managed,idiom_gc_trace_string);
        char *result=r65compile(managed,report,NULL,false,false,0,&plan);
        idiom_gc_root_restore(mark);free(raw);return result;
    }
    if(!head)return r65compile(src,report,NULL,false,false,0,NULL);
    const char *body=head+strlen(prefix);
    const char *list= " of list of integer";
    bool lists=!strncmp(body,list,strlen(list));
    bool texts=!strncmp(body," of string",10);
    if(texts)body+=10;
    if(lists)body+=strlen(list);
    bool interleaved=!strncmp(body," interleaved",12);
    if(interleaved)body+=12;
    bool fan99=!interleaved&&!strncmp(body," for each argument",18);
    if(fan99)body+=18;
    bool dag100=fan99&&!strncmp(body," by dependency",14);
    if(dag100)body+=14;
    if(*body!=10)return NULL;
    char *copy=strdup(body+1);
    const char *tail="\n    routine main of type action implements\n        tasks\n            create queue of type channel of integer set to 1\n";
    size_t n=(size_t)(head-src);
    if(!copy)return NULL;
    int line=graphOrigin81?graphOrigin81:source80_row(src,body+1);
    R59 parsed={.graph_line=line,.interleaved=interleaved,.fan99=fan99,.dag100=dag100};
    if(!g65parse(&parsed,copy)){
        if(!*r76_diag&&(strstr(body," of type mutex ")||strstr(body," of type borrowed mutex ")))
            snprintf(r76_diag,sizeof r76_diag,"IDIOM-S1|E6C-MUTEX001|%d|9",source80_row(src,body));
        free(copy);return NULL;
    }
    char *raw=NULL;size_t bytes=0;
    FILE *stream=open_memstream(&raw,&bytes);
    if(!stream){free(copy);return NULL;}
    fwrite(src,1,n,stream);fputs(tail,stream);
    for(int i=0;i<parsed.nodes;i++)
        fprintf(stream,"            create %s of type task handle set to start task %s taking queue\n",parsed.labels[i],parsed.workers[i]);
    if(fclose(stream)||bytes>S1_SOURCE_MAX){free(raw);free(copy);return NULL;}

    idiom_gc_root_node *mark=idiom_gc_root_mark();
    const char *managed=platform_managed_source(raw);
    idiom_gc_root(&managed,idiom_gc_trace_string);
    char *output=r65compile(managed,report,&parsed,lists,texts,line,NULL);
    idiom_gc_root_restore(mark);free(raw);free(copy);return output;
}
static char *lower81(const char *src,bool report){
    r76_diag[0]=0;
    if(strstr(src," giving back borrowed FileResource implements\n        if number of arguments ")){
        char *raw=conditional80(src);
        if(!raw){countRows82=0;return NULL;}
        char *result=r69compile_unit(raw,report);
        split80_site=countRows82=0;
        free(raw);return result;
    }
    if(strstr(src,"\n    blueprint ")&&strstr(src,"\n        graph of ")){
        fieldError82=0;
        char *raw=records69_source(src);
        if(!raw&&fieldError82)snprintf(r76_diag,sizeof r76_diag,"IDIOM-S1|E6B-REF002|%d|9",fieldError82);
        char *result=raw?r69compile_unit(raw,report):NULL;
        recordCount81=graphOrigin81=0;
        free(raw);return result;
    }
    return r69compile_unit(src,report);
}
static char *locks83(const char *src,bool report){
    if(!strstr(src," and ")||!strstr(src," of type borrowed mutex implements"))return lower81(src,report);
    sectionCount82=sectionError82=0;
    char *raw=critical81(src);
    char *result=raw?lower81(raw,report):NULL;
    if(!raw)snprintf(r76_diag,sizeof r76_diag,"IDIOM-S1|E6C-MUTEX001|%d|9",sectionError82?sectionError82:1);
    sectionCount82=0;free(raw);return result;
}
static char *typed83(const char *src,bool report){
    if(!strstr(src,"\n    issue ")||!strstr(src,"\n        graph"))return locks83(src,report);
    char *copy=strdup(src),*raw=NULL;size_t len=0;
    FILE *out=open_memstream(&raw,&len);
    bool ok=copy&&out&&issue83_lower(copy,out);
    if(out&&fclose(out))ok=false;
    char *result=ok&&len<=S1_SOURCE_MAX?locks83(raw,report):NULL;
    fields84=(Issue84){0};issue83[0]=0;free(copy);free(raw);return result;
}
static char *lower86(const char *src,bool report){
    if(!strstr(src," to move ")||!strstr(src,"create mutable ")||!strstr(src," of type FileResource set to "))return typed83(src,report);
    promotion83=(Promotion83){0};
    char *raw=prepare83(src);
    char *result=raw?typed83(raw,report):NULL;
    if(promotion83.applied!=promotion83.row){free(result);result=NULL;}
    promotion83=(Promotion83){0};free(raw);return result;
}
#include "references86.h"
#undef F
#undef M
#undef END
#undef IS
#undef NODE
#undef EACH
#undef OUT
#undef REQUIRE
#undef BIT
#endif

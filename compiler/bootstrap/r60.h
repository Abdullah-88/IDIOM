/* Native extension to the IDIOM front end. Operates only on the parser's
 * S1-AST1 tree. The ordinary validator must also accept resource modules.
 * All temporary code and proofs are discarded on any failed obligation. */
#ifndef IDIOM_R59_H
#define IDIOM_R59_H
#include <stdarg.h>
#include <ctype.h>
#define R59_MAX 64
typedef struct { const char *name; int node,slot; bool file,mut; } R59Binding;
typedef struct { R59Binding b[128]; int n; uint64_t live; bool terminal; } R59Env;
typedef struct {
    const char *name;
    int node,n,files,slots;
    bool returns,entry,receiver,texts,tcp_result;int messages;
    R59Binding args[32];
    uint64_t edges,tcp,loans;
} R59Fn;
typedef struct {
    idiom_list_rec_JNode tree;
    R59Fn fn[R59_MAX];
    int count,mainfn,current,err,ops;
    FILE *code,*proof;
    bool channels,extended,sockets,compute;int decreasing;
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
static int r59owner(R59 *r,R59Env *e,int id){
    if(!NODE(id,"Name"))return -1;
    int k=r59lookup(e,F(id,"ident"));
    if(k<0||!e->b[k].file||!(e->live&BIT(e->b[k].slot)))return -1;
    if(idiom_r_r60_binding(r->tree,r->fn[r->current].node,id)!=e->b[k].node)return -1;
    return e->b[k].slot;
}
static void r59op(R59 *r,int id,const char *op,int slot,uint64_t pre,uint64_t post,int target){
    fprintf(r->proof,"%s{\"routine\":%d,\"node\":%d,\"op\":\"%s\",\"slot\":%d,\"before\":\"%016llx\",\"after\":\"%016llx\",\"callee\":%d}",
        r->ops++?",":"",r->current,id,op,slot,(unsigned long long)pre,(unsigned long long)post,target);
}
static void r59quote(FILE *out,const char *s){
    fputs(idiom_r_ga_quote(s),out);
}
static bool r59expr(R59 *r,R59Env *e,int x,int depth,bool boolean){
    REQUIRE(x>0&&depth<64&&!F(x,"e5d_task_op")[0]&&!F(x,"e5d_spawn")[0],x);
    if(NODE(x,"Binary")){
        const char *op=F(x,"op");
        const char *names[]={"add","sub","mul","lt","le","gt","ge","eq","ne"};
        const char *ops[]={"idiom_add","idiom_sub","idiom_mul","<","<=",">",">=","==","!="};
        int i=0;while(i<9&&!r59eq(op,names[i]))i++;
        REQUIRE(i<9&&boolean==(i>=3),x);
        OUT("%s(",boolean?"":ops[i]);
        if(!r59expr(r,e,M(x,"left"),depth+1,false))return false;
        OUT("%s",boolean?ops[i]:",");
        if(!r59expr(r,e,M(x,"right"),depth+1,false))return false;
        OUT(")");
    }else if(NODE(x,"Literal")){
        const char *v=F(x,"value");
        if(boolean){
            REQUIRE(IS(x,"kind","boolean")&&(r59eq(v,"true")||r59eq(v,"false")),x);
            OUT("%s",v);
        }else{
            REQUIRE(IS(x,"kind","integer")&&*v,x);
            char *tail=NULL;errno=0;long long n=strtoll(v,&tail,10);
            REQUIRE(!errno&&!*tail,x);
            if(n==INT64_MIN)OUT("INT64_MIN");else OUT("(%lldLL)",n);
        }
    }else if(NODE(x,"Name")){
        int k=r59lookup(e,F(x,"ident"));
        REQUIRE(!boolean&&k>=0&&!e->b[k].file,x);
        OUT("v%d",e->b[k].node);
    }else if(NODE(x,"ArgumentCount")){
        REQUIRE(!boolean,x);OUT("%s",r->compute?"w->arguments":"idiom_argument_count()");
    }else REQUIRE(false,x);
    return true;
}
static bool r59scalar(R59 *r,R59Env *e,int st){
    bool create=NODE(st,"Create");
    int k=r59lookup(e,F(st,"ident")),id=st;
    if(create){
        REQUIRE(k<0&&e->n<128&&r59type(r,M(st,"declared"),"integer")&&!F(st,"e5e_handle")[0],st);
        OUT("int64_t ");
    }else{
        REQUIRE(NODE(st,"SetVar")&&k>=0&&e->b[k].mut&&!e->b[k].file,st);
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
    REQUIRE(NODE(x,"Call")&&id>=0&&id!=r->mainfn,x);
    R59Fn *g=&r->fn[id];
    REQUIRE(g->returns==(dest>=0)&&r59count(r,M(x,"args"))==g->n,x);
    if(dest>=0)REQUIRE(g->tcp_result==!!(r->fn[r->current].tcp&BIT(dest)),x);
    if(id==r->current){
        REQUIRE(r->decreasing>0,x);
        int j=0;bool decrease=false;
        EACH(arg,M(x,"args")){
            if(j<g->n&&g->args[j].node==r->decreasing){
                int l=M(arg,"left"),one=M(arg,"right");
                decrease=NODE(arg,"Binary")&&IS(arg,"op","sub")&&NODE(l,"Name")
                    &&IS(l,"ident",g->args[j].name)&&NODE(one,"Literal")&&IS(one,"value","1");
            }
            j++;
        }
        REQUIRE(decrease,x);
        OUT("if(v%d>128)idiom_rabi_raise(\"FileResourceFailure\",\"recursion budget exhausted\");\n",r->decreasing);
        r->extended=true;
    }else r->fn[r->current].edges|=BIT(id);
    uint64_t take=0;
    OUT("{idiom_rabi_arg args[32]={0};int64_t nums[32]={0};\n");
    EACH(j,M(x,"args")){
        if(g->args[a].file){
            int s=r59owner(r,e,j);
            REQUIRE(s>=0&&!(take&BIT(s)),j);
            take|=BIT(s);
            OUT("args[%d]=(idiom_rabi_arg){o[%d],types[%d]};\n",g->args[a].slot,s,s);
        }else{
            OUT("nums[%d]=",a);
            if(!r59expr(r,e,j,0,false))return false;
            OUT(";\n");
        }
        ++a;
    }
    r59op(r,x,"precommit",dest,e->live,e->live,id);
    r59op(r,x,"consume",dest,e->live,e->live&~take,id);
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
    int mark=e->n;
    EACH(i,body){
        int x=M(i,"expr");
        REQUIRE(!e->terminal,i);
        int line=atoi(F(i,"line"));
        if(line>0)OUT("\n#line %d \"source.idiom\"\n",line);
        if(NODE(i,"Borrow")){
            int k=r59lookup(e,F(i,"ident"));
            REQUIRE(k>=0&&e->b[k].file&&idiom_r_r60_binding(r->tree,fn->node,i)==e->b[k].node,i);
            int slot=e->b[k].slot;
            REQUIRE(e->live&BIT(slot),i);
            fn->loans|=BIT(slot);r->extended=true;
            r59op(r,i,"borrow",slot,e->live,e->live,-1);
            OUT("{\n");
            if(!r59block(r,e,M(i,"body"),depth+1))return false;
            OUT("}\n");fn->loans&=~BIT(slot);
            r59op(r,i,"loan-end",slot,e->live,e->live,-1);
        }else if(NODE(i,"If")||NODE(i,"While")){
            if(IS(i,"e6r_lexical","yes")){
                REQUIRE(!r59count(r,M(i,"else_body")),i);
                OUT("{\n");if(!r59block(r,e,M(i,"then_body"),depth+1))return false;OUT("}\n");
                continue;
            }
            REQUIRE(!*F(i,"e4b_attempt"),i);
            if(!fn->entry)r->extended=true;
            bool loop=NODE(i,"While");
            OUT("%s(",loop?"while":"if");
            if(!r59expr(r,e,M(i,"condition"),0,true))return false;
            OUT("){\n");
            R59Env yes=*e,no=*e;
            int previous=r->decreasing,cond=M(i,"condition"),lhs=M(cond,"left"),rhs=M(cond,"right");
            if(!loop&&IS(cond,"op","gt")&&NODE(lhs,"Name")&&NODE(rhs,"Literal")&&IS(rhs,"value","0"))
                for(int a=0;a<fn->n;a++)if(!fn->args[a].file&&IS(lhs,"ident",fn->args[a].name))
                    r->decreasing=fn->args[a].node;
            if(!r59block(r,&yes,M(i,loop?"body":"then_body"),depth+1))return false;
            OUT("}\n");
            r->decreasing=previous;
            if(!loop){
                OUT("else{\n");
                if(!r59block(r,&no,M(i,"else_body"),depth+1))return false;
                OUT("}\n");
            }
            REQUIRE(yes.terminal||no.terminal||yes.live==no.live,i);
            uint64_t old=e->live;
            *e=yes.terminal?no:yes;
            r59op(r,i,loop?"backedge":"join",-1,old,e->live,-1);
        }else if(NODE(i,"Create")&&(r59type(r,M(i,"declared"),"FileResource")||(r->sockets&&r59type(r,M(i,"declared"),"TcpResource")))){
            REQUIRE(IS(i,"mutable","false")&&fn->slots<64&&e->n<128&&r59lookup(e,F(i,"ident"))<0,i);
            int s=fn->slots++;
            if(r59type(r,M(i,"declared"),"TcpResource"))fn->tcp|=BIT(s);
            if(NODE(x,"Call")){
                if(!r59call(r,e,x,s))return false;
            }else{
                int path=M(x,"path");
                if(fn->tcp&BIT(s)){
                    REQUIRE(NODE(x,"ReadFile")&&IS(x,"e6r_op","open")&&IS(x,"e6r_nominal","TcpResource"),x);
                    OUT("r60_connect(frame,%d,",s);
                    if(!r59expr(r,e,path,0,false))return false;
                    OUT(",&o[%d]);\n",s);
                }else{
                REQUIRE(NODE(x,"ReadFile")&&IS(x,"e6r_op","open")&&NODE(path,"Literal")&&IS(path,"kind","string")
                    &&r59eq(idiom_r_e6r_open_type(r->tree,x),"FileResource")&&END(x)==END(path)+1,x);
                OUT("r59_check(idiom_rabi_file_open(frame,%d,",s);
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
            REQUIRE(fn->returns&&s>=0&&fn->tcp_result==!!(fn->tcp&BIT(s)),i);
            OUT("{idiom_rabi_owner result={0};r59_check(idiom_rabi_return(o[%d],types[%d],parent,dest,&result));return result;}\n",s,s);
            r59op(r,i,"return",s,e->live,0,-1);e->terminal=true;e->live=0;
        }else if(NODE(i,"Show")){
            if(*F(i,"r58_channel_send")){
                int k=r59lookup(e,F(i,"r58_channel_send"));
                REQUIRE(r->sockets&&k>=0&&e->b[k].file&&(e->live&BIT(e->b[k].slot)),i);
                REQUIRE((fn->tcp&BIT(e->b[k].slot))&&!(fn->loans&BIT(e->b[k].slot)),i);
                OUT("r60_send(o[%d],",e->b[k].slot);
                if(!r59expr(r,e,x,0,false))return false;
                OUT(");\n");
                r59op(r,i,"send-byte",e->b[k].slot,e->live,e->live,-1);
            }else if(NODE(x,"ReadFile")){
                int path=M(x,"path"),s=r59owner(r,e,path);
                REQUIRE(s>=0&&END(x)==END(path)+1,x);
                if(IS(x,"e6r_op","byte")){
                    if(fn->tcp&BIT(s))OUT("idiom_show_int(r60_receive(o[%d]));\n",s);
                    else OUT("{int64_t b;r59_check(idiom_rabi_file_read_byte(o[%d],&b));idiom_show_int(b);}\n",s);
                    r59op(r,i,"read",s,e->live,e->live,-1);
                }else{
                    REQUIRE(IS(x,"e6r_op","close"),x);
                    if(fn->tcp&BIT(s))OUT("r59_check(idiom_rabi_release(o[%d],types[%d]));idiom_show_int(0);\n",s,s);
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
    while(e->n>mark){
        R59Binding b=e->b[--e->n];
        if(b.file&&(e->live&BIT(b.slot))){
            OUT("r59_check(idiom_rabi_release(o[%d],types[%d]));\n",b.slot,b.slot);
            r59op(r,b.node,"release",b.slot,e->live,e->live&~BIT(b.slot),-1);
            e->live&=~BIT(b.slot);
        }
    }
    return true;
}
static bool r59literal_show(R59 *r,int i){
    int x=M(i,"expr");
    REQUIRE(NODE(i,"Show")&&NODE(x,"Literal")&&IS(x,"kind","string"),i);
    OUT("idiom_show_string(");r59quote(r->code,F(x,"value"));OUT(");\n");return true;
}
static bool r59main(R59 *r,int body){
    bool seen=false;
    OUT("int main(int argc,char **argv){idiom_set_arguments(argc,argv);\n");
    EACH(i,body){
        if(NODE(i,"Show")){if(!r59literal_show(r,i))return false;continue;}
        REQUIRE(!seen&&NODE(i,"If")&&IS(i,"e4b_attempt","FileResourceFailure"),i);
        seen=true;
        OUT("idiom_issue_push();if(setjmp(*idiom_issue_env())==0){idiom_rabi_frame frame;idiom_rabi_owner o[64]={0};"
            "idiom_rabi_type types[64];r59_types(types);");
        if(r->sockets)OUT("init_slots%d(types);",r->mainfn);
        OUT("r59_check(idiom_rabi_open(types,64,&frame));\n");
        R59Env e={0};
        if(!r59block(r,&e,M(i,"then_body"),0))return false;
        OUT("r59_check(idiom_rabi_finish(frame));idiom_issue_pop();}else{(void)idiom_issue_take(\"FileResourceFailure\");\n");
        int handler=M(i,"else_body");
        REQUIRE(r59count(r,handler)>1&&NODE(handler+1,"Create")&&r59type(r,M(handler+1,"declared"),"FileResourceFailure"),i);
        for(int j=END(handler+1);j<END(handler);j=END(j))if(!r59literal_show(r,j))return false;
        OUT("}\n");
    }
    OUT("idiom_cleanup();return 0;}\n");
    REQUIRE(seen&&r->fn[r->mainfn].slots,body);
    return true;
}
static void r59sig(R59 *r,R59Fn *f){
    OUT("%s r59_%s(idiom_rabi_frame parent,size_t dest,const idiom_rabi_arg *args,const int64_t *nums)",
        f->returns?"idiom_rabi_owner":"void",f->name);
}
static bool r59resources(R59 *r){
    idiom_record_Verdict v=idiom_r_validate(r->tree,false);
    REQUIRE(!*v.f_code,1);
    for(int k=0;k<r->count;k++){
        int invalid=(int)idiom_r_r60_admit(r->tree,r->fn[k].node);
        REQUIRE(!invalid,invalid);
    }
    if(r->sockets){
        OUT("#include \"idiom_resource_abi_impl.h\"\n#include \"idiom_socket_owner.h\"\n");
        r->extended=true;
    }
    OUT("#ifdef IDIOM_R59_OBJECT\n#include \"idiom_shared_runtime.h\"\n#else\n#include \"idiom_resource_abi_impl.h\"\n#endif\n"
        "static void r59_types(idiom_rabi_type *t){for(int i=0;i<64;i++)t[i]=IDIOM_RABI_FILE_TYPE;}\n"
        "static void r59_check(idiom_rabi_status s){if(s==IDIOM_RABI_NOMEM)idiom_rabi_raise(\"FileResourceFailure\",\"resource frame allocation failed\");"
        "if(s!=IDIOM_RABI_OK)idiom_panic(\"invalid resource plan\");}\n");
    for(int k=0;k<r->count;k++){
        R59Fn *f=&r->fn[k];
        if(f->entry)continue;
        f->tcp_result=r->sockets&&r59type(r,M(f->node,"result"),"TcpResource");
        f->returns=f->tcp_result||r59type(r,M(f->node,"result"),"FileResource");
        REQUIRE(f->returns||r59type(r,M(f->node,"result"),"action"),f->node);
        EACH(p,M(f->node,"params")){
            bool tcp=r->sockets&&r59type(r,M(p,"typ"),"TcpResource");
            bool file=tcp||r59type(r,M(p,"typ"),"FileResource");
            if(tcp)f->tcp|=BIT(f->files);
            REQUIRE(f->n<32&&(file||r59type(r,M(p,"typ"),"integer")),p);
            f->args[f->n++]=(R59Binding){F(p,"ident"),p,file?f->files++:-1,file,false};
        }
        if(f->returns&&(f->files||r->count>2))r->extended=true;
        REQUIRE(f->files||f->returns,f->node);
        r59sig(r,f);OUT(";\n");
    }
    for(int k=0;k<r->count;k++){
        R59Fn *f=&r->fn[k];r->current=k;
        int body=M(f->node,"body");
        if(f->entry)continue;
        if(r->sockets)OUT("static void init_slots%d(idiom_rabi_type *);\n",k);
        OUT("/* R59 BEGIN %s */\n",f->name);
        r59sig(r,f);
        OUT("{idiom_rabi_frame frame;idiom_rabi_owner o[64]={0};idiom_rabi_type types[64];r59_types(types);(void)nums;(void)dest;(void)o;\n");
        if(r->sockets)OUT("init_slots%d(types);\n",k);
        if(f->returns)OUT("r59_check(idiom_rabi_enter_result(parent,args,%d,types,64,dest,%s,&frame));\n",f->files,f->tcp_result?"IDIOM_TCP_TYPE":"IDIOM_RABI_FILE_TYPE");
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
        if(f->returns)REQUIRE(e.terminal,f->node);
        else{
            r59op(r,f->node,"finish",-1,e.live,0,-1);
            OUT("r59_check(idiom_rabi_finish(frame));\n");
        }
        OUT("}\n/* R59 END */\n");
    }
    r->current=r->mainfn;
    if(r->sockets)OUT("static void init_slots%d(idiom_rabi_type *);\n",r->mainfn);
    if(!r59main(r,M(r->fn[r->mainfn].node,"body")))return false;
    if(r->sockets)for(int k=0;k<r->count;k++){
        OUT("static void init_slots%d(idiom_rabi_type *t){(void)t;\n",k);
        for(int s=0;s<64;s++)if(r->fn[k].tcp&BIT(s))OUT("t[%d]=IDIOM_TCP_TYPE;\n",s);
        OUT("}\n");
    }
    REQUIRE(r->extended,1);
    for(int k=0;k<r->count;k++)for(int j=0;j<r->count;j++)
        if(r->fn[j].edges&BIT(k))r->fn[j].edges|=r->fn[k].edges;
    for(int k=0;k<r->count;k++){
        REQUIRE(!(r->fn[k].edges&BIT(k)),r->fn[k].node);
        REQUIRE(k==r->mainfn||(r->fn[r->mainfn].edges&BIT(k)),r->fn[k].node);
    }
    return true;
}
static bool r60local(R59 *r,R59Env *e,int i,int depth){
    REQUIRE(depth<16,i);
    if(NODE(i,"SetVar")||NODE(i,"Create"))return r59scalar(r,e,i);
    bool loop=NODE(i,"While");
    REQUIRE((loop||NODE(i,"If"))&&!*F(i,"e4b_attempt")&&!*F(i,"r59_task_scope"),i);
    OUT("%s(",loop?"while":"if");
    if(!r59expr(r,e,M(i,"condition"),0,true))return false;
    OUT("){\n");
    if(loop)OUT("if(e6c_cancelled(&w->token))return;\n");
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
    bool texts=r59type(r,M(ps+1,"typ"),"channel of string");
    REQUIRE(r59count(r,ps)==1&&(texts||r59type(r,M(ps+1,"typ"),"channel of integer"))
            &&r59type(r,M(rid,"result"),"action"),rid);
    const char *name=F(ps+1,"ident");
    R59Env locals={0};bool receiver=false;
    OUT("static void worker%d(struct e6c_job *w){(void)w;\n",k);
    r->compute=true;
    EACH(i,M(rid,"body")){
        if(!NODE(i,"Show")){
            REQUIRE(!r59eq(F(i,"ident"),name),i);
            if(!r60local(r,&locals,i,0))return false;
            continue;
        }
        bool recv=IS(i,"r58_channel_receive",name);
        REQUIRE(n<64&&(recv||IS(i,"r58_channel_send",name))&&(!n||recv==receiver),i);
        receiver=recv;
        if(!recv){
            int x=M(i,"expr");
            if(texts&&NODE(x,"Literal")&&IS(x,"kind","string")){
                OUT("w->texts[%d]=",n);r59quote(r->code,F(x,"value"));OUT(";\n");
            }else{
                if(texts){REQUIRE(NODE(x,"TextFromInteger"),x);x=M(x,"value");}
                OUT("w->values[%d]=",n);
                if(!r59expr(r,&locals,x,0,false))return false;
                OUT(";\n");
            }
        }
        ++n;
    }
    REQUIRE(n>0,rid);r->compute=false;
    f->messages=n;f->receiver=receiver;f->texts=texts;
    OUT("}\n");return true;
}
static bool r59scope(R59 *r,int scope,int depth){
    REQUIRE(depth<16&&NODE(scope,"If")&&IS(scope,"r59_task_scope","yes"),scope);
    int body=M(scope,"then_body"),q=body+1;
    bool texts=r59type(r,M(q,"declared"),"channel of string");
    REQUIRE(NODE(q,"Create")&&IS(q,"mutable","false")&&(texts||r59type(r,M(q,"declared"),"channel of integer")),q);
    EACH(child,body)if(IS(child,"r59_task_scope","yes")&&!r59scope(r,child,depth+1))return false;
    int quotas[64]={0},removed=0,producers=0;
    OUT("static int scope%d(void)",scope);
    const char *queue=F(q,"ident");
    int jobs=0,sends=0,receives=0,mainreads=0;
    R59Env handles={0};uint64_t live=0,cancelled=0;
    OUT("{struct e6c_channel queue;struct e6c_job jobs[64];memset(jobs,0,sizeof jobs);int64_t cap=");
    R59Env empty={0};
    if(!r59expr(r,&empty,M(q,"expr"),0,false))return false;
    OUT(";if(cap<1||cap>65536){return 1;}\n");
    int i=END(q);
    while(i<END(body)&&NODE(i,"Create")){
        int x=M(i,"expr"),args=M(x,"args"),k=r59find(r,F(x,"callee"));
        const char *name=F(i,"ident");
        REQUIRE(jobs<64&&IS(i,"e5e_handle","yes")&&IS(i,"mutable","false")&&NODE(x,"Call")&&IS(x,"e5d_spawn","yes")
            &&k>=0&&r59count(r,args)==1&&NODE(args+1,"Name")&&IS(args+1,"ident",queue)&&!r59eq(name,queue)
            &&r59lookup(&handles,name)<0,i);
        REQUIRE(k!=r->mainfn,i);
        R59Fn *f=&r->fn[k];REQUIRE(f->texts==texts,i);
        if(f->receiver){receives+=f->messages;quotas[jobs]=f->messages;}
        else{producers++;sends+=f->messages;}
        OUT("jobs[%d].receiver=%d;jobs[%d].count=%d;jobs[%d].compute=worker%d;jobs[%d].arguments=idiom_argument_count();\n",
            jobs,f->receiver,jobs,f->messages,jobs,k,jobs);
        handles.b[handles.n++]=(R59Binding){name,i,jobs,false,false};
        r59op(r,i,"spawn",jobs,live,live|BIT(jobs),k);live|=BIT(jobs);
        r->fn[r->mainfn].edges|=BIT(k);jobs++;i=END(i);
    }
    REQUIRE(jobs>0,scope);
    OUT("if(!e6c_channel_init(&queue,(size_t)cap)){return 1;}queue.strings=%d;queue.producers=%d;\n"
        "for(int j=0;j<%d;j++)if(!e6c_start_worker(&jobs[j],&queue)){e6c_scope_finish(&queue,jobs,%d,true);return 1;}\n",texts,producers,jobs,jobs);
    bool joining=false,closed=false;
    for(;i<END(body);i=END(i)){
        if(IS(i,"r59_task_scope","yes")){
            OUT("if(scope%d()){e6c_scope_finish(&queue,jobs,%d,true);return 1;}\n",i,jobs);
            r59op(r,i,"nested-scope",-1,live,live,-1);
            continue;
        }
        REQUIRE(NODE(i,"Show")&&!closed,i);
        if(IS(i,"r58_channel_receive",queue)){
            REQUIRE(!joining&&!cancelled,i);
            OUT("{int64_t value;if(e6c_receive(&queue,&value)!=E6C_OK){e6c_scope_finish(&queue,jobs,%d,true);return 1;}e6c_display(&queue,value);}\n",jobs);
            mainreads++;continue;
        }
        if(IS(i,"r58_channel_close",queue)){
            REQUIRE(!live,i);closed=true;continue;
        }
        int op=M(i,"expr"),arg=M(op,"value"),k=r59lookup(&handles,F(arg,"ident"));
        REQUIRE(NODE(arg,"Name")&&k>=0&&(live&BIT(k)),i);
        if(IS(op,"e5d_task_op","cancel")){
            REQUIRE(!(cancelled&BIT(k))&&!mainreads&&(!sends||!receives||quotas[k]),i);
            removed+=quotas[k];
            OUT("e6c_cancel_request(&jobs[%d].token);idiom_show_int(0);\n",k);
            cancelled|=BIT(k);r59op(r,i,"cancel",k,live,live,-1);
        }else{
            REQUIRE(IS(op,"e5d_task_op","join"),i);joining=true;
            OUT("e6c_join_worker(&jobs[%d]);idiom_show_int(0);\n",k);
            r59op(r,i,"join",k,live,live&~BIT(k),-1);live&=~BIT(k);
        }
    }
    uint64_t all=jobs==64?UINT64_MAX:BIT(jobs)-1;
    if(cancelled&&sends&&receives)REQUIRE(receives-removed>=sends,scope);
    else REQUIRE(cancelled?cancelled==all:sends==receives+mainreads,scope);
    r59op(r,scope,"scope-exit",-1,live,0,-1);
    OUT("e6c_scope_finish(&queue,jobs,%d,false);return queue.failed?1:0;}\n",jobs);
    return true;
}
static bool r59channels(R59 *r){
    r->current=r->mainfn;
    OUT("#include \"idiom_stage0_runtime.h\"\n#include \"idiom_blocking_int_channel.h\"\n");
    for(int k=0;k<r->count;k++)if(k!=r->mainfn&&!r60worker(r,k))return false;
    EACH(i,M(r->fn[r->mainfn].node,"body"))if(!r59scope(r,i,0))return false;
    for(int j=0;j<r->count;j++)REQUIRE(j==r->mainfn||(r->fn[r->mainfn].edges&BIT(j)),r->fn[j].node);
    OUT("int main(int argc,char **argv){idiom_set_arguments(argc,argv);\n");
    EACH(i,M(r->fn[r->mainfn].node,"body"))OUT("if(scope%d()){idiom_cleanup();return 1;}\n",i);
    OUT("idiom_cleanup();return 0;}\n");return true;
}
static int r60_unit_count;
static const char *r60_provider;
static bool r59plan(R59 *r){
    int root=M(0,"root"),bs=M(root,"blueprints");
    REQUIRE(root>0&&r->tree.len<65536&&!r59count(r,M(root,"exports"))&&!r59count(r,M(root,"contracts"))
            &&!r59count(r,M(root,"implementations"))&&!*F(root,"e6r_families"),1);
    for(size_t j=0;j<r->tree.len;j++){
        const char *k=r->tree.data[j].f_key;
        if(r59eq(k,"r59_task_scope"))r->channels=true;
        if(r59eq(k,"e6r_nominal")&&r59eq(r->tree.data[j].f_value,"TcpResource"))r->sockets=true;
        REQUIRE(!r59eq(k,"e6_alias")&&!r59eq(k,"e4c_rethrow"),(int)j);
    }
    REQUIRE(r59count(r,bs)==1&&IS(bs+1,"line","0")&&IS(bs+1,"name",r->channels?"TaskFailure":"FileResourceFailure"),root);
    r->mainfn=-1;
    EACH(i,M(root,"routines")){
        const char *name=F(i,"name");
        REQUIRE(strcmp(name,"types")&&strcmp(name,"check")&&*name&&IS(i,"type_param","null")&&r->count<64&&r59find(r,name)<0,i);
        for(const unsigned char *c=(const unsigned char *)name;*c;c++)REQUIRE(isalnum(*c)||*c=='_',i);
        bool entry=r59eq(name,"main");
        if(entry){
            REQUIRE(!r59count(r,M(i,"params"))&&r59type(r,M(i,"result"),"action"),i);
            r->mainfn=r->count;
        }
        r->fn[r->count++]=(R59Fn){.name=name,.node=i,.entry=entry};
    }
    REQUIRE(r->mainfn>=0&&(r->count>1||r->sockets)&&!(r->channels&&r->sockets),root);
    if(r60_unit_count){
        REQUIRE(!r->channels&&!r->sockets&&r->count==r60_unit_count,root);
        REQUIRE(r60_provider?r59eq(r->fn[0].name,r60_provider):r->mainfn==0,root);
        r->extended=true;
    }
    fprintf(r->proof,"{\"format\":\"IDIOM-%s-1\",\"executable_admission\":true,\"operations\":[",r->channels?"TASK-SCOPE":r->sockets?"TCP-IR":"FILE-IR");
    if(r->channels){if(!r59channels(r))return false;}
    else{
        for(size_t j=0;j<r->tree.len;j++){
            const char *k=r->tree.data[j].f_key;
            REQUIRE(strncmp(k,"e5",2)&&(strncmp(k,"r58_channel",11)||(r->sockets&&r59eq(k,"r58_channel_send"))), (int)j);
        }
        if(!r59resources(r))return false;
    }
    fprintf(r->proof,"],\"idiom_ownership_checked\":%s,\"routines\":[",r->channels?"false":"true");
    for(int j=0;j<r->count;j++){
        R59Fn *f=&r->fn[j];
        fprintf(r->proof,"%s{\"name\":\"%s\",\"node\":%d,\"consumes\":%d,\"result\":%s,\"slots\":%d,\"reachable\":\"%016llx\",\"parameters\":\"",
            j?",":"",f->name,f->node,f->files,f->returns?"true":"false",f->slots,(unsigned long long)f->edges);
        for(int a=0;a<f->n;a++)fputc(f->args[a].file?'F':'I',r->proof);
        fprintf(r->proof,"\"}");
    }
    fprintf(r->proof,"]}\n");return true;
}
static char *r59compile(const char *src,bool report){
    idiom_gc_root_node *mark=idiom_gc_root_mark();
    idiom_record_CompactResult ast=idiom_r_compact_compile_mode(src,false,10);
    if(*ast.f_rejection||strncmp(ast.f_emitted,"{\"format\":\"S1-AST1\"",19))return NULL;
    idiom_gc_root(&ast,idiom_gc_trace_record_CompactResult);
    idiom_record_NodeTree t=idiom_r_scan_tree(ast.f_emitted);
    idiom_gc_root(&t,idiom_gc_trace_record_NodeTree);
    char *code=NULL,*proof=NULL;size_t nc=0,np=0;
    R59 r={.tree=t.f_items,.code=open_memstream(&code,&nc),.proof=open_memstream(&proof,&np)};
    bool ok=!*t.f_error&&r.code&&r.proof&&r59plan(&r);
    if(r.code&&fclose(r.code))ok=false;
    if(r.proof&&fclose(r.proof))ok=false;
    idiom_gc_root_restore(mark);
    if(!ok||!report)free(proof);
    if(!ok||report)free(code);
    return ok?(report?proof:code):NULL;
}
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

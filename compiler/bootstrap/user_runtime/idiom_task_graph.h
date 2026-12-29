#ifndef IDIOM_TASK_GRAPH_H
#define IDIOM_TASK_GRAPH_H
#include "idiom_blocking_int_channel.h"
/* Synchronous host scope. Dependencies must be a DAG. Each worker must poll
 * its token or use cancellable channel operations. Contexts live until join. */
struct idiom_graph_node {
    uint64_t predecessors;
    bool (*run)(void *,struct e6c_cancel_token *);
    void *context;
};
struct idiom_graph_scope {
    const struct idiom_graph_node *nodes;
    struct e6c_cancel_token tokens[64];
    size_t count;
};
struct idiom_graph_job {
    struct idiom_graph_scope *scope;
    size_t index;
    pthread_t thread;
};
static inline void idiom_graph_cancel(struct idiom_graph_scope *s){
    for(size_t i=0;i<s->count;i++)e6c_cancel_request(&s->tokens[i]);
}
static inline void *idiom_graph_worker(void *arg){
    struct idiom_graph_job *j=arg;
    struct idiom_graph_scope *s=j->scope;
    const struct idiom_graph_node *n=&s->nodes[j->index];
    struct e6c_cancel_token *t=&s->tokens[j->index];
    if(!e6c_cancelled(t)&&!n->run(n->context,t))idiom_graph_cancel(s);
    return NULL;
}
static inline bool idiom_graph_run(const struct idiom_graph_node *nodes,size_t count){
    if(!nodes||!count||count>64)return false;
    uint64_t pending=count==64?UINT64_MAX:(UINT64_C(1)<<count)-1;
    uint64_t waves[64];
    size_t total=0;
    for(size_t i=0;i<count;i++)
        if(!nodes[i].run||(nodes[i].predecessors&~pending))return false;
    while(pending){
        uint64_t ready=0;
        for(size_t i=0;i<count;i++)
            if(!(nodes[i].predecessors&pending))ready|=UINT64_C(1)<<i;
        ready&=pending;
        if(!ready)return false;
        waves[total++]=ready;
        pending&=~ready;
    }
    struct idiom_graph_scope scope={.nodes=nodes,.count=count};
    struct idiom_graph_job jobs[64];
    bool ok=true;
    size_t init=0;
    while(init<count){
        if(!e6c_cancel_token_init(&scope.tokens[init])){ok=false;break;}
        init++;
    }
    for(size_t w=0;ok&&w<total;w++){
        size_t started=0;
        for(size_t i=0;i<count;i++)if(waves[w]&(UINT64_C(1)<<i)){
            if(e6c_cancelled(&scope.tokens[i]))break;
            struct idiom_graph_job *j=&jobs[started];
            j->scope=&scope;j->index=i;
            if(pthread_create(&j->thread,NULL,idiom_graph_worker,j)){
                idiom_graph_cancel(&scope);
                break;
            }
            started++;
        }
        for(size_t i=0;i<started;i++)e6c_check(pthread_join(jobs[i].thread,NULL));
        ok=!e6c_cancelled(&scope.tokens[0]);
    }
    while(init)e6c_cancel_token_destroy(&scope.tokens[--init]);
    return ok;
}
#endif

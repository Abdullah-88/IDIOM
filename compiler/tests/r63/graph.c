#include "idiom_task_graph.h"
#include <assert.h>
#include <sched.h>
static bool mark(void *p,struct e6c_cancel_token *t){
    (void)t;(*(int *)p)++;return true;
}
static bool wait_input(void *p,struct e6c_cancel_token *t){
    int64_t value;
    assert(e6c_receive_cancellable(p,&value,t)==E6C_CANCELLED);
    return true;
}
static bool fail_after_wait(void *p,struct e6c_cancel_token *t){
    struct e6c_channel *c=p;
    while(!e6c_cancelled(t)){
        pthread_mutex_lock(&c->lock);
        bool ready=c->waiting_readers!=0;
        pthread_mutex_unlock(&c->lock);
        if(ready)break;
        sched_yield();
    }
    return false;
}
int main(void){
    int seen[4]={0};
    struct idiom_graph_node nodes[]={{0,mark,seen},{1,mark,seen+1},{1,mark,seen+2},{6,mark,seen+3}};
    assert(idiom_graph_run(nodes,4));
    for(int i=0;i<4;i++)assert(seen[i]==1);
    nodes[0].predecessors=8;
    assert(!idiom_graph_run(nodes,4)&&seen[0]==1);
    nodes[0].predecessors=16;
    assert(!idiom_graph_run(nodes,4));
    for(int i=0;i<100;i++){
        struct e6c_channel q;
        assert(e6c_channel_init(&q,1));
        struct idiom_graph_node group[]={{0,wait_input,&q},{0,fail_after_wait,&q},{3,mark,seen}};
        assert(!idiom_graph_run(group,3)&&seen[0]==1);
        e6c_close(&q);e6c_channel_destroy(&q);
    }
}

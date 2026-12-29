#include <stdlib.h>
#include <assert.h>
#include <stdbool.h>
static int active;
static bool fail;
static void *track(size_t n){
    if(fail)return NULL;
    void *p=malloc(n);
    if(p)active++;
    return p;
}
static void *zero(size_t n,size_t size){
    void *p=calloc(n,size);
    if(p)active++;
    return p;
}
static void drop(void *ptr){
    if(ptr){assert(active>0);active--;}
    free(ptr);
}
#define malloc track
#define calloc zero
#define free drop
#include "idiom_blocking_int_channel.h"
#undef malloc
#undef calloc
#undef free
/* Synchronous worker invocation forces exact states without racing counters. */
static void stage(struct e6c_job *job){
    struct r61_list xs={.count=1,.values={42}};
    if(!r61_stage(job,0,&xs))return;
    xs.values[0]=23;
    if(!r61_stage(job,1,&xs))return;
    if(job->arguments==1)r61_raise(job,"stop after staging");
}
int main(void){
    for(int i=0;i<500;i++){
        struct e6c_channel q;
        assert(e6c_channel_init(&q,2));
        q.lists=true;q.producers=1;
        struct e6c_job producer={.queue=&q,.compute=stage,.count=2,.arguments=i%4};
        assert(e6c_cancel_token_init(&producer.token));
        if(i%4==2)e6c_cancel_request(&producer.token);
        fail=i%4==3;
        e6c_worker(&producer);
        fail=false;
        e6c_cancel_token_destroy(&producer.token);
        if(i%4==0){
            assert(q.size==2&&active==3);
            int64_t value=0;
            assert(e6c_receive(&q,&value)==E6C_OK);
            struct r61_list *p=(struct r61_list *)(intptr_t)value;
            assert(p->count==1&&p->values[0]==42);drop(p);
            /* The second snapshot must be released by destruction. */
        }else{
            assert(!q.size&&active==1);
            if(i%4==1)assert(q.failed&&!strcmp(q.issue,"stop after staging"));
            if(i%4==3)assert(q.failed&&!strcmp(q.issue,"list allocation failed"));
        }
        assert(q.closed);
        e6c_channel_destroy(&q);assert(active==0);
    }
    return 0;
}

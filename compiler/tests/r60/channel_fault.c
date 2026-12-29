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
int main(void){
    for(int i=0;i<500;i++){
        struct e6c_channel q;
        struct e6c_job worker={.queue=&q,.texts={"one","two","three"}};
        assert(e6c_channel_init(&q,2));q.strings=true;
        assert(e6c_cancel_token_init(&worker.token));
        assert(e6c_publish_text(&worker,0)==E6C_OK);
        assert(e6c_publish_text(&worker,1)==E6C_OK);
        int64_t value=0;
        assert(e6c_receive(&q,&value)==E6C_OK);
        assert(!strcmp((char *)(intptr_t)value,"one"));drop((char *)(intptr_t)value);
        assert(e6c_publish_text(&worker,2)==E6C_OK);
        assert(q.head==1&&active==3);
        if(i%2){
            fail=true;
            assert(e6c_publish_text(&worker,2)==E6C_CLOSED&&q.failed);
            fail=false;
        }else{
            e6c_cancel_request(&worker.token);
            assert(e6c_publish_text(&worker,2)==E6C_CANCELLED);
        }
        assert(active==3);
        e6c_cancel_token_destroy(&worker.token);
        e6c_close(&q);e6c_channel_destroy(&q);assert(active==0);
    }
    return 0;
}

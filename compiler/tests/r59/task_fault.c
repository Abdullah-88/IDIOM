#define _POSIX_C_SOURCE 200809L
#include "idiom_stage0_runtime.h"
#include <errno.h>
#include <assert.h>
static unsigned live,calls,fail_at;
static int create_test(pthread_t *t,const pthread_attr_t *a,void *(*fn)(void *),void *arg){
    if(++calls==fail_at)return EAGAIN;
    int rc=pthread_create(t,a,fn,arg);if(!rc)live++;return rc;
}
static int join_test(pthread_t t,void **v){
    int rc=pthread_join(t,v);assert(!rc&&live);live--;return rc;
}
#define pthread_create create_test
#define pthread_join join_test
#define main task_test
#include R59_PROGRAM
#undef main
int main(int argc,char **argv){
    for(fail_at=1;fail_at<=3;fail_at++)for(int i=0;i<40;i++){
        calls=0;assert(task_test(argc,argv)==1);assert(!live&&calls==fail_at);
    }
    return 0;
}

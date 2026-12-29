#define _POSIX_C_SOURCE 200809L
#include "idiom_mailbox.h"
#include <stdlib.h>
#include <stdio.h>
#include <string.h>
#include <assert.h>
#include <sched.h>
struct record {int id;char *name;};
static int dropped;
static void drop(void *data){
    struct record *v=data;free(v->name);free(v);dropped++;
}
static const struct idiom_payload_type record_type={drop},other={drop};
static struct idiom_message message(int i){
    struct record *v=malloc(sizeof *v);assert(v);
    v->id=i;v->name=strdup("nested");assert(v->name);
    return (struct idiom_message){&record_type,v};
}
static void *producer(void *arg){
    for(int i=0;i<1000;i++){
        struct idiom_message src=message(i);
        int rc;
        while((rc=idiom_mailbox_send(arg,&src))==EAGAIN)sched_yield();
        assert(!rc&&!src.data);
    }
    return NULL;
}
int main(void){
    struct idiom_mailbox box;
    assert(!idiom_mailbox_init(&box,&record_type));
    struct idiom_message dst={&other,NULL};
    assert(idiom_mailbox_receive(&box,&dst)==EINVAL);
    dst.type=&record_type;
    assert(!pthread_mutex_lock(&box.mutex));
    assert(idiom_mailbox_receive(&box,&dst)==EDEADLK);
    assert(!pthread_mutex_unlock(&box.mutex));
    pthread_t thread;
    assert(!pthread_create(&thread,NULL,producer,&box));
    for(int i=0;i<1000;i++){
        int rc;
        while((rc=idiom_mailbox_receive(&box,&dst))==EAGAIN)sched_yield();
        assert(!rc);
        struct record *v=dst.data;
        assert(v->id==i&&!strcmp(v->name,"nested"));
        dst.type->drop(v);dst.data=NULL;
    }
    assert(!pthread_join(thread,NULL));
    struct idiom_message src=message(1000),next=message(1001);
    assert(!idiom_mailbox_send(&box,&src));
    assert(idiom_mailbox_send(&box,&next)==EAGAIN&&next.data);
    assert(!idiom_mailbox_cancel(&box)&&dropped==1001);
    assert(idiom_mailbox_send(&box,&next)==ECANCELED&&next.data);
    next.type->drop(next.data);
    assert(!idiom_mailbox_destroy(&box)&&dropped==1002);
    puts("PASS managed transfers, lock recursion, cancellation and disposal");
}

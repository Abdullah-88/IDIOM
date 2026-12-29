#ifndef IDIOM_BLOCKING_INT_CHANNEL_H
#define IDIOM_BLOCKING_INT_CHANNEL_H
/* Bounded R58 native channel runtime, also usable as a host API.
 * Callers must prevent pthread cancellation during operations and ensure all users
 * have returned before destruction. Close wakes every blocked operation. */
#include <pthread.h>
#include <stdio.h>
#include <stdint.h>
#include <stdbool.h>
#include <stdlib.h>
#include <string.h>

enum e6c_channel_status { E6C_OK, E6C_CLOSED, E6C_CANCELLED, E6C_BUSY };
struct e6c_channel {
    pthread_mutex_t lock;
    pthread_cond_t readable, writable;
    int64_t *data;
    size_t cap, allocated, size, head, waiting_readers, waiting_writers;
    bool closed,strings,failed,lists;
    const char *issue;
    size_t producers;
    /* Explicitly bound payloads are owned by the enclosing task scope. */
    void *bound[128];
    size_t bound_count;
};
static void e6c_check(int error) { if (error) abort(); }
static bool e6c_channel_init(struct e6c_channel *c, size_t capacity) {
    if (!capacity || capacity > 65536) return false;
    memset(c,0,sizeof *c);
    c->allocated=capacity<8?capacity:8;
    c->data=calloc(c->allocated,sizeof *c->data);
    if (!c->data) return false;
    if (pthread_mutex_init(&c->lock,NULL)) goto fail_data;
    if (pthread_cond_init(&c->readable,NULL)) goto fail_mutex;
    if (pthread_cond_init(&c->writable,NULL)) goto fail_readable;
    c->cap=capacity; return true;
fail_readable: e6c_check(pthread_cond_destroy(&c->readable));
fail_mutex: e6c_check(pthread_mutex_destroy(&c->lock));
fail_data: free(c->data); c->data=NULL; return false;
}
/* R38 experimental per-operation cancellation. One operation may register
 * each token at a time; the token is sticky and must outlive that operation.
 * Lock order is token -> channel. While registered, requested is protected
 * by both locks on write, and by the channel lock on wait/commit. Cancellation
 * does not close the channel and never consumes or publishes a value. */
struct e6c_cancel_token {
    pthread_mutex_t lock;
    struct e6c_channel *active;
    bool requested;
};
static bool e6c_cancel_token_init(struct e6c_cancel_token *t) {
    memset(t,0,sizeof *t); return pthread_mutex_init(&t->lock,NULL)==0;
}
static void e6c_cancel_request(struct e6c_cancel_token *t) {
    e6c_check(pthread_mutex_lock(&t->lock));
    struct e6c_channel *c=t->active;
    if(c)e6c_check(pthread_mutex_lock(&c->lock));
    t->requested=true;
    if(c){
        e6c_check(pthread_cond_broadcast(&c->readable));
        e6c_check(pthread_cond_broadcast(&c->writable));
        e6c_check(pthread_mutex_unlock(&c->lock));
    }
    e6c_check(pthread_mutex_unlock(&t->lock));
}
static void e6c_cancel_token_destroy(struct e6c_cancel_token *t) {
    /* All users and concurrent requesters must have joined. */
    if(t->active)abort();
    e6c_check(pthread_mutex_destroy(&t->lock));
}
/* Success returns with c locked and optional t registered. */
static enum e6c_channel_status e6c_begin(struct e6c_channel *c,struct e6c_cancel_token *t) {
    if(t){
        e6c_check(pthread_mutex_lock(&t->lock));
        if(t->active||t->requested){
            enum e6c_channel_status result=t->active?E6C_BUSY:E6C_CANCELLED;
            e6c_check(pthread_mutex_unlock(&t->lock));return result;
        }
    }
    e6c_check(pthread_mutex_lock(&c->lock));
    if(t){t->active=c;e6c_check(pthread_mutex_unlock(&t->lock));}
    return E6C_OK;
}
static void e6c_end(struct e6c_channel *c,struct e6c_cancel_token *t) {
    e6c_check(pthread_mutex_unlock(&c->lock));
    if(t){
        e6c_check(pthread_mutex_lock(&t->lock));
        if(t->active!=c)abort();
        t->active=NULL;
        e6c_check(pthread_mutex_unlock(&t->lock));
    }
}
static enum e6c_channel_status e6c_send_cancellable(struct e6c_channel *c,int64_t value,struct e6c_cancel_token *t) {
    enum e6c_channel_status status=e6c_begin(c,t);
    if(status!=E6C_OK)return status;
    while ((!t||!t->requested) && !c->closed && c->size==c->cap) {
        ++c->waiting_writers;e6c_check(pthread_cond_wait(&c->writable,&c->lock));--c->waiting_writers;
    }
    if(t&&t->requested)status=E6C_CANCELLED;
    else if(c->closed)status=E6C_CLOSED;
    else {
        /* Grow under the channel lock. Moving references does not copy payloads. */
        if(c->size==c->allocated){
            size_t capacity=c->allocated*2;
            if(capacity>c->cap)capacity=c->cap;
            int64_t *next=calloc(capacity,sizeof *next);
            if(!next){
                c->failed=c->closed=true;
                c->issue="channel growth failed";
                e6c_check(pthread_cond_broadcast(&c->readable));
                e6c_check(pthread_cond_broadcast(&c->writable));
                e6c_end(c,t);
                return E6C_CLOSED;
            }
            for(size_t i=0;i<c->size;i++)next[i]=c->data[(c->head+i)%c->allocated];
            free(c->data);c->data=next;c->head=0;c->allocated=capacity;
        }
        c->data[(c->head+c->size)%c->allocated]=value;++c->size;
        /* Wake all: a selected waiter may have been cancelled. */
        e6c_check(pthread_cond_broadcast(&c->readable));
    }
    e6c_end(c,t);return status;
}
static enum e6c_channel_status e6c_receive_cancellable(struct e6c_channel *c,int64_t *value,struct e6c_cancel_token *t) {
    enum e6c_channel_status status=e6c_begin(c,t);
    if(status!=E6C_OK)return status;
    while ((!t||!t->requested) && !c->closed && !c->size) {
        ++c->waiting_readers;e6c_check(pthread_cond_wait(&c->readable,&c->lock));--c->waiting_readers;
    }
    if(t&&t->requested)status=E6C_CANCELLED;
    else if(!c->size)status=E6C_CLOSED;
    else {
        *value=c->data[c->head];c->head=(c->head+1)%c->allocated;--c->size;
        e6c_check(pthread_cond_broadcast(&c->writable));
    }
    e6c_end(c,t);return status;
}
static enum e6c_channel_status e6c_send(struct e6c_channel *c,int64_t value) {
    return e6c_send_cancellable(c,value,NULL);
}
static enum e6c_channel_status e6c_receive(struct e6c_channel *c,int64_t *value) {
    return e6c_receive_cancellable(c,value,NULL);
}
static void e6c_close(struct e6c_channel *c) {
    e6c_check(pthread_mutex_lock(&c->lock)); c->closed=true;
    e6c_check(pthread_cond_broadcast(&c->readable));e6c_check(pthread_cond_broadcast(&c->writable));
    e6c_check(pthread_mutex_unlock(&c->lock));
}
static void e6c_channel_destroy(struct e6c_channel *c) {
    /* External synchronization required; inspecting counters is not a proof
       that other threads will not enter after this call. */
    if (!c->closed || c->waiting_readers || c->waiting_writers) abort();
    while(c->bound_count)free(c->bound[--c->bound_count]);
    if(c->strings||c->lists)for(size_t i=0;i<c->size;i++)
        free((char *)(intptr_t)c->data[(c->head+i)%c->allocated]);
    c->size=0;
    e6c_check(pthread_cond_destroy(&c->writable));e6c_check(pthread_cond_destroy(&c->readable));
    e6c_check(pthread_mutex_destroy(&c->lock));free(c->data);c->data=NULL;
}
/* R60 groups. Workers compute staged values.
 * Workers never share the parent's managed allocation or exception context. */
struct r61_list {size_t count;int64_t values[64];};
struct e6c_job {
    pthread_t thread;
    struct e6c_channel *queue;
    struct e6c_cancel_token token;
#ifdef IDIOM_GRAPH_DYNAMIC
    int64_t *values,arguments;
    const char **texts;
#else
    int64_t values[64],arguments;
    const char *texts[64];
#endif
    void (*compute)(struct e6c_job *);
    size_t count;
    bool receiver, started, joined;
    enum e6c_channel_status status;
};
static bool e6c_cancelled(struct e6c_cancel_token *t){
    e6c_check(pthread_mutex_lock(&t->lock));
    bool flag=t->requested;
    e6c_check(pthread_mutex_unlock(&t->lock));return flag;
}
/* Queue publication transfers ownership. Failed publication retains it. */
static enum e6c_channel_status e6c_publish_text(struct e6c_job *job,size_t i){
    char decimal[32];
    const char *src=job->texts[i];
    if(!src){
        snprintf(decimal,sizeof decimal,"%lld",(long long)job->values[i]);
        src=decimal;
    }
    size_t n=strlen(src)+1;
    char *copy=malloc(n);
    if(!copy){
        e6c_check(pthread_mutex_lock(&job->queue->lock));
        job->queue->failed=true;
        e6c_check(pthread_mutex_unlock(&job->queue->lock));
        e6c_close(job->queue);
        return E6C_CLOSED;
    }
    memcpy(copy,src,n);
    enum e6c_channel_status status=e6c_send_cancellable(job->queue,(int64_t)(intptr_t)copy,&job->token);
    if(status!=E6C_OK)free(copy);
    return status;
}
static void r61_raise(struct e6c_job *job,const char *message){
    struct e6c_channel *q=job->queue;
    e6c_check(pthread_mutex_lock(&q->lock));
    q->failed=true;
    if(!q->issue)q->issue=message;
    e6c_check(pthread_mutex_unlock(&q->lock));
    e6c_close(q);
}
static bool r61_stop(struct e6c_job *job){
    struct e6c_channel *q=job->queue;
    e6c_check(pthread_mutex_lock(&q->lock));
    bool failed=q->failed;
    e6c_check(pthread_mutex_unlock(&q->lock));
    return failed||e6c_cancelled(&job->token);
}
static bool r61_stage(struct e6c_job *job,size_t at,const struct r61_list *value){
    struct r61_list *copy=malloc(sizeof *copy);
    if(!copy){r61_raise(job,"list allocation failed");return false;}
    *copy=*value;job->values[at]=(int64_t)(intptr_t)copy;
    return true;
}
static void e6c_print_bound(struct e6c_channel *q,int64_t value){
    if(q->lists){
        struct r61_list *v=(struct r61_list *)(intptr_t)value;
        char line[1536];size_t used=0;
        line[used++]='[';
        for(size_t i=0;i<v->count;i++)
            used+=(size_t)snprintf(line+used,sizeof line-used,"%s%lld",i?", ":"",(long long)v->values[i]);
        line[used++]=']';line[used]=0;puts(line);
    }else if(q->strings){char *owned=(char *)(intptr_t)value;puts(owned);}
    else printf("%lld\n",(long long)value);
}
static void e6c_discard(struct e6c_channel *q,int64_t value){
    if(q->strings||q->lists)free((void *)(intptr_t)value);
}
static void e6c_display(struct e6c_channel *q,int64_t value){
    e6c_print_bound(q,value);
    e6c_discard(q,value);
}
static void *e6c_worker(void *ptr){
    struct e6c_job *job=ptr;
    if(job->compute)job->compute(job);
    for(size_t i=0;i<job->count;i++){
        if(r61_stop(job))break;
        if(job->receiver)job->status=e6c_receive_cancellable(job->queue,&job->values[i],&job->token);
        else if(job->queue->strings)job->status=e6c_publish_text(job,i);
        else job->status=e6c_send_cancellable(job->queue,job->values[i],&job->token);
        if(job->status!=E6C_OK)break;
        if(job->queue->lists&&!job->receiver)job->values[i]=0;
        if(job->receiver)e6c_discard(job->queue,job->values[i]);
    }
    if(!job->receiver){
        struct e6c_channel *q=job->queue;
        if(q->lists)for(size_t i=0;i<job->count;i++)free((void *)(intptr_t)job->values[i]);
        e6c_check(pthread_mutex_lock(&q->lock));
        bool last=q->producers&&!--q->producers;
        e6c_check(pthread_mutex_unlock(&q->lock));
        if(last)e6c_close(q);
    }
    return NULL;
}
static bool e6c_start_worker(struct e6c_job *job,struct e6c_channel *queue){
    job->queue=queue;
    if(!e6c_cancel_token_init(&job->token))return false;
    if(pthread_create(&job->thread,NULL,e6c_worker,job)){
        e6c_cancel_token_destroy(&job->token);
        return false;
    }
    job->started=true;
    return true;
}
static void e6c_join_worker(struct e6c_job *job){
    if(!job->started||job->joined)abort();
    e6c_check(pthread_join(job->thread,NULL));
    job->joined=true;
    e6c_cancel_token_destroy(&job->token);
}
static void e6c_scope_finish(struct e6c_channel *q,struct e6c_job *jobs,size_t n,bool failed){
    if(failed){
        for(size_t i=0;i<n;i++)if(jobs[i].started&&!jobs[i].joined)e6c_cancel_request(&jobs[i].token);
        e6c_close(q);
    }
    for(size_t i=0;i<n;i++)if(jobs[i].started&&!jobs[i].joined)e6c_join_worker(&jobs[i]);
    if(!failed)e6c_close(q);
    e6c_channel_destroy(q);
}
#endif
